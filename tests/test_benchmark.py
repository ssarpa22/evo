import unittest

from evo.benchmark import (
    DEFAULT_POLICY,
    RetryPolicy,
    candidate_policies,
    evaluate_policy,
    optimize_policy,
)


class BenchmarkTests(unittest.TestCase):
    def test_default_policy_metrics_are_bounded(self):
        metrics = evaluate_policy(DEFAULT_POLICY)
        self.assertGreaterEqual(metrics.success_rate, 0.0)
        self.assertLessEqual(metrics.success_rate, 1.0)
        self.assertGreater(metrics.score, 0.0)

    def test_search_finds_a_better_policy_for_initial_baseline(self):
        result = optimize_policy(DEFAULT_POLICY)
        self.assertGreater(result.improvement, 0.0)
        self.assertGreater(result.evaluated_candidates, 0)
        self.assertEqual(result.evaluated_candidates, len(candidate_policies()))

    def test_policy_rejects_unsafe_values(self):
        with self.assertRaises(ValueError):
            RetryPolicy(max_retries=99)
        with self.assertRaises(ValueError):
            RetryPolicy(base_delay_seconds=0.0)
        with self.assertRaises(ValueError):
            RetryPolicy(backoff_multiplier=0.5)

    def test_empty_scenario_set_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_policy(DEFAULT_POLICY, [])


if __name__ == "__main__":
    unittest.main()
