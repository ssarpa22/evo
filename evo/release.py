"""Read-only release-readiness checks for EVO 2.3."""
from __future__ import annotations
import sys
import tempfile
from pathlib import Path
from typing import Any

from . import __version__
from .evidence import EvidencePolicy, evaluate_paired_evidence
from .knowledge import EvidenceLedger
from .lab import LabRequest, RunLimits, compare_repository_snapshots, prepare_repository_workspace
from .candidate_patch import apply_candidate_patch
from .workflow import Workflow
from .db import Store
from .proposals import parse_proposal_json
from .workflow_repository import WorkflowRepository
from .measurement import MeasurementManifest, MeasurementRegistry, summarize_measurements
from .worker_runner import run_in_worker
from .generation import MockProposalGenerator
from .repository_scan import scan_repository
from .research import ResearchMemory, record_decision, run_research_cycle
import json
import hashlib


def run_release_check() -> dict[str, Any]:
    """Run lightweight local contract checks, including a bounded fixed-operation probe."""
    checks: list[dict[str, Any]] = []

    def record(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    record("package_version", __version__ == "2.3.0", f"package version: {__version__}")
    record("python_version", sys.version_info >= (3, 12), f"Python {sys.version_info.major}.{sys.version_info.minor}")
    try:
        RunLimits()
        LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {}})
        try:
            LabRequest.from_dict({"operation": "execute_python", "parameters": {}})
        except ValueError:
            denied = True
        else:
            denied = False
        record("allowlisted_runner", denied, "only the fixed built-in operation is accepted")
    except (TypeError, ValueError) as exc:
        record("allowlisted_runner", False, str(exc))
    try:
        policy = EvidencePolicy(minimum_samples=4)
        try:
            evaluate_paired_evidence([10, 10, 10], [9, 9, 9], policy=policy)
        except ValueError:
            enforced = True
        else:
            enforced = False
        record("evidence_policy", enforced, "configured minimum sample count is enforced")
    except (TypeError, ValueError) as exc:
        record("evidence_policy", False, str(exc))
    try:
        flow = Workflow("release-check")
        flow = flow.transition("reviewed", actor="release-check", rationale="contract probe")
        flow = flow.transition("accepted", actor="release-check", rationale="contract probe")
        flow = flow.transition("planned", actor="release-check", rationale="contract probe")
        try:
            flow.transition("approved", actor="release-check", rationale="must reject")
        except ValueError:
            approval_gate = True
        else:
            approval_gate = False
        record("human_approval_gate", approval_gate and flow.verify_history(), "approval cannot be skipped")
    except (TypeError, ValueError) as exc:
        record("human_approval_gate", False, str(exc))
    try:
        with tempfile.TemporaryDirectory(prefix="evo-release-") as directory:
            ledger = EvidenceLedger(Path(directory) / "evidence.sqlite3")
            ledger.append(source="release-check", payload={"probe": "ok"}, tags=["release"])
            verification = ledger.verify()
        record("evidence_ledger", verification["valid"] and verification["records_checked"] == 1,
               "temporary append-only evidence ledger verifies")
    except (OSError, TypeError, ValueError) as exc:
        record("evidence_ledger", False, str(exc))
    try:
        with tempfile.TemporaryDirectory(prefix="evo-workflow-release-") as directory:
            store = Store(Path(directory) / "evo.sqlite3")
            store.initialize()
            proposal = parse_proposal_json(json.dumps({
                "schema_version": "1.0", "title": "release probe",
                "problem": "verify persistent workflows", "hypothesis": "records persist",
                "proposed_change": "run repository contract check", "expected_benefit": "release confidence",
                "risks": ["test-only fixture"], "validation_plan": ["verify stored history"],
                "scope": "tests", "created_by": "release-check",
            }))
            saved, _ = store.save_proposal(proposal)
            review, _ = store.record_proposal_review(
                saved["proposal_id"], {"rubric_version": "release-check", "score": 100}
            )
            decision = store.record_proposal_decision(
                saved["proposal_id"], decision="accept", actor="release-check",
                rationale="Temporary release contract fixture.",
            )
            store.create_experiment_plan(saved["proposal_id"], {
                "proposal_id": saved["proposal_id"], "proposal_fingerprint": saved["fingerprint"],
                "review_id": review["id"], "decision_id": decision["id"],
                "plan_version": "release-check", "status": "draft", "execution_authorized": False,
            })
            repository = WorkflowRepository(store.path)
            workflow, created = repository.start(saved["proposal_id"])
            exported = repository.export(workflow["workflow_id"])
            imported, imported_created = repository.import_record(exported)
            valid = (created and not imported_created and workflow["history_valid"]
                     and imported["workflow_id"] == workflow["workflow_id"])
        record("persistent_workflow", valid, "linked workflow persists and verified export re-import is idempotent")
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        record("persistent_workflow", False, str(exc))
    try:
        with tempfile.TemporaryDirectory(prefix="evo-measurement-release-") as directory:
            registry = MeasurementRegistry(Path(directory) / "measurements.sqlite3")
            registry.initialize()
            manifest = MeasurementManifest(
                name="release probe", metric="latency", unit="ms", direction="lower",
                workload_fingerprint="workload", environment_fingerprint="environment",
                baseline_revision="baseline", candidate_revision="candidate",
                dataset_fingerprint="dataset", repetitions=3, warmups=1, role="holdout",
            )
            registry.register(manifest)
            claim = registry.claim_holdout(manifest.fingerprint, "release-probe")
            summary = summarize_measurements([10, 11, 9], [9, 10, 8], direction="lower", minimum_samples=3)
            record("measurement_integrity", claim["authorized"] and summary["wins"] == 3,
                   "protocol manifest, single-use holdout claim, and paired summary pass")
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        record("measurement_integrity", False, str(exc))
    try:
        request = LabRequest.from_dict({"operation": "retry_policy_benchmark", "parameters": {}})
        worker_result = run_in_worker(request, timeout_seconds=20)
        record("bounded_worker", worker_result["status"] == "completed"
               and worker_result["return_code"] == 0,
               "fixed allowlisted operation completes in a bounded child process")
    except (OSError, TypeError, ValueError, RuntimeError, TimeoutError) as exc:
        record("bounded_worker", False, str(exc))
    try:
        with tempfile.TemporaryDirectory(prefix="evo-repository-scan-release-") as directory:
            probe = Path(directory) / "probe.py"
            probe.write_text("# TODO: release probe\n", encoding="utf-8")
            report = scan_repository(directory)
            valid = (report["inventory"]["python_files_scanned"] == 1
                     and report["finding_count"] == 1
                     and report["findings"][0]["path"] == "probe.py"
                     and report["safety"]["read_only"]
                     and not report["safety"]["executes_repository_code"]
                     and not report["safety"]["writes_repository_files"])
        record("repository_intelligence", valid,
               "bounded read-only scanner emits line-level evidence without executing or writing")
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        record("repository_intelligence", False, str(exc))
    try:
        generated = MockProposalGenerator().generate(
            "A repeated local validation step consumes unnecessary time."
        )
        record("proposal_generation_contract", generated.created_by == "mock:deterministic-v1"
               and bool(generated.fingerprint),
               "offline mock provider returns a validated inert proposal")
    except (TypeError, ValueError, RuntimeError) as exc:
        record("proposal_generation_contract", False, str(exc))
    try:
        with tempfile.TemporaryDirectory(prefix="evo-research-release-") as directory:
            base = Path(directory)
            repository = base / "source"
            home = base / "memory"
            repository.mkdir()
            (repository / "probe.py").write_text("# TODO: verify research memory\n", encoding="utf-8")
            first = run_research_cycle(repository, home, provider="mock")
            second = run_research_cycle(repository, home, provider="mock")
            record_decision(home, first["run_id"], "revise", "release-check",
                            "Require a measurable validation baseline.")
            events = ResearchMemory(home).events()
            valid = (first["status"] == "draft" and second["status"] == "unchanged"
                     and len(events) == 2 and events[1]["type"] == "decision"
                     and first["verified_findings"] == 1)
        record("evidence_research_memory", valid,
               "verified repository evidence, duplicate suppression, and human decision ledger pass")
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        record("evidence_research_memory", False, str(exc))
    try:
        from .opportunities import prioritize_findings
        triage = prioritize_findings({
            "repository_fingerprint": "release-probe",
            "findings": [
                {"rule_id": "maintenance-marker", "severity": "info", "path": "a.py",
                 "line": 1, "message": "marker", "evidence": "# TODO"},
                {"rule_id": "dynamic-execution", "severity": "warning", "path": "b.py",
                 "line": 2, "message": "dynamic execution", "evidence": "eval(value)"},
            ],
        })
        valid = (triage["opportunity_count"] == 2
                 and triage["opportunities"][0]["rule_id"] == "dynamic-execution"
                 and triage["safety"]["read_only"])
        record("actionable_opportunity_triage", valid,
               "deterministic ranking prioritizes higher-risk evidence without execution")
    except (TypeError, ValueError, RuntimeError) as exc:
        record("actionable_opportunity_triage", False, str(exc))

    try:
        with tempfile.TemporaryDirectory(prefix="evo-repository-compare-release-") as directory:
            root = Path(directory)
            baseline = root / "baseline"
            candidate = root / "candidate"
            home = root / "home"
            baseline.mkdir()
            candidate.mkdir()
            (baseline / "probe.py").write_text("def probe(value=[]):\n    return value\n", encoding="utf-8")
            (candidate / "probe.py").write_text("def probe(value=None):\n    return [] if value is None else value\n", encoding="utf-8")
            comparison = compare_repository_snapshots(str(baseline), str(candidate), str(home))
            valid = (comparison["assessment"]["static_candidate_looks_better"]
                     and not comparison["assessment"]["behavioral_improvement_proven"]
                     and not comparison["safety"]["input_repositories_modified"])
        record("isolated_repository_comparison", valid,
               "complete baseline/candidate static comparison persists without executing source")
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        record("isolated_repository_comparison", False, str(exc))


    try:
        with tempfile.TemporaryDirectory(prefix="evo-candidate-patch-release-") as directory:
            root = Path(directory)
            source = root / "source"
            home = root / "home"
            source.mkdir()
            original = "def probe():\\n    return 1\\n"
            (source / "probe.py").write_text(original, encoding="utf-8")
            workspace = prepare_repository_workspace(str(source), str(home))
            candidate_file = Path(workspace["workspace"]["candidate"]) / "probe.py"
            patch_file = root / "patch.json"
            patch_file.write_text(json.dumps({
                "schema_version": "1.0",
                "path": "probe.py",
                "expected_sha256": hashlib.sha256(candidate_file.read_bytes()).hexdigest(),
                "old_text": "return 1",
                "new_text": "return 2",
            }), encoding="utf-8")
            try:
                apply_candidate_patch(
                    workspace["manifest_file"], str(patch_file), str(home), approved=False
                )
            except ValueError:
                approval_required = True
            else:
                approval_required = False
            result = apply_candidate_patch(
                workspace["manifest_file"], str(patch_file), str(home), approved=True
            )
            valid = (
                approval_required
                and result["status"] == "applied_to_candidate"
                and "return 2" in candidate_file.read_text(encoding="utf-8")
                and (Path(workspace["workspace"]["baseline"]) / "probe.py").read_text(encoding="utf-8") == original
                and (source / "probe.py").read_text(encoding="utf-8") == original
                and Path(result["backup_file"]).is_file()
            )
        record("human_approved_candidate_patch", valid,
               "exact SHA-256 guarded edit changes candidate only after explicit approval and keeps backup")
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        record("human_approved_candidate_patch", False, str(exc))

    return {
        "release_version": "2.3.0",
        "ready": all(item["passed"] for item in checks),
        "checks_passed": sum(item["passed"] for item in checks),
        "checks_total": len(checks),
        "checks": checks,
        "scope": "read-only local contract checks; not a security audit or production certification",
    }
