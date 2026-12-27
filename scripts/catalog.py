"""sprava navrhu vydani komunitnich modulu bez spousteni jejich kodu"""

import argparse
import sys
from pathlib import Path
from typing import Any, Literal

from bodx import Release, Target
from bodx.files import MAX_CATALOG, encode, load, read, write
from pydantic import BaseModel, ConfigDict, ValidationError

from targets import TARGETS

CATALOG = Path(__file__).resolve().parents[1] / "catalog.json"
Key = tuple[str, str]


class Entry(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    status: Literal["unreviewed"]
    release: Release


class Catalog:
    def __init__(self) -> None:
        self.entries: dict[Key, Entry] = {}
        self.publishers: dict[str, str] = {}

    def add(self, entry: Entry) -> None:
        release = entry.release
        if release.key in self.entries:
            raise ValueError(
                f"Opakované vydání {release.identifier} {release.version}."
            )
        owner = self.publishers.setdefault(release.identifier, release.publisher)
        if owner != release.publisher:
            raise ValueError(f"Modul {release.identifier} má jiného vydavatele.")
        self.entries[release.key] = entry

    @classmethod
    def read(cls, path: Path, *, base: bool = False) -> "Catalog":
        return cls.parse(load(path, MAX_CATALOG), base=base)

    @classmethod
    def parse(cls, data: dict[str, Any], *, base: bool = False) -> "Catalog":
        # prvni katalog byl prazdny a popisoval jen ukazky csv
        if (
            base
            and set(data) == {"format", "kit_version", "contract_sha256", "entries"}
            and type(data["format"]) is int
            and data["format"] == 1
            and data["entries"] == []
        ):
            return cls()
        if (
            set(data) != {"entries", "format"}
            or type(data["format"]) is not int
            or data["format"] != 2
            or not isinstance(data["entries"], list)
        ):
            raise ValueError("Neznámý formát katalogu modulů.")
        result = cls()
        for item in data["entries"]:
            result.add(Entry.model_validate(item))
        return result

    def preserve(self, base: "Catalog") -> None:
        for key, entry in base.entries.items():
            current = self.entries.get(key)
            if current is None or current.model_dump(
                exclude_unset=True
            ) != entry.model_dump(exclude_unset=True):
                raise ValueError(f"Vydání {key[0]} {key[1]} chybí nebo se změnilo.")

    def validate(self, sources: list[Path]) -> None:
        # kazde vydani overime v ramci stejne verze jadra
        targets: dict[str, Target] = {}
        for source in sources or sorted(TARGETS.glob("*.json")):
            target = Target.read(source)
            if not sources and (source.is_symlink() or source.stem != target.version):
                raise ValueError("Chybná referenční sestava jádra.")
            if target.version in targets:
                raise ValueError(f"Opakovaný zdroj jádra {target.version}.")
            targets[target.version] = target
        groups: dict[str, list[Release]] = {}
        for entry in self.entries.values():
            release = entry.release
            groups.setdefault(release.core_version, []).append(release)
        for version, releases in groups.items():
            if version not in targets:
                raise ValueError(f"Doplňte --against pro jádro {version}.")
            # pro kazde id vybereme nejnovejsi vydani, starsi dosadime po jednom
            latest = {}
            for release in sorted(releases, key=version_key):
                latest[release.identifier] = release
            target = targets[version]
            target.check([item.manifest for item in latest.values()])
            for release in releases:
                if release is not latest[release.identifier]:
                    selection = {**latest, release.identifier: release}
                    target.check([item.manifest for item in selection.values()])

    def build(self) -> bytes:
        entries = [
            self.entries[key].model_dump(exclude_unset=True)
            for key in sorted(self.entries)
        ]
        return encode({"format": 2, "entries": entries}, MAX_CATALOG)


def version_key(release: Release) -> tuple[int, ...]:
    return tuple(map(int, release.version.split(".")))


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Registr komunitních modulů bodu.")
    commands = parser.add_subparsers(dest="command", required=True, title="Příkazy")
    propose = commands.add_parser(
        "propose", help="Přidat návrhy vydání do kopie katalogu"
    )
    propose.add_argument("releases", type=Path, nargs="+", metavar="VYDÁNÍ")
    propose.add_argument("--out", type=Path, required=True, metavar="SOUBOR")
    check = commands.add_parser("check", help="Ověřit katalog a zachování historie")
    check.add_argument("--catalog", type=Path, default=CATALOG, metavar="KATALOG")
    for command in (check, propose):
        command.add_argument("--base", type=Path, default=CATALOG, metavar="ZÁKLAD")
        command.add_argument(
            "--against",
            type=Path,
            action="append",
            default=[],
            metavar="BOD",
            help="Kořen bodu nebo jeho release.json",
        )
    return parser.parse_args()


def main() -> int:
    args = arguments()
    try:
        base = Catalog.read(args.base, base=True)
        if args.command == "propose":
            for path in args.releases:
                base.add(Entry(status="unreviewed", release=Release.read(path)))
            base.validate(args.against)
            write(args.out, base.build())
            print(f"Návrh katalogu je v souboru {args.out}.")
        else:
            catalog = Catalog.read(args.catalog)
            catalog.preserve(base)
            catalog.validate(args.against)
            if read(args.catalog, MAX_CATALOG) != catalog.build():
                raise ValueError("Katalog neodpovídá reprodukovatelnému sestavení.")
            print(f"Katalog je v pořádku. Počet vydání je {len(catalog.entries)}.")
    except FileExistsError:
        print("Zvolte nový výstupní soubor.", file=sys.stderr)
    except ValidationError as error:
        issue = error.errors(include_input=False, include_url=False)[0]
        field = ".".join(str(key) for key in issue["loc"])
        print(f"Chybná metadata vydání v poli {field}.", file=sys.stderr)
    except (AttributeError, KeyError, TypeError, RecursionError, UnicodeError):
        print("Neplatná struktura katalogu nebo manifestu.", file=sys.stderr)
    except (OSError, ValueError) as error:
        print(f"Chyba při zpracování katalogu. {error}", file=sys.stderr)
    else:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
