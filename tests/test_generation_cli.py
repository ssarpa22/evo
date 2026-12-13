import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from evo.cli import main


class ProposalGenerationCliTests(unittest.TestCase):
    def test_mock_generation_works_without_initializing_database(self):
        with tempfile.TemporaryDirectory() as directory:
            output = io.StringIO()
            errors = io.StringIO()
            with redirect_stdout(output), redirect_stderr(errors):
                result = main([
                    "--home", directory, "proposal", "generate",
                    "--problem", "Repeated local checks waste time.",
                ])
            self.assertEqual(result, 0)
            payload = json.loads(output.getvalue())
            self.assertEqual(payload["created_by"], "mock:deterministic-v1")
            self.assertFalse((Path(directory) / "evo.sqlite3").exists())
            self.assertIn("not stored", errors.getvalue())

    def test_mock_generation_rejects_model_argument(self):
        errors = io.StringIO()
        with redirect_stderr(errors):
            result = main([
                "proposal", "generate", "--problem", "A problem",
                "--provider", "mock", "--model", "ignored",
            ])
        self.assertEqual(result, 2)
        self.assertIn("--model is only valid", errors.getvalue())

    def test_ollama_generation_requires_explicit_model(self):
        errors = io.StringIO()
        with redirect_stderr(errors):
            result = main([
                "proposal", "generate", "--problem", "A problem", "--provider", "ollama",
            ])
        self.assertEqual(result, 2)
        self.assertIn("--model is required", errors.getvalue())

    def test_ollama_generation_uses_requested_local_model(self):
        proposal = {
            "created_by": "ollama:qwen",
            "schema_version": "1.0",
            "title": "Reduce repeated checks",
            "problem": "A problem",
            "hypothesis": "A testable mechanism can reduce repeated checks without changing outputs.",
            "proposed_change": "Add a bounded regression test around the repeated operation.",
            "expected_benefit": "Reduce repeated checks by measuring the before and after count.",
            "risks": ["The test may be too narrow; mitigation: add regression cases."],
            "validation_plan": ["Run the new test.", "Run the full suite."],
            "scope": "tests",
        }
        class FakeProposal:
            def __init__(self, payload):
                self.payload = payload
            def to_payload(self):
                return self.payload

        class FakeGenerator:
            def __init__(self, model, timeout_seconds):
                self.model = model
                self.timeout = timeout_seconds
            def generate(self, problem):
                self.problem = problem
                return FakeProposal(proposal)

        with patch("evo.cli.OllamaProposalGenerator", FakeGenerator):
            output = io.StringIO()
            with redirect_stdout(output):
                result = main([
                    "proposal", "generate", "--problem", "A problem",
                    "--provider", "ollama", "--model", "qwen", "--timeout", "30",
                ])
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue())["created_by"], "ollama:qwen")


if __name__ == "__main__":
    unittest.main()
