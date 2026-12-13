import unittest
from dataclasses import replace

from evo.workflow import Workflow


def move(workflow, target, **kwargs):
    defaults = {"actor": "owner", "rationale": "reviewed gate"}
    defaults.update(kwargs)
    return workflow.transition(target, **defaults)


class WorkflowStateMachineTests(unittest.TestCase):
    def test_happy_path_requires_each_gate(self):
        flow = Workflow("proposal-1")
        flow = move(flow, "reviewed")
        flow = move(flow, "accepted")
        flow = move(flow, "planned")
        with self.assertRaisesRegex(ValueError, "human_approval"):
            move(flow, "approved")
        flow = move(flow, "approved", human_approval=True)
        with self.assertRaisesRegex(ValueError, "evidence_ref"):
            move(flow, "completed")
        flow = move(flow, "completed", evidence_ref="evidence:42")
        self.assertEqual(flow.state, "completed")
        self.assertTrue(flow.verify_history())

    def test_rejects_skipped_or_backwards_transitions(self):
        flow = Workflow("p")
        for target in ("accepted", "planned", "approved", "completed", "blocked"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                move(flow, target)

    def test_rejected_workflow_is_terminal(self):
        flow = move(move(Workflow("p"), "reviewed"), "rejected")
        with self.assertRaises(ValueError):
            move(flow, "accepted")

    def test_blocked_workflow_can_return_to_planning(self):
        flow = Workflow("p")
        for target in ("reviewed", "accepted", "planned"):
            flow = move(flow, target)
        flow = move(flow, "approved", human_approval=True)
        flow = move(flow, "blocked")
        flow = move(flow, "planned", rationale="risk mitigated")
        self.assertEqual(flow.state, "planned")
        self.assertTrue(flow.verify_history())

    def test_requires_actor_and_rationale(self):
        for kwargs in ({"actor": "", "rationale": "why"}, {"actor": "owner", "rationale": ""}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Workflow("p").transition("reviewed", **kwargs)

    def test_approval_flag_cannot_be_used_for_other_transitions(self):
        with self.assertRaisesRegex(ValueError, "only valid"):
            Workflow("p").transition("reviewed", actor="owner", rationale="why", human_approval=True)

    def test_evidence_reference_only_valid_on_completion(self):
        with self.assertRaisesRegex(ValueError, "only valid"):
            Workflow("p").transition("reviewed", actor="owner", rationale="why", evidence_ref="x")

    def test_event_history_is_hash_chained(self):
        flow = Workflow("p")
        flow = move(flow, "reviewed")
        flow = move(flow, "accepted")
        self.assertEqual(flow.events[1].previous_hash, flow.events[0].event_hash)
        self.assertTrue(flow.verify_history())

    def test_detects_modified_event(self):
        flow = move(Workflow("p"), "reviewed")
        modified = replace(flow.events[0], rationale="tampered")
        tampered = replace(flow, events=(modified,))
        self.assertFalse(tampered.verify_history())

    def test_detects_modified_current_state(self):
        flow = move(Workflow("p"), "reviewed")
        tampered = replace(flow, state="accepted")
        self.assertFalse(tampered.verify_history())


if __name__ == "__main__":
    unittest.main()
