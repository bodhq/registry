"""kontrola vrstev offline bez otevreni wheelu."""

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from package_check import verify_package
from public_index import encode


class Package(unittest.TestCase):
    def test_bad_layer_is_rejected(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            root = folder / "blobs/sha256"
            root.mkdir(parents=True)

            def store(content, title):
                digest = hashlib.sha256(content).hexdigest()
                (root / digest).write_bytes(content)
                return {
                    "size": len(content),
                    "digest": "sha256:" + digest,
                    "annotations": {"org.opencontainers.image.title": title},
                }

            module = {"id": "library", "web": {"enabled": False}}
            wheel = store(b"sample", "library.whl")
            manifest = store(
                encode(
                    {
                        "mediaType": "application/vnd.oci.image.manifest.v1+json",
                        "config": store(b"{}", "config"),
                        "layers": [
                            store(encode(module), "module.json"),
                            wheel,
                            store(b"MIT", "LICENSE"),
                        ],
                    }
                ),
                "manifest",
            )
            release = {
                "artifact": "example.org/demo/library@" + manifest["digest"],
                "manifest": module,
            }
            verify_package(folder, release)
            (root / wheel["digest"][7:]).write_bytes(b"broken")
            with self.assertRaisesRegex(ValueError, "podpisu"):
                verify_package(folder, release)
