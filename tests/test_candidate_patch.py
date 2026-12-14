import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from evo.candidate_patch import apply_candidate_patch
from evo.lab import prepare_repository_workspace


class CandidatePatchTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        (self.source / "sample.py").write_text("def value():\n    return 1\n", encoding="utf-8")
        self.home = self.root / "evo-home"
        self.workspace = prepare_repository_workspace(str(self.source), str(self.home))
        self.manifest = Path(self.workspace["manifest_file"])
        self.baseline = Path(self.workspace["workspace"]["baseline"])
        self.candidate = Path(self.workspace["workspace"]["candidate"])
        self.patch_file = self.root / "patch.json"

    def tearDown(self):
        self.temporary.cleanup()

    def write_patch(self, **overrides):
        source = (self.candidate / "sample.py").read_bytes()
        payload = {
            "schema_version": "1.0",
            "path": "sample.py",
            "expected_sha256": hashlib.sha256(source).hexdigest(),
            "old_text": "return 1",
            "new_text": "return 2",
        }
        payload.update(overrides)
        self.patch_file.write_text(json.dumps(payload), encoding="utf-8")

    def test_requires_explicit_human_approval(self):
        self.write_patch()
        with self.assertRaisesRegex(ValueError, "explicit human approval"):
            apply_candidate_patch(str(self.manifest), str(self.patch_file), str(self.home))

    def test_applies_exact_patch_only_to_candidate_and_keeps_backup(self):
        self.write_patch()
        original = (self.source / "sample.py").read_text(encoding="utf-8")
        baseline = (self.baseline / "sample.py").read_text(encoding="utf-8")

        result = apply_candidate_patch(
            str(self.manifest), str(self.patch_file), str(self.home), approved=True
        )

        self.assertEqual(result["status"], "applied_to_candidate")
        self.assertIn("return 2", (self.candidate / "sample.py").read_text(encoding="utf-8"))
        self.assertEqual((self.source / "sample.py").read_text(encoding="utf-8"), original)
        self.assertEqual((self.baseline / "sample.py").read_text(encoding="utf-8"), baseline)
        self.assertEqual(Path(result["backup_file"]).read_text(encoding="utf-8"), baseline)
        self.assertTrue(Path(result["report_file"]).is_file())
        self.assertFalse(result["safety"]["original_source_modified"])

    def test_rejects_stale_file_digest_without_writing(self):
        self.write_patch(expected_sha256="0" * 64)
        before = (self.candidate / "sample.py").read_bytes()
        with self.assertRaisesRegex(ValueError, "precondition failed"):
            apply_candidate_patch(
                str(self.manifest), str(self.patch_file), str(self.home), approved=True
            )
        self.assertEqual((self.candidate / "sample.py").read_bytes(), before)

    def test_rejects_non_unique_old_text(self):
        (self.candidate / "sample.py").write_text("x = 1\nx = 1\n", encoding="utf-8")
        self.write_patch(old_text="x = 1", new_text="x = 2")
        with self.assertRaisesRegex(ValueError, "match exactly once"):
            apply_candidate_patch(
                str(self.manifest), str(self.patch_file), str(self.home), approved=True
            )

    def test_rejects_path_traversal_and_non_python_files(self):
        for path in ("../sample.py", "sample.txt", "/absolute.py"):
            with self.subTest(path=path):
                self.write_patch(path=path)
                with self.assertRaises(ValueError):
                    apply_candidate_patch(
                        str(self.manifest), str(self.patch_file), str(self.home), approved=True
                    )

    def test_cli_requires_approve_and_applies_after_explicit_flag(self):
        from evo.cli import main
        import io
        from contextlib import redirect_stdout, redirect_stderr

        self.write_patch()
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rejected = main([
                "--home", str(self.home), "repo", "apply",
                "--workspace", str(self.manifest), "--patch", str(self.patch_file),
            ])
        self.assertEqual(rejected, 2)
        output = io.StringIO()
        with redirect_stdout(output):
            accepted = main([
                "--home", str(self.home), "repo", "apply",
                "--workspace", str(self.manifest), "--patch", str(self.patch_file), "--approve",
            ])
        self.assertEqual(accepted, 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "applied_to_candidate")


if __name__ == "__main__":
    unittest.main()
