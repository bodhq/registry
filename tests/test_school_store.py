"""transakce a synchronizace nad fiktivnimi balicky bez skolnich dat."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from public_index import encode
from school_store import advance, digest, sync, transaction


class Store(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.directory = self.root / "state"
        self.key = self.root / "school.pub"
        self.output = self.directory / "view/current.json"
        for name in ("school", "catalog", "other"):
            subprocess.run(
                [
                    "ssh-keygen",
                    "-q",
                    "-t",
                    "ed25519",
                    "-N",
                    "",
                    "-f",
                    str(self.root / name),
                ],
                check=True,
            )
        self.release = {
            "version": "1.0.0",
            "manifest": {"title": "Knihovna"},
            "artifact": "abc",
            "publisher": "demo",
        }
        plan = encode({"core": "0.2.1", "modules": {"library": self.release}})
        signed = self.root / "plan"
        signed.write_bytes(plan)
        subprocess.run(
            [
                "ssh-keygen",
                "-q",
                "-Y",
                "sign",
                "-n",
                "bod-school-review-v1",
                "-f",
                str(self.root / "school"),
                str(signed),
            ],
            check=True,
        )
        with transaction(self.directory, self.key, self.root) as db:
            db.execute(
                "INSERT INTO history(hash,plan,signature) VALUES (?,?,?)",
                (digest(plan), plan, (self.root / "plan.sig").read_bytes()),
            )
            db.execute(
                "INSERT INTO packages VALUES (?,?,?)",
                ("abc", b"sample", digest(b"sample")),
            )
            db.execute("UPDATE state SET current_plan=?,suspended=0", (digest(plan),))

    def refresh(self, revision, active=True):
        records = {"library@1.0.0": self.release} if active else {}
        with patch(
            "school_store.receive",
            return_value=(encode({"revision": revision}), records),
        ):
            return sync(self.directory, self.key, self.root, self.root / "bundle")

    def test_withdrawal_is_sticky(self):
        self.assertFalse(self.refresh(1))
        data = json.loads(self.output.read_bytes())
        self.assertEqual(
            list(data["modules"][0].keys()),
            ["id", "official", "publisher", "title", "version"],
        )
        self.assertFalse(data["modules"][0]["official"])
        self.assertEqual(data["modules"][0]["publisher"], "demo")
        self.assertTrue(self.refresh(2, False))
        self.assertFalse(self.output.exists())
        with self.assertRaises(ValueError):
            self.refresh(1)
        self.assertTrue(self.refresh(3))
        self.assertFalse(self.output.exists())

    def test_wrong_school_and_failed_update(self):
        self.refresh(1)
        with (
            self.assertRaises(ValueError),
            transaction(self.directory, self.root / "other.pub", self.root),
        ):
            self.fail()
        with (
            self.assertRaises(RuntimeError),
            transaction(self.directory, self.key, self.root) as db,
        ):
            advance(db, 5, "new")
            db.execute("DELETE FROM packages")
            raise RuntimeError("interrupted")
        self.assertFalse(self.refresh(1))

    def test_invalid_signature_or_changed_package_hides_view(self):
        self.refresh(1)
        with (
            patch("school_store.receive", side_effect=ValueError),
            self.assertRaises(ValueError),
        ):
            sync(self.directory, self.key, self.root, self.root / "bundle")
        self.assertFalse(self.output.exists())
        self.refresh(1)
        with transaction(self.directory, self.key, self.root) as db:
            db.execute("UPDATE packages SET wheel=?", (b"other",))
        self.assertTrue(self.refresh(1))
        self.assertFalse(self.output.exists())
