import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evo.cli import main
from evo.db import Store
from evo.evaluation import evaluate_proposal
from evo.experiment_planning import build_experiment_plan
from evo.export import export_store, verify_export
from evo.knowledge import EvidenceLedger
from evo.proposals import parse_proposal_json
from tests.test_cli import valid_payload


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Fixture:
    def __init__(self, directory):
        self.store = Store(Path(directory) / "evo.sqlite3")
        self.store.initialize()
        record, _ = self.store.save_proposal(parse_proposal_json(json.dumps(valid_payload())))
        self.pid = record["proposal_id"]

    def review(self):
        result = evaluate_proposal(self.store.get_proposal(self.pid)["payload"])
        result["proposal_id"] = self.pid
        return self.store.record_proposal_review(self.pid, result)[0]

    def decide(self, decision="accept"):
        return self.store.record_proposal_decision(self.pid, decision=decision, actor="owner", rationale="ok")

    def plan(self):
        record = self.store.get_proposal(self.pid)
        plan = build_experiment_plan(
            self.pid, record["fingerprint"], record["payload"],
            self.store.proposal_reviews(self.pid)[0], self.store.proposal_decisions(self.pid)[0],
        )
        return self.store.create_experiment_plan(self.pid, plan)[0]

    def advance(self, target, **kwargs):
        return self.store.advance_workflow(self.pid, target, actor="owner", rationale="gate", **kwargs)


class WorkflowPersistenceTests(unittest.TestCase):
    def test_full_path_is_persisted_and_linked(self):
        with tempfile.TemporaryDirectory() as d:
            f = Fixture(d)
            flow, created = f.store.start_workflow(f.pid)
            self.assertTrue(created)
            self.assertFalse(f.store.start_workflow(f.pid)[1])
            review = f.review()
            f.advance("reviewed")
            decision = f.decide()
            f.advance("accepted")
            plan = f.plan()
            f.advance("planned")
            f.advance("approved", human_approval=True)
            ledger = EvidenceLedger(Path(d) / "ev.sqlite3")
            ref = ledger.append(source="test", payload={"ok": True})["record_id"]
            done = f.advance("completed", evidence_ref=ref, evidence_exists=lambda r: r == ref)
            self.assertEqual(done["state"], "completed")
            self.assertTrue(done["history_valid"])
            ids = [(e["to_state"], e["review_id"], e["decision_id"], e["plan_id"]) for e in done["events"]]
            self.assertEqual(ids[0], ("reviewed", review["id"], None, None))
            self.assertEqual(ids[1], ("accepted", review["id"], decision["id"], None))
            self.assertEqual(ids[2], ("planned", None, decision["id"], plan["id"]))
            self.assertEqual(f.store.status()["workflows"], 1)

    def test_gates_require_persisted_records(self):
        with tempfile.TemporaryDirectory() as d:
            f = Fixture(d)
            with self.assertRaisesRegex(ValueError, "not started"):
                f.advance("reviewed")
            f.store.start_workflow(f.pid)
            with self.assertRaisesRegex(ValueError, "review is required"):
                f.advance("reviewed")
            f.review()
            f.advance("reviewed")
            with self.assertRaisesRegex(ValueError, "latest human decision"):
                f.advance("accepted")
            f.decide("revise")
            with self.assertRaisesRegex(ValueError, "latest human decision"):
                f.advance("accepted")
            f.decide("accept")
            f.advance("accepted")
            with self.assertRaisesRegex(ValueError, "plan tied"):
                f.advance("planned")

    def test_stale_review_blocks_acceptance(self):
        with tempfile.TemporaryDirectory() as d:
            f = Fixture(d)
            f.store.start_workflow(f.pid)
            f.review()
            f.advance("reviewed")
            f.decide("accept")
            with f.store.connection() as c:  # simulate a newer review superseding the decision's
                c.execute("DROP TRIGGER proposal_reviews_no_update")
                c.execute("INSERT INTO proposal_reviews (proposal_id, proposal_fingerprint, rubric_version, result_json, created_at) "
                          "SELECT proposal_id, proposal_fingerprint, 'x', result_json, created_at FROM proposal_reviews")
            with self.assertRaisesRegex(ValueError, "latest review"):
                f.advance("accepted")

    def test_rejection_requires_reject_decision(self):
        with tempfile.TemporaryDirectory() as d:
            f = Fixture(d)
            f.store.start_workflow(f.pid)
            f.review()
            f.advance("reviewed")
            f.decide("accept")
            with self.assertRaisesRegex(ValueError, "'reject'"):
                f.advance("rejected")
            f.decide("reject")
            self.assertEqual(f.advance("rejected")["state"], "rejected")

    def test_completion_requires_existing_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            f = Fixture(d)
            f.store.start_workflow(f.pid)
            f.review(); f.advance("reviewed"); f.decide(); f.advance("accepted"); f.plan()
            f.advance("planned")
            f.advance("approved", human_approval=True)
            with self.assertRaisesRegex(ValueError, "not found"):
                f.advance("completed", evidence_ref="missing")
            with self.assertRaisesRegex(ValueError, "not found"):
                f.advance("completed", evidence_ref="missing", evidence_exists=lambda r: False)
            self.assertEqual(f.store.get_workflow(f.pid)["state"], "approved")

    def test_events_are_immutable_and_tampering_is_detected(self):
        with tempfile.TemporaryDirectory() as d:
            f = Fixture(d)
            f.store.start_workflow(f.pid)
            f.review()
            f.advance("reviewed")
            with f.store.connection() as c:
                with self.assertRaises(sqlite3.DatabaseError):
                    c.execute("UPDATE workflow_events SET actor = 'x'")
                with self.assertRaises(sqlite3.DatabaseError):
                    c.execute("DELETE FROM workflows")
            with f.store.connection() as c:
                c.execute("DROP TRIGGER workflow_events_no_update")
                c.execute("UPDATE workflow_events SET rationale = 'forged'")
            flow = f.store.get_workflow(f.pid)
            self.assertFalse(flow["history_valid"])
            self.assertEqual(flow["state"], "corrupt")
            with self.assertRaisesRegex(ValueError, "integrity"):
                f.advance("accepted")


class ExportTests(unittest.TestCase):
    def build(self, d):
        f = Fixture(d)
        f.store.start_workflow(f.pid)
        f.review(); f.advance("reviewed"); f.decide(); f.advance("accepted"); f.plan()
        return f

    def test_export_verifies_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            data = export_store(self.build(d).store)
            self.assertTrue(verify_export(data)["valid"])
            roundtrip = json.loads(json.dumps(data))
            self.assertTrue(verify_export(roundtrip)["valid"])
            roundtrip["tables"]["workflow_events"][0]["actor"] = "mallory"
            result = verify_export(roundtrip)
            self.assertFalse(result["valid"])
            self.assertTrue(any("digest" in p for p in result["problems"]))
            self.assertTrue(any("hash-chain" in p for p in result["problems"]))

    def test_forged_manifest_with_recomputed_digest_still_fails_chain(self):
        with tempfile.TemporaryDirectory() as d:
            from evo.export import _digest
            data = json.loads(json.dumps(export_store(self.build(d).store)))
            data["tables"]["workflow_events"][0]["rationale"] = "forged"
            data["sha256"] = _digest(data["tables"])
            result = verify_export(data)
            self.assertFalse(result["valid"])
            self.assertTrue(any("hash-chain" in p for p in result["problems"]))

    def test_malformed_inputs_are_rejected_not_crashed(self):
        for bad in (None, [], {}, {"format": "evo-export/1"}, {"format": "evo-export/1", "tables": {}}):
            self.assertFalse(verify_export(bad)["valid"])

    def test_dangling_references_are_reported(self):
        with tempfile.TemporaryDirectory() as d:
            from evo.export import _digest
            data = json.loads(json.dumps(export_store(self.build(d).store)))
            data["tables"]["workflow_events"][0]["review_id"] = 999
            data["sha256"] = _digest(data["tables"])
            self.assertTrue(any("dangling" in p for p in verify_export(data)["problems"]))


class WorkflowCliTests(unittest.TestCase):
    def test_cli_flow_export_and_verify(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d) / "home"
            src = Path(d) / "p.json"
            src.write_text(json.dumps(valid_payload()), encoding="utf-8")
            base = ["--home", str(home)]
            self.assertEqual(run(*base, "init")[0], 0)
            code, out, _ = run(*base, "proposal", "add", "--file", str(src))
            pid = out.split("Proposal stored: ", 1)[1].splitlines()[0]
            self.assertEqual(run(*base, "workflow", "start", pid)[0], 0)
            code, _, err = run(*base, "workflow", "advance", pid, "reviewed", "--actor", "me", "--rationale", "r")
            self.assertEqual(code, 2)
            self.assertIn("review is required", err)
            self.assertEqual(run(*base, "proposal", "review", pid)[0], 0)
            code, out, _ = run(*base, "workflow", "advance", pid, "reviewed", "--actor", "me", "--rationale", "r")
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["state"], "reviewed")
            code, out, _ = run(*base, "workflow", "show", pid)
            self.assertTrue(json.loads(out)["history_valid"])
            target = Path(d) / "export.json"
            code, out, _ = run(*base, "export", "--out", str(target))
            self.assertEqual(code, 0)
            self.assertEqual(run(*base, "export", "--out", str(target))[0], 2)
            self.assertEqual(run(*base, "verify-export", "--file", str(target))[0], 0)
            data = json.loads(target.read_text(encoding="utf-8"))
            data["tables"]["proposals"][0]["title"] = "changed"
            target.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(run(*base, "verify-export", "--file", str(target))[0], 1)

    def test_workflow_requires_initialized_store(self):
        with tempfile.TemporaryDirectory() as d:
            code, _, err = run("--home", d, "workflow", "start", "x")
            self.assertEqual(code, 2)
            self.assertIn("not initialized", err)


if __name__ == "__main__":
    unittest.main()
