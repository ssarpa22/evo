import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from evo.knowledge import EvidenceLedger, GENESIS


class EvidenceLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "memory" / "evidence.sqlite3"
        self.ledger = EvidenceLedger(self.path)

    def test_initializes_empty_valid_chain(self):
        self.assertEqual(self.ledger.verify()["valid"], True)
        self.assertEqual(self.ledger.verify()["records_checked"], 0)

    def test_appends_and_retrieves_record(self):
        record = self.ledger.append(source="human-review", payload={"finding": "baseline stable"}, tags=["benchmark"])
        self.assertEqual(record["sequence"], 1)
        self.assertEqual(self.ledger.records()[0]["payload"]["finding"], "baseline stable")
        self.assertTrue(self.ledger.verify()["valid"])

    def test_hash_chain_links_each_record(self):
        first = self.ledger.append(source="test", payload={"n": 1})
        second = self.ledger.append(source="test", payload={"n": 2})
        self.assertEqual(first["previous_hash"], GENESIS)
        self.assertEqual(second["previous_hash"], first["chain_hash"])
        self.assertTrue(self.ledger.verify()["valid"])

    def test_update_and_delete_are_blocked(self):
        self.ledger.append(source="test", payload={"n": 1})
        with closing(sqlite3.connect(self.path)) as connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE evidence_records SET source='tampered'")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM evidence_records")

    def test_detects_payload_tampering_if_triggers_are_removed(self):
        self.ledger.append(source="test", payload={"n": 1})
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute("DROP TRIGGER evidence_no_update")
            connection.execute("UPDATE evidence_records SET payload_json='{}'")
            connection.commit()
        result = self.ledger.verify()
        self.assertFalse(result["valid"])
        self.assertEqual(result["failed_sequence"], 1)

    def test_rejects_invalid_source_payload_and_tags(self):
        cases = (
            {"source": "", "payload": {}},
            {"source": "x", "payload": []},
            {"source": "x", "payload": {"bad": float("nan")}},
            {"source": "x", "payload": {}, "tags": [""]},
            {"source": "x", "payload": {}, "tags": ["x"] * 21},
        )
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.ledger.append(**kwargs)

    def test_rejects_payload_over_32_kib(self):
        with self.assertRaisesRegex(ValueError, "32 KiB"):
            self.ledger.append(source="test", payload={"large": "x" * 33000})

    def test_limits_record_listing(self):
        with self.assertRaises(ValueError):
            self.ledger.records(0)
        with self.assertRaises(ValueError):
            self.ledger.records(True)

    def test_returns_latest_records_first(self):
        self.ledger.append(source="test", payload={"n": 1})
        self.ledger.append(source="test", payload={"n": 2})
        self.assertEqual([r["payload"]["n"] for r in self.ledger.records()], [2, 1])


if __name__ == "__main__":
    unittest.main()
