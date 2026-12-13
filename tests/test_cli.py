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
