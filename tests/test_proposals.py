import json
import unittest

from evo.proposals import (
    ALLOWED_SCOPES,
    CONTRACT_VERSION,
    MAX_PROPOSAL_BYTES,
    parse_proposal_json,
)


def valid_payload():
    return {
        "schema_version": CONTRACT_VERSION,
        "title": "Improve proposal validation",
        "problem": "External ideas currently have no structured intake.",
        "hypothesis": "A strict contract makes ideas easier to compare and test.",
        "proposed_change": "Add a parser and persist validated proposal metadata.",
        "expected_benefit": "Reduce malformed experiments and improve traceability.",
        "risks": ["Overly strict fields may reject useful proposals."],
        "validation_plan": ["Test valid input.", "Reject malformed input."],
        "scope": "architecture",
        "created_by": "chatgpt-manual",
    }


class ProposalTests(unittest.TestCase):
    def test_valid_proposal_is_normalized_and_fingerprinted(self):
        proposal = parse_proposal_json(json.dumps(valid_payload()))
        self.assertEqual(proposal.title, "Improve proposal validation")
        self.assertEqual(len(proposal.fingerprint), 64)
        self.assertEqual(proposal.to_payload()["schema_version"], "1.0")
        self.assertEqual(proposal.scope, "architecture")

    def test_fingerprint_is_stable_for_equivalent_json(self):
        payload = valid_payload()
        first = parse_proposal_json(json.dumps(payload))
        second = parse_proposal_json(json.dumps(payload, indent=4))
        self.assertEqual(first.fingerprint, second.fingerprint)

    def test_rejects_missing_and_unexpected_fields(self):
        payload = valid_payload()
        del payload["risks"]
        with self.assertRaises(ValueError):
            parse_proposal_json(json.dumps(payload))
        payload = valid_payload()
        payload["execute"] = True
        with self.assertRaises(ValueError):
            parse_proposal_json(json.dumps(payload))

    def test_rejects_duplicate_keys_and_nonstandard_numbers(self):
        duplicate = '{"schema_version":"1.0","schema_version":"1.0"}'
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            parse_proposal_json(duplicate)
        with self.assertRaises(ValueError):
            parse_proposal_json('{"score":NaN}')

    def test_rejects_invalid_types_and_empty_values(self):
        for field, value in (
            ("title", True),
            ("problem", ""),
            ("risks", []),
            ("validation_plan", [""]),
            ("scope", "shell"),
        ):
            payload = valid_payload()
            payload[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                parse_proposal_json(json.dumps(payload))

    def test_rejects_oversized_input(self):
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            parse_proposal_json(b" " * (MAX_PROPOSAL_BYTES + 1))

    def test_rejects_unsupported_contract_version_and_scope(self):
        payload = valid_payload()
        payload["schema_version"] = "2.0"
        with self.assertRaises(ValueError):
            parse_proposal_json(json.dumps(payload))
        payload = valid_payload()
        payload["scope"] = "unknown"
        with self.assertRaises(ValueError):
            parse_proposal_json(json.dumps(payload))

    def test_accepts_utf8_bom_common_in_windows_text_files(self):
        raw = json.dumps(valid_payload()).encode("utf-8")
        proposal = parse_proposal_json(b"\\xef\\xbb\\xbf" + raw)
        self.assertEqual(proposal.title, "Improve proposal validation")

    def test_rejects_invalid_unicode_surrogates(self):
        payload = valid_payload()
        payload["title"] = "\ud800"
        with self.assertRaises(ValueError):
            parse_proposal_json(json.dumps(payload))

    def test_scope_catalog_is_explicit(self):
        self.assertEqual(
            ALLOWED_SCOPES,
            {"documentation", "tests", "benchmark", "runtime", "architecture"},
        )


if __name__ == "__main__":
    unittest.main()
