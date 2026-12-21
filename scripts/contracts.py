"""shoda verzi vyvojovych nastroju a verejnych konzumentu registru"""

import argparse
import json
import re
import tomllib
from pathlib import Path

from public_index import ROOT, encode, read


def check_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    packages = {item["name"]: item for item in lock["package"]}
    kit = "bod-extension-kit"
    pin = project["tool"]["uv"]["sources"][kit]["rev"]
    if (
        not re.fullmatch(r"[a-f0-9]{40}", pin)
        or not packages[kit]["source"]["git"].endswith(f"#{pin}")
        or f"{kit}=={packages[kit]['version']}"
        not in project["project"]["dependencies"]
    ):
        raise ValueError("Verze nebo revize nástroje nesouhlasí se zámkem uv.")
    if not re.search(r"#[a-f0-9]{40}$", packages["bod-module-kit"]["source"]["git"]):
        raise ValueError("Chybí revize sdíleného validátoru.")


def check_snapshots(bod: Path, site: Path) -> None:
    # pracujeme vyhradne s daty, nespoustime skripty ze zadanych repozitaru
    library = bod / "apps/web/src/application/module-library"
    content = site / "src/content"
    expected = encode(read(ROOT / "public.json"))
    if (library / "community.json").read_bytes() != expected:
        raise ValueError("Knihovna školy má odlišný přehled vydání.")
    catalog = json.loads((content / "catalog.json").read_text(encoding="utf-8"))
    if encode(catalog["community"]) != expected:
        raise ValueError("Prezentační web má odlišný přehled vydání.")
    validator = (library / "community-index.ts").read_bytes()
    if validator != (content / "vendor/community-index.ts").read_bytes():
        raise ValueError("Spotřebitelé používají odlišné verze kontraktu.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Porovnat kontrakty a verze.")
    parser.add_argument("--bod", type=Path)
    parser.add_argument("--site", type=Path)
    args = parser.parse_args()
    if bool(args.bod) != bool(args.site):
        parser.error("Zadejte obě pracovní kopie.")
    try:
        check_dependencies()
        if args.bod:
            check_snapshots(args.bod, args.site)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
