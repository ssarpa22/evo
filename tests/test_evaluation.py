import unittest

from evo.evaluation import RUBRIC_VERSION, evaluate_proposal


def proposal():
    return {
        "schema_version": "1.0",
        "title": "Measure duplicate proposal handling",
        "problem": (
            "Repeated equivalent submissions create duplicate records and "
            "increase review time for each incoming proposal."
        ),
        "hypothesis": (
            "A stable content fingerprint allows EVO to detect equivalent "
            "submissions and reduce duplicate records."
        ),
        "proposed_change": (
            "Add a deterministic fingerprint check before inserting a proposal."
        ),
        "expected_benefit": "Reduce duplicate records by 50% in the test fixture.",
        "risks": [
            "Canonicalization changes could alter fingerprints; keep a versioned "
            "normalization rule and provide a migration fallback."
        ],
        "validation_plan": [
            "Submit equivalent JSON documents with different whitespace.",
            "Count stored rows and verify exactly one record remains.",
        ],
        "scope": "architecture",
        "created_by": "test",
    }


class ProposalEvaluationTests(unittest.TestCase):
    def test_result_is_deterministic_and_versioned(self):
        first = evaluate_proposal(proposal())
        second = evaluate_proposal(proposal())
        self.assertEqual(first, second)
        self.assertEqual(first["rubric_version"], RUBRIC_VERSION)
        self.assertEqual(first["max_score"], 100)
        self.assertTrue(first["human_review_required"])

    def test_strong_proposal_can_be_flagged_as_experiment_candidate(self):
        result = evaluate_proposal(proposal())
        self.assertGreaterEqual(result["score"], 70)
        self.assertTrue(result["experiment_candidate"])

    def test_missing_measurement_and_weak_validation_produce_warnings(self):
        item = proposal()
        item["expected_benefit"] = "Make the workflow better."
        item["validation_plan"] = ["Review the change."]
        result = evaluate_proposal(item)
        self.assertFalse(result["experiment_candidate"])
        self.assertTrue(any("metric" in warning for warning in result["warnings"]))
        self.assertTrue(any("Validation plan" in warning for warning in result["warnings"]))

    def test_execution_related_change_is_never_flagged_ready(self):
        item = proposal()
        item["proposed_change"] = "Execute arbitrary shell commands to modify files."
        result = evaluate_proposal(item)
        self.assertFalse(result["experiment_candidate"])
        self.assertTrue(any("security review" in warning for warning in result["warnings"]))

    def test_execution_terms_in_validation_plan_also_block_candidate(self):
        item = proposal()
        item["validation_plan"] = [
            "Run commands to execute arbitrary code in the host environment.",
            "Compare the output with the baseline.",
        ]
        result = evaluate_proposal(item)
        self.assertFalse(result["experiment_candidate"])
        self.assertTrue(any("security review" in warning for warning in result["warnings"]))

    def test_weak_risk_handling_produces_actionable_warning(self):
        item = proposal()
        item["risks"] = ["There may be issues."]
        result = evaluate_proposal(item)
        self.assertEqual(result["dimensions"]["risk_handling"]["score"], 1)
        self.assertTrue(any("Risk handling is weak" in warning for warning in result["warnings"]))

    def test_output_explains_limits_and_dimension_weights(self):
        result = evaluate_proposal(proposal())
        self.assertEqual(sum(result["weights"].values()), 100)
        self.assertEqual(set(result["dimensions"]), set(result["weights"]))
        self.assertTrue(result["limitations"])


if __name__ == "__main__":
    unittest.main()
