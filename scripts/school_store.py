"""soukrome uloziste jedne skoly, bez importu kodu autora do hostitele."""

import hashlib
import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bodx import Target

from package_check import verify_package
from provenance import verify_signature
from public_index import Document, encode, read
from school_bundle import receive


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def key_id(path: Path) -> str:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
        raise ValueError("Chybí klíč.")
    fields = path.read_text().split()
    if len(fields) < 2 or fields[0] != "ssh-ed25519":
        raise ValueError("Chybí klíč Ed25519.")
    return digest(fields[1].encode("ascii"))


@contextmanager
def transaction(
    directory: Path, school: Path, trust: Path
) -> Iterator[sqlite3.Connection]:
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = directory / "school.sqlite"
    if directory.is_symlink() or directory.stat().st_mode & 0o077 or file.is_symlink():
        raise ValueError("Použijte vlastní soukromý adresář s právy 0700.")
    connection = sqlite3.connect(file, timeout=5)
    try:
        connection.execute("PRAGMA trusted_schema=OFF")
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("""CREATE TABLE IF NOT EXISTS state(
              id INTEGER PRIMARY KEY CHECK(id=1), school TEXT, catalog_key TEXT,
              revision INTEGER, snapshot TEXT, current_plan TEXT, suspended INTEGER)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS history(
              hash TEXT PRIMARY KEY, plan BLOB NOT NULL, signature BLOB NOT NULL,
              created TEXT DEFAULT CURRENT_TIMESTAMP)""")
            connection.execute("""CREATE TABLE IF NOT EXISTS packages(
              artifact TEXT PRIMARY KEY, wheel BLOB NOT NULL,
              checksum TEXT NOT NULL)""")
            keys = key_id(school), key_id(trust / "catalog.pub")
            if keys[0] == keys[1]:
                raise ValueError("Škola a katalog musí používat různé klíče.")
            connection.execute(
                "INSERT OR IGNORE INTO state VALUES(1,?,?,-1,NULL,NULL,1)", keys
            )
            if (
                connection.execute("SELECT school,catalog_key FROM state").fetchone()
                != keys
            ):
                raise ValueError("Úložiště patří jiné škole nebo katalogu.")
            yield connection
    finally:
        connection.close()


def advance(db: sqlite3.Connection, revision: int, snapshot: str) -> str | None:
    last, known, current = db.execute(
        "SELECT revision,snapshot,current_plan FROM state"
    ).fetchone()
    if revision < last or (revision == last and known != snapshot):
        raise ValueError("Zastaralý nebo změněný katalog.")
    db.execute("UPDATE state SET revision=?,snapshot=?", (revision, snapshot))
    return str(current) if current else None


@dataclass
class Job:
    selection: str
    request: Document
    result: bytes | None = None
    binding: Document | None = None


def sync(
    directory: Path,
    school: Path,
    trust: Path,
    bundle: Path,
    target: "Target | None" = None,
    packages: Path | None = None,
    *,
    job: Job | None = None,
) -> bool:
    if job is not None:
        job.result = None
        if packages is None or target is None:
            raise ValueError("Chybí jádro nebo balíčky úlohy.")
    # pri odebrani libovolne zavislosti zastavime celou sestavu
    with transaction(directory, school, trust) as db:
        projection = directory / "view"
        if projection.is_symlink():
            raise ValueError("Nepřípustný odkaz na výstup.")
        projection.mkdir(mode=0o700, exist_ok=True)
        output = projection / "current.json"
        current = db.execute("SELECT current_plan FROM state").fetchone()[0]
        if not current:
            output.unlink(missing_ok=True)
            return True
        if (
            job
            and job.binding is not None
            and (
                current != job.binding["plan"]
                or key_id(school) != job.binding["school"]
            )
        ):
            raise ValueError("Plán školy se změnil.")
        record = db.execute(
            "SELECT plan,signature FROM history WHERE hash=?", (current,)
        ).fetchone()
        try:
            if not record:
                raise ValueError("Chybí podepsaná sestava.")
            data, signature = record
            verify_signature(data, signature, school, "bod-school-review-v1")
            if digest(data) != current:
                raise ValueError("Poškozená historie souhlasů.")
            plan = json.loads(data)
            modules = plan["modules"]
            if target:
                from bodx import Release

                if plan["core"] != target.version:
                    raise ValueError("Sestava patří jiné verzi jádra.")
                target.check(
                    [Release.model_validate(item).manifest for item in modules.values()]
                )
            selection = {name + "@" + r["version"] for name, r in modules.items()}
            official: set[str] = set()
            public, available = receive(bundle, trust, selection, official=official)
            advance(db, json.loads(public)["revision"], digest(public))
        except (ValueError, OSError, KeyError, TypeError):
            output.unlink(missing_ok=True)
            raise
        for name, release in modules.items():
            stored = db.execute(
                "SELECT wheel,checksum FROM packages WHERE artifact=?",
                (release["artifact"],),
            ).fetchone()
            if (
                not stored
                or digest(stored[0]) != stored[1]
                or available.get(name + "@" + release["version"]) != release
            ):
                db.execute("UPDATE state SET suspended=1")
                break
        if db.execute("SELECT suspended FROM state").fetchone()[0]:
            output.unlink(missing_ok=True)
            return True
        if packages is not None:
            # pred kazdym spustenim znovu svazeme ulozeny wheel s podepsanym OCI
            try:
                from bodx import Release
                from bodx.sandbox import probe_release, run_job

                selected = None

                for name in plan["order"]:
                    if name not in modules:
                        continue
                    metadata = modules[name]
                    expected = verify_package(packages / name, metadata, collect=True)
                    wheel = db.execute(
                        "SELECT wheel FROM packages WHERE artifact=?",
                        (metadata["artifact"],),
                    ).fetchone()[0]
                    if wheel != expected:
                        raise ValueError("Uložený balíček neodpovídá zdroji OCI.")
                    if job is None:
                        probe_release(Release.model_validate(metadata), wheel)
                    elif name + "@" + metadata["version"] == job.selection:
                        selected = (Release.model_validate(metadata), wheel)
            except (OSError, ValueError, TypeError, KeyError):
                output.unlink(missing_ok=True)
                raise
            if job is not None:
                if selected is None:
                    raise ValueError("Tato verze není v sestavě školy.")
                job.result = run_job(*selected, job.request)
        view = encode(
            {
                "format": 1,
                "school": key_id(school),
                "plan": current,
                "core": plan["core"],
                "checked": int(time.time()),
                "modules": [
                    {
                        "id": name,
                        "version": release["version"],
                        "title": release["manifest"]["title"],
                        "publisher": release["publisher"],
                        "official": name + "@" + release["version"] in official,
                    }
                    for name, release in modules.items()
                ],
            }
        )
        with NamedTemporaryFile(dir=projection, delete=False) as handle:
            handle.write(view)
        Path(handle.name).replace(output)
        return False


def install(
    directory: Path,
    school: Path,
    trust: Path,
    plan: Document,
    approval: Path,
    packages: Path | None,
) -> None:
    from bodx import Release

    try:
        probe_release = import_module("bodx.sandbox").probe_release
    except (ImportError, AttributeError):
        raise ValueError(
            "Převzetí vyžaduje bodx s kontrolou vydání v Dockeru."
        ) from None

    data = encode(plan)
    signature_path = Path(str(approval) + ".sig")
    if (
        signature_path.is_symlink()
        or signature_path.stat().st_size > 16384
        or read(approval) != plan
    ):
        raise ValueError("Neplatný původ souhlasu.")
    signature = signature_path.read_bytes()
    verify_signature(data, signature, school, "bod-school-review-v1")
    with transaction(directory, school, trust) as db:
        current = advance(db, plan["revision"], plan["catalog"])
        if plan["previous"] != current:
            raise ValueError("Souhlas nenavazuje na poslední instalaci.")
        if set(plan["modules"]) - set(plan["order"]):
            raise ValueError("Chybí pořadí modulu.")
        for name in plan["order"]:
            if name not in plan["modules"]:
                continue
            if packages is None:
                raise ValueError("Chybí ověřené podklady OCI.")
            metadata = plan["modules"][name]
            wheel = verify_package(packages / name, metadata, collect=True)
            probe_release(Release.model_validate(metadata), wheel)
            db.execute(
                "INSERT OR REPLACE INTO packages VALUES(?,?,?)",
                (metadata["artifact"], wheel, digest(wheel)),
            )
        db.execute(
            "INSERT INTO history(hash,plan,signature) VALUES(?,?,?)",
            (digest(data), data, signature),
        )
        db.execute(
            "UPDATE state SET current_plan=?,suspended=?",
            (digest(data), not bool(plan["modules"])),
        )
        view = directory / "view"
        if view.is_symlink():
            raise ValueError("Nepřípustný odkaz na výstup.")
        (view / "current.json").unlink(missing_ok=True)
