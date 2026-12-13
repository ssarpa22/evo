import subprocess
import unittest
from unittest.mock import patch

from evo.lab import LabRequest
from evo.worker_runner import WorkerError, run_in_worker


def request():
    return LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {}})


class WorkerRunnerTests(unittest.TestCase):
    def test_runs_allowlisted_operation_in_real_child_process(self):
        result = run_in_worker(request(), timeout_seconds=20)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["return_code"], 0)
        self.assertEqual(result["result"]["operation"], "retry_policy_benchmark")
        self.assertIn("not an OS security sandbox", result["execution_boundary"])

    def test_rejects_unvalidated_request_objects(self):
        with self.assertRaises(TypeError):
            run_in_worker({"operation": "retry_policy_benchmark"})

    def test_rejects_invalid_timeout_values(self):
        for value in (True, float("nan"), float("inf"), 0, 30.1, "5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run_in_worker(request(), timeout_seconds=value)

    @patch("evo.worker_runner.subprocess.run")
    def test_never_uses_shell_and_passes_only_fixed_module_command(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["python", "-m", "evo.worker"], returncode=0,
            stdout='{"ok":true,"result":{"status":"completed","operation":"retry_policy_benchmark"}}',
            stderr="",
        )
        run_in_worker(request(), timeout_seconds=2)
        args, kwargs = run.call_args
        self.assertEqual(args[0][-2:], ["-m", "evo.worker"])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["timeout"], 2.0)
        self.assertNotIn("SECRET_TOKEN", kwargs["env"])
        self.assertEqual(kwargs["env"]["PYTHONNOUSERSITE"], "1")

    @patch("evo.worker_runner.subprocess.run")
    def test_timeout_is_reported_as_worker_error(self, run):
        run.side_effect = subprocess.TimeoutExpired(cmd="python", timeout=1)
        with self.assertRaisesRegex(WorkerError, "wall-time limit"):
            run_in_worker(request(), timeout_seconds=1)

    @patch("evo.worker_runner.subprocess.run")
    def test_startup_failure_is_reported(self, run):
        run.side_effect = OSError("missing interpreter")
        with self.assertRaisesRegex(WorkerError, "could not start"):
            run_in_worker(request())

    @patch("evo.worker_runner.subprocess.run")
    def test_nonzero_exit_is_rejected(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["python"], returncode=2, stdout="", stderr="invalid request"
        )
        with self.assertRaisesRegex(WorkerError, "invalid request"):
            run_in_worker(request())

    @patch("evo.worker_runner.subprocess.run")
    def test_invalid_json_response_is_rejected(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["python"], returncode=0, stdout="not-json", stderr=""
        )
        with self.assertRaisesRegex(WorkerError, "invalid JSON"):
            run_in_worker(request())

    @patch("evo.worker_runner.subprocess.run")
    def test_invalid_envelope_is_rejected(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["python"], returncode=0, stdout='{"ok":false,"error":"no"}', stderr=""
        )
        with self.assertRaisesRegex(WorkerError, "envelope"):
            run_in_worker(request())

    @patch("evo.worker_runner.subprocess.run")
    def test_incomplete_result_is_rejected(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["python"], returncode=0, stdout='{"ok":true,"result":{"status":"failed"}}', stderr=""
        )
        with self.assertRaisesRegex(WorkerError, "completion contract"):
            run_in_worker(request())


if __name__ == "__main__":
    unittest.main()
