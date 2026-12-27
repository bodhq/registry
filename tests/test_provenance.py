"""fiktivni vydavatele a docasne klice bez publikace modulu."""

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from listing import proposal
from public_index import encode
from verified import verify_catalog


class SignedCatalog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.trust = self.root / "trust"
        self.trust.mkdir()
        self.key = self.trust / "demo"
        for key in (self.key, self.root / "school"):
            subprocess.run(
                ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                check=True,
            )
        self.entries = []
        self.history = []
        self.add("library", "1.0.0")

    def add(self, name, version, requires=(), permissions=None):
        prefix = "org.opencontainers.image."
        manifest = encode(
            {
                "schemaVersion": 2,
                "mediaType": "application/vnd.oci.image.manifest.v1+json",
                "annotations": {
                    prefix + "licenses": "MIT",
                    prefix + "version": version,
                    prefix + "source": "https://example.org/demo/" + name,
                    prefix + "description": "Ukázka",
                },
            }
        )
        release = {
            "format": 1,
            "publisher": "demo",
            "version": version,
            "core_version": "0.2.1",
            "license": "MIT",
            "artifact": "example.org/demo/"
            + name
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
            ["ssh-keygen", "-Y", "sign", "-n", "bod-release-v1", "-f", str(self.key)],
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

    def test_export_only_listed(self):
        from school_bundle import export

        self.add("helper", "1.0.0", ["library"])
        self.history.pop()
        self.save()
        bundle = self.root / "public-bundle.json"
        export(self.root, bundle, self.trust)
        self.assertEqual(
            set(json.loads(bundle.read_bytes())["records"]), {"library@1.0.0"}
        )
        for private in [b"helper", b'"decisions"', b'"listing"']:
            self.assertNotIn(private, bundle.read_bytes())
        withdrawn = dict(self.history[0], status="withdrawn")
        withdrawn.pop("listing")
        self.history.append(withdrawn)
        self.save()
        second = self.root / "updated.json"
        export(self.root, second, self.trust)
        self.assertEqual(json.loads(second.read_bytes())["records"], {})

    def test_signature_and_manifest(self):
        proof = self.add("helper", "1.0.0", ["library"])
        self.assertEqual(
            len(json.loads(verify_catalog(self.root, None, self.trust))["releases"]), 2
        )
        key = self.trust / "demo.pub"
        original = key.read_bytes()
        key.write_bytes((self.root / "school.pub").read_bytes())
        with self.assertRaises(ValueError):
            verify_catalog(self.root, None, self.trust)
        key.write_bytes(original)
        (proof / "manifest.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            verify_catalog(self.root, None, self.trust)

    @unittest.skipUnless(importlib.util.find_spec("bodx"), "vyzaduje lokalni bodx")
    def test_school_decisions(self):
        from bodx import Target
        from school_bundle import export
        from school_review import approved, review

        self.add("helper", "1.0.0", ["library"])
        target = Target("0.2.1", {})

        school = self.root / "trusted"
        (school / "authors").mkdir(parents=True)
        (school / "authors/demo.pub").write_bytes(
            (self.trust / "demo.pub").read_bytes()
        )
        key = self.root / "catalog"
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True
        )
        (school / "catalog.pub").write_bytes((self.root / "catalog.pub").read_bytes())
        bundle = self.root / "bundle.json"

        def plan(ids, previous=None):
            bundle.unlink(missing_ok=True)
            Path(str(bundle) + ".sig").unlink(missing_ok=True)
            export(self.root, bundle, self.trust)
            subprocess.run(
                [
                    "ssh-keygen",
                    "-Y",
                    "sign",
                    "-n",
                    "bod-catalog-v1",
                    "-f",
                    str(key),
                    str(bundle),
                ],
                check=True,
                capture_output=True,
            )
            return review(bundle, school, target, ids, previous)

        initial = plan(["library@1.0.0", "helper@1.0.0"])
        data = json.loads(bundle.read_bytes())
        data["index"]["revision"] += 1
        bundle.write_bytes(encode(data))
        with self.assertRaisesRegex(ValueError, "Podpis"):
            review(bundle, school, target, ["library@1.0.0"])
        path = self.root / "plan.json"
        path.write_bytes(encode(initial))
        subprocess.run(
            [
                "ssh-keygen",
                "-Y",
                "sign",
                "-n",
                "bod-school-review-v1",
                "-f",
                str(self.root / "school"),
                str(path),
            ],
            check=True,
            capture_output=True,
        )
        self.assertEqual(approved(path, self.root / "school.pub"), initial)
        with self.assertRaises(ValueError):
            approved(path, self.trust / "demo.pub")
        self.add("library", "1.1.0", permissions={"library.read": "Číst"})
        update = plan(["library@1.1.0", "helper@1.0.0"], initial)
        self.assertEqual(
            update["changes"]["library"]["added_permissions"], ["library.read"]
        )
        self.assertEqual(
            plan(["library@1.0.0"], update)["changes"]["helper"]["to"], None
        )
        self.assertEqual(plan([], update)["modules"], {})
        with self.assertRaises(ValueError):
            plan(["helper@1.0.0"])
        with self.assertRaises(ValueError):
            review(bundle, school, Target("9.0.0", {}), ["library@1.0.0"])
        withdrawn = dict(self.history[-1], status="withdrawn")
        withdrawn.pop("listing")
        self.history.append(withdrawn)
        self.save()
        with self.assertRaises(ValueError):
            plan(["library@1.1.0"], update)
        (self.root / "catalog.json").unlink()
        with self.assertRaisesRegex(ValueError, "běžný soubor"):
            plan(["library@1.0.0"], initial)
