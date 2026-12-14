import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from evo.lab import compare_repository_snapshots, prepare_repository_workspace
from evo.cli import main


class RepositorySnapshotComparisonTests(unittest.TestCase):

    def test_prepare_creates_verified_copies_and_excludes_env_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source"
            home = root / "evo-home"
            source.mkdir()
            (source / "app.py").write_text("value = 1\\n", encoding="utf-8")
            (source / "README.md").write_text("project\\n", encoding="utf-8")
            (source / ".env").write_text("TOKEN=do-not-copy\\n", encoding="utf-8")
            (source / ".git").mkdir()
            (source / ".git" / "config").write_text("secret metadata", encoding="utf-8")

            result = prepare_repository_workspace(str(source), str(home))
            baseline = Path(result["workspace"]["baseline"])
            candidate = Path(result["workspace"]["candidate"])

            self.assertTrue((baseline / "app.py").is_file())
            self.assertTrue((candidate / "app.py").is_file())
            self.assertFalse((baseline / ".env").exists())
            self.assertFalse((candidate / ".env").exists())
            self.assertFalse((baseline / ".git").exists())
            self.assertEqual((baseline / "app.py").read_bytes(), (candidate / "app.py").read_bytes())
            self.assertFalse(result["safety"]["source_repository_modified"])
            manifest = json.loads(Path(result["manifest_file"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["run_id"], result["run_id"])

    def test_compares_findings_and_persists_a_honest_report(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            baseline = root / "baseline"
            candidate = root / "candidate"
            home = root / "evo-home"
            baseline.mkdir()
            candidate.mkdir()
            (baseline / "sample.py").write_text(
                "def risky(value=[]):\n    return value\n", encoding="utf-8"
            )
            (candidate / "sample.py").write_text(
                "def safe(value=None):\n    return [] if value is None else value\n",
                encoding="utf-8",
            )

            report = compare_repository_snapshots(str(baseline), str(candidate), str(home))

            self.assertEqual(report["status"], "completed")
            self.assertEqual(report["comparison_type"], "static_repository_evidence")
            self.assertGreater(report["delta"]["findings_removed"], 0)
            self.assertTrue(report["assessment"]["static_candidate_looks_better"])
            self.assertFalse(report["assessment"]["behavioral_improvement_proven"])
            self.assertFalse(report["safety"]["input_repositories_modified"])
            saved = json.loads(Path(report["report_file"]).read_text(encoding="utf-8"))
            self.assertEqual(saved["run_id"], report["run_id"])


    def test_cli_exposes_comparison_without_database_initialization(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            baseline = root / "baseline"
            candidate = root / "candidate"
            home = root / "evo-home"
            baseline.mkdir()
            candidate.mkdir()
            (baseline / "sample.py").write_text("def f(value=[]):\n    return value\n", encoding="utf-8")
            (candidate / "sample.py").write_text("def f(value=None):\n    return [] if value is None else value\n", encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                result = main([
                    "--home", str(home), "repo", "compare",
                    "--baseline", str(baseline), "--candidate", str(candidate),
                ])
            self.assertEqual(result, 0)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["comparison_type"], "static_repository_evidence")
            self.assertTrue(Path(payload["report_file"]).is_file())


    def test_file_deletion_cannot_be_counted_as_static_improvement(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            baseline = root / "baseline"
            candidate = root / "candidate"
            baseline.mkdir()
            candidate.mkdir()
            (baseline / "risky.py").write_text("def f(value=[]):\\n    return value\\n", encoding="utf-8")
            report = compare_repository_snapshots(str(baseline), str(candidate), str(root / "home"))
            self.assertFalse(report["assessment"]["same_python_file_inventory"])
            self.assertFalse(report["assessment"]["static_candidate_looks_better"])
            self.assertEqual(report["delta"]["python_files_removed"], ["risky.py"])

    def test_rejects_same_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "different"):
                compare_repository_snapshots(temporary, temporary, temporary)

    def test_rejects_incomplete_scan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            baseline = root / "baseline"
            candidate = root / "candidate"
            baseline.mkdir()
            candidate.mkdir()
            (baseline / "large.py").write_text("x" * 1_000_001, encoding="utf-8")
            (candidate / "ok.py").write_text("x = 1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "incomplete"):
                compare_repository_snapshots(str(baseline), str(candidate), str(root / "home"))


if __name__ == "__main__":
    unittest.main()
