#!/usr/bin/env python3
"""Synthetic tests of the existing caller-bound description transport.

No real metadata, credentials, backend connection or service is used.
"""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "scripts/kandev-agent-docker-broker"
loader = importlib.machinery.SourceFileLoader("description_broker_test", str(SOURCE))
spec = importlib.util.spec_from_loader(loader.name, loader)
broker = importlib.util.module_from_spec(spec)
loader.exec_module(broker)


class DescriptionTransportTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="description-transport-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.context = {"task_id": "11111111-1111-4111-8111-111111111111",
                        "workspace_id": "22222222-2222-4222-8222-222222222222"}
        self.token = "synthetic-broker-only-token"
        self.current = "previous description"
        self.requests = []
        self.audits = []
        self.normalize_response = False
        token = mock.patch.object(broker, "temporary_operator_token")
        self.token_factory = token.start()
        self.addCleanup(token.stop)
        self.token_factory.return_value.__enter__.return_value = self.token
        audit = mock.patch.object(broker, "audit_source", side_effect=lambda *a, **k: self.audits.append(k))
        audit.start()
        self.addCleanup(audit.stop)
        transport = mock.patch.object(broker.urllib.request, "urlopen", side_effect=self.backend)
        transport.start()
        self.addCleanup(transport.stop)

    def backend(self, request, timeout):
        # Exercise the real backend_json JSON serialization/deserialization.
        self.assertEqual(timeout, 30)
        self.assertEqual(request.full_url,
                         "http://127.0.0.1:38429/api/v1/tasks/" + self.context["task_id"])
        self.assertEqual(request.get_header("Authorization"), "Bearer " + self.token)
        self.requests.append(request)
        if request.get_method() == "PATCH":
            body = json.loads(request.data)
            self.assertEqual(set(body), {"description"})
            self.current = body["description"]
            if self.normalize_response:
                self.current = self.current.strip()
        else:
            self.assertEqual(request.get_method(), "GET")
            self.assertIsNone(request.data)
        return io.BytesIO(json.dumps({"description": self.current}).encode("utf-8"))

    def check_round_trip(self, original):
        self.current = "different prior value"
        self.requests.clear()
        self.audits.clear()
        source = self.root / "PROMPT.md"
        source.write_bytes(original)
        result = broker.coordinator_description_update(self.context, self.root, source.name)
        receipt = json.loads(result["stdout"])
        self.assertEqual(result["returncode"], 0)
        self.assertEqual(self.current.encode("utf-8"), original)
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual(receipt["bytes"], len(original))
        self.assertEqual(receipt["sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(receipt["task_id"], self.context["task_id"])
        self.assertTrue(receipt["changed"])
        self.assertEqual([r.get_method() for r in self.requests], ["GET", "PATCH"])
        self.assertNotIn(self.token, json.dumps(result))
        self.assertNotIn(self.token, json.dumps(self.audits))
        for record in self.audits:
            self.assertEqual(record["bytes"], len(original))
            self.assertEqual(record["sha256"], receipt["sha256"])
        # Already exact descriptions need no PATCH and retain all whitespace.
        self.requests.clear()
        again = broker.coordinator_description_update(self.context, self.root, source.name)
        self.assertFalse(json.loads(again["stdout"])["changed"])
        self.assertEqual([r.get_method() for r in self.requests], ["GET"])

    def test_no_final_lf(self):
        self.check_round_trip(b"# Charter\nExact content.")

    def test_one_final_lf(self):
        self.check_round_trip(b"# Charter\nExact content.\n")

    def test_multiple_final_lfs_and_leading_whitespace(self):
        self.check_round_trip(b" \t\n# Charter\nExact content. \t\n\n\n")

    def test_unicode(self):
        self.check_round_trip("\ufeffCaf\u00e9 \u2014 \u65e5\u672c\u8a9e \U0001f9ea\n".encode("utf-8"))

    def test_crlf_and_cr_are_not_normalized(self):
        self.check_round_trip(b"# Charter\r\nLine\rEnd\r\n\r\n")

    def test_large_77800_byte_file(self):
        self.check_round_trip(b"# Synthetic charter\n" + b"x" * (77800 - 21) + b"\n")

    def test_normalizing_backend_cannot_report_success(self):
        (self.root / "PROMPT.md").write_bytes(b"# Charter\n\n")
        self.normalize_response = True
        with self.assertRaisesRegex(broker.BrokerError, "did not persist the exact description"):
            broker.coordinator_description_update(self.context, self.root, "PROMPT.md")
        self.assertEqual([a["result"] for a in self.audits], ["attempt"])

    def test_invalid_utf8_is_rejected_before_auth(self):
        (self.root / "PROMPT.md").write_bytes(b"\xff\n")
        with self.assertRaisesRegex(broker.BrokerError, "UTF-8"):
            broker.coordinator_description_update(self.context, self.root, "PROMPT.md")
        self.token_factory.assert_not_called()
        self.assertFalse(self.requests)

    def test_oversized_source_is_rejected_before_auth(self):
        (self.root / "PROMPT.md").write_bytes(b"x" * (broker.MAX_DESCRIPTION_BYTES + 1))
        with self.assertRaisesRegex(broker.BrokerError, "exceeds"):
            broker.coordinator_description_update(self.context, self.root, "PROMPT.md")
        self.token_factory.assert_not_called()
        self.assertFalse(self.requests)

    def test_directory_is_rejected_before_auth(self):
        with self.assertRaisesRegex(broker.BrokerError, "regular"):
            broker.coordinator_description_update(self.context, self.root, ".")
        self.token_factory.assert_not_called()

    def test_outside_source_is_rejected_before_auth(self):
        with tempfile.TemporaryDirectory(prefix="description-outside-") as other:
            outside = Path(other) / "PROMPT.md"
            outside.write_bytes(b"foreign\n")
            with self.assertRaises(broker.BrokerError):
                broker.coordinator_description_update(self.context, self.root, str(outside))
        self.token_factory.assert_not_called()


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    if not result.wasSuccessful():
        raise SystemExit(1)
