import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from evo.cli import main
from evo.db import Store


def valid_payload():
    return {
        "schema_version": "1.0",
        "title": "CLI proposal test",
        "problem": "The CLI needs proposal intake coverage.",
        "hypothesis": "Round-trip tests will catch interface regressions.",
        "proposed_change": "Add CLI tests for add, list, and show.",
        "expected_benefit": "Keep the proposal workflow usable.",
        "risks": ["The output format may change."],
        "validation_plan": ["Run the full CLI test suite."],
        "scope": "tests",
        "created_by": "test",
    }


class ProposalCliTests(unittest.TestCase):
    def test_proposal_add_list_and_show(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir) / "home"
            source = Path(temp_dir) / "proposal.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")

            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "init"]), 0)

            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "add", "--file", str(source)]),
                    0,
                )
            proposal_id = output.getvalue().split("Proposal stored: ", 1)[1].splitlines()[0]

            listed = io.StringIO()
            with redirect_stdout(listed):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "list"]), 0
                )
            self.assertIn(proposal_id, listed.getvalue())

            shown = io.StringIO()
            with redirect_stdout(shown):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "show", proposal_id]), 0
                )
            self.assertIn("CLI proposal test", shown.getvalue())
            self.assertEqual(
                Store(home / "evo.sqlite3").status()["proposals"], 1
            )


    def test_proposal_evaluate_is_read_only(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir) / "home"
            source = Path(temp_dir) / "proposal.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "init"]), 0)
                self.assertEqual(
                    main(["--home", str(home), "proposal", "add", "--file", str(source)]),
                    0,
                )
            proposal_id = Store(home / "evo.sqlite3").recent_proposals(1)[0]["proposal_id"]
            before = Store(home / "evo.sqlite3").status()
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "evaluate", proposal_id]),
                    0,
                )
            report = json.loads(output.getvalue())
            self.assertEqual(report["proposal_id"], proposal_id)
            self.assertTrue(report["human_review_required"])
            self.assertIn("rubric_version", report)
            self.assertEqual(Store(home / "evo.sqlite3").status(), before)

    def test_review_and_decision_commands_preserve_proposal_status(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir) / "home"
            source = Path(temp_dir) / "proposal.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "init"]), 0)
                self.assertEqual(
                    main(["--home", str(home), "proposal", "add", "--file", str(source)]),
                    0,
                )
            store = Store(home / "evo.sqlite3")
            proposal_id = store.recent_proposals(1)[0]["proposal_id"]
            reviewed = io.StringIO()
            with redirect_stdout(reviewed):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "review", proposal_id]), 0
                )
            review = json.loads(reviewed.getvalue())
            self.assertTrue(review["created"])
            self.assertEqual(review["result"]["rubric_version"], "1.0")

            repeated = io.StringIO()
            with redirect_stdout(repeated):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "review", proposal_id]), 0
                )
            self.assertFalse(json.loads(repeated.getvalue())["created"])

            decisions = io.StringIO()
            with redirect_stdout(decisions):
                self.assertEqual(
                    main([
                        "--home", str(home), "proposal", "decide", proposal_id, "revise",
                        "--actor", "human", "--rationale", "Add a measurable rollback test.",
                    ]),
                    0,
                )
            self.assertIn("Human decision recorded", decisions.getvalue())

            review_history = io.StringIO()
            with redirect_stdout(review_history):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "reviews", proposal_id]), 0
                )
            self.assertEqual(len(json.loads(review_history.getvalue())), 1)

            decision_history = io.StringIO()
            with redirect_stdout(decision_history):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "decisions", proposal_id]), 0
                )
            self.assertEqual(json.loads(decision_history.getvalue())[0]["decision"], "revise")
            self.assertEqual(store.get_proposal(proposal_id)["status"], "received")

    def test_decision_command_requires_a_persisted_review(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir) / "home"
            source = Path(temp_dir) / "proposal.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "init"]), 0)
                self.assertEqual(
                    main(["--home", str(home), "proposal", "add", "--file", str(source)]),
                    0,
                )
            proposal_id = Store(home / "evo.sqlite3").recent_proposals(1)[0]["proposal_id"]
            errors = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(errors):
                result = main([
                    "--home", str(home), "proposal", "decide", proposal_id, "accept",
                    "--actor", "human", "--rationale", "Ready for experiment design.",
                ])
            self.assertEqual(result, 2)
            self.assertIn("must be reviewed", errors.getvalue())

    def test_plan_command_requires_acceptance_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir) / "home"
            source = Path(temp_dir) / "proposal.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "init"]), 0)
                self.assertEqual(
                    main(["--home", str(home), "proposal", "add", "--file", str(source)]), 0
                )
            store = Store(home / "evo.sqlite3")
            proposal_id = store.recent_proposals(1)[0]["proposal_id"]

            errors = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(errors):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "plan", proposal_id]), 2
                )
            self.assertIn("must be reviewed", errors.getvalue())

            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "proposal", "review", proposal_id]), 0)
                self.assertEqual(
                    main([
                        "--home", str(home), "proposal", "decide", proposal_id, "accept",
                        "--actor", "human", "--rationale", "Ready for experiment design.",
                    ]),
                    0,
                )

            planned = io.StringIO()
            with redirect_stdout(planned), redirect_stderr(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "proposal", "plan", proposal_id]), 0)
            plan_record = json.loads(planned.getvalue())
            self.assertTrue(plan_record["created"])
            self.assertFalse(plan_record["plan"]["execution_authorized"])
            self.assertIsNone(plan_record["plan"]["measurement"]["primary_metric"])
            self.assertGreater(len(plan_record["plan"]["unresolved_requirements"]), 0)

            repeated = io.StringIO()
            with redirect_stdout(repeated), redirect_stderr(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "proposal", "plan", proposal_id]), 0)
            self.assertFalse(json.loads(repeated.getvalue())["created"])

            plans = io.StringIO()
            with redirect_stdout(plans):
                self.assertEqual(main(["--home", str(home), "proposal", "plans", proposal_id]), 0)
            self.assertEqual(len(json.loads(plans.getvalue())), 1)
            self.assertEqual(store.get_proposal(proposal_id)["status"], "received")
            self.assertEqual(store.status()["experiment_plans"], 1)

    def test_duplicate_proposal_is_reported_without_extra_record(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir) / "home"
            source = Path(temp_dir) / "proposal.json"
            source.write_text(json.dumps(valid_payload()), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "init"]), 0)
                self.assertEqual(
                    main(["--home", str(home), "proposal", "add", "--file", str(source)]),
                    0,
                )
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(
                    main(["--home", str(home), "proposal", "add", "--file", str(source)]),
                    0,
                )
            self.assertIn("already exists", output.getvalue())
            self.assertEqual(Store(home / "evo.sqlite3").status()["proposals"], 1)

    def test_invalid_proposal_returns_error_without_persisting(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir) / "home"
            source = Path(temp_dir) / "invalid.json"
            source.write_text('{"unexpected": true}', encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--home", str(home), "init"]), 0)
            errors = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(errors):
                result = main(
                    ["--home", str(home), "proposal", "add", "--file", str(source)]
                )
            self.assertEqual(result, 2)
            self.assertIn("Proposal rejected", errors.getvalue())
            self.assertEqual(Store(home / "evo.sqlite3").status()["proposals"], 0)


if __name__ == "__main__":
    unittest.main()
