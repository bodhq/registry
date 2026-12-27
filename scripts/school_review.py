"""mistni posouzeni a prevzeti sestavy bez pristupu ke skolnim datum."""

import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path

from bodx import Release, Target
from bodx.files import load
from form_session import serve
from form_worker import listen
from package_check import verify_package
from provenance import verify_signature
from public_index import Document, encode, read
from school_bundle import receive
from school_store import Job, install, sync


def review(
    source: Path,
    trust: Path,
    target: Target,
    selection: list[str],
    previous: Document | None = None,
) -> Document:
    public, available = receive(source, trust, set(selection))
    revision = json.loads(public)["revision"]
    digest = hashlib.sha256(public).hexdigest()
    prior = {}
    if previous is not None:
        if revision < previous["revision"] or (
            revision == previous["revision"] and digest != previous["catalog"]
        ):
            raise ValueError("Katalog je starší nebo změnil přijatou revizi.")
        prior = previous["modules"]
    selected: Document = {}
    modules = []
    for name in selection:
        if name not in available:
            raise ValueError("Požadované vydání chybí nebo bylo staženo.")
        raw = available[name]
        release = Release.model_validate(raw)
        if release.identifier in selected or release.core_version != target.version:
            raise ValueError("Duplicitní modul nebo nekompatibilní jádro.")
        modules.append(release.manifest)
        old = prior.get(release.identifier)
        if old and old["publisher"] != release.publisher:
            raise ValueError("Vydavatel se změnil.")
        if old and old["version"] == release.version and old != raw:
            raise ValueError("Schválená verze se změnila.")
        selected[release.identifier] = raw
    order = target.check(modules)
    # prava i role jsou soucasti podpisu, rozdil slouzi pro cteni spravcem
    changes = {}
    for key in sorted(prior.keys() | selected.keys()):
        old = prior.get(key, {})
        new = selected.get(key, {})
        if old == new:
            continue
        before = old.get("manifest", {})
        after = new.get("manifest", {})
        changes[key] = {
            "from": old.get("version"),
            "to": new.get("version"),
            "added_permissions": sorted(
                set(after.get("permissions", {})) - set(before.get("permissions", {}))
            ),
            "removed_permissions": sorted(
                set(before.get("permissions", {})) - set(after.get("permissions", {}))
            ),
            "changed_fields": sorted(
                field
                for field in before.keys() | after.keys()
                if before.get(field) != after.get(field)
            ),
            "roles_changed": before.get("roles", {}) != after.get("roles", {}),
        }
    return {
        "format": 1,
        "revision": revision,
        "catalog": digest,
        "core": target.version,
        "modules": selected,
        "order": order,
        "changes": changes,
        "previous": hashlib.sha256(encode(previous)).hexdigest() if previous else None,
    }


def approved(path: Path, key: Path) -> Document:
    data = read(path)
    verify_signature(
        encode(data), Path(str(path) + ".sig"), key, "bod-school-review-v1"
    )
    return data


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Porovnat sestavu nebo ověřit souhlas školy."
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--against", type=Path, required=True)
    parser.add_argument("--trust", type=Path, required=True)
    parser.add_argument(
        "--packages", type=Path, help="Adresář s místními OCI layouty podle ID"
    )
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--school-key", type=Path)
    parser.add_argument("--select", nargs="+", default=[])
    parser.add_argument("--empty", action="store_true")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--out", type=Path)
    action.add_argument("--verify", type=Path)
    action.add_argument(
        "--sync",
        type=Path,
        metavar="STORE",
        help="Ověřit katalog a obnovit přehled pro školu",
    )
    parser.add_argument(
        "--install",
        type=Path,
        metavar="STORE",
        help="Spustit kontrolu Pythonu v Dockeru a uložit sestavu",
    )
    parser.add_argument(
        "--probe",
        action="store_true",
        help="Při synchronizaci ověřit uložené balíčky v Dockeru",
    )
    parser.add_argument(
        "--form", metavar="ID@VERSION", help="Otevřít jednorázový místní formulář"
    )
    parser.add_argument("--worker", type=Path, help="Adresář spojení s API školy")
    parser.add_argument("--job", metavar="ID@VERSION")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    if args.worker and not args.form:
        parser.error("--worker vyžaduje --form.")
    has_job = any(v is not None for v in (args.job, args.input, args.result))
    if args.form is not None and (
        not args.form or has_job or args.probe or not args.sync or not args.packages
    ):
        parser.error("Použijte --form s --sync a --packages samostatně.")
    if has_job and (
        args.probe
        or not all((args.sync, args.packages, args.job, args.input, args.result))
    ):
        parser.error(
            "Použijte --sync, --packages, --job, --input a --result bez --probe."
        )
    if args.probe and not (args.sync and args.packages):
        parser.error("--probe vyžaduje --sync a --packages.")
    if args.install and not args.verify:
        parser.error("--install vyžaduje --verify.")
    if args.sync:
        if (
            not args.school_key
            or args.select
            or args.empty
            or args.previous
            or (args.packages and not (args.probe or args.job or args.form))
        ):
            parser.error("--sync vyžaduje klíč školy a žádný výběr.")
        try:
            if args.form:
                binding = None
                if args.worker:
                    if sync(
                        args.sync,
                        args.school_key,
                        args.trust,
                        args.source,
                        Target.read(args.against),
                    ):
                        raise ValueError("Sestava je pozastavená.")
                    binding = read(args.sync / "view/current.json")
                    if args.form not in {
                        m["id"] + "@" + m["version"] for m in binding["modules"]
                    }:
                        raise ValueError("Verze není schválena.")

                def execute(request: Document) -> Document:
                    task = Job(args.form, request, binding=binding)
                    paused = sync(
                        args.sync,
                        args.school_key,
                        args.trust,
                        args.source,
                        Target.read(args.against),
                        args.packages,
                        job=task,
                    )
                    if paused or task.result is None:
                        raise ValueError("Úloha není dostupná.")
                    response = json.loads(task.result)
                    if not isinstance(response, dict):
                        raise ValueError("Chybná odpověď úlohy.")
                    return response

                if binding is not None:
                    listen(args.worker, args.form, binding, execute)
                else:
                    serve(args.form, execute)
                return
            job = Job(args.job, load(args.input)) if args.job else None
            paused = sync(
                args.sync,
                args.school_key,
                args.trust,
                args.source,
                Target.read(args.against),
                args.packages,
                job=job,
            )
            if paused:
                if args.probe or job:
                    parser.error("Sestava je pozastavená.")
                print("Sestava je pozastavená.")
            elif job:
                if job.result is None:
                    raise ValueError("Úloha nevrátila výsledek.")
                fd = os.open(args.result, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(job.result)
                print("Výsledek úlohy uložen.")
            else:
                print("Sestava odpovídá katalogu.")
        except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as error:
            parser.error(str(error))
        return
    if bool(args.select) == args.empty:
        parser.error("Zadej úplný výběr nebo výslovně --empty.")
    if (args.previous or args.verify) and not args.school_key:
        parser.error("Doplň veřejný klíč školy.")
    try:
        prior = approved(args.previous, args.school_key) if args.previous else None
        plan = review(
            args.source, args.trust, Target.read(args.against), args.select, prior
        )
        if args.verify:
            if encode(approved(args.verify, args.school_key)) != encode(plan):
                raise ValueError("Souhlas neodpovídá aktuálnímu návrhu.")
            if plan["modules"] and not args.packages:
                parser.error("Pro převzetí doplň místní balíčky --packages.")
            if args.install:
                install(
                    args.install,
                    args.school_key,
                    args.trust,
                    plan,
                    args.verify,
                    args.packages,
                )
                print("Sestava Pythonu uložena. Web a data jsou odpojené.")
                return
            for name, metadata in plan["modules"].items():
                verify_package(args.packages / name, metadata)
            print("Souhlas odpovídá. Žádný balíček nebyl spuštěn.")
        else:
            with args.out.open("xb") as output:
                output.write(encode(plan))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        sqlite3.Error,
        ImportError,
    ) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
