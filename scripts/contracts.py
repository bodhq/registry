"""shoda verzi vyvojovych nastroju a prehledu vydani v registru a skole"""

import argparse
import re
import tomllib
from pathlib import Path

from public_index import ROOT, encode, read


def check_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    packages = {item["name"]: item for item in lock["package"]}
    kit = "bod-extension-kit"
    source = project["tool"]["uv"]["sources"][kit]
    pin = source["rev"]
    if (
        not re.fullmatch(r"[a-f0-9]{40}", pin)
        or source["git"] != "https://github.com/bodhq/bodx.git"
        or packages[kit]["source"]["git"] != f"{source['git']}?rev={pin}#{pin}"
        or f"{kit}=={packages[kit]['version']}"
        not in project["project"]["dependencies"]
    ):
        raise ValueError("Verze nebo revize nástroje nesouhlasí se zámkem uv.")
    if not re.search(r"#[a-f0-9]{40}$", packages["bod-module-kit"]["source"]["git"]):
        raise ValueError("Chybí revize sdíleného validátoru.")


def check_snapshot(bod: Path) -> None:
    # pracujeme vyhradne s daty, nespoustime skripty ze zadaneho repozitare
    library = bod / "apps/web/src/application/module-library"
    expected = encode(read(ROOT / "public.json"))
    if encode(read(library / "community.json")) != expected:
        raise ValueError("Knihovna školy má odlišný přehled vydání.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Porovnat kontrakty a verze.")
    parser.add_argument("--bod", type=Path)
    args = parser.parse_args()
    try:
        check_dependencies()
        if args.bod:
            check_snapshot(args.bod)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
