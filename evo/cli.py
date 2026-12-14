"""Command-line interface for EVO."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .db import Store
from .engine import ACTIVE_POLICY_KEY, run_optimization_cycle
from .evaluation import evaluate_proposal
from .experiment_planning import build_experiment_plan
from .ollama import get_ollama_status
from .proposals import MAX_PROPOSAL_BYTES, parse_proposal_json
from .workflow_repository import WorkflowRepository
from .generation import GenerationError, MockProposalGenerator, OllamaProposalGenerator
from .repository_scan import RepositoryScanError, scan_repository


def default_home() -> Path:
    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "EVO"
    return Path.home() / ".local" / "share" / "evo"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evo",
        description="EVO: local, measurable self-improvement experiments.",
    )
    parser.add_argument(
        "--home",
        type=Path,
        default=default_home(),
        help="Data directory (default: platform-specific user data directory).",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="Create the local database and initialize EVO.")
    commands.add_parser("doctor", help="Check Python, storage, and local Ollama availability.")
    commands.add_parser("release-check", help="Run read-only local release contract checks; no database initialization required.")

    repo_parser = commands.add_parser("repo", help="Inspect a source repository without executing or modifying it.")
    repo_commands = repo_parser.add_subparsers(dest="repo_command", required=True)
    scan_parser = repo_commands.add_parser("scan", help="Produce deterministic, line-level Python repository evidence.")
    scan_parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root to inspect (default: current directory).")
    opportunities_parser = repo_commands.add_parser("opportunities", help="Rank actionable, evidence-linked repository review opportunities.")
    opportunities_parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root to inspect.")
    opportunities_parser.add_argument("--limit", type=int, default=20, help="Maximum opportunities to return (1-100).")
    prepare_parser = repo_commands.add_parser(
        "prepare", help="Create verified baseline and editable candidate snapshots."
    )
    prepare_parser.add_argument("--root", type=Path, default=Path.cwd())

    compare_parser = repo_commands.add_parser(
        "compare", help="Compare static evidence between baseline and candidate snapshots."
    )
    compare_parser.add_argument("--baseline", type=Path, required=True)
    compare_parser.add_argument("--candidate", type=Path, required=True)

    apply_parser = repo_commands.add_parser(
        "apply", help="Apply one exact, human-approved patch to a candidate workspace only."
    )
    apply_parser.add_argument("--workspace", type=Path, required=True, help="Manifest returned by repo prepare.")
    apply_parser.add_argument("--patch", type=Path, required=True, help="Strict JSON replacement patch.")
    apply_parser.add_argument("--approve", action="store_true", help="Explicitly approve this candidate-only edit.")

    draft_parser = repo_commands.add_parser(
        "draft-patch", help="Draft one evidence-bound candidate patch with local Ollama; does not apply it."
    )
    draft_parser.add_argument("--workspace", type=Path, required=True, help="Manifest returned by repo prepare.")
    draft_parser.add_argument("--path", required=True, help="Candidate-relative Python file path.")
    draft_parser.add_argument("--line", type=int, required=True, help="Verified evidence line in the candidate file.")
    draft_parser.add_argument("--problem", required=True, help="Bounded change to investigate.")
    draft_parser.add_argument("--model", default="qwen2.5:1.5b", help="Local Ollama model tag.")
    draft_parser.add_argument("--timeout", type=float, default=90.0, help="Ollama timeout in seconds (1-120).")

    auto_draft_parser = repo_commands.add_parser(
        "draft-opportunity", help="Select the top verified candidate opportunity and draft a patch with local Ollama."
    )
    auto_draft_parser.add_argument("--workspace", type=Path, required=True, help="Manifest returned by repo prepare.")
    auto_draft_parser.add_argument("--model", default="qwen2.5:1.5b", help="Local Ollama model tag.")
    auto_draft_parser.add_argument("--timeout", type=float, default=90.0, help="Ollama timeout in seconds (1-120).")

    validate_parser = repo_commands.add_parser(
        "validate", help="Run candidate unittest discovery after explicit approval; not an OS sandbox."
    )
    validate_parser.add_argument("--workspace", type=Path, required=True, help="Manifest returned by repo prepare.")
    validate_parser.add_argument("--approve-execution", action="store_true", help="Explicitly authorize executing candidate tests.")
    validate_parser.add_argument("--timeout", type=float, default=60.0, help="Wall-time limit in seconds (1-120).")

    validate_pair_parser = repo_commands.add_parser(
        "validate-pair", help="Run the same approved unittest protocol against baseline and candidate."
    )
    validate_pair_parser.add_argument("--workspace", type=Path, required=True, help="Manifest returned by repo prepare.")
    validate_pair_parser.add_argument("--approve-execution", action="store_true", help="Explicitly authorize executing both test suites.")
    validate_pair_parser.add_argument("--timeout", type=float, default=60.0, help="Wall-time limit per snapshot (1-120 seconds).")

    experiment_parser = repo_commands.add_parser(
        "experiment", help="Apply a reviewed patch to candidate, then compare static signals and paired tests."
    )
    experiment_parser.add_argument("--workspace", type=Path, required=True, help="Manifest returned by repo prepare.")
    experiment_parser.add_argument("--patch", type=Path, required=True, help="Reviewed patch JSON from draft-patch or draft-opportunity.")
    experiment_parser.add_argument("--approve-patch", action="store_true", help="Explicitly approve applying this patch to candidate.")
    experiment_parser.add_argument("--approve-execution", action="store_true", help="Explicitly approve running baseline and candidate tests.")
    experiment_parser.add_argument("--timeout", type=float, default=60.0, help="Wall-time limit per snapshot (1-120 seconds).")



    cycle_parser = commands.add_parser("cycle", help="Run one or more bounded optimization cycles.")
    cycle_parser.add_argument("--count", type=int, default=1, help="Number of cycles (1-1000).")

    commands.add_parser("status", help="Show stored cycle and experiment statistics.")

    history_parser = commands.add_parser("history", help="Show recent experiment history.")
    history_parser.add_argument("--limit", type=int, default=10, help="Number of rows (1-100).")

    proposal_parser = commands.add_parser(
        "proposal", help="Receive, inspect, and list structured improvement proposals."
    )
    proposal_commands = proposal_parser.add_subparsers(dest="proposal_command", required=True)
    add_parser = proposal_commands.add_parser("add", help="Validate and store a JSON proposal.")
    add_parser.add_argument("--file", type=Path, required=True, help="UTF-8 JSON proposal file.")
    list_parser = proposal_commands.add_parser("list", help="List recent proposals.")
    list_parser.add_argument("--limit", type=int, default=10, help="Number of proposals (1-100).")
    show_parser = proposal_commands.add_parser("show", help="Show one proposal by ID.")
    show_parser.add_argument("proposal_id", help="Proposal UUID.")
    evaluate_parser = proposal_commands.add_parser(
        "evaluate", help="Run the read-only deterministic review rubric for one proposal."
    )
    evaluate_parser.add_argument("proposal_id", help="Proposal UUID.")
    review_parser = proposal_commands.add_parser(
        "review", help="Evaluate and persist an immutable review snapshot."
    )
    review_parser.add_argument("proposal_id", help="Proposal UUID.")
    reviews_parser = proposal_commands.add_parser(
        "reviews", help="List persisted review snapshots for one proposal."
    )
    reviews_parser.add_argument("proposal_id", help="Proposal UUID.")
    decide_parser = proposal_commands.add_parser(
        "decide", help="Append a human decision tied to the latest review."
    )
    decide_parser.add_argument("proposal_id", help="Proposal UUID.")
    decide_parser.add_argument("decision", choices=("accept", "reject", "revise"))
    decide_parser.add_argument("--actor", required=True, help="Human reviewer (1-80 characters).")
    decide_parser.add_argument("--rationale", required=True, help="Decision rationale (1-2000 characters).")
    decisions_parser = proposal_commands.add_parser(
        "decisions", help="List the immutable human decision history."
    )
    decisions_parser.add_argument("proposal_id", help="Proposal UUID.")
    plan_parser = proposal_commands.add_parser(
        "plan", help="Create a non-executable experiment plan draft after human acceptance."
    )
    plan_parser.add_argument("proposal_id", help="Proposal UUID.")
    plans_parser = proposal_commands.add_parser(
        "plans", help="List immutable experiment plan drafts for one proposal."
    )
    plans_parser.add_argument("proposal_id", help="Proposal UUID.")
    generate_parser = proposal_commands.add_parser(
        "generate", help="Generate an inert proposal draft (never stores or approves it)."
    )
    generate_parser.add_argument("--problem", required=True, help="Observed problem to investigate.")
    generate_parser.add_argument("--provider", choices=("mock", "ollama"), default="mock")
    generate_parser.add_argument("--model", help="Local Ollama model name (required for --provider ollama).")
    generate_parser.add_argument("--timeout", type=float, default=90.0, help="Ollama timeout in seconds (1-120).")

    workflow_parser = commands.add_parser(
        "workflow", help="Persist, resume, verify, and transfer proposal research workflows."
    )
    workflow_commands = workflow_parser.add_subparsers(dest="workflow_command", required=True)
    workflow_start = workflow_commands.add_parser("start", help="Start or resume the workflow for the latest accepted plan.")
    workflow_start.add_argument("proposal_id")
    workflow_list = workflow_commands.add_parser("list", help="List persistent workflows.")
    workflow_list.add_argument("--limit", type=int, default=50)
    workflow_show = workflow_commands.add_parser("show", help="Show one workflow and its event history.")
    workflow_show.add_argument("workflow_id")
    workflow_transition = workflow_commands.add_parser("transition", help="Append a governed workflow transition.")
    workflow_transition.add_argument("workflow_id")
    workflow_transition.add_argument("target", choices=("planned", "approved", "completed", "blocked"))
    workflow_transition.add_argument("--actor", required=True)
    workflow_transition.add_argument("--rationale", required=True)
    workflow_transition.add_argument("--human-approval", action="store_true")
    workflow_transition.add_argument("--evidence-ref")
    workflow_verify = workflow_commands.add_parser("verify", help="Verify the workflow event hash chain.")
    workflow_verify.add_argument("workflow_id")
    workflow_export = workflow_commands.add_parser("export", help="Export a verified workflow as JSON.")
    workflow_export.add_argument("workflow_id")
    workflow_export.add_argument("--file", type=Path, required=True)
    workflow_import = workflow_commands.add_parser("import", help="Import a verified workflow whose source records exist locally.")
    workflow_import.add_argument("--file", type=Path, required=True)

    research_parser = commands.add_parser(
        "research", help="Run bounded repository research and retain an auditable memory."
    )
    research_commands = research_parser.add_subparsers(dest="research_command", required=True)
    def add_research_options(command):
        command.add_argument("--root", type=Path, default=Path.cwd())
        command.add_argument("--provider", choices=("mock", "ollama"), default="ollama")
        command.add_argument("--model", default="qwen2.5:1.5b")
        command.add_argument("--max-findings", type=int, default=8)
        command.add_argument("--problem", default="Identify one high-value, measurable improvement supported by this repository evidence.")
    research_run = research_commands.add_parser("run", help="Scan, verify evidence, and draft one proposal.")
    add_research_options(research_run)
    research_loop = research_commands.add_parser("loop", help="Repeat bounded scans without editing source code.")
    add_research_options(research_loop)
    research_loop.add_argument("--cycles", type=int, default=3)
    research_loop.add_argument("--interval", type=int, default=60)
    research_history_parser = research_commands.add_parser("history", help="Show the append-only research and decision history.")
    research_history_parser.add_argument("--limit", type=int, default=20)
    research_decide = research_commands.add_parser("decide", help="Record a human decision about a research draft.")
    research_decide.add_argument("run_id")
    research_decide.add_argument("decision", choices=("accept", "reject", "revise"))
    research_decide.add_argument("--actor", required=True)
    research_decide.add_argument("--rationale", required=True)

    commands.add_parser(
        "recover",
        help="Mark orphaned running cycles as interrupted (only when no cycle is active).",
    )
    return parser


def _print_doctor(home: Path) -> int:
    print(f"EVO {__version__}")
    print(f"Python: {sys.version.split()[0]}")
    print(f"Platform: {platform.platform()}")
    print(f"CPU threads visible: {os.cpu_count() or 'unknown'}")
    print(f"Data directory: {home}")
    home.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(home)
    print(f"Disk free: {usage.free / (1024 ** 3):.1f} GiB")

    executable = shutil.which("ollama")
    status = get_ollama_status()
    print(f"Ollama command: {executable or 'not found in PATH'}")
    if status["available"]:
        names = ", ".join(status["models"]) if status["models"] else "none downloaded"
        print(f"Ollama server: available ({names})")
    else:
        print(f"Ollama server: not reachable ({status['error']})")
    return 0


def _print_status(store: Store) -> int:
    stats = store.status()
    policy = store.get_setting(ACTIVE_POLICY_KEY, None)
    print("EVO STATUS")
    print(f"Cycles: {stats['cycles']}")
    print(f"Accepted improvements: {stats['accepted_cycles']}")
    print(f"Failed cycles: {stats['failed_cycles']}")
    print(f"Interrupted cycles: {stats['interrupted_cycles']}")
    print(f"Experiments: {stats['experiments']}")
    print(f"Proposals received: {stats['proposals']}")
    print(f"Proposal reviews: {stats['proposal_reviews']}")
    print(f"Human decisions: {stats['proposal_decisions']}")
    print(f"Experiment plan drafts: {stats['experiment_plans']}")
    print(f"Events: {stats['events']}")
    print(f"Active retry policy: {policy or 'default (not optimized yet)'}")
    return 0


def _print_history(store: Store, limit: int) -> int:
    if not 1 <= limit <= 100:
        print("Error: --limit must be between 1 and 100.", file=sys.stderr)
        return 2
    rows = store.recent_experiments(limit)
    if not rows:
        print("No experiments recorded yet. Run: python -m evo cycle")
        return 0
    for row in rows:
        print(
            f"Experiment #{row['id']} | cycle #{row['cycle_id']} | "
            f"{row['name']} | {'ACCEPTED' if row['accepted'] else 'REJECTED'}"
        )
        print(f"  Created: {row['created_at']}")
        print(f"  Baseline: {row['baseline_json']}")
        print(f"  Candidate: {row['candidate_json']}")
        print(f"  Metrics: {row['metrics_json']}")
    return 0


def _handle_generation(args: argparse.Namespace) -> int:
    try:
        if args.provider == "mock":
            if args.model:
                raise ValueError("--model is only valid with --provider ollama")
            generator = MockProposalGenerator()
        else:
            if not args.model:
                raise ValueError("--model is required with --provider ollama")
            generator = OllamaProposalGenerator(args.model, timeout_seconds=args.timeout)
        proposal = generator.generate(args.problem)
    except (OSError, TypeError, ValueError, GenerationError) as exc:
        print(f"Generation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(proposal.to_payload(), ensure_ascii=False, indent=2))
    print("Draft only: not stored, approved, or executed.", file=sys.stderr)
    return 0


def _handle_proposal(store: Store, args: argparse.Namespace) -> int:
    if args.proposal_command == "add":
        try:
            if args.file.stat().st_size > MAX_PROPOSAL_BYTES:
                raise ValueError("proposal exceeds the 64 KiB size limit")
            raw = args.file.read_bytes()
            proposal = parse_proposal_json(raw)
            record, created = store.save_proposal(proposal)
        except (OSError, ValueError) as exc:
            print(f"Proposal rejected: {exc}", file=sys.stderr)
            return 2
        state = "stored" if created else "already exists (duplicate fingerprint)"
        print(f"Proposal {state}: {record['proposal_id']}")
        print(f"Title: {record['title']}")
        print(f"Status: {record['status']}")
        print("No code was executed and no configuration was changed.")
        return 0

    if args.proposal_command == "list":
        if not 1 <= args.limit <= 100:
            print("Error: --limit must be between 1 and 100.", file=sys.stderr)
            return 2
        rows = store.recent_proposals(args.limit)
        if not rows:
            print("No proposals received yet.")
            return 0
        for row in rows:
            print(
                f"{row['proposal_id']} | {row['status'].upper()} | "
                f"{row['scope']} | {row['title']} | {row['created_at']}"
            )
        return 0

    if args.proposal_command == "evaluate":
        record = store.get_proposal(args.proposal_id)
        if record is None:
            print("Proposal not found.", file=sys.stderr)
            return 1
        result = evaluate_proposal(record["payload"])
        result["proposal_id"] = record["proposal_id"]
        result["title"] = record["title"]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.proposal_command == "review":
        record = store.get_proposal(args.proposal_id)
        if record is None:
            print("Proposal not found.", file=sys.stderr)
            return 1
        result = evaluate_proposal(record["payload"])
        result["proposal_id"] = record["proposal_id"]
        result["title"] = record["title"]
        try:
            review, created = store.record_proposal_review(args.proposal_id, result)
        except ValueError as exc:
            print(f"Review rejected: {exc}", file=sys.stderr)
            return 2
        review["created"] = created
        print(json.dumps(review, ensure_ascii=False, indent=2))
        return 0

    if args.proposal_command == "reviews":
        if store.get_proposal(args.proposal_id) is None:
            print("Proposal not found.", file=sys.stderr)
            return 1
        print(json.dumps(store.proposal_reviews(args.proposal_id), ensure_ascii=False, indent=2))
        return 0

    if args.proposal_command == "decide":
        try:
            decision = store.record_proposal_decision(
                args.proposal_id,
                decision=args.decision,
                actor=args.actor,
                rationale=args.rationale,
            )
        except ValueError as exc:
            print(f"Decision rejected: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(decision, ensure_ascii=False, indent=2))
        print("Human decision recorded. Proposal status and experiment settings were not changed.")
        return 0

    if args.proposal_command == "decisions":
        if store.get_proposal(args.proposal_id) is None:
            print("Proposal not found.", file=sys.stderr)
            return 1
        print(json.dumps(store.proposal_decisions(args.proposal_id), ensure_ascii=False, indent=2))
        return 0

    if args.proposal_command == "plan":
        record = store.get_proposal(args.proposal_id)
        if record is None:
            print("Proposal not found.", file=sys.stderr)
            return 1
        reviews = store.proposal_reviews(args.proposal_id)
        decisions = store.proposal_decisions(args.proposal_id)
        if not reviews:
            print("Proposal must be reviewed before planning.", file=sys.stderr)
            return 2
        if not decisions or decisions[0]["decision"] != "accept":
            print("The latest human decision must be accept before planning.", file=sys.stderr)
            return 2
        try:
            plan = build_experiment_plan(
                args.proposal_id, record["fingerprint"], record["payload"],
                reviews[0], decisions[0],
            )
            saved, created = store.create_experiment_plan(args.proposal_id, plan)
        except ValueError as exc:
            print(f"Plan rejected: {exc}", file=sys.stderr)
            return 2
        saved["created"] = created
        print(json.dumps(saved, ensure_ascii=False, indent=2))
        print("Draft only: no workspace was created and no code or command was executed.", file=sys.stderr)
        return 0

    if args.proposal_command == "plans":
        if store.get_proposal(args.proposal_id) is None:
            print("Proposal not found.", file=sys.stderr)
            return 1
        print(json.dumps(store.experiment_plans(args.proposal_id), ensure_ascii=False, indent=2))
        return 0

    if args.proposal_command == "show":
        record = store.get_proposal(args.proposal_id)
        if record is None:
            print("Proposal not found.", file=sys.stderr)
            return 1
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0

    return 2


def _handle_workflow(store: Store, args: argparse.Namespace) -> int:
    repository = WorkflowRepository(store.path)
    try:
        if args.workflow_command == "start":
            record, created = repository.start(args.proposal_id)
            print(json.dumps({"created": created, "workflow": record}, ensure_ascii=False, indent=2))
            return 0
        if args.workflow_command == "list":
            print(json.dumps(repository.list(args.limit), ensure_ascii=False, indent=2))
            return 0
        if args.workflow_command == "show":
            print(json.dumps(repository.get(args.workflow_id), ensure_ascii=False, indent=2))
            return 0
        if args.workflow_command == "transition":
            record = repository.transition(
                args.workflow_id, args.target, actor=args.actor, rationale=args.rationale,
                human_approval=args.human_approval, evidence_ref=args.evidence_ref,
            )
            print(json.dumps(record, ensure_ascii=False, indent=2))
            return 0
        if args.workflow_command == "verify":
            record = repository.get(args.workflow_id)
            print(json.dumps({
                "workflow_id": args.workflow_id,
                "valid": record["history_valid"],
                "state": record["state"],
                "events_checked": len(record["events"]),
            }, ensure_ascii=False, indent=2))
            return 0 if record["history_valid"] else 1
        if args.workflow_command == "export":
            payload = repository.export(args.workflow_id)
            args.file.parent.mkdir(parents=True, exist_ok=True)
            args.file.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"Verified workflow exported: {args.file}")
            return 0
        if args.workflow_command == "import":
            if args.file.stat().st_size > 1_000_000:
                raise ValueError("workflow export exceeds the 1 MB limit")
            payload = json.loads(args.file.read_text(encoding="utf-8"))
            record, created = repository.import_record(payload)
            print(json.dumps({"created": created, "workflow": record}, ensure_ascii=False, indent=2))
            return 0
    except (OSError, json.JSONDecodeError, ValueError, RuntimeError) as exc:
        print(f"Workflow operation rejected: {exc}", file=sys.stderr)
        return 2
    return 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "repo" and args.repo_command == "prepare":
        from .lab import prepare_repository_workspace
        try:
            result = prepare_repository_workspace(str(args.root), str(args.home))
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Workspace preparation failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "repo" and args.repo_command == "draft-patch":
        from .patch_generation import draft_candidate_patch
        try:
            result = draft_candidate_patch(
                str(args.workspace), args.path, args.line, args.problem,
                str(args.home), model=args.model, timeout_seconds=args.timeout,
            )
        except (OSError, ValueError, GenerationError, RuntimeError) as exc:
            print(f"Candidate patch drafting failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "repo" and args.repo_command == "experiment":
        from .experiment import run_candidate_experiment
        try:
            result = run_candidate_experiment(
                str(args.workspace), str(args.patch), str(args.home),
                approve_patch=args.approve_patch,
                approve_execution=args.approve_execution,
                timeout_seconds=args.timeout,
            )
        except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
            print(f"Candidate experiment rejected: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["assessment"] in {"both_passed", "candidate_only_passes"} else 1

    if args.command == "repo" and args.repo_command == "validate-pair":
        from .candidate_validation import validate_workspace_pair
        try:
            result = validate_workspace_pair(
                str(args.workspace), str(args.home),
                approved=args.approve_execution, timeout_seconds=args.timeout,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Paired candidate validation rejected: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["assessment"] in {"both_passed", "candidate_only_passes"} else 1

    if args.command == "repo" and args.repo_command == "validate":
        from .candidate_validation import validate_candidate_tests
        try:
            result = validate_candidate_tests(
                str(args.workspace), str(args.home),
                approved=args.approve_execution, timeout_seconds=args.timeout,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Candidate validation rejected: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["status"] == "passed" else 1

    if args.command == "repo" and args.repo_command == "draft-opportunity":
        from .patch_generation import draft_best_opportunity_patch
        try:
            result = draft_best_opportunity_patch(
                str(args.workspace), str(args.home),
                model=args.model, timeout_seconds=args.timeout,
            )
        except (OSError, ValueError, GenerationError, RepositoryScanError, RuntimeError) as exc:
            print(f"Opportunity patch drafting failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "repo" and args.repo_command == "apply":
        from .candidate_patch import apply_candidate_patch
        try:
            result = apply_candidate_patch(
                str(args.workspace), str(args.patch), str(args.home),
                approved=args.approve,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Candidate patch rejected: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "repo" and args.repo_command == "compare":
        from .lab import compare_repository_snapshots
        try:
            result = compare_repository_snapshots(
                str(args.baseline), str(args.candidate), str(args.home)
            )
        except (OSError, ValueError, RepositoryScanError, RuntimeError) as exc:
            print(f"Repository comparison failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "repo" and args.repo_command == "opportunities":
        try:
            from .opportunities import scan_and_prioritize
            result = scan_and_prioritize(args.root, limit=args.limit)
        except (OSError, ValueError, RepositoryScanError) as exc:
            print(f"Repository prioritization failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    if args.command == "repo" and args.repo_command == "scan":
        try:
            report = scan_repository(args.root)
        except (OSError, RepositoryScanError) as exc:
            print(f"Repository scan failed: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if args.command == "research":
        from .research import (
            record_decision, research_history, run_research_cycle, run_research_loop,
        )
        try:
            if args.research_command == "run":
                result = run_research_cycle(
                    args.root, args.home, provider=args.provider, model=args.model,
                    max_findings=args.max_findings, problem=args.problem,
                )
            elif args.research_command == "loop":
                result = run_research_loop(
                    args.root, args.home, cycles=args.cycles,
                    interval_seconds=args.interval, provider=args.provider,
                    model=args.model, max_findings=args.max_findings,
                    problem=args.problem,
                )
            elif args.research_command == "history":
                result = research_history(args.home, args.limit)
            else:
                result = record_decision(
                    args.home, args.run_id, args.decision, args.actor, args.rationale,
                )
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        except (OSError, ValueError, GenerationError, RuntimeError) as exc:
            print(f"Research operation failed: {exc}", file=sys.stderr)
            return 2

    store = Store(args.home / "evo.sqlite3")

    if args.command == "proposal" and args.proposal_command == "generate":
        return _handle_generation(args)

    if args.command == "init":
        store.initialize()
        print(f"EVO initialized. Database: {store.path}")
        print("Next: python -m evo doctor")
        return 0

    if args.command == "doctor":
        return _print_doctor(args.home)

    if args.command == "release-check":
        from .release import run_release_check
        result = run_release_check()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["ready"] else 1

    if args.command in {"cycle", "status", "history", "recover", "proposal", "workflow"} and not store.path.exists():
        print("EVO is not initialized. Run: python -m evo init", file=sys.stderr)
        return 2

    if args.command == "cycle":
        if not 1 <= args.count <= 1000:
            print("Error: --count must be between 1 and 1000.", file=sys.stderr)
            return 2
        for _ in range(args.count):
            result = run_optimization_cycle(store)
            state = "IMPROVED" if result["accepted"] else "NO CHANGE"
            print(
                f"Cycle #{result['cycle_id']}: {state} | "
                f"train {result['baseline_metrics']['score']:.4f} -> "
                f"{result['candidate_metrics']['score']:.4f} | "
                f"holdout {result['validation_baseline_metrics']['score']:.4f} -> "
                f"{result['validation_candidate_metrics']['score']:.4f} | "
                f"{result['evaluated_candidates']} candidates"
            )
            print(f"  {result['summary']}")
        return 0

    if args.command == "status":
        return _print_status(store)

    if args.command == "history":
        return _print_history(store, args.limit)

    if args.command == "proposal":
        return _handle_proposal(store, args)

    if args.command == "workflow":
        return _handle_workflow(store, args)

    if args.command == "recover":
        print(
            "Warning: run this only after confirming that no EVO cycle is active.",
            file=sys.stderr,
        )
        recovered = store.recover_interrupted_cycles()
        print(f"Recovered cycles: {recovered}")
        return 0

    parser.error("Unknown command.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
