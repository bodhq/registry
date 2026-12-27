"""synchronizace podkladu pro Starlight s dokumentaci bodu"""

import argparse
import json
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
UI = Path("packages/core-web/src/ui")
PUBLIC = Path("apps/web/public")
DOCS = Path("apps/docs")
VENDOR = Path("src/vendor/bod")


def sources(bod: Path) -> dict[Path, bytes]:
    docs = json.loads((bod / DOCS / "package.json").read_text())
    registry = json.loads((WEB / "package.json").read_text())
    for name in ("astro", "@astrojs/starlight", "@astrojs/markdown-remark"):
        if docs["dependencies"][name] != registry["dependencies"][name]:
            raise ValueError(f"Verze {name} se liší od dokumentace bodu.")

    files = {
        Path("scripts/seo.py"): DOCS / "scripts/seo.py",
        VENDOR / "SearchHead.astro": DOCS / "src/components/SearchHead.astro",
        VENDOR / "tokens.css": UI / "styles/tokens.css",
        VENDOR / "buttons.css": UI / "styles/buttons.css",
        VENDOR / "button-interactions.ts": UI / "actions/button-interactions.ts",
        VENDOR / "logo-black.svg": PUBLIC / "brand/logo-black.svg",
        VENDOR / "logo-white.svg": PUBLIC / "brand/logo-white.svg",
        Path("public/assets/OFL.txt"): PUBLIC / "fonts/OFL.txt",
        Path("public/assets/bod-license.txt"): Path("LICENSE"),
        Path("public/favicon.ico"): PUBLIC / "favicon.ico",
        Path("public/assets/favicon.png"): PUBLIC / "brand/favicon.png",
        Path("public/assets/apple-touch-icon.png"): PUBLIC
        / "brand/apple-touch-icon.png",
        Path("public/assets/favicon.svg"): PUBLIC / "brand/favicon.svg",
        Path("public/fonts/plus-jakarta-sans.ttf"): PUBLIC
        / "fonts/plus-jakarta-sans.ttf",
    }
    output = {target: (bod / source).read_bytes() for target, source in files.items()}
    theme = (bod / DOCS / "src/styles/docs.css").read_bytes()
    output[VENDOR / "docs.css"] = theme.replace(
        b"../../../../packages/core-web/src/ui/styles/", b"./"
    )
    return output


def sync(bod: Path, write: bool) -> None:
    differences = []
    for relative, content in sources(bod).items():
        target = WEB / relative
        if target.is_file() and target.read_bytes() == content:
            continue
        if not write:
            differences.append(str(relative))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    if differences:
        raise ValueError(
            "Odlišné soubory vzhledu dokumentace: " + ", ".join(differences)
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Porovnat vzhled s dokumentací bodu.")
    parser.add_argument("--bod", type=Path, required=True)
    parser.add_argument("--write", action="store_true", help="Převzít zdrojové soubory")
    args = parser.parse_args()
    try:
        sync(args.bod, args.write)
    except (OSError, KeyError, ValueError) as error:
        parser.error(str(error))
