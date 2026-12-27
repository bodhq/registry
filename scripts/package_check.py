"""cteni obsahu podle otisku, bez rozbalovani nebo spusteni ciziho kodu."""

import hashlib
import json
import re
import stat
from pathlib import Path

from listing import unique_fields
from public_index import LIMIT, Document, encode

MAX_BYTES = 256 * 1024 * 1024
TITLE = "org.opencontainers.image.title"


def blob(root: Path, digest: str, size: int | None, *, read: bool = False) -> bytes:
    if not re.fullmatch("sha256:[a-f0-9]{64}", digest):
        raise ValueError("Chybný otisk vrstvy.")
    path = root / digest[7:]
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or (size is not None and info.st_size != size)
        or (read and info.st_size > LIMIT)
    ):
        raise ValueError("Chybí běžný soubor správné velikosti.")
    with path.open("rb") as stream:
        if read:
            data = stream.read(LIMIT + 1)
            actual = hashlib.sha256(data).hexdigest()
        else:
            data = b""
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != digest[7:]:
        raise ValueError("Obsah souboru neodpovídá podpisu.")
    return data


def verify_package(
    directory: Path, release: Document, *, collect: bool = False
) -> bytes:
    wheel = b""
    root = directory / "blobs" / "sha256"
    if any(p.is_symlink() for p in (directory, root.parent, root)):
        raise ValueError("Odkaz místo adresáře OCI.")
    digest = release["artifact"].partition("@")[2]
    raw = blob(root, digest, None, read=True)
    data = json.loads(raw, object_pairs_hook=unique_fields)
    layers = data.get("layers")
    if (
        data.get("mediaType") != "application/vnd.oci.image.manifest.v1+json"
        or not isinstance(layers, list)
        or not 1 <= len(layers) <= 32
    ):
        raise ValueError("Očekávám jeden manifest s nejvýše 32 vrstvami.")
    total = 0
    titles = set()
    for part in [data["config"], *layers]:
        size = part["size"]
        if (
            type(size) is not int
            or size <= 0
            or total + size > MAX_BYTES
            or "urls" in part
        ):
            raise ValueError("Nepřípustná velikost nebo externí vrstva.")
        total += size
        config = part is data["config"]
        title = "" if config else part["annotations"][TITLE]
        if not config:
            if title in titles or not re.fullmatch(
                r"[a-zA-Z0-9][a-zA-Z0-9._-]*", title
            ):
                raise ValueError("Kolize nebo nepovolený název vrstvy.")
            titles.add(title)
        collect_wheel = collect and title.endswith(".whl")
        contents = blob(
            root, part["digest"], size, read=title == "module.json" or collect_wheel
        )
        if collect_wheel:
            wheel = contents
        if title == "module.json" and encode(
            json.loads(contents, object_pairs_hook=unique_fields)
        ) != encode(release["manifest"]):
            raise ValueError("Manifest modulu se liší od schváleného vydání.")
    required = {"LICENSE", "module.json"}
    if release["manifest"].get("web", {}).get("enabled", True):
        required.add("web")
    wheels = {title for title in titles if title.endswith(".whl")}
    if len(wheels) != 1 or titles != required | wheels:
        raise ValueError("Obsah vydání neodpovídá typu modulu.")
    return wheel
