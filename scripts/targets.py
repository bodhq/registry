"""referencni manifesty bodu z konkretni revize bez spousteni kodu hostitele."""

import argparse
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from bodx import Target
from public_index import ROOT, encode

TARGETS = ROOT / "targets"


def snapshot(repository: Path, revision: str) -> tuple[str, bytes]:
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Použijte úplný otisk commitu bodu.")

    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", "-C", str(repository), *args])

    names = git("ls-tree", "-r", "--name-only", revision, "modules").decode()
    manifests = [
        name
        for name in names.splitlines()
        if re.fullmatch(r"modules/[a-z][a-z0-9_]*/module\.json", name)
    ]
    with TemporaryDirectory() as work:
        root = Path(work)
        for name in ["apps/web/package.json", *manifests]:
            output = root / name
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(git("show", revision + ":" + name))
        target = Target.read(root)
        target.check([])
        return target.version, encode(
            {
                "format": 1,
                "core": {"version": target.version, "revision": revision},
                "modules": target.modules,
            }
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Převzít manifesty z revize bodu.")
    parser.add_argument("--bod", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    try:
        version, data = snapshot(args.bod, args.revision)
        TARGETS.mkdir(exist_ok=True)
        path = TARGETS / (version + ".json")
        if path.exists():
            if path.is_symlink() or path.read_bytes() != data:
                raise ValueError("Tato verze má jinou referenční sestavu.")
        else:
            with path.open("xb") as stream:
                stream.write(data)
        print(f"Ověřena referenční sestava {version}.")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
