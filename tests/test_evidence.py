import unittest

from evo.evidence import EvidencePolicy, evaluate_paired_evidence


class EvidencePolicyTests(unittest.TestCase):
    def test_default_policy_is_bounded(self):
        policy = EvidencePolicy()
        self.assertEqual(policy.minimum_samples, 3)
        self.assertEqual(policy.minimum_win_rate, 0.8)

    def test_rejects_invalid_policy_boundaries(self):
        cases = (
            {"minimum_samples": 2}, {"minimum_samples": 101},
            {"minimum_samples": True}, {"minimum_win_rate": 0.5},
            {"minimum_win_rate": 1.1}, {"minimum_win_rate": True},
            {"minimum_median_improvement_percent": -1},
            {"minimum_median_improvement_percent": 101},
        )
        for kwargs in cases:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                EvidencePolicy(**kwargs)


class PairedEvidenceTests(unittest.TestCase):
    def test_supports_lower_is_better_measurement(self):
        result = evaluate_paired_evidence([100, 102, 98, 101, 99], [90, 92, 89, 91, 90])
        self.assertEqual(result["decision"], "candidate_supported")
        self.assertEqual(result["wins"], 5)
        self.assertEqual(result["losses"], 0)

    def test_supports_higher_is_better_measurement(self):
        result = evaluate_paired_evidence([10, 11, 9], [12, 13, 11], direction="higher")
        self.assertEqual(result["decision"], "candidate_supported")

    def test_rejects_unequal_sample_counts(self):
        with self.assertRaisesRegex(ValueError, "same sample count"):
            evaluate_paired_evidence([1, 2, 3], [1, 2, 3, 4])

    def test_rejects_too_few_samples(self):
        with self.assertRaises(ValueError):
            evaluate_paired_evidence([1, 2], [1, 2])

    def test_rejects_too_many_samples(self):
        with self.assertRaises(ValueError):
            evaluate_paired_evidence([1] * 101, [1] * 101)

    def test_rejects_zero_negative_nan_and_infinity(self):
        for bad in (0, -1, float("nan"), float("inf"), float("-inf"), True, "1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                evaluate_paired_evidence([1, 2, 3], [1, bad, 3])

    def test_rejects_unknown_direction(self):
        with self.assertRaisesRegex(ValueError, "direction"):
            evaluate_paired_evidence([1, 2, 3], [1, 2, 3], direction="faster")

    def test_counts_wins_losses_and_ties(self):
        result = evaluate_paired_evidence([10, 10, 10, 10, 10], [9, 11, 10, 9, 11])
        self.assertEqual((result["wins"], result["losses"], result["ties"]), (2, 2, 1))
        self.assertEqual(result["decision"], "insufficient_evidence")

    def test_rejects_when_median_improvement_is_too_small(self):
        result = evaluate_paired_evidence([100, 100, 100], [99.9, 99.9, 99.9])
        self.assertEqual(result["decision"], "insufficient_evidence")

    def test_result_discloses_noninferential_limitations(self):
        result = evaluate_paired_evidence([10, 10, 10], [9, 9, 9])
        self.assertEqual(result["evidence_version"], "1.0")
        self.assertTrue(any("no p-value" in item for item in result["limitations"]))


if __name__ == "__main__":
    unittest.main()
