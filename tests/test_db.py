import json
import tempfile
import unittest
from pathlib import Path

from evo.db import Store
from evo.proposals import parse_proposal_json


def proposal():
    return parse_proposal_json(json.dumps({
        "schema_version": "1.0",
        "title": "Proposal persistence",
        "problem": "Ideas are not stored yet.",
        "hypothesis": "Persistent records improve traceability.",
        "proposed_change": "Store validated proposal JSON in SQLite.",
        "expected_benefit": "Avoid losing external improvement ideas.",
        "risks": ["Duplicate submissions could clutter history."],
        "validation_plan": ["Submit twice and verify one record."],
        "scope": "architecture",
        "created_by": "human",
    }))


class StoreTests(unittest.TestCase):
    def test_settings_and_events_persist(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "nested" / "evo.sqlite3")
            store.initialize()
            store.set_setting("sample", {"value": 42})
            self.assertEqual(store.get_setting("sample"), {"value": 42})
            stats = store.status()
            self.assertEqual(stats["events"], 1)
            self.assertEqual(stats["cycles"], 0)
            self.assertEqual(stats["proposals"], 0)

    def test_recovery_marks_orphaned_cycles_and_records_event(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            cycle_id = store.start_cycle()
            recovered = store.recover_interrupted_cycles()
            self.assertEqual(recovered, 1)
            cycle = store.recent_cycles()[0]
            self.assertEqual(cycle["id"], cycle_id)
            self.assertEqual(cycle["status"], "interrupted")
            self.assertEqual(cycle["accepted"], 0)
            self.assertIsNotNone(cycle["finished_at"])
            self.assertIn("interrupted", cycle["summary"])
            stats = store.status()
            self.assertEqual(stats["interrupted_cycles"], 1)
            self.assertEqual(stats["events"], 2)

    def test_recovery_is_idempotent_when_no_cycles_are_running(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            self.assertEqual(store.recover_interrupted_cycles(), 0)
            self.assertEqual(store.recover_interrupted_cycles(), 0)
            self.assertEqual(store.status()["events"], 1)

    def test_recovery_refuses_to_run_while_exclusive_cycle_lock_is_held(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            with store.exclusive_operation():
                with self.assertRaisesRegex(RuntimeError, "already active"):
                    store.recover_interrupted_cycles()

    def test_cycle_cannot_be_finished_twice_or_with_unknown_status(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            cycle_id = store.start_cycle()
            store.finish_cycle(
                cycle_id, status="completed", baseline_score=1.0,
                candidate_score=2.0, accepted=True, summary="done",
            )
            with self.assertRaises(ValueError):
                store.finish_cycle(
                    cycle_id, status="completed", baseline_score=1.0,
                    candidate_score=2.0, accepted=True, summary="duplicate",
                )
            with self.assertRaises(ValueError):
                store.finish_cycle(
                    999, status="unknown", baseline_score=None,
                    candidate_score=None, accepted=False, summary="invalid",
                )

    def test_proposal_is_persisted_and_duplicate_submission_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            first, created_first = store.save_proposal(proposal())
            second, created_second = store.save_proposal(proposal())
            self.assertTrue(created_first)
            self.assertFalse(created_second)
            self.assertEqual(first["proposal_id"], second["proposal_id"])
            self.assertEqual(first["status"], "received")
            self.assertEqual(store.status()["proposals"], 1)
            self.assertEqual(store.status()["events"], 2)
            self.assertEqual(store.get_proposal(first["proposal_id"])["payload"]["title"],
                             "Proposal persistence")
            self.assertEqual(len(store.recent_proposals()), 1)

    def test_cycle_completion_rolls_back_all_writes_on_audit_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            cycle_id = store.start_cycle()
            with store.connection() as connection:
                connection.execute(
                    """
                    CREATE TRIGGER fail_cycle_audit
                    BEFORE INSERT ON events
                    WHEN NEW.event_type = 'cycle_completed'
                    BEGIN SELECT RAISE(ABORT, 'forced audit failure'); END
                    """
                )

            with self.assertRaises(Exception):
                store.complete_experiment_cycle(
                    cycle_id,
                    name="atomicity_test",
                    baseline={"value": 1},
                    candidate={"value": 2},
                    metrics={"score": 2.0},
                    accepted=True,
                    baseline_score=1.0,
                    candidate_score=2.0,
                    summary="should roll back",
                    setting_key="active",
                    setting_value={"value": 2},
                )

            self.assertEqual(store.recent_experiments(), [])
            self.assertIsNone(store.get_setting("active"))
            self.assertEqual(store.recent_cycles()[0]["status"], "running")

    def test_initialize_refuses_a_newer_database_schema(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            with store.connection() as connection:
                connection.execute("PRAGMA user_version = 99")
            with self.assertRaisesRegex(RuntimeError, "newer than this EVO build"):
                store.initialize()

    def test_review_snapshot_is_idempotent_and_immutable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            result = {"rubric_version": "1.0", "score": 61, "warnings": ["risk"]}
            first, created_first = store.record_proposal_review(saved["proposal_id"], result)
            second, created_second = store.record_proposal_review(saved["proposal_id"], result)
            self.assertTrue(created_first)
            self.assertFalse(created_second)
            self.assertEqual(first["id"], second["id"])
            self.assertEqual(first["result"], result)
            self.assertEqual(len(store.proposal_reviews(saved["proposal_id"])), 1)
            with store.connection() as connection:
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "UPDATE proposal_reviews SET result_json = '{}' WHERE id = ?",
                        (first["id"],),
                    )
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "DELETE FROM proposal_reviews WHERE id = ?", (first["id"],)
                    )

    def test_decisions_are_append_only_and_require_a_review(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            proposal_id = saved["proposal_id"]
            with self.assertRaisesRegex(ValueError, "must be reviewed"):
                store.record_proposal_decision(
                    proposal_id, decision="accept", actor="human", rationale="Looks good."
                )
            review, _ = store.record_proposal_review(
                proposal_id, {"rubric_version": "1.0", "score": 75}
            )
            first = store.record_proposal_decision(
                proposal_id, decision="revise", actor="human", rationale="Add rollback evidence."
            )
            second = store.record_proposal_decision(
                proposal_id, decision="accept", actor="human", rationale="Revision verified."
            )
            self.assertEqual(first["review_id"], review["id"])
            self.assertNotEqual(first["id"], second["id"])
            self.assertEqual(
                [item["decision"] for item in store.proposal_decisions(proposal_id)],
                ["accept", "revise"],
            )
            with store.connection() as connection:
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "UPDATE proposal_decisions SET rationale = 'changed' WHERE id = ?",
                        (first["id"],),
                    )
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "DELETE FROM proposal_decisions WHERE id = ?", (first["id"],)
                    )

    def test_schema_v1_migrates_to_current_without_losing_proposals(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            with store.connection() as connection:
                connection.execute("DROP TABLE workflow_events")
                connection.execute("DROP TABLE workflows")
                connection.execute("DROP TRIGGER experiment_plans_no_update")
                connection.execute("DROP TRIGGER experiment_plans_no_delete")
                connection.execute("DROP TABLE experiment_plans")
                connection.execute("DROP TRIGGER proposal_reviews_no_update")
                connection.execute("DROP TRIGGER proposal_reviews_no_delete")
                connection.execute("DROP TRIGGER proposal_decisions_no_update")
                connection.execute("DROP TRIGGER proposal_decisions_no_delete")
                connection.execute("DROP TABLE proposal_decisions")
                connection.execute("DROP TABLE proposal_reviews")
                connection.execute("PRAGMA user_version = 1")
            store.initialize()
            self.assertEqual(store.get_proposal(saved["proposal_id"])["title"], "Proposal persistence")
            with store.connection() as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 4)
                self.assertIsNotNone(
                    connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'proposal_reviews'"
                    ).fetchone()
                )

    def test_decision_fields_are_validated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            store.record_proposal_review(
                saved["proposal_id"], {"rubric_version": "1.0", "score": 50}
            )
            for kwargs in (
                {"decision": "maybe", "actor": "human", "rationale": "No"},
                {"decision": "accept", "actor": " ", "rationale": "No"},
                {"decision": "accept", "actor": "human", "rationale": " "},
            ):
                with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                    store.record_proposal_decision(saved["proposal_id"], **kwargs)

    def test_experiment_plan_requires_acceptance_and_is_immutable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            proposal_id = saved["proposal_id"]
            review, _ = store.record_proposal_review(
                proposal_id, {"rubric_version": "1.0", "score": 75}
            )
            decision = store.record_proposal_decision(
                proposal_id, decision="accept", actor="human", rationale="Ready for design."
            )
            plan = {
                "proposal_id": proposal_id,
                "proposal_fingerprint": saved["fingerprint"],
                "review_id": review["id"],
                "decision_id": decision["id"],
                "plan_version": "1.0",
                "status": "draft",
                "execution_authorized": False,
                "measurement": {"baseline": None, "success_threshold": None},
            }
            first, created_first = store.create_experiment_plan(proposal_id, plan)
            second, created_second = store.create_experiment_plan(proposal_id, plan)
            self.assertTrue(created_first)
            self.assertFalse(created_second)
            self.assertEqual(first["id"], second["id"])
            self.assertFalse(first["plan"]["execution_authorized"])
            self.assertEqual(len(store.experiment_plans(proposal_id)), 1)
            revised_plan = {**plan, "plan_version": "1.1", "notes": "Refined planning draft."}
            revised, revised_created = store.create_experiment_plan(proposal_id, revised_plan)
            self.assertTrue(revised_created)
            self.assertNotEqual(first["id"], revised["id"])
            self.assertEqual(
                [item["plan_version"] for item in store.experiment_plans(proposal_id)],
                ["1.1", "1.0"],
            )
            with store.connection() as connection:
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "UPDATE experiment_plans SET plan_json = '{}' WHERE id = ?",
                        (first["id"],),
                    )
                with self.assertRaisesRegex(Exception, "immutable"):
                    connection.execute(
                        "DELETE FROM experiment_plans WHERE id = ?", (first["id"],)
                    )
            self.assertEqual(store.get_proposal(proposal_id)["status"], "received")

    def test_experiment_plan_rejects_nonaccepted_or_stale_decisions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            proposal_id = saved["proposal_id"]
            review, _ = store.record_proposal_review(
                proposal_id, {"rubric_version": "1.0", "score": 75}
            )
            decision = store.record_proposal_decision(
                proposal_id, decision="revise", actor="human", rationale="Needs work."
            )
            plan = {
                "proposal_fingerprint": saved["fingerprint"],
                "review_id": review["id"],
                "decision_id": decision["id"],
            }
            with self.assertRaisesRegex(ValueError, "latest human decision must be accept"):
                store.create_experiment_plan(proposal_id, plan)

    def test_experiment_plan_rejects_stale_review_and_execution_authorization(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            proposal_id = saved["proposal_id"]
            first_review, _ = store.record_proposal_review(
                proposal_id, {"rubric_version": "1.0", "score": 75}
            )
            decision = store.record_proposal_decision(
                proposal_id, decision="accept", actor="human", rationale="Ready."
            )
            newer_review, _ = store.record_proposal_review(
                proposal_id, {"rubric_version": "1.1", "score": 80}
            )
            stale_plan = {
                "proposal_id": proposal_id,
                "proposal_fingerprint": saved["fingerprint"],
                "review_id": first_review["id"],
                "decision_id": decision["id"],
                "status": "draft",
                "execution_authorized": False,
            }
            with self.assertRaisesRegex(ValueError, "latest review"):
                store.create_experiment_plan(proposal_id, stale_plan)

            newer_decision = store.record_proposal_decision(
                proposal_id, decision="accept", actor="human", rationale="New review checked."
            )
            unsafe_plan = {
                **stale_plan,
                "review_id": newer_review["id"],
                "decision_id": newer_decision["id"],
                "execution_authorized": True,
            }
            with self.assertRaisesRegex(ValueError, "must not authorize execution"):
                store.create_experiment_plan(proposal_id, unsafe_plan)

    def test_schema_v2_migrates_to_current_without_losing_review_history(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            saved, _ = store.save_proposal(proposal())
            review, _ = store.record_proposal_review(
                saved["proposal_id"], {"rubric_version": "1.0", "score": 60}
            )
            decision = store.record_proposal_decision(
                saved["proposal_id"], decision="revise", actor="human", rationale="Keep revising."
            )
            with store.connection() as connection:
                connection.execute("DROP TABLE workflow_events")
                connection.execute("DROP TABLE workflows")
                connection.execute("DROP TRIGGER experiment_plans_no_update")
                connection.execute("DROP TRIGGER experiment_plans_no_delete")
                connection.execute("DROP TABLE experiment_plans")
                connection.execute("PRAGMA user_version = 2")
            store.initialize()
            self.assertEqual(store.proposal_reviews(saved["proposal_id"])[0]["id"], review["id"])
            self.assertEqual(store.proposal_decisions(saved["proposal_id"])[0]["id"], decision["id"])
            with store.connection() as connection:
                self.assertEqual(connection.execute("PRAGMA user_version").fetchone()[0], 4)

    def test_proposal_limit_is_validated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = Store(Path(temp_dir) / "evo.sqlite3")
            store.initialize()
            for limit in (0, 101, True, 1.5):
                with self.subTest(limit=limit), self.assertRaises(ValueError):
                    store.recent_proposals(limit)


if __name__ == "__main__":
    unittest.main()
