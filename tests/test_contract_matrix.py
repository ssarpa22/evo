"""Generated boundary matrix for the strict proposal contract."""
import json
import unittest
from evo.proposals import CONTRACT_VERSION, MAX_PROPOSAL_BYTES, TEXT_LIMITS, parse_proposal_json

def payload():
    return {
        "schema_version": CONTRACT_VERSION,
        "title": "Contract matrix",
        "problem": "A sufficiently detailed problem statement for validation.",
        "hypothesis": "A stable parser rejects malformed untrusted input.",
        "proposed_change": "Validate every contract field before persistence.",
        "expected_benefit": "Reduce invalid proposal intake by 20%.",
        "risks": ["A strict contract can reject malformed records."],
        "validation_plan": ["Parse a valid proposal.", "Reject invalid input."],
        "scope": "tests",
        "created_by": "matrix",
    }

def field_boundary(field, length, valid):
    def test(self):
        item = payload()
        item[field] = "x" * length
        if valid:
            self.assertEqual(len(getattr(parse_proposal_json(json.dumps(item)), field)), length)
        else:
            with self.assertRaisesRegex(ValueError, "exceeds"):
                parse_proposal_json(json.dumps(item))
    return test

def scope_case(value, valid):
    def test(self):
        item = payload()
        item["scope"] = value
        if valid:
            self.assertEqual(parse_proposal_json(json.dumps(item)).scope, value)
        else:
            with self.assertRaisesRegex(ValueError, "scope"):
                parse_proposal_json(json.dumps(item))
    return test

def array_case(field, size, valid):
    def test(self):
        item = payload()
        item[field] = [f"entry {i}" for i in range(size)]
        if valid:
            self.assertEqual(len(getattr(parse_proposal_json(json.dumps(item)), field)), size)
        else:
            with self.assertRaisesRegex(ValueError, "array with 1 to 8"):
                parse_proposal_json(json.dumps(item))
    return test

def item_length_case(field, length, valid):
    def test(self):
        item = payload()
        item[field] = ["x" * length]
        if valid:
            self.assertEqual(len(getattr(parse_proposal_json(json.dumps(item)), field)[0]), length)
        else:
            with self.assertRaisesRegex(ValueError, "exceeds 500"):
                parse_proposal_json(json.dumps(item))
    return test

def root_case(value):
    def test(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            parse_proposal_json(json.dumps(value))
    return test

def control_case(field):
    def test(self):
        item = payload()
        item[field] = ["safe\x00hidden"] if field in {"risks", "validation_plan"} else "safe\x00hidden"
        with self.assertRaisesRegex(ValueError, "control characters"):
            parse_proposal_json(json.dumps(item))
    return test

class ProposalContractMatrixTests(unittest.TestCase):
    pass

for field, limit in TEXT_LIMITS.items():
    setattr(ProposalContractMatrixTests, f"test_{field}_accepts_exact_limit", field_boundary(field, limit, True))
    setattr(ProposalContractMatrixTests, f"test_{field}_rejects_one_over_limit", field_boundary(field, limit + 1, False))

for scope in ("documentation", "tests", "benchmark", "runtime", "architecture"):
    setattr(ProposalContractMatrixTests, f"test_scope_accepts_{scope}", scope_case(scope, True))
for scope in ("unknown", "shell", "database", "", "RUNTIME"):
    setattr(ProposalContractMatrixTests, f"test_scope_rejects_{scope or 'empty'}", scope_case(scope, False))

for field in ("risks", "validation_plan"):
    for size in (1, 8):
        setattr(ProposalContractMatrixTests, f"test_{field}_accepts_{size}_items", array_case(field, size, True))
    for size in (0, 9):
        setattr(ProposalContractMatrixTests, f"test_{field}_rejects_{size}_items", array_case(field, size, False))
    setattr(ProposalContractMatrixTests, f"test_{field}_accepts_500_character_item", item_length_case(field, 500, True))
    setattr(ProposalContractMatrixTests, f"test_{field}_rejects_501_character_item", item_length_case(field, 501, False))

for name, value in (("array", []), ("string", "proposal"), ("number", 12), ("null", None)):
    setattr(ProposalContractMatrixTests, f"test_rejects_root_{name}", root_case(value))

for field in (*TEXT_LIMITS.keys(), "risks", "validation_plan"):
    setattr(ProposalContractMatrixTests, f"test_rejects_control_character_in_{field}", control_case(field))

def test_rejects_invalid_utf8_bytes(self):
    with self.assertRaisesRegex(ValueError, "valid UTF-8"):
        parse_proposal_json(b"\\xff\\xfe")
ProposalContractMatrixTests.test_rejects_invalid_utf8_bytes = test_rejects_invalid_utf8_bytes

def test_rejects_non_text_input(self):
    for value in (None, 1, object()):
        with self.subTest(value=type(value).__name__), self.assertRaisesRegex(ValueError, "input must be"):
            parse_proposal_json(value)
ProposalContractMatrixTests.test_rejects_non_text_input = test_rejects_non_text_input

def test_rejects_size_limit_plus_one(self):
    with self.assertRaisesRegex(ValueError, "64 KiB"):
        parse_proposal_json(b" " * (MAX_PROPOSAL_BYTES + 1))
ProposalContractMatrixTests.test_rejects_size_limit_plus_one = test_rejects_size_limit_plus_one

if __name__ == "__main__":
    unittest.main()
