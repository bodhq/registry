"""uplne prevzeti lokalni sestavy, bez odeslani souboru do registru."""

import argparse
import hashlib
import io
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from bodx import Target
from listing import proposal
from public_index import encode, read
from school_bundle import export
from school_review import review
from school_store import install, sync


def sign(file: Path, key: Path, namespace: str) -> None:
    subprocess.run(
        ["ssh-keygen", "-q", "-Y", "sign", "-n", namespace, "-f", key, file], check=True
    )


def exercise(root: Path, build: Path, target: Target, version: str) -> None:
    module = read(build / "module.json")
    name = module["id"]
    packages = root / "packages"
    blobs = packages / name / "blobs/sha256"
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
            "size": len(content),
            "digest": "sha256:" + digest,
            "annotations": {"org.opencontainers.image.title": title},
        }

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
    artifact = "demo.invalid/demo/" + name + "@" + store(manifest, "manifest")["digest"]
    release = {
        "format": 1,
        "publisher": "demo",
        "version": version,
        "core_version": target.version,
        "license": "MIT",
        "artifact": artifact,
        "manifest": module,
    }
    decision = proposal(release, manifest, None)
    proof = root / "proofs" / decision["sha256"]
    proof.mkdir(parents=True)
    (proof / "manifest.json").write_bytes(manifest)
    (proof / "release").write_bytes(encode(release))
    sign(proof / "release", authors / "demo", "bod-release-v1")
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
    if name in sys.modules or "bod_" + name in sys.modules:
        raise AssertionError("Hostitel načetl modul.")
    try:
        sync(state, key, trust, source, Target("99.0.0", {}), packages)
    except ValueError:
        if view.exists():
            raise AssertionError("Nekompatibilní modul zůstal v přehledu.") from None
    else:
        raise AssertionError("Nekompatibilní jádro bylo přijato.")
    withdrawn = dict(decision, status="withdrawn")
    withdrawn.pop("listing")
    if (
        not sync(state, key, trust, bundle([decision, withdrawn]), target)
        or view.exists()
    ):
        raise AssertionError("Odvolaná verze zůstala v přehledu.")
    try:
        sync(state, key, trust, source, target, packages)
    except ValueError:
        print("Instalace, izolace, odvolání a odmítnutí starého katalogu prošly.")
    else:
        raise AssertionError("Systém přijal starou revizi.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--against", type=Path, required=True)
    parser.add_argument("--build", type=Path)
    parser.add_argument("--version", default="0.1.0")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        build = args.build
        if not build:
            build = root / "build"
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
            subprocess.run(
                [*cli, "build", project, "--against", args.against, "--out", build],
                check=True,
            )
        exercise(root, build, Target.read(args.against), args.version)
