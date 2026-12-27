"""spolecna kontrola pro staticky web, verejny index a kontrolu ve skole."""

import json
from pathlib import Path

from catalog import Catalog
from listing import proposal
from provenance import verify_signature
from public_index import LIMIT, ROOT, Document, encode, read, releases, render, rows


def verify_catalog(
    source: Path, base: Path | None = None, trust: Path = ROOT / "trust"
) -> bytes:
    return verified_releases(source, base, trust)[0]


def verified_releases(
    source: Path, base: Path | None, trust: Path
) -> tuple[bytes, dict[str, Document]]:
    catalog = read(source / "catalog.json")
    decisions = read(source / "decisions.json")
    result = render(catalog, decisions, base)
    # navrh nesmi splnit zavislost verejneho vydani
    proposals = Catalog.parse(catalog)
    active = Catalog()
    private = releases(catalog)
    history = {
        (row["id"], row["version"]): row for row in rows(decisions, "decisions", 1)
    }
    available = {}
    for item in json.loads(result)["releases"]:
        if item["status"] != "listed":
            continue
        key = (item["id"], item["version"])
        release = private[key]
        decision = history[key]
        proof = source / "proofs" / decision["sha256"]
        if proof.is_symlink() or (source / "proofs").is_symlink():
            raise ValueError("Doklady nesmějí odkazovat mimo katalog.")
        manifest = proof / "manifest.json"
        if (
            manifest.is_symlink()
            or not manifest.is_file()
            or manifest.stat().st_size > LIMIT
        ):
            raise ValueError("Chybí původní manifest OCI.")
        verify_signature(
            encode(release),
            proof / "release.sig",
            trust / (item["publisher"] + ".pub"),
            "bod-release-v1",
        )
        if (
            proposal(release, manifest.read_bytes(), decision["listing"].get("fork_of"))
            != decision
        ):
            raise ValueError("Rozhodnutí neodpovídá ověřenému manifestu OCI.")
        active.add(proposals.entries[key])
        available[item["id"] + "@" + item["version"]] = release
    active.validate([])
    return result, available
