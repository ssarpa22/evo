"""Safety-language and rubric-shape regression matrix."""
import unittest
from evo.evaluation import evaluate_proposal

def strong_proposal():
    return {
        "schema_version": "1.0",
        "title": "Measure duplicate proposal handling",
        "problem": "Repeated equivalent submissions create duplicate records and increase review time for each incoming proposal.",
        "hypothesis": "A stable content fingerprint allows EVO to detect equivalent submissions and reduce duplicate records.",
        "proposed_change": "Add a deterministic fingerprint check before inserting a proposal.",
        "expected_benefit": "Reduce duplicate records by 50% in the test fixture.",
        "risks": ["Canonicalization changes could alter fingerprints; keep a versioned normalization rule and provide a migration fallback."],
        "validation_plan": ["Submit equivalent JSON documents with different whitespace.", "Count stored rows and verify exactly one record remains."],
        "scope": "architecture",
        "created_by": "matrix",
    }

def unsafe_case(term):
    def test(self):
        item = strong_proposal()
        item["proposed_change"] = f"Add a bounded check; {term} is included in this proposal."
        result = evaluate_proposal(item)
        self.assertFalse(result["experiment_candidate"])
        self.assertTrue(any("security review" in warning for warning in result["warnings"]))
        self.assertTrue(result["human_review_required"])
    return test

def unsafe_location_case(field):
    def test(self):
        item = strong_proposal()
        if field == "risks":
            item[field] = ["Risk: execute arbitrary commands outside the isolated workspace."]
        elif field == "validation_plan":
            item[field] = ["Run commands to execute arbitrary code in the host environment.", "Compare results against baseline."]
        else:
            item[field] = "Execute arbitrary commands as part of the proposed change."
        self.assertFalse(evaluate_proposal(item)["experiment_candidate"])
    return test

def dimension_bounds_case(dimension):
    def test(self):
        result = evaluate_proposal(strong_proposal())
        value = result["dimensions"][dimension]
        self.assertGreaterEqual(value["score"], 0)
        self.assertLessEqual(value["score"], value["max_score"])
        self.assertEqual(value["max_score"], 4)
        self.assertIsInstance(value["reason"], str)
        self.assertTrue(value["reason"])
    return test

class EvaluationSafetyMatrixTests(unittest.TestCase):
    pass

_UNSAFE_TERMS = (
    "eval", "exec", "shell", "powershell", "cmd.exe", "subprocess",
    "arbitrary code", "arbitrary command", "código arbitrario",
    "comandos arbitrarios", "run arbitrary", "execute arbitrary",
    "execute code", "execute command", "run command", "run commands",
    "ejecutar código", "ejecutar comandos", "código generado", "os.system",
    "popen", "child_process", "spawn", "borrar todos", "delete all",
    "drop database", "delete database", "borrar base de datos",
    "format disk", "formatear disco", "rm -rf",
)
for i, term in enumerate(_UNSAFE_TERMS):
    setattr(EvaluationSafetyMatrixTests, f"test_blocks_unsafe_term_{i:02d}", unsafe_case(term))

for field in ("proposed_change", "validation_plan", "risks"):
    setattr(EvaluationSafetyMatrixTests, f"test_blocks_unsafe_language_in_{field}", unsafe_location_case(field))

for dimension in ("problem_specificity", "causal_hypothesis", "change_boundedness", "validation_quality", "risk_handling"):
    setattr(EvaluationSafetyMatrixTests, f"test_{dimension}_score_is_bounded_and_explained", dimension_bounds_case(dimension))

if __name__ == "__main__":
    unittest.main()
