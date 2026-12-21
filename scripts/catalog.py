"""sestaveni navrhu katalogu z archivu dodanych spravcem"""

import argparse
import csv
import json
import sys
from importlib.metadata import version
from pathlib import Path
from zipfile import BadZipFile

from bodx.bundle import read, write
from bodx.contract import Contract, encode, unique_keys
from bodx.registry import MAX_INDEX, Registry
from pydantic import ValidationError

CATALOG = Path(__file__).resolve().parents[1] / "catalog.json"


def header(contract: Contract) -> dict[str, object]:
    return {
        "format": 1,
        "kit_version": version("bod-extension-kit"),
        "contract_sha256": contract.digest,
    }


def rebuild(base: Path, archives: list[Path]) -> bytes:
    contract = Contract()
    expected = header(contract)
    previous = json.loads(
        read(base, MAX_INDEX).decode("utf-8"), object_pairs_hook=unique_keys
    )
    if not isinstance(previous, dict):
        raise ValueError("Chybí hlavička katalogu.")
    entries = previous.pop("entries", None)
    if not isinstance(entries, list) or encode(previous) != encode(expected):
        raise ValueError("Nesouhlasí formát katalogu, verze bodx nebo otisk pravidel.")

    # archivy vybira spravce, cesty nikdy neprebirame z metadat
    registry = Registry(contract)
    for archive in archives:
        registry.add(archive)
    registry.compare_entries(entries)
    result = encode({**expected, "entries": registry.records()})
    if len(result) > MAX_INDEX:
        raise ValueError("Katalog překročil velikostní limit.")
    return result


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Správa místního katalogu profilů.")
    commands = parser.add_subparsers(dest="command", required=True, title="Příkazy")
    propose = commands.add_parser("propose", help="Sestavit návrh změny")
    propose.add_argument("archives", type=Path, nargs="+", metavar="ARCHIV")
    propose.add_argument("--out", type=Path, required=True, metavar="SOUBOR")
    check = commands.add_parser("check", help="Porovnat katalog s archivy")
    check.add_argument("archives", type=Path, nargs="*", metavar="ARCHIV")
    check.add_argument("--catalog", type=Path, default=CATALOG, metavar="KATALOG")
    check.add_argument("--base", type=Path, default=CATALOG, metavar="ZÁKLAD")
    return parser.parse_args()


def main() -> int:
    args = arguments()
    try:
        if args.command == "propose":
            data = rebuild(CATALOG, args.archives)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            write(args.out, data)
            print(f"Návrh katalogu je v souboru {args.out}.")
        else:
            data = rebuild(args.base, args.archives)
            if read(args.catalog, MAX_INDEX) != data:
                raise ValueError("Katalog neodpovídá sestavení z předaných archivů.")
            print(f"Katalog odpovídá archivům. Počet vydání je {len(args.archives)}.")
    except FileExistsError:
        print("Zvolte nový výstupní soubor.", file=sys.stderr)
    except (ValidationError, UnicodeError, RecursionError, BadZipFile, csv.Error):
        print("Neplatná deklarace, struktura archivu nebo ukázka.", file=sys.stderr)
    except (OSError, ValueError) as error:
        print(f"Chyba při zpracování katalogu. {error}", file=sys.stderr)
    else:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
