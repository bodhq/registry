"""predani schvalenych verejnych udaju statickemu katalogu"""

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

from public_index import ROOT, Document, encode, listing, read, releases, rows
from verified import verify_catalog

DATA = ROOT / "web/.generated"


def build(source: Path, preview: bool) -> None:
    catalog = read(source / "catalog.json")
    decisions = read(source / "decisions.json")
    public = verify_catalog(
        source, trust=source / "trust" if preview else ROOT / "trust"
    )
    if (source / "public.json").read_bytes() != public:
        raise ValueError("Nejprve obnovte public.json podle rozhodnutí.")
    approved = {
        (item["id"], item["version"]): item["listing"]
        for item in rows(decisions, "decisions", 1)
        if "listing" in item
    }
    private = releases(catalog)
    groups: dict[str, list[Document]] = {}
    for entry in json.loads(public)["releases"]:
        module_id = entry["id"]
        key = (module_id, entry["version"])
        if key not in approved:
            raise ValueError(f"Vydání {key} nemá potvrzené veřejné odkazy.")
        info = listing(private[key], approved[key])
        urls = (info["repository"], info["fork_of"], "oci://" + info["artifact"])
        if not preview and any(
            (urlsplit(url).hostname or "").endswith(".invalid") for url in urls if url
        ):
            raise ValueError("Ukázková data patří pouze do místního náhledu.")
        if entry["status"] == "withdrawn":
            info["artifact"] = None
        groups.setdefault(module_id, []).append({**entry, **info})

    records = {}
    for module_id, versions in groups.items():
        versions.sort(
            key=lambda item: tuple(map(int, item["version"].split("."))), reverse=True
        )
        records[module_id] = {"versions": versions}
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "modules.json").write_bytes(encode(records))
    (DATA / "snapshot.json").write_bytes(public)
    (DATA / "mode.json").write_bytes(encode({"preview": preview}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Připravit data pro Astro.")
    parser.add_argument("--preview", type=Path, help="Oddělený adresář ukázkových dat")
    args = parser.parse_args()
    try:
        build(args.preview or ROOT, args.preview is not None)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
