import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from evo.cli import main


class ResearchCliTests(unittest.TestCase):
    def test_research_run_and_history_do_not_initialize_sqlite(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            repo = base / "repo"
            home = base / "evo-home"
            repo.mkdir()
            (repo / "sample.py").write_text("# TODO: verify the cycle\n", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                result = main([
                    "--home", str(home), "research", "run", "--root", str(repo),
                    "--provider", "mock",
                ])
            payload = json.loads(output.getvalue())
            self.assertEqual(result, 0)
            self.assertEqual(payload["status"], "draft")
            self.assertGreater(payload["opportunities"], [])
            self.assertEqual(payload["opportunities"][0]["status"], "unverified-signal")
            self.assertTrue((home / "research-memory.jsonl").exists())
            self.assertFalse((home / "evo.sqlite3").exists())
            self.assertFalse((repo / "evo.sqlite3").exists())

    def test_research_loop_is_bounded(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            repo = base / "repo"
            repo.mkdir()
            (repo / "sample.py").write_text("# TODO: inspect\n", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stderr(output):
                result = main([
                    "--home", str(base / "home"), "research", "loop",
                    "--root", str(repo), "--provider", "mock",
                    "--cycles", "26", "--interval", "0",
                ])
            self.assertEqual(result, 2)
            self.assertIn("cycles must be between 1 and 25", output.getvalue())


if __name__ == "__main__":
    unittest.main()
