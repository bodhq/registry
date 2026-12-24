"""verejny vyrez registru bez pristupu ke kodu modulu nebo k instalaci skoly"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 8 * 1024 * 1024
Document = dict[str, Any]


def encode(value: object) -> bytes:
    text = json.dumps(
        value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
    )
    return (text + "\n").encode()


def read(path: Path) -> Document:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError(f"Očekávám běžný soubor do 8 MiB: {path}")
    data = path.read_bytes()
    result = json.loads(data)
    if not isinstance(result, dict) or encode(result) != data:
        raise ValueError(f"Nejednoznačný nebo nestandardní zápis JSON v {path}.")
    return result


def rows(document: Document, field: str, version: int) -> list[Document]:
    if (
        set(document) != {"format", field}
        or type(document["format"]) is not int
        or document["format"] != version
        or not isinstance(document[field], list)
        or not all(isinstance(item, dict) for item in document[field])
    ):
        raise ValueError(f"Neznámý formát seznamu {field}.")
    values: list[Document] = document[field]
    return values


def releases(document: Document) -> dict[tuple[str, str], Document]:
    result = {}
    owners: dict[str, str] = {}
    for entry in rows(document, "entries", 2):
        if set(entry) != {"release", "status"} or entry["status"] != "unreviewed":
            raise ValueError("Chybná položka soukromého katalogu.")
        release = entry["release"]
        name = release["manifest"]["id"]
        key = (name, release["version"])
        if (
            key in result
            or owners.setdefault(name, release["publisher"]) != release["publisher"]
        ):
            raise ValueError("Duplicitní vydání nebo změna vydavatele.")
        result[key] = release
    return result


def label(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("Prázdný nebo neplatný veřejný údaj.")
    return value


def identifier(value: object) -> str:
    name = label(value)
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name in {
        "core",
        "bod",
        "content",
        "komunita",
    }:
        raise ValueError("Neplatný veřejný identifikátor.")
    return name


def version(value: object) -> str:
    number = label(value)
    if len(number) > 40 or not re.fullmatch(
        r"(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){2}", number
    ):
        raise ValueError("Neplatná verze vydání nebo jádra.")
    return number


def project(release: Document, status: str) -> Document:
    # nikdy nekopirujeme cely manifest, odkaz na artefakt ani soukrome rozhodnuti
    manifest = release["manifest"]
    module = identifier(manifest["id"])
    publisher = label(release["publisher"])
    web = manifest.get("web", {}).get("enabled", True)
    permissions = manifest.get("permissions", {})
    required = manifest["requires"]
    if (
        release["format"] != 1
        or manifest["format"] != 1
        or not re.fullmatch(r"[a-z][a-z0-9]*(-[a-z0-9]+)*", publisher)
        or type(web) is not bool
        or not isinstance(permissions, dict)
        or not isinstance(required, list)
        or module in required
        or len(set(required)) != len(required)
    ):
        raise ValueError("Neplatná veřejná metadata.")
    return {
        "id": module,
        "title": label(manifest["title"]),
        "version": version(release["version"]),
        "publisher": publisher,
        "license": label(release["license"]),
        "core": version(release["core_version"]),
        "requires": [identifier(item) for item in required],
        "permissions": {label(key): label(value) for key, value in permissions.items()},
        "web": web,
        "status": status,
    }


def listing(release: Document, metadata: Document) -> Document:
    # odkaz na balicek patri na web jen po vyslovnem potvrzeni presne adresy
    required = {"repository", "description", "artifact"}
    if not isinstance(metadata, dict) or set(metadata) not in (
        required,
        required | {"fork_of"},
    ):
        raise ValueError("Chybná pole veřejného popisu.")
    repository = label(metadata["repository"])
    origin = label(metadata["fork_of"]) if "fork_of" in metadata else None
    for url in (repository, origin):
        if url and (
            not re.fullmatch(
                r"https://[a-z0-9][a-z0-9.-]*[.][a-z]{2,}(?:/[A-Za-z0-9_.-]+){2,}", url
            )
            or any(part in {".", ".."} for part in url.split("/"))
        ):
            raise ValueError("Zadejte veřejné HTTPS URL repozitáře bez parametrů.")
    if origin == repository:
        raise ValueError("Fork musí být samostatný repozitář.")
    artifact = label(metadata["artifact"])
    if artifact != release["artifact"] or not re.fullmatch(
        r"[a-z0-9][a-z0-9.-]*[.][a-z]{2,}(?::[0-9]+)?"
        r"(?:/[a-z0-9]+(?:[._-]+[a-z0-9]+)*)+@sha256:[0-9a-f]{64}",
        artifact,
    ):
        raise ValueError("Veřejná adresa OCI neodpovídá vydání s otiskem.")
    description = label(metadata["description"])
    if len(description) > 280:
        raise ValueError("Popis má nejvýše 280 znaků.")
    return {
        "repository": repository,
        "description": description,
        "artifact": artifact,
        "fork_of": origin,
    }


def render(catalog: Document, decisions: Document, base: Path | None) -> bytes:
    items = releases(catalog)
    history = rows(decisions, "decisions", 1)
    if base:
        old = releases(read(base / "catalog.json"))
        for key, original in old.items():
            if key not in items or encode(items[key]) != encode(original):
                raise ValueError("Přijaté vydání se změnilo nebo chybí.")
        previous = rows(read(base / "decisions.json"), "decisions", 1)
        if encode(history[: len(previous)]) != encode(previous):
            raise ValueError("Historie rozhodnutí se změnila.")

    visible: dict[tuple[str, str], Document] = {}
    for decision in history:
        fields = {"id", "version", "sha256", "status"}
        if decision["status"] == "listed":
            if "listing" not in decision:
                raise ValueError("Zveřejnění vyžaduje schválenou adresu a popis.")
            listing(items[(decision["id"], decision["version"])], decision["listing"])
            fields.add("listing")
        if set(decision) != fields:
            raise ValueError("Neznámé pole rozhodnutí.")
        key = (decision["id"], decision["version"])
        release = items[key]
        if hashlib.sha256(encode(release)).hexdigest() != decision["sha256"]:
            raise ValueError("Otisk rozhodnutí neodpovídá vydání.")
        status = decision["status"]
        if key not in visible:
            if status != "listed":
                raise ValueError("Zařadit lze jen nové vydání.")
        elif status != "withdrawn" or visible[key]["status"] != "listed":
            raise ValueError("Zařazené vydání lze stáhnout pouze jednou.")
        visible[key] = project(release, status)
    return encode(
        {
            "format": 1,
            "revision": len(history),
            "releases": [visible[key] for key in sorted(visible)],
        }
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Veřejný přehled komunitních modulů.")
    parser.add_argument("--digest", type=Path, help="Otisk připraveného vydání")
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--base", type=Path, help="Dříve přijatý stav registru")
    parser.add_argument("--out", type=Path, help="Nový soubor pro porovnání")
    args = parser.parse_args()
    try:
        if args.digest:
            print(hashlib.sha256(encode(read(args.digest))).hexdigest())
            return 0
        index = render(
            read(args.source / "catalog.json"),
            read(args.source / "decisions.json"),
            args.base,
        )
        if args.out:
            with args.out.open("xb") as stream:
                stream.write(index)
        elif (args.source / "public.json").read_bytes() != index:
            raise ValueError("Veřejný přehled se liší od rozhodnutí registru.")
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OSError,
        RecursionError,
    ) as error:
        print(f"Chyba veřejného přehledu. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
