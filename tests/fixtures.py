"""fiktivni vydavatele a docasne klice bez publikace modulu."""

import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from listing import proposal
from public_index import encode


class SignedCatalog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.trust = self.root / "trust"
        self.trust.mkdir()
        self.key = self.trust / "demo"
        for key in (self.key, self.trust / "studio", self.root / "school"):
            subprocess.run(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                check=True,
            )
        self.entries = []
        self.history = []
        self.add("library", "1.0.0")

    def add(
        self,
        name,
        version,
        requires=(),
        permissions=None,
        core="0.2.1",
        publisher="demo",
    ):
        prefix = "org.opencontainers.image."
        manifest = encode(
            {
                "schemaVersion": 2,
                "mediaType": "application/vnd.oci.image.manifest.v1+json",
                "annotations": {
                    prefix + "licenses": "MIT",
                    prefix + "version": version,
                    prefix + "source": f"https://example.org/{publisher}/{name}",
                    prefix + "description": "Ukázka",
                },
            }
        )
        release = {
            "format": 1,
            "publisher": publisher,
            "version": version,
            "core_version": core,
            "license": "MIT",
            "artifact": f"example.org/{publisher}/{name}"
            + "@sha256:"
            + hashlib.sha256(manifest).hexdigest(),
            "manifest": {
                "format": 1,
                "id": name,
                "title": name,
                "requires": list(requires),
                "web": {"enabled": not requires},
                "tables": [],
                "permissions": permissions or {},
            },
        }
        decision = proposal(release, manifest, None)
        self.entries.append({"release": release, "status": "unreviewed"})
        self.history.append(decision)
        proof = self.root / "proofs" / decision["sha256"]
        proof.mkdir(parents=True)
        (proof / "manifest.json").write_bytes(manifest)
        signature = subprocess.run(
            [
                "ssh-keygen",
                "-Y",
                "sign",
                "-n",
                "bod-release-v1",
                "-f",
                str(self.trust / publisher),
            ],
            input=encode(release),
            capture_output=True,
            check=True,
        )
        (proof / "release.sig").write_bytes(signature.stdout)
        self.save()
        return proof

    def save(self):
        (self.root / "catalog.json").write_bytes(
            encode({"format": 2, "entries": self.entries})
        )
        (self.root / "decisions.json").write_bytes(
            encode({"format": 1, "decisions": self.history})
        )
