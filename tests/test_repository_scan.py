import tempfile
import unittest
from pathlib import Path

from evo.repository_scan import RepositoryScanError, scan_repository


class RepositoryScanTests(unittest.TestCase):
    def test_scan_is_deterministic_and_reports_line_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "sample.py").write_text(
                "def risky(value=[]):\n"
                "    # TODO: revisit this\n"
                "    try:\n"
                "        return eval('1')\n"
                "    except Exception:\n"
                "        return None\n",
                encoding="utf-8",
            )
            first = scan_repository(root)
            second = scan_repository(root)
            self.assertEqual(first, second)
            self.assertEqual(first["inventory"]["python_files_scanned"], 1)
            rules = {item["rule_id"] for item in first["findings"]}
            self.assertTrue({
                "mutable-default", "maintenance-marker",
                "dynamic-execution", "broad-exception",
            }.issubset(rules))
            for finding in first["findings"]:
                self.assertGreaterEqual(finding["line"], 1)
                self.assertEqual(len(finding["evidence_sha256"]), 64)

    def test_maintenance_markers_only_match_comments(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "markers.py").write_text(
                "text = 'TODO inside a string'\\n"
                "# TODO: real maintenance task\\n"
                "doc = '''FIXME inside a docstring'''\\n"
                "# XXX: another real task\\n",
                encoding="utf-8",
            )
            report = scan_repository(root)
            markers = [
                item for item in report["findings"]
                if item["rule_id"] == "maintenance-marker"
            ]
            self.assertEqual([item["line"] for item in markers], [2, 4])
            self.assertEqual(len(markers), 2)

    def test_ignores_virtual_environments_and_non_python_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".venv").mkdir()
            (root / ".venv" / "ignored.py").write_text("eval('x')", encoding="utf-8")
            (root / "notes.txt").write_text("TODO", encoding="utf-8")
            report = scan_repository(root)
            self.assertEqual(report["inventory"]["python_files_found"], 0)
            self.assertEqual(report["finding_count"], 0)

    def test_reports_syntax_errors_as_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "broken.py").write_text("def broken(:\n", encoding="utf-8")
            report = scan_repository(root)
            self.assertEqual(report["findings"][0]["rule_id"], "python-syntax-error")
            self.assertEqual(report["findings"][0]["line"], 1)

    def test_rejects_missing_root_and_invalid_limits(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(RepositoryScanError):
                scan_repository(Path(temporary) / "missing")
            with self.assertRaises(RepositoryScanError):
                scan_repository(temporary, max_files=0)

    def test_enforces_file_count_limit(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "a.py").write_text("pass\n", encoding="utf-8")
            (root / "b.py").write_text("pass\n", encoding="utf-8")
            with self.assertRaisesRegex(RepositoryScanError, "file scan limit"):
                scan_repository(root, max_files=1)

    def test_never_claims_execution_or_repository_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = scan_repository(temporary)
            self.assertTrue(report["safety"]["read_only"])
            self.assertFalse(report["safety"]["executes_repository_code"])
            self.assertFalse(report["safety"]["writes_repository_files"])


if __name__ == "__main__":
    unittest.main()
