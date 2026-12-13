import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evo.cli import main
from evo.db import Store
from evo.proposals import parse_proposal_json


def prepare(home: Path) -> str:
    store = Store(home / "evo.sqlite3")
    store.initialize()
    payload = {
        "schema_version": "1.0", "title": "CLI workflow", "problem": "Need persistent state",
        "hypothesis": "CLI can resume a workflow", "proposed_change": "Add workflow commands",
        "expected_benefit": "Traceable research", "risks": ["bad import"],
        "validation_plan": ["exercise CLI"], "scope": "tests", "created_by": "test",
    }
    proposal, _ = store.save_proposal(parse_proposal_json(json.dumps(payload)))
    proposal_id = proposal["proposal_id"]
    review, _ = store.record_proposal_review(proposal_id, {"rubric_version": "1.1"})
    decision = store.record_proposal_decision(
        proposal_id, decision="accept", actor="human", rationale="Approved for plan."
    )
    store.create_experiment_plan(proposal_id, {
        "proposal_id": proposal_id, "proposal_fingerprint": proposal["fingerprint"],
        "review_id": review["id"], "decision_id": decision["id"],
        "plan_version": "1.0", "status": "draft", "execution_authorized": False,
    })
    return proposal_id


class WorkflowCliTests(unittest.TestCase):
    def test_start_approve_verify_export_and_import(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            proposal_id = prepare(home)
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["--home", str(home), "workflow", "start", proposal_id]), 0)
            workflow_id = json.loads(output.getvalue())["workflow"]["workflow_id"]

            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([
                    "--home", str(home), "workflow", "transition", workflow_id, "approved",
                    "--actor", "human", "--rationale", "Reviewed the plan.", "--human-approval",
                ]), 0)

            verified = io.StringIO()
            with redirect_stdout(verified):
                self.assertEqual(main(["--home", str(home), "workflow", "verify", workflow_id]), 0)
            self.assertTrue(json.loads(verified.getvalue())["valid"])

            backup = Path(directory) / "workflow.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([
                    "--home", str(home), "workflow", "export", workflow_id, "--file", str(backup),
                ]), 0)
            imported = io.StringIO()
            with redirect_stdout(imported):
                self.assertEqual(main([
                    "--home", str(home), "workflow", "import", "--file", str(backup),
                ]), 0)
            self.assertFalse(json.loads(imported.getvalue())["created"])

    def test_workflow_commands_require_initialized_database(self):
        with tempfile.TemporaryDirectory() as directory:
            errors = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(errors):
                result = main(["--home", directory, "workflow", "list"])
            self.assertEqual(result, 2)
            self.assertIn("not initialized", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
