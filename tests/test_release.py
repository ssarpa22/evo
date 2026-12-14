import unittest
from unittest.mock import patch
import subprocess

from evo.release import run_release_check


class ReleaseReadinessTests(unittest.TestCase):
    def test_release_check_passes_all_local_contracts(self):
        result = run_release_check()
        self.assertTrue(result["ready"], result["checks"])
        self.assertEqual(result["release_version"], "2.3.0")
        self.assertEqual(result["checks_passed"], result["checks_total"])
        self.assertGreaterEqual(result["checks_total"], 10)

    def test_release_check_uses_bounded_worker_not_parent_benchmark(self):
        worker_output = '{"ok":true,"result":{"status":"completed","operation":"retry_policy_benchmark"}}'
        completed = subprocess.CompletedProcess(
            args=["python", "-m", "evo.worker"], returncode=0,
            stdout=worker_output, stderr="",
        )
        with patch("evo.lab.optimize_policy", side_effect=AssertionError("must not execute in parent")):
            with patch("evo.worker_runner.subprocess.run", return_value=completed):
                result = run_release_check()
        self.assertTrue(result["ready"])

    def test_release_check_reports_version_mismatch(self):
        with patch("evo.release.__version__", "9.9.9"):
            result = run_release_check()
        self.assertFalse(result["ready"])
        version_check = next(item for item in result["checks"] if item["name"] == "package_version")
        self.assertFalse(version_check["passed"])

    def test_report_discloses_scope_limit(self):
        result = run_release_check()
        self.assertIn("not a security audit", result["scope"])


if __name__ == "__main__":
    unittest.main()
