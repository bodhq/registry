"""prijeti, stazeni a vazba posouzeni na presne vydani"""

import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from listing import proposal
from public_index import render


class Decisions(unittest.TestCase):
    def setUp(self):
        self.annotations = {
            "org.opencontainers.image.source": "https://example.org/demo/library",
            "org.opencontainers.image.description": "Ukázková knihovna",
            "org.opencontainers.image.version": "1.0.0",
            "org.opencontainers.image.licenses": "MIT",
        }
        self.manifest = {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "annotations": self.annotations,
        }
        self.release = {
            "format": 1,
            "version": "1.0.0",
            "publisher": "demo",
            "core_version": "0.2.1",
            "license": "MIT",
            "manifest": {
                "format": 1,
                "id": "library",
                "title": "Knihovna",
                "requires": [],
            },
        }
        self.raw = json.dumps(self.manifest).encode()
        self.pin(self.raw)
        self.catalog = {
            "format": 2,
            "entries": [{"release": self.release, "status": "unreviewed"}],
        }

    def pin(self, raw):
        digest = hashlib.sha256(raw).hexdigest()
        self.release["artifact"] = f"example.org/demo/library@sha256:{digest}"

    def index(self, *history):
        return json.loads(
            render(self.catalog, {"format": 1, "decisions": list(history)}, None)
        )

    def test_only_reviewed_releases_can_appear(self):
        self.assertEqual(self.index()["releases"], [])
        entry = proposal(self.release, self.raw, None)
        self.assertNotIn("artifact", self.index(entry)["releases"][0])
        withdrawal = dict(entry, status="withdrawn")
        withdrawal.pop("listing")
        self.assertEqual(
            self.index(entry, withdrawal)["releases"][0]["status"], "withdrawn"
        )
        with self.assertRaises(ValueError):
            self.index(entry, withdrawal, entry)
        with self.assertRaises(ValueError):
            self.index(dict(withdrawal, status="listed"))
        self.release["license"] = "Apache-2.0"
        with self.assertRaises(ValueError):
            self.index(entry)

    def test_digest_duplicate_fields_and_license(self):
        with self.assertRaises(ValueError):
            proposal(self.release, self.raw + b" ", None)
        duplicate = b'{"schemaVersion": 2,' + self.raw[1:]
        self.annotations.pop("org.opencontainers.image.licenses")
        for raw in [duplicate, json.dumps(self.manifest).encode()]:
            self.pin(raw)
            with self.assertRaises(ValueError):
                proposal(self.release, raw, None)
