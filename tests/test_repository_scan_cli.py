import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from evo.cli import main


class RepositoryScanCliTests(unittest.TestCase):
    def test_repo_scan_prints_json_without_initializing_database(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "sample.py").write_text("# TODO: inspect\n", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = main(["repo", "scan", "--root", str(root)])
            report = json.loads(output.getvalue())
            self.assertEqual(result, 0)
            self.assertEqual(report["inventory"]["python_files_scanned"], 1)
            self.assertFalse((root / "evo.sqlite3").exists())
            self.assertTrue(report["safety"]["read_only"])

    def test_repo_scan_rejects_missing_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = io.StringIO()
            with contextlib.redirect_stderr(output):
                result = main(["repo", "scan", "--root", str(Path(temporary) / "missing")])
            self.assertEqual(result, 2)
            self.assertIn("Repository scan failed", output.getvalue())


if __name__ == "__main__":
    unittest.main()
