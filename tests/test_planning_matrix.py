"""Experiment planning contract matrix: deterministic draft-only behavior."""
import unittest
from evo.experiment_planning import build_experiment_plan, PLAN_VERSION

def payload():
    return {
        "hypothesis": "A measurable change reduces repeated work by 20%.",
        "problem": "Repeated operations create unnecessary processing overhead.",
        "scope": "benchmark",
        "proposed_change": "Add a bounded deterministic cache lookup.",
        "expected_benefit": "Reduce repeated work by 20%.",
        "validation_plan": ["Measure baseline duration.", "Compare candidate duration."],
        "risks": ["Stale cache entries; invalidate and rollback on regression."],
    }

def build(review=None, decision=None, fingerprint="fingerprint-1", proposal_id="proposal-1", data=None):
    review = {"id": 7} if review is None else review
    decision = {
        "id": 9, "decision": "accept", "review_id": review["id"],
        "proposal_fingerprint": fingerprint,
    } if decision is None else decision
    return build_experiment_plan(proposal_id, fingerprint, payload() if data is None else data, review, decision)

def reject_decision_case(value):
    def test(self):
        review = {"id": 7}
        decision = {"id": 9, "decision": value, "review_id": 7, "proposal_fingerprint": "fingerprint-1"}
        with self.assertRaisesRegex(ValueError, "accepted human decision"):
            build(review=review, decision=decision)
    return test

def reject_review_link_case(review_id, decision_review_id):
    def test(self):
        review = {"id": review_id}
        decision = {"id": 9, "decision": "accept", "review_id": decision_review_id, "proposal_fingerprint": "fingerprint-1"}
        with self.assertRaisesRegex(ValueError, "do not match"):
            build(review=review, decision=decision)
    return test

def reject_fingerprint_case(value):
    def test(self):
        review = {"id": 7}
        decision = {"id": 9, "decision": "accept", "review_id": 7, "proposal_fingerprint": value}
        with self.assertRaisesRegex(ValueError, "current proposal version"):
            build(review=review, decision=decision)
    return test

class ExperimentPlanningMatrixTests(unittest.TestCase):
    pass

for i, value in enumerate(("reject", "revise", "pending", "", None)):
    setattr(ExperimentPlanningMatrixTests, f"test_rejects_nonaccept_decision_{i:02d}", reject_decision_case(value))

for i, (review_id, decision_review_id) in enumerate(((7, 8), (0, 7), (99, 1))):
    setattr(ExperimentPlanningMatrixTests, f"test_rejects_review_link_mismatch_{i:02d}", reject_review_link_case(review_id, decision_review_id))

for i, value in enumerate(("old-fingerprint", "", None)):
    setattr(ExperimentPlanningMatrixTests, f"test_rejects_stale_fingerprint_{i:02d}", reject_fingerprint_case(value))

def test_copies_proposal_content_into_plan(self):
    item = payload()
    result = build(data=item)
    self.assertEqual(result["hypothesis"], item["hypothesis"])
    self.assertEqual(result["validation_steps"], item["validation_plan"])
    self.assertEqual(result["risks"], item["risks"])
    self.assertEqual(result["scope"], item["scope"])
ExperimentPlanningMatrixTests.test_copies_proposal_content_into_plan = test_copies_proposal_content_into_plan

def test_plan_does_not_mutate_input_lists(self):
    item = payload()
    original_steps = list(item["validation_plan"])
    original_risks = list(item["risks"])
    result = build(data=item)
    result["validation_steps"].append("later edit")
    result["risks"].append("later edit")
    self.assertEqual(item["validation_plan"], original_steps)
    self.assertEqual(item["risks"], original_risks)
ExperimentPlanningMatrixTests.test_plan_does_not_mutate_input_lists = test_plan_does_not_mutate_input_lists

def test_measurement_fields_remain_unset(self):
    measurement = build()["measurement"]
    self.assertEqual(set(measurement), {"primary_metric", "unit", "baseline", "success_threshold", "failure_threshold"})
    self.assertTrue(all(value is None for value in measurement.values()))
ExperimentPlanningMatrixTests.test_measurement_fields_remain_unset = test_measurement_fields_remain_unset

def test_resource_limits_are_not_invented_and_network_is_disabled(self):
    budget = build()["resource_budget"]
    self.assertIsNone(budget["max_duration_minutes"])
    self.assertIsNone(budget["max_memory_mb"])
    self.assertEqual(budget["max_processes"], 1)
    self.assertIs(budget["network_access"], False)
ExperimentPlanningMatrixTests.test_resource_limits_are_not_invented_and_network_is_disabled = test_resource_limits_are_not_invented_and_network_is_disabled

def test_plan_is_versioned_and_never_authorizes_execution(self):
    result = build()
    self.assertEqual(result["plan_version"], PLAN_VERSION)
    self.assertEqual(result["status"], "draft")
    self.assertIs(result["execution_authorized"], False)
ExperimentPlanningMatrixTests.test_plan_is_versioned_and_never_authorizes_execution = test_plan_is_versioned_and_never_authorizes_execution

def test_rollback_and_human_approval_are_mandatory(self):
    result = build()
    self.assertTrue(result["rollback"]["required"])
    self.assertFalse(result["rollback"]["verified"])
    self.assertGreaterEqual(len(result["approval_gates"]), 3)
    self.assertTrue(any("Explicit human approval" in gate for gate in result["approval_gates"]))
ExperimentPlanningMatrixTests.test_rollback_and_human_approval_are_mandatory = test_rollback_and_human_approval_are_mandatory

if __name__ == "__main__":
    unittest.main()
