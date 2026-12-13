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

    def test_policy_rejects_out_of_range_values(self):
        with self.assertRaises(ValueError):
            RetryPolicy(max_retries=99)
        with self.assertRaises(ValueError):
            RetryPolicy(base_delay_seconds=0.0)
        with self.assertRaises(ValueError):
            RetryPolicy(backoff_multiplier=0.5)

    def test_policy_rejects_booleans_and_wrong_types(self):
        invalid_values = (
            {"max_retries": True, "base_delay_seconds": 0.05, "backoff_multiplier": 2.0},
            {"max_retries": 1.5, "base_delay_seconds": 0.05, "backoff_multiplier": 2.0},
            {"max_retries": 1, "base_delay_seconds": True, "backoff_multiplier": 2.0},
            {"max_retries": 1, "base_delay_seconds": 0.05, "backoff_multiplier": "2.0"},
        )
        for values in invalid_values:
            with self.subTest(values=values), self.assertRaises(ValueError):
                RetryPolicy(**values)

    def test_policy_rejects_non_finite_numbers(self):
        for invalid in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                RetryPolicy(base_delay_seconds=invalid)
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                RetryPolicy(backoff_multiplier=invalid)

    def test_from_dict_rejects_missing_or_unexpected_fields(self):
        with self.assertRaises(ValueError):
            RetryPolicy.from_dict({"max_retries": 1})
        with self.assertRaises(ValueError):
            RetryPolicy.from_dict({
                "max_retries": 1,
                "base_delay_seconds": 0.05,
                "backoff_multiplier": 2.0,
                "unexpected": True,
            })

    def test_from_dict_round_trips_valid_policy(self):
        self.assertEqual(
            RetryPolicy.from_dict(DEFAULT_POLICY.to_dict()),
            DEFAULT_POLICY,
        )

    def test_empty_scenario_set_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_policy(DEFAULT_POLICY, [])


if __name__ == "__main__":
    unittest.main()
