import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from evo.research import (
    ResearchIntegrityError,
    ResearchMemory,
    record_decision,
    research_history,
    run_research_cycle,
)


class ResearchCycleTests(unittest.TestCase):
    def test_cycle_verifies_evidence_persists_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            repo = base / "repo"
            home = base / "evo-home"
            repo.mkdir()
            (repo / "sample.py").write_text(
                "# TODO: measure repeated parsing\n"
                "def parse(value):\n"
                "    try:\n"
                "        return value.strip()\n"
                "    except Exception:\n"
                "        return value\n",
                encoding="utf-8",
            )
            first = run_research_cycle(repo, home, provider="mock")
            self.assertEqual(first["status"], "draft")
            self.assertGreaterEqual(first["verified_findings"], 1)
            self.assertTrue(first["evidence_refs"])
            self.assertIn(first["evidence_refs"][0], first["proposal"]["problem"])
            second = run_research_cycle(repo, home, provider="mock")
            self.assertEqual(second["status"], "unchanged")
            self.assertEqual(second["run_id"], first["run_id"])
            self.assertEqual(len(research_history(home)), 1)

    def test_human_decisions_are_append_only_and_chain_verified(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            (repo / "sample.py").write_text("# TODO: review\n", encoding="utf-8")
            result = run_research_cycle(repo, root / "home", provider="mock")
            decision = record_decision(
                root / "home", result["run_id"], "reject", "reviewer", "Evidence is too weak."
            )
            self.assertEqual(decision["decision"], "reject")
            events = ResearchMemory(root / "home").events()
            self.assertEqual([item["type"] for item in events], ["research", "decision"])

    def test_corrupted_ledger_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            memory = ResearchMemory(home)
            memory.append({"type": "research", "run_id": "one"})
            path = memory.path
            row = json.loads(path.read_text(encoding="utf-8"))
            row["event"]["run_id"] = "tampered"
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaises(ResearchIntegrityError):
                memory.events()

    def test_memory_write_respects_byte_limit(self):
        with tempfile.TemporaryDirectory() as temporary:
            memory = ResearchMemory(temporary)
            with patch("evo.research.MAX_MEMORY_BYTES", 1):
                with self.assertRaisesRegex(ResearchIntegrityError, "would exceed"):
                    memory.append({"type": "research", "run_id": "too-large"})

    def test_evidence_is_not_reused_after_source_line_changes(self):
        from evo.research import _verified_findings
        from evo.repository_scan import scan_repository

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "sample.py"
            source.write_text("# TODO: original evidence\n", encoding="utf-8")
            report = scan_repository(root)
            source.write_text("# TODO: changed evidence\n", encoding="utf-8")
            self.assertEqual(_verified_findings(root, report, 8), [])

    def test_research_loop_deduplicates_unchanged_repository(self):
        from evo.research import run_research_loop

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            (repo / "sample.py").write_text("# TODO: inspect\n", encoding="utf-8")
            results = run_research_loop(
                repo, root / "home", cycles=2, interval_seconds=0,
                provider="mock", model=None, max_findings=8, problem="Investigate.",
            )
            self.assertEqual([item["status"] for item in results], ["draft", "unchanged"])

    def test_memory_directory_must_be_outside_scanned_repository(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            (repo / "sample.py").write_text("# TODO: inspect\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "outside the scanned repository"):
                run_research_cycle(repo, repo / ".evo-memory", provider="mock")

    def test_incomplete_scan_does_not_generate_proposal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            (repo / "sample.py").write_text("# TODO: inspect\n", encoding="utf-8")
            (repo / "oversized.py").write_bytes(b"x" * 1_000_001)
            result = run_research_cycle(repo, root / "home", provider="mock")
            self.assertEqual(result["status"], "partial-scan")
            self.assertFalse(result["scan_complete"])
            self.assertIsNone(result["proposal"])

    def test_new_skipped_file_invalidates_a_previously_complete_scan(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            (repo / "sample.py").write_text("# TODO: inspect\n", encoding="utf-8")
            home = root / "home"
            first = run_research_cycle(repo, home, provider="mock")
            self.assertEqual(first["status"], "draft")
            (repo / "oversized.py").write_bytes(b"x" * 1_000_001)
            second = run_research_cycle(repo, home, provider="mock")
            self.assertEqual(second["status"], "partial-scan")
            self.assertIsNone(second["proposal"])

    def test_decision_requires_existing_research_run(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "run not found"):
                record_decision(temporary, "missing", "accept", "reviewer", "Looks good.")


    def test_opportunities_only_include_verified_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            (repo / "sample.py").write_text(
                "# TODO: verified item\\n# FIXME: unverified item\\n",
                encoding="utf-8",
            )
            verified = [{
                "ref": "sample.py:1",
                "rule_id": "maintenance-marker",
                "severity": "info",
                "message": "verified marker",
                "evidence": "# TODO: verified item",
                "evidence_sha256": "test-digest",
            }]
            with patch("evo.research._verified_findings", return_value=verified):
                result = run_research_cycle(repo, root / "home", provider="mock")
            opportunity_refs = {item["evidence_ref"] for item in result["opportunities"]}
            self.assertEqual(opportunity_refs, {"sample.py:1"})
            self.assertTrue(opportunity_refs.issubset(set(result["evidence_refs"])))

if __name__ == "__main__":
    unittest.main()
