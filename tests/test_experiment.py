from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evo.experiment import run_candidate_experiment


class CandidateExperimentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.baseline = self.root / "baseline"
        self.candidate = self.root / "candidate"
        for path in (self.source, self.baseline, self.candidate):
            path.mkdir()
        self.manifest = self.root / "workspace.json"
        self.manifest.write_text(json.dumps({
            "schema_version": "1.0",
            "source": {"path": str(self.source)},
            "workspace": {"baseline": str(self.baseline), "candidate": str(self.candidate)},
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_requires_both_approvals_before_any_action(self):
        with patch("evo.experiment.apply_candidate_patch") as apply:
            with self.assertRaisesRegex(ValueError, "approve-patch"):
                run_candidate_experiment(str(self.manifest), "patch.json", str(self.root / "home"))
            apply.assert_not_called()

    def test_applies_then_compares_and_validates_and_persists_combined_report(self):
        home = self.root / "home"
        patch_result = {"status": "applied_to_candidate"}
        static_result = {"status": "compared"}
        paired_result = {"assessment": "both_passed"}
        with patch("evo.experiment.apply_candidate_patch", return_value=patch_result) as apply, \
             patch("evo.experiment.compare_repository_snapshots", return_value=static_result) as compare, \
             patch("evo.experiment.validate_workspace_pair", return_value=paired_result) as validate:
            result = run_candidate_experiment(
                str(self.manifest), "patch.json", str(home),
                approve_patch=True, approve_execution=True, timeout_seconds=9,
            )
        apply.assert_called_once()
        compare.assert_called_once_with(str(self.baseline), str(self.candidate), str(home))
        validate.assert_called_once_with(
            str(self.manifest), str(home), approved=True, timeout_seconds=9
        )
        self.assertEqual(result["assessment"], "both_passed")
        self.assertEqual(result["candidate_disposition"], "retained_for_human_review")
        self.assertTrue(Path(result["report_file"]).is_file())
        saved = json.loads(Path(result["report_file"]).read_text(encoding="utf-8"))
        self.assertEqual(saved["patch"], patch_result)

    def test_test_failure_is_reported_without_automatic_rollback(self):
        with patch("evo.experiment.apply_candidate_patch", return_value={"status": "applied"}), \
             patch("evo.experiment.compare_repository_snapshots", return_value={}), \
             patch("evo.experiment.validate_workspace_pair", return_value={"assessment": "candidate_regression"}):
            result = run_candidate_experiment(
                str(self.manifest), "patch.json", str(self.root / "home"),
                approve_patch=True, approve_execution=True,
            )
        self.assertEqual(result["assessment"], "candidate_regression")
        self.assertFalse(result["safety"]["automatic_rollback"])
        self.assertFalse(result["safety"]["original_source_modified"])


if __name__ == "__main__":
    unittest.main()
