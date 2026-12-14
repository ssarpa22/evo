from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evo.patch_generation import draft_candidate_patch
from evo.generation import GenerationError


class _Response:
    def __init__(self, payload: bytes):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit=-1):
        return self.payload[:limit]


class _Opener:
    def __init__(self, payload: bytes):
        self.payload = payload

    def open(self, request, timeout):
        return _Response(self.payload)


class CandidatePatchDraftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.workspace = self.root / "workspace"
        self.baseline = self.workspace / "baseline"
        self.candidate = self.workspace / "candidate"
        self.home = self.root / "evo-home"
        for directory in (self.source, self.baseline, self.candidate):
            directory.mkdir(parents=True)
        self.source_file = self.source / "sample.py"
        self.candidate_file = self.candidate / "sample.py"
        original = "def value():\n    return 1\n"
        self.source_file.write_text(original, encoding="utf-8")
        self.candidate_file.write_text(original, encoding="utf-8")
        (self.baseline / "sample.py").write_text(original, encoding="utf-8")
        self.manifest = self.root / "workspace.json"
        self.manifest.write_text(json.dumps({
            "schema_version": "1.0",
            "run_id": "test-run",
            "source": {"path": str(self.source)},
            "workspace": {"baseline": str(self.baseline), "candidate": str(self.candidate)},
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def _model_response(self, old_text="    return 1", new_text="    return 2"):
        raw = self.candidate_file.read_bytes()
        patch_doc = {
            "schema_version": "1.0",
            "path": "sample.py",
            "expected_sha256": hashlib.sha256(raw).hexdigest(),
            "old_text": old_text,
            "new_text": new_text,
        }
        envelope = {"response": json.dumps(patch_doc)}
        return json.dumps(envelope).encode("utf-8")

    def test_creates_inert_patch_draft_without_mutating_any_snapshot(self):
        response = self._model_response()
        with patch("evo.patch_generation.build_opener", return_value=_Opener(response)):
            result = draft_candidate_patch(
                str(self.manifest), "sample.py", 2, "Correct the return value",
                str(self.home), model="qwen2.5:1.5b",
            )
        self.assertEqual(result["status"], "draft")
        self.assertFalse(result["safety"]["patch_applied"])
        self.assertTrue(Path(result["patch_file"]).is_file())
        self.assertEqual(self.source_file.read_text(encoding="utf-8"), "def value():\n    return 1\n")
        self.assertEqual(self.baseline.joinpath("sample.py").read_text(encoding="utf-8"), "def value():\n    return 1\n")
        self.assertEqual(self.candidate_file.read_text(encoding="utf-8"), "def value():\n    return 1\n")

    def test_rejects_model_patch_with_stale_digest(self):
        response = json.loads(self._model_response())
        generated = json.loads(response["response"])
        generated["expected_sha256"] = "0" * 64
        response["response"] = json.dumps(generated)
        with patch("evo.patch_generation.build_opener", return_value=_Opener(json.dumps(response).encode())):
            with self.assertRaises(GenerationError):
                draft_candidate_patch(
                    str(self.manifest), "sample.py", 2, "Correct the return value",
                    str(self.home), model="qwen2.5:1.5b",
                )

    def test_rejects_patch_that_breaks_python_syntax(self):
        response = self._model_response(new_text="    return (")
        with patch("evo.patch_generation.build_opener", return_value=_Opener(response)):
            with self.assertRaises(GenerationError):
                draft_candidate_patch(
                    str(self.manifest), "sample.py", 2, "Correct the return value",
                    str(self.home), model="qwen2.5:1.5b",
                )

    def test_rejects_path_traversal_before_contacting_model(self):
        with patch("evo.patch_generation.build_opener") as opener:
            with self.assertRaises(ValueError):
                draft_candidate_patch(
                    str(self.manifest), "../sample.py", 2, "Correct the return value",
                    str(self.home), model="qwen2.5:1.5b",
                )
            opener.assert_not_called()


if __name__ == "__main__":
    unittest.main()
