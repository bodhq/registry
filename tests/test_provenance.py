"""fiktivni vydavatele a docasne klice bez publikace modulu."""

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fixtures import SignedCatalog
from public_index import encode
from verified import verify_catalog


class Provenance(SignedCatalog):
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

    def test_reference_contract(self):
        self.add("science_lab", "1.2.0", ["school"])
        data = json.loads(verify_catalog(self.root, None, self.trust))
        self.assertEqual(
            {row["id"] for row in data["releases"]}, {"library", "science_lab"}
        )

    def test_multiple_publishers(self):
        self.add("science_lab", "1.2.0", ["library", "school"], publisher="studio")
        result = json.loads(verify_catalog(self.root, None, self.trust))
        self.assertEqual(
            {row["publisher"] for row in result["releases"]}, {"studio", "demo"}
        )
        (self.trust / "studio.pub").write_bytes((self.trust / "demo.pub").read_bytes())
        with self.assertRaises(ValueError):
            verify_catalog(self.root, None, self.trust)

    def test_publisher_change(self):
        self.add("library", "2.0.0", publisher="studio")
        with self.assertRaises(ValueError):
            verify_catalog(self.root, None, self.trust)

    def test_builtin_collision(self):
        self.add("school", "1.0.0")
        with self.assertRaisesRegex(ValueError, "Identifikátor"):
            verify_catalog(self.root, None, self.trust)

    def test_unlisted_dependency(self):
        self.add("helper", "1.0.0", ["library"])
        self.history.pop(0)
        self.save()
        with self.assertRaisesRegex(ValueError, "library"):
            verify_catalog(self.root, None, self.trust)

    def test_unknown_core(self):
        self.add("other", "2.0.0", core="99.0.0")
        with self.assertRaisesRegex(ValueError, "99.0.0"):
            verify_catalog(self.root, None, self.trust)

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


class OfficialPublisher(SignedCatalog):
    def test_requires_an_independent_organization_key(self):
        from shutil import copyfile

        from school_bundle import export, receive

        (self.trust / "bodhq").hardlink_to(self.key)
        pin = self.trust / "bodhq.pub"
        copyfile(self.trust / "demo.pub", pin)
        self.add("helper", "1.0.0", publisher="bodhq")
        bundle = self.root / "signed.json"
        export(self.root, bundle, self.trust)
        subprocess.run(
            [
                "ssh-keygen",
                "-q",
                "-Y",
                "sign",
                "-n",
                "bod-catalog-v1",
                "-f",
                self.root / "school",
                bundle,
            ],
            check=True,
        )
        copyfile(self.root / "school.pub", self.trust / "catalog.pub")
        authors = self.trust / "authors"
        authors.mkdir()
        for name in ("demo", "bodhq"):
            copyfile(pin, authors / (name + ".pub"))
        selected = {"library@1.0.0", "helper@1.0.0"}
        official = set()
        pin.unlink()
        receive(bundle, self.trust, selected, official=official)
        self.assertFalse(official)
        copyfile(self.trust / "studio.pub", pin)
        with self.assertRaises(ValueError):
            receive(bundle, self.trust, selected, official=official)
        copyfile(self.trust / "demo.pub", pin)
        receive(bundle, self.trust, selected, official=official)
        self.assertEqual(official, {"helper@1.0.0"})
