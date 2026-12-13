"""Boundary and invariant matrix for deterministic benchmark policy search."""
import math
import unittest
from evo.benchmark import RetryPolicy, Scenario, evaluate_policy, candidate_policies, DEFAULT_POLICY

def policy_case(kwargs, valid):
    def test(self):
        if valid:
            policy = RetryPolicy(**kwargs)
            self.assertIsInstance(policy, RetryPolicy)
        else:
            with self.assertRaises(ValueError):
                RetryPolicy(**kwargs)
    return test

def scenario_case(name, probability, weight, valid):
    def test(self):
        if valid:
            item = Scenario(name, probability, weight)
            self.assertEqual(item.name, name)
        else:
            with self.assertRaises(ValueError):
                Scenario(name, probability, weight)
    return test

def metric_case(probability, retries):
    def test(self):
        metrics = evaluate_policy(
            RetryPolicy(max_retries=retries),
            [Scenario(f"p-{probability}", probability)],
        )
        expected_success = 1.0 - probability ** (retries + 1)
        expected_attempts = sum(probability ** i for i in range(retries + 1))
        self.assertAlmostEqual(metrics.success_rate, expected_success, places=6)
        self.assertAlmostEqual(metrics.expected_attempts, expected_attempts, places=6)
        self.assertTrue(math.isfinite(metrics.score))
        self.assertGreaterEqual(metrics.success_rate, 0.0)
        self.assertLessEqual(metrics.success_rate, 1.0)
        self.assertGreaterEqual(metrics.expected_attempts, 1.0)
        self.assertLessEqual(metrics.expected_attempts, retries + 1)
    return test

class BenchmarkMatrixTests(unittest.TestCase):
    pass

_valid_policies = [
    {"max_retries": 0}, {"max_retries": 8},
    {"base_delay_seconds": 0.001}, {"base_delay_seconds": 2.0},
    {"backoff_multiplier": 1.0}, {"backoff_multiplier": 5.0},
]
for i, override in enumerate(_valid_policies):
    setattr(BenchmarkMatrixTests, f"test_policy_accepts_boundary_{i:02d}", policy_case(override, True))

_invalid_policies = [
    {"max_retries": -1}, {"max_retries": 9},
    {"base_delay_seconds": 0.0009}, {"base_delay_seconds": 2.001},
    {"backoff_multiplier": 0.999}, {"backoff_multiplier": 5.001},
    {"max_retries": True}, {"max_retries": 1.5},
    {"base_delay_seconds": True}, {"base_delay_seconds": "0.05"},
    {"backoff_multiplier": False}, {"backoff_multiplier": "2.0"},
]
for i, override in enumerate(_invalid_policies):
    setattr(BenchmarkMatrixTests, f"test_policy_rejects_invalid_value_{i:02d}", policy_case(override, False))

for i, value in enumerate((float("nan"), float("inf"), float("-inf"))):
    setattr(BenchmarkMatrixTests, f"test_policy_rejects_nonfinite_delay_{i:02d}", policy_case({"base_delay_seconds": value}, False))
    setattr(BenchmarkMatrixTests, f"test_policy_rejects_nonfinite_multiplier_{i:02d}", policy_case({"backoff_multiplier": value}, False))

_valid_scenarios = [
    ("zero-risk", 0.0, 1.0), ("certain-failure", 1.0, 1.0),
    ("tiny-weight", 0.5, 1e-300), ("huge-weight", 0.5, 1e308),
]
for i, values in enumerate(_valid_scenarios):
    setattr(BenchmarkMatrixTests, f"test_scenario_accepts_boundary_{i:02d}", scenario_case(*values, True))

_invalid_probabilities = (-0.01, 1.01, True, "0.5", float("nan"), float("inf"))
for i, value in enumerate(_invalid_probabilities):
    setattr(BenchmarkMatrixTests, f"test_scenario_rejects_probability_{i:02d}", scenario_case("bad-probability", value, 1.0, False))

_invalid_weights = (0, -1, True, "1.0", float("nan"), float("inf"))
for i, value in enumerate(_invalid_weights):
    setattr(BenchmarkMatrixTests, f"test_scenario_rejects_weight_{i:02d}", scenario_case("bad-weight", 0.5, value, False))

for probability in (0.0, 0.1, 0.5, 1.0):
    for retries in (0, 1, 4, 8):
        name = f"test_metric_invariants_probability_{str(probability).replace('.', '_')}_retries_{retries}"
        setattr(BenchmarkMatrixTests, name, metric_case(probability, retries))

def test_candidate_search_is_bounded_and_unique(self):
    candidates = candidate_policies()
    self.assertEqual(len(candidates), 60)
    self.assertEqual(len(set(candidates)), 60)
    self.assertTrue(all(0 <= item.max_retries <= 8 for item in candidates))
BenchmarkMatrixTests.test_candidate_search_is_bounded_and_unique = test_candidate_search_is_bounded_and_unique

def test_metric_rounding_is_stable(self):
    first = evaluate_policy(DEFAULT_POLICY)
    second = evaluate_policy(DEFAULT_POLICY)
    self.assertEqual(first.to_dict(), second.to_dict())
BenchmarkMatrixTests.test_metric_rounding_is_stable = test_metric_rounding_is_stable

if __name__ == "__main__":
    unittest.main()
