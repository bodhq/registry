import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from job_form import decode, form, result


class JobForm(unittest.TestCase):
    def setUp(self):
        self.schema = {
            "format": "form.v1",
            "inputs": {
                "profile": {"label": "<svg>", "choices": ["one", "two"]},
                "fields": {"label": "Fields", "type": "identifiers"},
            },
            "outputs": {"message": "Message"},
        }

    def test_only_text_is_rendered(self):
        self.assertIn(b"&lt;svg&gt;", form("example", self.schema))
        output = result("example", self.schema, {"message": ["<b>hi</b>"]})
        self.assertIn(b"&lt;b&gt;", output)
        self.assertNotIn(b"<b>", output)
        with self.assertRaises(ValueError):
            result("example", self.schema, {"other": 1})

    def test_no_arbitrary_controls(self):
        self.schema["inputs"]["fields"]["type"] = "password"
        with self.assertRaises(ValueError):
            form("example", self.schema)

    def test_only_declared_choices_and_identifiers(self):
        self.assertEqual(
            decode(self.schema, b"profile=one&fields=a%2Cb+a"),
            {"profile": "one", "fields": ["a", "b", "a"]},
        )
        for body in (
            b"profile=three&fields=a",
            b"profile=one&fields=",
            b"profile=one",
            b"profile=one&fields=a&fields=b",
            b"profile=one&fields=%3Cxml%3E",
        ):
            with self.assertRaises(ValueError):
                decode(self.schema, body)


class SummaryWorker(unittest.TestCase):
    def test_only_counts_cross_the_worker_boundary(self):
        import json

        from form_worker import handle

        binding = {"school": "test-school", "plan": "test-plan"}
        counts = {"students": 3, "records": 5, "placements": 4}
        packet = {**binding, "selection": "sample@1.2.3", "record_summary": counts}
        calls = []

        def exchange(payload, output):
            def execute(request):
                calls.append(request)
                return output

            return handle(
                json.dumps(payload).encode(), packet["selection"], binding, execute, {}
            )

        result = {"status": "overlap"}
        self.assertEqual(json.loads(exchange(packet, result)), result)
        for override in (
            {"selection": "sample@1.0.0"},
            {"school": "other"},
            {"plan": "other"},
            {"values": {}},
            {"record_summary": counts | {"user": "test"}},
            {"record_summary": counts | {"students": True}},
            {"record_summary": counts | {"placements": 1}},
        ):
            with self.assertRaises(ValueError):
                exchange(packet | override, result)
        self.assertEqual(calls, [{"$bod": "record-summary.v1", **counts}])
        for malformed in ({"status": "message"}, result | {"text": "extra"}):
            with self.assertRaises(ValueError):
                exchange(packet, malformed)
