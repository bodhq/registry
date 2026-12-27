"""predani schvalenych vydani bez internich rozhodnuti, klicu a vrstev OCI."""

import argparse
import hashlib
import json
from pathlib import Path

from provenance import verify_signature
from public_index import LIMIT, ROOT, Document, encode, project, read


def export(source: Path, destination: Path, trust: Path) -> None:
    from verified import verified_releases

    public, available = verified_releases(source, None, trust)
    records = {}
    for key, release in available.items():
        digest = hashlib.sha256(encode(release)).hexdigest()
        signature = source / "proofs" / digest / "release.sig"
        records[key] = {"release": release, "signature": signature.read_text("ascii")}
    data = encode({"format": 1, "index": json.loads(public), "records": records})
    if len(data) > LIMIT:
        raise ValueError("Předání přesáhlo 8 MiB.")
    with destination.open("xb") as stream:
        stream.write(data)


def receive(
    source: Path, trust: Path, selected: set[str], *, official: set[str] | None = None
) -> tuple[bytes, dict[str, Document]]:
    bundle = read(source)
    raw = encode(bundle)
    verify_signature(
        raw, Path(str(source) + ".sig"), trust / "catalog.pub", "bod-catalog-v1"
    )
    if bundle.get("format") != 1 or set(bundle) != {"format", "index", "records"}:
        raise ValueError("Neznámé předání katalogu.")
    index = bundle["index"]
    records = bundle["records"]
    seen = set()
    available = {}
    revision = 0
    for item in index["releases"]:
        key = item["id"] + "@" + item["version"]
        if key in seen or item["status"] not in {"withdrawn", "listed"}:
            raise ValueError("Neplatná verze nebo stav.")
        seen.add(key)
        revision += 1
        if item["status"] == "withdrawn":
            revision += 1
            continue
        entry = records[key]
        release = entry["release"]
        if project(release, "listed") != item:
            raise ValueError("Metadata neodpovídají zveřejněným údajům.")
        available[key] = release
        if key not in selected:
            continue
        verify_signature(
            encode(release),
            entry["signature"].encode("ascii"),
            trust / "authors" / (item["publisher"] + ".pub"),
            "bod-release-v1",
        )
        # oznaceni vyzaduje jeste nezavisle dodany klic organizace
        pin = trust / "bodhq.pub"
        if item["publisher"] == "bodhq" and pin.exists():
            verify_signature(
                encode(release),
                entry["signature"].encode("ascii"),
                pin,
                "bod-release-v1",
            )
            if official is not None:
                official.add(key)
    if (
        set(available) != set(records)
        or index["format"] != 1
        or index["revision"] != revision
    ):
        raise ValueError("Neúplná nebo neplatná revize katalogu.")
    return encode(index), available


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Připravit podklady pro školy.")
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--trust", type=Path, default=ROOT / "trust")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        export(args.source, args.out, args.trust)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
