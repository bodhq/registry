"""samostatny kontrolni nastroj pro prostredi s nainstalovanym bodx."""

import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo

SOURCES = (
    "form_session.py",
    "form_worker.py",
    "job_form.py",
    "listing.py",
    "package_check.py",
    "provenance.py",
    "public_index.py",
    "school_bundle.py",
    "school_review.py",
    "school_store.py",
)


def build(destination: Path) -> None:
    root = Path(__file__).parent
    with ZipFile(destination, "x") as archive:
        for name in SOURCES:
            archive.writestr(ZipInfo(name), (root / name).read_bytes())
        archive.writestr(
            ZipInfo("__main__.py"), b"from school_review import main\nmain()\n"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sestavit nástroj pro školu.")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        build(args.out)
    except OSError as error:
        parser.error(str(error))
