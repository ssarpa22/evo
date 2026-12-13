import unittest

from evo.benchmark import (
    DEFAULT_POLICY,
    RetryPolicy,
    Scenario,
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
        for kwargs in (
            {"max_retries": 99},
            {"base_delay_seconds": 0.0},
            {"backoff_multiplier": 0.5},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                RetryPolicy(**kwargs)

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
        self.assertEqual(RetryPolicy.from_dict(DEFAULT_POLICY.to_dict()), DEFAULT_POLICY)

    def test_empty_scenario_set_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_policy(DEFAULT_POLICY, [])

    def test_scenario_rejects_invalid_names(self):
        for name in ("", "   ", None, 42):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Scenario(name, 0.2)

    def test_scenario_rejects_invalid_failure_probabilities(self):
        invalid_values = (True, "0.2", float("nan"), float("inf"), float("-inf"), -0.1, 1.1)
        for value in invalid_values:
            with self.subTest(value=value), self.assertRaises(ValueError):
                Scenario("invalid", value)

    def test_scenario_rejects_invalid_weights(self):
        invalid_values = (True, "1.0", float("nan"), float("inf"), float("-inf"), 0, -1)
        for value in invalid_values:
            with self.subTest(value=value), self.assertRaises(ValueError):
                Scenario("invalid", 0.2, value)

    def test_scenario_accepts_boundary_values_and_large_weights(self):
        scenario = Scenario("boundary", 0, 1e308)
        self.assertEqual(scenario.failure_probability, 0)
        self.assertEqual(scenario.weight, 1e308)
        metrics = evaluate_policy(DEFAULT_POLICY, [scenario, Scenario("also-valid", 1, 1e308)])
        self.assertTrue(0 <= metrics.success_rate <= 1)

    def test_evaluator_rejects_non_scenario_entries(self):
        with self.assertRaises(ValueError):
            evaluate_policy(DEFAULT_POLICY, [object()])

    def test_evaluator_rejects_invalid_policy_objects(self):
        with self.assertRaises(ValueError):
            evaluate_policy(object())  # type: ignore[arg-type]

    def test_optimizer_reports_independent_holdout_metrics(self):
        from evo.benchmark import DEFAULT_VALIDATION_SCENARIOS

        result = optimize_policy(DEFAULT_POLICY)
        self.assertEqual(
            result.baseline_validation_metrics,
            evaluate_policy(DEFAULT_POLICY, DEFAULT_VALIDATION_SCENARIOS),
        )
        self.assertEqual(
            result.candidate_validation_metrics,
            evaluate_policy(result.candidate, DEFAULT_VALIDATION_SCENARIOS),
        )
        self.assertGreater(result.validation_improvement, 0.0)

    def test_optimization_and_validation_scenarios_must_not_overlap(self):
        shared = Scenario("shared", 0.3, 1.0)
        with self.assertRaises(ValueError):
            optimize_policy(
                DEFAULT_POLICY,
                scenarios=(shared,),
                validation_scenarios=(shared,),
            )

    def test_holdout_scenarios_do_not_change_candidate_ranking(self):
        first = optimize_policy(DEFAULT_POLICY)
        second = optimize_policy(
            DEFAULT_POLICY,
            validation_scenarios=(
                Scenario("alternate_holdout", 0.99, 1.0),
            ),
        )
        self.assertEqual(first.candidate, second.candidate)
        self.assertEqual(
            first.candidate_metrics,
            second.candidate_metrics,
        )


if __name__ == "__main__":
    unittest.main()
