import json
import shutil
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

from evo.db import Store
from evo.proposals import parse_proposal_json
from evo.workflow_repository import WorkflowRepository


def make_store(path: Path) -> tuple[Store, str]:
    store = Store(path)
    store.initialize()
    payload = {
        "schema_version": "1.0",
        "title": "Persistent workflow test",
        "problem": "Workflow state is currently transient.",
        "hypothesis": "Persisted workflow records survive process restarts.",
        "proposed_change": "Connect proposal records to workflow events.",
        "expected_benefit": "A research cycle can be resumed.",
        "risks": ["SQLite migration errors"],
        "validation_plan": ["Verify state and event history after reopening."],
        "scope": "architecture",
        "created_by": "tests",
    }
    proposal, _ = store.save_proposal(parse_proposal_json(json.dumps(payload)))
    proposal_id = proposal["proposal_id"]
    review, _ = store.record_proposal_review(proposal_id, {"rubric_version": "1.1", "score": 80})
    decision = store.record_proposal_decision(
        proposal_id, decision="accept", actor="human", rationale="Approved for experiment design."
    )
    store.create_experiment_plan(proposal_id, {
        "proposal_id": proposal_id,
        "proposal_fingerprint": proposal["fingerprint"],
        "review_id": review["id"],
        "decision_id": decision["id"],
        "plan_version": "1.0",
        "status": "draft",
        "execution_authorized": False,
    })
    return store, proposal_id


class PersistentWorkflowTests(unittest.TestCase):
    def test_start_links_latest_accepted_review_decision_and_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, created = repository.start(proposal_id)
            self.assertTrue(created)
            self.assertEqual(workflow["state"], "planned")
            self.assertEqual(workflow["proposal_id"], proposal_id)
            self.assertTrue(workflow["history_valid"])
            self.assertEqual(workflow["events"], [])

    def test_start_is_idempotent_for_same_proposal_and_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            first, created_first = repository.start(proposal_id)
            second, created_second = repository.start(proposal_id)
            self.assertTrue(created_first)
            self.assertFalse(created_second)
            self.assertEqual(first["workflow_id"], second["workflow_id"])

    def test_start_requires_accepted_decision_and_plan(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "evo.sqlite3")
            store.initialize()
            payload = {
                "schema_version": "1.0", "title": "No approval", "problem": "p",
                "hypothesis": "h", "proposed_change": "c", "expected_benefit": "b",
                "risks": ["r"], "validation_plan": ["v"], "scope": "tests", "created_by": "test",
            }
            proposal, _ = store.save_proposal(parse_proposal_json(json.dumps(payload)))
            store.record_proposal_review(proposal["proposal_id"], {"rubric_version": "1.1"})
            store.record_proposal_decision(
                proposal["proposal_id"], decision="revise", actor="human", rationale="Needs work."
            )
            with self.assertRaisesRegex(ValueError, "latest human decision"):
                WorkflowRepository(store.path).start(proposal["proposal_id"])

    def test_approval_requires_explicit_human_flag(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, _ = repository.start(proposal_id)
            with self.assertRaisesRegex(ValueError, "human_approval"):
                repository.transition(workflow["workflow_id"], "approved", actor="human", rationale="Go.")
            approved = repository.transition(
                workflow["workflow_id"], "approved", actor="human",
                rationale="I reviewed the plan.", human_approval=True,
            )
            self.assertEqual(approved["state"], "approved")
            self.assertTrue(approved["history_valid"])

    def test_completion_requires_evidence_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, _ = repository.start(proposal_id)
            repository.transition(
                workflow["workflow_id"], "approved", actor="human",
                rationale="Approved.", human_approval=True,
            )
            with self.assertRaisesRegex(ValueError, "evidence_ref"):
                repository.transition(
                    workflow["workflow_id"], "completed", actor="human", rationale="Done."
                )
            completed = repository.transition(
                workflow["workflow_id"], "completed", actor="human",
                rationale="Evidence reviewed.", evidence_ref="evidence-record:abc123",
            )
            self.assertEqual(completed["state"], "completed")
            self.assertTrue(completed["history_valid"])

    def test_history_survives_repository_reopen_and_lists(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            first = WorkflowRepository(store.path)
            workflow, _ = first.start(proposal_id)
            first.transition(
                workflow["workflow_id"], "approved", actor="human",
                rationale="Approved.", human_approval=True,
            )
            reopened = WorkflowRepository(store.path)
            record = reopened.get(workflow["workflow_id"])
            self.assertEqual(record["state"], "approved")
            self.assertEqual(len(record["events"]), 1)
            self.assertTrue(record["history_valid"])
            self.assertEqual(len(reopened.list()), 1)

    def test_event_rows_are_append_only(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, _ = repository.start(proposal_id)
            repository.transition(
                workflow["workflow_id"], "approved", actor="human",
                rationale="Approved.", human_approval=True,
            )
            with store.connection() as connection:
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "UPDATE research_workflow_events SET rationale='changed' WHERE workflow_id=?",
                        (workflow["workflow_id"],),
                    )
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "DELETE FROM research_workflow_events WHERE workflow_id=?",
                        (workflow["workflow_id"],),
                    )

    def test_hash_chain_detects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, _ = repository.start(proposal_id)
            repository.transition(
                workflow["workflow_id"], "approved", actor="human",
                rationale="Approved.", human_approval=True,
            )
            with store.connection() as connection:
                connection.execute("DROP TRIGGER research_workflow_events_no_update")
                connection.execute(
                    "UPDATE research_workflow_events SET rationale='tampered' WHERE workflow_id=?",
                    (workflow["workflow_id"],),
                )
            self.assertFalse(repository.get(workflow["workflow_id"])["history_valid"])

    def test_export_import_is_idempotent_and_verifies_integrity(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, _ = repository.start(proposal_id)
            repository.transition(
                workflow["workflow_id"], "approved", actor="human",
                rationale="Approved.", human_approval=True,
            )
            exported = repository.export(workflow["workflow_id"])
            imported, created = repository.import_record(exported)
            repeated, created_again = repository.import_record(exported)
            self.assertFalse(created)
            self.assertFalse(created_again)
            self.assertEqual(imported, repeated)
            tampered = json.loads(json.dumps(exported))
            tampered["workflow"]["events"][0]["rationale"] = "forged"
            with self.assertRaisesRegex(ValueError, "integrity"):
                repository.import_record(tampered)

    def test_import_rejects_unknown_export_version(self):
        with tempfile.TemporaryDirectory() as directory:
            store, _ = make_store(Path(directory) / "evo.sqlite3")
            with self.assertRaisesRegex(ValueError, "unsupported"):
                WorkflowRepository(store.path).import_record({
                    "format": "evo-workflow-export", "version": 99, "workflow": {}
                })

    def test_invalid_transition_does_not_append_an_event(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, _ = repository.start(proposal_id)
            with self.assertRaisesRegex(ValueError, "not allowed"):
                repository.transition(
                    workflow["workflow_id"], "completed", actor="human",
                    rationale="Skip gates.", evidence_ref="evidence:1",
                )
            self.assertEqual(len(repository.get(workflow["workflow_id"])["events"]), 0)


    def test_export_import_transfers_to_database_with_matching_source_records(self):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.sqlite3"
            store, proposal_id = make_store(source_path)
            source_repository = WorkflowRepository(source_path)
            workflow, _ = source_repository.start(proposal_id)
            source_repository.transition(
                workflow["workflow_id"], "approved", actor="human",
                rationale="Approved.", human_approval=True,
            )
            exported = source_repository.export(workflow["workflow_id"])

            destination_path = Path(directory) / "destination.sqlite3"
            shutil.copy2(source_path, destination_path)
            with closing(sqlite3.connect(destination_path)) as connection:
                connection.execute("DROP TRIGGER research_workflow_events_no_update")
                connection.execute("DROP TRIGGER research_workflow_events_no_delete")
                connection.execute("DROP TABLE research_workflow_events")
                connection.execute("DROP TABLE research_workflows")
                connection.execute("DROP TABLE evo_workflow_meta")
                connection.commit()

            destination = WorkflowRepository(destination_path)
            imported, created = destination.import_record(exported)
            self.assertTrue(created)
            self.assertEqual(imported["state"], "approved")
            self.assertTrue(imported["history_valid"])
            self.assertEqual(len(imported["events"]), 1)

    def test_workflow_schema_is_additive_to_existing_evo_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            store, _ = make_store(Path(directory) / "evo.sqlite3")
            with store.connection() as connection:
                before = connection.execute("PRAGMA user_version").fetchone()[0]
            WorkflowRepository(store.path).initialize()
            with store.connection() as connection:
                after = connection.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(before, 3)
            self.assertEqual(after, 3)


    def test_start_rejects_accepted_decision_when_a_newer_review_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            store.record_proposal_review(
                proposal_id, {"rubric_version": "1.2", "score": 82}
            )
            with self.assertRaisesRegex(ValueError, "latest review"):
                WorkflowRepository(store.path).start(proposal_id)

    def test_transition_rolls_back_event_when_state_update_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            store, proposal_id = make_store(Path(directory) / "evo.sqlite3")
            repository = WorkflowRepository(store.path)
            workflow, _ = repository.start(proposal_id)
            with store.connection() as connection:
                connection.execute("""
                    CREATE TRIGGER reject_workflow_state_update
                    BEFORE UPDATE ON research_workflows
                    BEGIN SELECT RAISE(ABORT, 'forced state update failure'); END
                """)
            with self.assertRaisesRegex(Exception, "forced state update failure"):
                repository.transition(
                    workflow["workflow_id"], "approved", actor="human",
                    rationale="Approved.", human_approval=True,
                )
            record = repository.get(workflow["workflow_id"])
            self.assertEqual(record["state"], "planned")
            self.assertEqual(record["events"], [])
            self.assertTrue(record["history_valid"])


if __name__ == "__main__":
    unittest.main()
