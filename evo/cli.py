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

    workflow_parser = commands.add_parser(
        "workflow", help="Persistent, human-gated workflow for a proposal (no execution)."
    )
    workflow_commands = workflow_parser.add_subparsers(dest="workflow_command", required=True)
    wf_start = workflow_commands.add_parser("start", help="Open the workflow for a proposal.")
    wf_start.add_argument("proposal_id")
    wf_show = workflow_commands.add_parser("show", help="Show state and verified history.")
    wf_show.add_argument("proposal_id")
    wf_advance = workflow_commands.add_parser("advance", help="Append one gated transition.")
    wf_advance.add_argument("proposal_id")
    wf_advance.add_argument("target")
    wf_advance.add_argument("--actor", required=True, help="Human actor (1-80 characters).")
    wf_advance.add_argument("--rationale", required=True, help="Rationale (1-2000 characters).")
    wf_advance.add_argument("--approve", action="store_true", help="Explicit human approval (only for 'approved').")
    wf_advance.add_argument("--evidence-ref", help="Evidence ledger record_id (only for 'completed').")
    wf_advance.add_argument("--ledger", type=Path, help="Evidence ledger path (default: HOME/evidence.sqlite3).")

    export_parser = commands.add_parser("export", help="Write a verifiable JSON export of decision records.")
    export_parser.add_argument("--out", type=Path, required=True, help="Destination file (must not exist).")
    verify_parser = commands.add_parser("verify-export", help="Verify an export file without touching the database.")
    verify_parser.add_argument("--file", type=Path, required=True)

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


def _handle_workflow(store: Store, args: argparse.Namespace, home: Path) -> int:
    cmd = args.workflow_command
    try:
        if cmd == "start":
            record, created = store.start_workflow(args.proposal_id)
            record["created"] = created
        elif cmd == "show":
            record = store.get_workflow(args.proposal_id)
            if record is None:
                print("Workflow not started for this proposal.", file=sys.stderr)
                return 1
        else:
            ledger_path = args.ledger or home / "evidence.sqlite3"

            def evidence_exists(ref: str) -> bool:
                if not ledger_path.exists():
                    return False
                from .knowledge import EvidenceLedger

                ledger = EvidenceLedger(ledger_path)
                return ledger.verify()["valid"] and any(
                    item["record_id"] == ref for item in ledger.records(1000)
                )

            record = store.advance_workflow(
                args.proposal_id, args.target, actor=args.actor, rationale=args.rationale,
                human_approval=args.approve, evidence_ref=args.evidence_ref,
                evidence_exists=evidence_exists,
            )
    except ValueError as exc:
        print(f"Workflow rejected: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(record, ensure_ascii=False, indent=2))
    print("State recorded only. Nothing was executed, merged, or deployed.", file=sys.stderr)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = Store(args.home / "evo.sqlite3")

    if args.command == "init":
        store.initialize()
        print(f"EVO initialized. Database: {store.path}")
        print("Next: python -m evo doctor")
        return 0

    if args.command == "doctor":
        return _print_doctor(args.home)

    if args.command in {"cycle", "status", "history", "recover", "proposal", "workflow", "export"} and not store.path.exists():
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
        return _handle_workflow(store, args, args.home)

    if args.command == "export":
        from .export import export_store

        if args.out.exists():
            print("Refusing to overwrite an existing file.", file=sys.stderr)
            return 2
        data = export_store(store)
        try:
            with args.out.open("x", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
        except OSError as exc:
            print(f"Export failed: {exc}", file=sys.stderr)
            return 2
        print(f"Exported {sum(data['counts'].values())} rows. SHA-256: {data['sha256']}")
        return 0

    if args.command == "verify-export":
        from .export import verify_export

        try:
            data = json.loads(args.file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(f"Cannot read export: {exc}", file=sys.stderr)
            return 2
        result = verify_export(data)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["valid"] else 1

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
