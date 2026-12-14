import json
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from evo.generation import (
    GenerationError, MockProposalGenerator, OllamaProposalGenerator,
    OLLAMA_PROPOSAL_SCHEMA, _NoRedirect,
)
from evo.proposals import REQUIRED_FIELDS


def valid_payload():
    return {
        "schema_version": "1.0",
        "title": "Reduce duplicate work",
        "problem": "The same validation is repeated across workflow runs.",
        "hypothesis": "Caching a deterministic result will reduce repeated work without changing output.",
        "proposed_change": "Add a bounded cache keyed by input fingerprint and evaluator version.",
        "expected_benefit": "Reduce repeated computations by measuring cache hit rate.",
        "risks": ["Stale cache entries; mitigation: include versioned inputs in the key."],
        "validation_plan": ["Test cache hits and misses.", "Compare outputs against uncached execution."],
        "scope": "runtime",
        "created_by": "untrusted-model-output",
    }


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit=-1):
        return self.payload[:limit]


class FakeOpener:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.error:
            raise self.error
        return self.response


class MockGenerationTests(unittest.TestCase):
    def test_mock_provider_returns_valid_deterministic_proposal(self):
        provider = MockProposalGenerator()
        first = provider.generate("Repeated checks slow down the process.")
        second = provider.generate("Repeated checks slow down the process.")
        self.assertEqual(first.title, second.title)
        self.assertEqual(first.problem, "Repeated checks slow down the process.")
        self.assertEqual(first.created_by, "mock:deterministic-v1")

    def test_mock_provider_rejects_empty_nontext_and_oversized_problem(self):
        provider = MockProposalGenerator()
        for problem in (" ", None, "x" * 2001):
            with self.subTest(problem=str(problem)[:20]), self.assertRaises(ValueError):
                provider.generate(problem)


class OllamaGeneratorTests(unittest.TestCase):
    def test_accepts_only_numeric_loopback_http_endpoints(self):
        for url in ("https://127.0.0.1:11434", "http://localhost:11434",
                    "http://example.com", "http://user@127.0.0.1:11434",
                    "http://127.0.0.1:11434/path", "http://127.0.0.1:99999"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OllamaProposalGenerator("qwen", base_url=url)

    def test_validates_model_timeout_and_keep_alive(self):
        for kwargs in (
            {"model": ""}, {"model": "x" * 129}, {"model": "bad model"}, {"timeout_seconds": 0},
            {"timeout_seconds": 121}, {"timeout_seconds": True}, {"keep_alive": "1h"},
        ):
            model = kwargs.pop("model", "qwen")
            with self.subTest(kwargs=kwargs, model=model), self.assertRaises(ValueError):
                OllamaProposalGenerator(model, **kwargs)

    def test_success_validates_contract_and_overwrites_created_by(self):
        payload = valid_payload()
        envelope = {"response": json.dumps(payload)}
        opener = FakeOpener(FakeResponse(json.dumps(envelope).encode("utf-8")))
        provider = OllamaProposalGenerator("qwen2.5:3b", timeout_seconds=12)
        with patch("evo.generation.build_opener", return_value=opener):
            proposal = provider.generate("Repeated validation creates overhead.")
        self.assertEqual(proposal.created_by, "ollama:qwen2.5:3b")
        self.assertEqual(set(proposal.to_payload()), REQUIRED_FIELDS)
        self.assertEqual(set(json.loads(opener.request.data.decode()).keys()),
                         {"model", "prompt", "stream", "format", "keep_alive", "options"})
        request_data = json.loads(opener.request.data.decode())
        self.assertFalse(request_data["stream"])
        self.assertEqual(request_data["format"], OLLAMA_PROPOSAL_SCHEMA)
        self.assertEqual(request_data["format"]["properties"]["scope"]["enum"],
                         ["documentation", "tests", "benchmark", "runtime", "architecture"])
        self.assertEqual(request_data["format"]["properties"]["validation_plan"]["minItems"], 1)
        self.assertEqual(request_data["format"]["properties"]["validation_plan"]["maxItems"], 8)
        self.assertFalse(request_data["format"]["additionalProperties"])
        self.assertEqual(request_data["keep_alive"], "0")
        self.assertIn("Repeated validation creates overhead.", request_data["prompt"])
        self.assertEqual(opener.timeout, 12)
        self.assertEqual(opener.request.full_url, "http://127.0.0.1:11434/api/generate")

    def test_research_context_is_passed_and_citations_are_required(self):
        payload = valid_payload()
        payload["problem"] = "Potential duplicate work at src/module.py:12."
        opener = FakeOpener(FakeResponse(json.dumps({
            "response": json.dumps(payload)
        }).encode("utf-8")))
        provider = OllamaProposalGenerator("qwen2.5:1.5b")
        with patch("evo.generation.build_opener", return_value=opener):
            proposal = provider.generate(
                "Investigate repository evidence.",
                research_context="[src/module.py:12] source=call()",
                required_refs=("src/module.py:12",),
            )
        prompt = json.loads(opener.request.data.decode())["prompt"]
        self.assertIn("src/module.py:12", prompt)
        self.assertIn("cite at least one exact path:line", prompt)
        self.assertIn("src/module.py:12", proposal.problem)

    def test_research_proposal_without_verified_citation_is_rejected(self):
        opener = FakeOpener(FakeResponse(json.dumps({
            "response": json.dumps(valid_payload())
        }).encode("utf-8")))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "did not cite"):
                OllamaProposalGenerator("qwen").generate(
                    "Investigate.", research_context="[src/module.py:12] source=call()",
                    required_refs=("src/module.py:12",),
                )

    def test_research_proposal_cannot_add_unverified_citations(self):
        payload = valid_payload()
        payload["problem"] = "Evidence at src/module.py:12 and fabricated.py:99."
        opener = FakeOpener(FakeResponse(json.dumps({
            "response": json.dumps(payload)
        }).encode("utf-8")))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "unverified path:line"):
                OllamaProposalGenerator("qwen").generate(
                    "Investigate.", research_context="[src/module.py:12] source=call()",
                    required_refs=("src/module.py:12",),
                )

    def test_invalid_outer_json_is_rejected(self):
        opener = FakeOpener(FakeResponse(b"not-json"))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "invalid JSON"):
                OllamaProposalGenerator("qwen").generate("A problem")

    def test_missing_response_text_is_rejected(self):
        opener = FakeOpener(FakeResponse(b'{"done":true}'))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "missing text output"):
                OllamaProposalGenerator("qwen").generate("A problem")

    def test_invalid_proposal_contract_is_rejected(self):
        opener = FakeOpener(FakeResponse(json.dumps({"response": '{"title":"incomplete"}'}).encode()))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "contract validation"):
                OllamaProposalGenerator("qwen").generate("A problem")

    def test_duplicate_keys_in_generated_proposal_are_rejected(self):
        duplicate = '{"schema_version":"1.0","schema_version":"1.0"}'
        opener = FakeOpener(FakeResponse(json.dumps({"response": duplicate}).encode()))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "contract validation"):
                OllamaProposalGenerator("qwen").generate("A problem")

    def test_oversized_response_is_rejected(self):
        opener = FakeOpener(FakeResponse(b"x" * 65537))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "64 KiB"):
                OllamaProposalGenerator("qwen").generate("A problem")

    def test_connection_failure_is_reported(self):
        opener = FakeOpener(error=URLError("connection refused"))
        with patch("evo.generation.build_opener", return_value=opener):
            with self.assertRaisesRegex(GenerationError, "could not reach local Ollama"):
                OllamaProposalGenerator("qwen").generate("A problem")

    def test_redirects_are_disabled(self):
        handler = _NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "https://example.com"))

    def test_prompt_only_requests_json_and_forbids_execution(self):
        opener = FakeOpener(FakeResponse(json.dumps({"response": json.dumps(valid_payload())}).encode()))
        with patch("evo.generation.build_opener", return_value=opener):
            OllamaProposalGenerator("qwen").generate("Improve test feedback.")
        prompt = json.loads(opener.request.data.decode())["prompt"]
        self.assertIn("Return exactly one raw JSON object", prompt)
        self.assertIn("Do not propose shell commands", prompt)
        self.assertNotIn("tools", json.loads(opener.request.data.decode()))


    def test_ollama_schema_requires_bounded_arrays_and_exact_fields(self):
        schema = OLLAMA_PROPOSAL_SCHEMA
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["required"]), REQUIRED_FIELDS)
        for field in ("risks", "validation_plan"):
            with self.subTest(field=field):
                self.assertEqual(schema["properties"][field]["type"], "array")
                self.assertEqual(schema["properties"][field]["minItems"], 1)
                self.assertEqual(schema["properties"][field]["maxItems"], 8)
        self.assertEqual(schema["properties"]["scope"]["enum"],
                         ["documentation", "tests", "benchmark", "runtime", "architecture"])


if __name__ == "__main__":
    unittest.main()
