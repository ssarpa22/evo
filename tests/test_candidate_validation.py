from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evo.candidate_validation import validate_candidate_tests


class _Process:
    def __init__(self, return_code=0):
        self.return_code = return_code

    def poll(self):
        return self.return_code

    def wait(self, timeout=None):
        return self.return_code

    def kill(self):
        self.return_code = -9


class CandidateValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.workspace = self.root / "workspace"
        self.baseline = self.workspace / "baseline"
        self.candidate = self.workspace / "candidate"
        self.home = self.root / "evo-home"
        for directory in (self.source, self.baseline, self.candidate):
            directory.mkdir(parents=True)
        (self.candidate / "tests").mkdir()
        (self.candidate / "tests" / "test_sample.py").write_text(
            "import unittest\nclass Sample(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n",
            encoding="utf-8",
        )
        self.manifest = self.root / "workspace.json"
        self.manifest.write_text(json.dumps({
            "schema_version": "1.0",
            "run_id": "validation-test",
            "source": {"path": str(self.source)},
            "workspace": {"baseline": str(self.baseline), "candidate": str(self.candidate)},
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_requires_explicit_execution_approval(self):
        with patch("evo.candidate_validation.subprocess.Popen") as popen:
            with self.assertRaisesRegex(ValueError, "explicit --approve-execution"):
                validate_candidate_tests(str(self.manifest), str(self.home))
            popen.assert_not_called()

    def test_rejects_timeout_outside_bound(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 120"):
            validate_candidate_tests(
                str(self.manifest), str(self.home), approved=True, timeout_seconds=121
            )

    def test_runs_only_fixed_unittest_discovery_in_candidate_and_persists_report(self):
        def fake_popen(command, **kwargs):
            kwargs["stdout"].write(b"Ran 1 test\\nOK\\n")
            kwargs["stderr"].write(b"")
            self.assertEqual(kwargs["cwd"], self.candidate)
            self.assertFalse(kwargs["shell"])
            self.assertEqual(command[2:7], ["-m", "unittest", "discover", "-s", "tests"])
            self.assertEqual(command[7:], ["-t", ".", "-v"])
            return _Process(0)

        with patch("evo.candidate_validation.subprocess.Popen", side_effect=fake_popen):
            result = validate_candidate_tests(
                str(self.manifest), str(self.home), approved=True, timeout_seconds=5
            )
        self.assertEqual(result["status"], "passed")
        self.assertTrue(result["safety"]["explicit_human_execution_approval"])
        self.assertFalse(result["safety"]["os_sandbox"])
        self.assertIn("Ran 1 test", result["stdout"])
        self.assertTrue(Path(result["report_file"]).is_file())
        saved = json.loads(Path(result["report_file"]).read_text(encoding="utf-8"))
        self.assertEqual(saved["status"], "passed")

    def test_refuses_missing_tests_directory(self):
        (self.candidate / "tests" / "test_sample.py").unlink()
        (self.candidate / "tests").rmdir()
        with patch("evo.candidate_validation.subprocess.Popen") as popen:
            with self.assertRaisesRegex(ValueError, "tests directory"):
                validate_candidate_tests(
                    str(self.manifest), str(self.home), approved=True
                )
            popen.assert_not_called()

    def test_refuses_data_home_inside_candidate(self):
        nested_home = self.candidate / "evo-data"
        with self.assertRaisesRegex(ValueError, "outside source and workspace"):
            validate_candidate_tests(
                str(self.manifest), str(nested_home), approved=True
            )


if __name__ == "__main__":
    unittest.main()



class PairedCandidateValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.workspace = self.root / "workspace"
        self.baseline = self.workspace / "baseline"
        self.candidate = self.workspace / "candidate"
        self.home = self.root / "evo-home"
        for directory in (self.source, self.baseline, self.candidate):
            directory.mkdir(parents=True)
            (directory / "tests").mkdir()
            (directory / "tests" / "test_sample.py").write_text(
                "import unittest\nclass Sample(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n",
                encoding="utf-8",
            )
        self.manifest = self.root / "workspace.json"
        self.manifest.write_text(json.dumps({
            "schema_version": "1.0",
            "source": {"path": str(self.source)},
            "workspace": {"baseline": str(self.baseline), "candidate": str(self.candidate)},
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_requires_explicit_approval(self):
        from evo.candidate_validation import validate_workspace_pair
        with patch("evo.candidate_validation.validate_candidate_tests") as runner:
            with self.assertRaisesRegex(ValueError, "explicit --approve-execution"):
                validate_workspace_pair(str(self.manifest), str(self.home))
            runner.assert_not_called()

    def test_runs_baseline_and_candidate_with_same_protocol_and_reports_regression(self):
        from evo.candidate_validation import validate_workspace_pair

        calls = []
        def fake_runner(manifest_path, home, *, approved, timeout_seconds):
            data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
            calls.append((data["workspace"]["candidate"], approved, timeout_seconds))
            status = "passed" if len(calls) == 1 else "failed"
            return {
                "status": status, "return_code": 0 if status == "passed" else 1,
                "elapsed_seconds": 0.1, "report_file": f"{len(calls)}.json",
            }

        with patch("evo.candidate_validation.validate_candidate_tests", side_effect=fake_runner):
            result = validate_workspace_pair(
                str(self.manifest), str(self.home), approved=True, timeout_seconds=7
            )
        self.assertEqual([item[0] for item in calls], [str(self.baseline), str(self.candidate)])
        self.assertTrue(all(item[1:] == (True, 7) for item in calls))
        self.assertEqual(result["assessment"], "candidate_regression")
        self.assertTrue(Path(result["report_file"]).is_file())


if __name__ == "__main__":
    unittest.main()
