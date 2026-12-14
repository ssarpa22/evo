import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from evo.cli import main
from evo.opportunities import prioritize_findings


class OpportunityPrioritizationTests(unittest.TestCase):
    def test_security_signals_rank_above_maintenance_markers(self):
        report = {
            "repository_fingerprint": "abc123",
            "findings": [
                {"rule_id": "maintenance-marker", "severity": "info",
                 "path": "src/a.py", "line": 2, "message": "TODO marker",
                 "evidence": "# TODO: later"},
                {"rule_id": "dynamic-execution", "severity": "warning",
                 "path": "src/b.py", "line": 8, "message": "dynamic execution",
                 "evidence": "eval(value)"},
            ],
        }
        result = prioritize_findings(report)
        self.assertEqual(result["opportunities"][0]["rule_id"], "dynamic-execution")
        self.assertEqual(result["opportunities"][0]["evidence_ref"], "src/b.py:8")
        self.assertEqual(result["opportunities"][0]["status"], "unverified-signal")

    def test_duplicate_findings_are_removed_and_limit_is_respected(self):
        finding = {"rule_id": "broad-exception", "severity": "warning",
                   "path": "a.py", "line": 4, "message": "broad exception",
                   "evidence": "except Exception:"}
        result = prioritize_findings({"findings": [finding, finding]}, limit=1)
        self.assertEqual(result["opportunity_count"], 1)
        self.assertEqual(result["returned_count"], 1)

    def test_invalid_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            prioritize_findings({"findings": []}, limit=0)

    def test_cli_returns_ranked_opportunities_without_database_side_effects(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "sample.py").write_text("# TODO: inspect\neval(value)\n", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["repo", "opportunities", "--root", str(root)])
            payload = json.loads(output.getvalue())
            self.assertEqual(code, 0)
            self.assertGreater(payload["opportunity_count"], 0)
            self.assertFalse((root / "evo.sqlite3").exists())
            self.assertTrue(payload["safety"]["read_only"])


if __name__ == "__main__":
    unittest.main()
