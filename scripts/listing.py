"""navrh zaznamu katalogu z presnych bajtu manifestu OCI a metadat bodx"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

from public_index import LIMIT, Document, encode, listing, read


def unique_fields(pairs: list[tuple[str, object]]) -> Document:
    data: Document = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Manifest OCI obsahuje opakovaný klíč.")
        data[key] = value
    return data


def proposal(release: Document, manifest: bytes, fork_of: str | None) -> Document:
    digest = hashlib.sha256(manifest).hexdigest()
    if not release["artifact"].endswith(f"@sha256:{digest}"):
        raise ValueError("Otisk manifestu OCI neodpovídá odkazu v metadatech vydání.")
    if len(manifest) > LIMIT:
        raise ValueError("Manifest překročil limit 8 MiB.")
    data = json.loads(manifest, object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or not isinstance(data.get("annotations"), dict):
        raise ValueError("Chybí anotace vydání OCI.")
    if data["schemaVersion"] != 2 or data["mediaType"] not in {
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.oci.image.index.v1+json",
    }:
        raise ValueError("Očekávám manifest nebo index OCI.")
    annotations = data["annotations"]
    prefix = "org.opencontainers.image."
    if annotations[prefix + "version"] != release["version"]:
        raise ValueError("Verze v OCI nesouhlasí s vydáním.")
    if annotations.get(prefix + "licenses") != release["license"]:
        raise ValueError("Licence v OCI nesouhlasí s vydáním.")
    details = {
        "repository": annotations[prefix + "source"],
        "description": annotations[prefix + "description"],
        "artifact": release["artifact"],
    }
    if fork_of:
        details["fork_of"] = fork_of
    listing(release, details)
    return {
        "id": release["manifest"]["id"],
        "listing": details,
        "sha256": hashlib.sha256(encode(release)).hexdigest(),
        "status": "listed",
        "version": release["version"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Připravit návrh pro posouzení.")
    parser.add_argument("release", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--fork-of")
    args = parser.parse_args()
    try:
        if args.manifest.is_symlink() or not args.manifest.is_file():
            raise ValueError("Očekávám běžný soubor manifestu OCI.")
        with args.manifest.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("Manifest překročil limit 8 MiB.")
        sys.stdout.buffer.write(encode(proposal(read(args.release), raw, args.fork_of)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
