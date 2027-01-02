"""uplne prevzeti lokalni sestavy, bez odeslani souboru do registru."""

import argparse
import hashlib
import io
import json
import socket
import subprocess
import sys
import tempfile
from collections.abc import Callable
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from bodx import Module, Target
from bodx.files import load
from build_reviewer import build as build_reviewer
from listing import proposal
from public_index import encode, read
from school_bundle import export
from school_review import review
from school_store import install, sync


def sign(file: Path, key: Path, namespace: str) -> None:
    subprocess.run(
        ["ssh-keygen", "-q", "-Y", "sign", "-n", namespace, "-f", key, file], check=True
    )


def exercise(
    root: Path,
    build: Path,
    target: Target,
    version: str,
    request: Path | None,
    expected: Path | None,
    against: Path,
    check_form: bool,
    on_worker_ready: Callable[[Path, Path], None] | None = None,
    on_index: Callable[[bytes], None] | None = None,
    transfer: Callable[[Path, Path, dict], None] | None = None,
) -> None:
    module = read(build / "module.json")
    name = Module.model_validate(module).id
    packages = root / "packages"
    publisher = (root / "publisher" if transfer else packages) / name
    blobs = publisher / "blobs/sha256"
    blobs.mkdir(parents=True)
    trust = root / "trust"
    authors = trust / "authors"
    authors.mkdir(parents=True)
    for key in [root / "school", authors / "demo", trust / "catalog"]:
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True
        )

    def store(content: bytes, title: str) -> dict:
        digest = hashlib.sha256(content).hexdigest()
        (blobs / digest).write_bytes(content)
        return {
            "mediaType": "application/vnd.oci.empty.v1+json"
            if title == "config"
            else "application/octet-stream",
            "size": len(content),
            "digest": "sha256:" + digest,
            "annotations": {"org.opencontainers.image.title": title},
        }

    def publish(build: Path, version: str) -> tuple[dict, dict]:
        if read(build / "module.json") != module:
            raise AssertionError("Neočekávaná změna manifestu.")
        (wheel,) = build.glob("*.whl")
        layers = [
            store(p.read_bytes(), p.name)
            for p in (wheel, build / "module.json", build / "LICENSE")
        ]
        if module.get("web", {}).get("enabled", True):
            buffer = io.BytesIO()
            with ZipFile(buffer, "w") as archive:
                for file in (build / "web").rglob("*"):
                    if file.is_file():
                        archive.write(file, file.relative_to(build / "web"))
            layers.append(store(buffer.getvalue(), "web"))
        manifest = encode(
            {
                "schemaVersion": 2,
                "mediaType": "application/vnd.oci.image.manifest.v1+json",
                "config": store(b"{}", "config"),
                "layers": layers,
                "annotations": {
                    "org.opencontainers.image." + k: v
                    for k, v in {
                        "source": "https://demo.invalid/demo/" + name,
                        "version": version,
                        "description": "Zkouška převzetí",
                        "licenses": "MIT",
                    }.items()
                },
            }
        )
        artifact = (
            "demo.invalid/demo/" + name + "@" + store(manifest, "manifest")["digest"]
        )
        # Pro externí sestavy přijímáme i vlastní název výstupní složky.
        folder = build
        if not check_form:
            folder = root / "metadata" / name
            folder.mkdir(parents=True)
            (folder / "module.json").write_bytes((build / "module.json").read_bytes())
        metadata = root / f"release-{version}.json"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "bodx",
                "pack",
                folder,
                "--against",
                against,
                "--publisher",
                "demo",
                "--version",
                version,
                "--license",
                "MIT",
                "--artifact",
                artifact,
                "--out",
                metadata,
            ],
            check=True,
        )
        release = read(metadata)
        if release["manifest"] != module or release["core_version"] != target.version:
            raise AssertionError("Metadata neodpovídají sestavě.")
        decision = proposal(release, manifest, None)
        proof = root / "proofs" / decision["sha256"]
        proof.mkdir(parents=True)
        (proof / "manifest.json").write_bytes(manifest)
        (proof / "release").write_bytes(metadata.read_bytes())
        sign(proof / "release", authors / "demo", "bod-release-v1")
        if transfer:
            transfer(publisher, packages / name, release)
        return release, decision

    release, decision = publish(build, version)
    history = [decision]
    (root / "catalog.json").write_bytes(
        encode({"format": 2, "entries": [{"status": "unreviewed", "release": release}]})
    )

    def bundle(history: list[dict]) -> Path:
        (root / "decisions.json").write_bytes(
            encode({"format": 1, "decisions": history})
        )
        file = root / f"bundle-{len(history)}"
        export(root, file, authors)
        sign(file, trust / "catalog", "bod-catalog-v1")
        if on_index:
            on_index(encode(read(file)["index"]))
        return file

    source = bundle([decision])
    plan = review(source, trust, target, [name + "@" + version])
    approval = root / "approval"
    approval.write_bytes(encode(plan))
    sign(approval, root / "school", "bod-school-review-v1")
    state = root / "store"
    key = root / "school.pub"
    install(state, key, trust, plan, approval, packages)
    view = state / "view/current.json"
    if (
        sync(state, key, trust, source, target, packages)
        or read(view)["modules"][0]["id"] != name
    ):
        raise AssertionError("Chybí přehled instalace.")
    if request and expected:
        output = root / "result"
        reviewer = root / "reviewer.pyz"
        build_reviewer(reviewer)

        def invoke(selection: str, catalog: Path, success: bool) -> None:
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    reviewer,
                    "--sync",
                    state,
                    "--source",
                    catalog,
                    "--against",
                    against,
                    "--school-key",
                    key,
                    "--trust",
                    trust,
                    "--packages",
                    packages,
                    "--job",
                    selection,
                    "--input",
                    request,
                    "--result",
                    output,
                ],
                capture_output=True,
            )
            if (result.returncode == 0) != success or output.exists() != success:
                raise AssertionError(
                    f"Neočekávaný výsledek úlohy {selection}: {result.stderr!r}"
                )

        invoke(name + "@999.0.0", source, False)
        invoke(name + "@" + version, source, True)
        if load(output) != load(expected) or output.stat().st_mode & 0o077:
            raise AssertionError("Chybná odpověď nebo oprávnění výsledku.")
        output.unlink()
        summary_job = load(request).get("$bod") == "record-summary.v1"
        if check_form or summary_job:
            worker_dir = root / "worker"
            worker_dir.mkdir(mode=0o700)
            command = [
                sys.executable,
                "-I",
                reviewer,
                "--sync",
                state,
                "--source",
                source,
                "--against",
                against,
                "--trust",
                trust,
                "--school-key",
                key,
                "--packages",
                packages,
                "--form",
                name + "@" + version,
                "--worker",
                worker_dir,
            ]
            with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as worker:
                try:
                    if not worker.stdout.readline():
                        raise AssertionError("Školní služba není dostupná.")
                    current = read(view)
                    if on_worker_ready:
                        on_worker_ready(view, worker_dir)

                    def exchange(**changes):
                        packet = {
                            "selection": name + "@" + version,
                            "school": current["school"],
                            "plan": current["plan"],
                            "values": None,
                            **changes,
                        }
                        if "record_summary" in changes:
                            del packet["values"]
                        with socket.socket(socket.AF_UNIX) as client:
                            client.settimeout(100)
                            client.connect(str(worker_dir / (name + ".sock")))
                            client.sendall(json.dumps(packet).encode() + b"\n")
                            with client.makefile("rb") as stream:
                                return stream.read()

                    if (
                        exchange(plan="0" * 64)
                        or exchange(school="0" * 64)
                        or exchange(values={"other": "a"})
                    ):
                        raise AssertionError("Služba přijala neplatné zadání.")
                    counts = dict(records=4, students=2, placements=3)
                    if exchange(record_summary=dict(counts, student_id="test")):
                        raise AssertionError("Služba přijala další pole.")
                    if json.loads(exchange(record_summary=counts)) != {
                        "status": "overlap"
                    }:
                        raise AssertionError("Souhrn neodpovídá zadání.")
                    if json.loads(exchange())["format"] != "form.v1":
                        raise AssertionError("Chybí formulář.")
                    if check_form and json.loads(exchange(values={"fields": "a b"}))[
                        "data"
                    ] != load(expected):
                        raise AssertionError("Výsledek úlohy nesouhlasí.")
                finally:
                    worker.terminate()
            if (worker_dir / (name + ".sock")).exists():
                raise AssertionError("Po ukončení zůstal soket.")
    if name in sys.modules or "bod_" + name in sys.modules:
        raise AssertionError("Hostitel načetl modul.")
    try:
        sync(state, key, trust, source, Target("99.0.0", {}), packages)
    except ValueError:
        if view.exists():
            raise AssertionError("Nekompatibilní modul zůstal v přehledu.") from None
    else:
        raise AssertionError("Nekompatibilní jádro bylo přijato.")
    if check_form:
        project = root / "library"
        config = project / "api/pyproject.toml"
        prefix, _, patch = version.rpartition(".")
        newer = f"{prefix}.{int(patch) + 1}"
        config.write_text(
            config.read_text().replace(f'version = "{version}"', f'version = "{newer}"')
        )
        updated = root / "updated" / name
        subprocess.run(
            [
                sys.executable,
                "-m",
                "bodx",
                "build",
                project,
                "--against",
                against,
                "--out",
                updated,
            ],
            check=True,
        )
        other, change = publish(updated, newer)
        history.append(change)
        (root / "catalog.json").write_bytes(
            encode(
                {
                    "format": 2,
                    "entries": [
                        {"status": "unreviewed", "release": entry}
                        for entry in (release, other)
                    ],
                }
            )
        )
        source = bundle(history)

        def transition(previous: dict, selected: str) -> dict:
            next_plan = review(source, trust, target, [name + "@" + selected], previous)
            consent = root / ("approval-" + selected)
            consent.write_bytes(encode(next_plan))
            sign(consent, root / "school", "bod-school-review-v1")
            install(state, key, trust, next_plan, consent, packages)
            if (
                sync(state, key, trust, source, target, packages)
                or read(view)["modules"][0]["version"] != selected
            ):
                raise AssertionError("Po převzetí je aktivní jiná verze.")
            return next_plan

        upgraded = transition(plan, newer)
        invoke(name + "@" + version, source, False)
        try:
            install(state, key, trust, plan, approval, packages)
        except ValueError:
            pass
        else:
            raise AssertionError("Starý podpis nahradil novější rozhodnutí školy.")
        transition(upgraded, version)
        invoke(name + "@" + newer, source, False)
        invoke(name + "@" + version, source, True)
        if load(output) != load(expected):
            raise AssertionError("Po návratu nefunguje původní úloha.")
        output.unlink()
        print("Aktualizace, odmítnutí starého souhlasu a schválený návrat prošly.")
    withdrawn = dict(decision, status="withdrawn")
    withdrawn.pop("listing")
    revoked = bundle([*history, withdrawn])
    if request and expected:
        if check_form:
            command = [
                sys.executable,
                "-I",
                reviewer,
                "--sync",
                state,
                "--source",
                source,
                "--against",
                against,
                "--school-key",
                key,
                "--trust",
                trust,
                "--packages",
                packages,
                "--form",
                name + "@" + version,
            ]
            with subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
            ) as process:
                try:
                    process.stdout.readline()
                    url = urlsplit(process.stdout.readline().strip())
                    if url.hostname != "127.0.0.1":
                        raise AssertionError("Chybí místní formulář.")

                    def submit(origin: str) -> int:
                        connection = HTTPConnection(url.netloc, timeout=15)
                        try:
                            connection.request(
                                "POST",
                                url.path,
                                "fields=a+b",
                                {
                                    "Origin": origin,
                                    "Content-Type": "application/x-www-form-urlencoded",
                                },
                            )
                            return connection.getresponse().status
                        finally:
                            connection.close()

                    if submit("https://example.invalid") != 403:
                        raise AssertionError("Přijat cizí původ.")
                    if not sync(state, key, trust, revoked, target):
                        raise AssertionError("Chybí odvolání.")
                    if (
                        submit("http://" + url.netloc) != 422
                        or process.wait(timeout=10) == 0
                    ):
                        raise AssertionError("Odvolaná úloha byla přijata.")
                finally:
                    if process.poll() is None:
                        process.kill()
        invoke(name + "@" + version, revoked, False)
    if not sync(state, key, trust, revoked, target) or view.exists():
        raise AssertionError("Odvolaná verze zůstala v přehledu.")
    try:
        sync(state, key, trust, source, target, packages)
    except ValueError:
        print("Instalace, izolace, odvolání a odmítnutí starého katalogu prošly.")
    else:
        raise AssertionError("Systém přijal starou revizi.")


def main(
    argv: list[str] | None = None,
    *,
    on_worker_ready: Callable[[Path, Path], None] | None = None,
    on_index: Callable[[bytes], None] | None = None,
    transfer: Callable[[Path, Path, dict], None] | None = None,
) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--against", type=Path, required=True)
    parser.add_argument("--build", type=Path)
    parser.add_argument("--version", default="0.1.0")
    parser.add_argument("--request", type=Path)
    parser.add_argument("--expected", type=Path)
    args = parser.parse_args(argv)
    args.check_form = not args.build
    if bool(args.request) != bool(args.expected):
        parser.error("Doplňte oba soubory úlohy.")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        build = args.build
        if not build:
            build = root / "build" / "library"
            cli = [sys.executable, "-m", "bodx"]
            project = root / "library"
            subprocess.run(
                [
                    *cli,
                    "init",
                    project,
                    "--no-web",
                    "--version",
                    args.version,
                    "--title",
                    "Knihovna",
                    "--against",
                    args.against,
                    "--license-file",
                    Path(__file__).resolve().parents[1] / "LICENSE",
                ],
                check=True,
            )
            path = project / "module.json"
            manifest = read(path)
            manifest["permissions"]["library.jobs.run"] = "Spočítat pole"
            path.write_bytes(encode(manifest))
            (project / "api/bod_library/job_v1.py").write_text(
                "def run(request):\n"
                '    if request == {"$bod":"form.v1"}:\n'
                '        return {"format":"form.v1","inputs":{"fields":'
                '{"type":"identifiers","label":"Fields"}},"outputs":{"count":"Count"}}\n'
                '    if request.get("$bod") == "record-summary.v1":\n'
                "        assert set(request)=="
                '{"$bod","records","students","placements"}\n'
                '        return {"status":"overlap"}\n'
                '    return {"count": len(request["fields"])}\n'
            )
            args.request = root / "input"
            args.request.write_bytes(encode({"fields": ["a", "b"]}))
            args.expected = root / "expected"
            args.expected.write_bytes(encode({"count": 2}))
            subprocess.run(
                [*cli, "build", project, "--against", args.against, "--out", build],
                check=True,
            )
        exercise(
            root,
            build,
            Target.read(args.against),
            args.version,
            args.request,
            args.expected,
            args.against,
            args.check_form,
            on_worker_ready=on_worker_ready,
            on_index=on_index,
            transfer=transfer,
        )


if __name__ == "__main__":
    main()
