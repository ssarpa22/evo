import unittest
from unittest.mock import patch

from evo.lab import LabRequest, RunLimits, run_registered_experiment


class LabRequestTests(unittest.TestCase):
    def test_accepts_only_fixed_builtin_operation(self):
        request = LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {}})
        self.assertEqual(request.operation, "retry_policy_benchmark")

    def test_rejects_arbitrary_operation_names(self):
        for operation in ("python", "shell", "eval", "../module", ""):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                LabRequest.from_dict({"operation": operation, "parameters": {}})

    def test_rejects_extra_or_missing_fields(self):
        for value in ({"operation": "retry_policy_benchmark"}, {"operation": "retry_policy_benchmark", "parameters": {}, "code": "x"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                LabRequest.from_dict(value)

    def test_rejects_nonempty_parameters(self):
        with self.assertRaisesRegex(ValueError, "no caller parameters"):
            LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {"command": "whoami"}})

    def test_rejects_non_json_values(self):
        with self.assertRaises(ValueError):
            LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {"bad": object()}})

    def test_rejects_network_process_and_filesystem_permissions(self):
        for kwargs in ({"network_access": True}, {"subprocess_access": True}, {"filesystem_write": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                RunLimits(**kwargs)

    def test_rejects_unbounded_limits(self):
        for kwargs in ({"max_invocations": 2}, {"max_elapsed_seconds": 31}, {"max_memory_mb": 8}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                RunLimits(**kwargs)

    def test_bool_is_not_accepted_as_numeric_limit(self):
        with self.assertRaises(ValueError):
            RunLimits(max_invocations=True)
        with self.assertRaises(ValueError):
            RunLimits(max_elapsed_seconds=True)

    def test_runner_executes_only_builtin_and_reports_boundary(self):
        request = LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {}})
        result = run_registered_experiment(request)
        self.assertEqual(result["runner_version"], "0.6")
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["result"]["evaluated_candidates"], 72)
        self.assertIn("not a security sandbox", result["execution_boundary"])
        self.assertFalse(result["limits"]["network_access"])

    def test_runner_rejects_forged_request_object(self):
        with self.assertRaises(ValueError):
            run_registered_experiment(object())

    def test_elapsed_budget_is_checked_after_operation(self):
        request = LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {}})
        with patch("evo.lab.optimize_policy", return_value=object()), patch("evo.lab.monotonic", side_effect=(1.0, 40.0)):
            with self.assertRaises(TimeoutError):
                run_registered_experiment(request)


if __name__ == "__main__":
    unittest.main()
