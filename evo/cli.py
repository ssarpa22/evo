"""Command-line interface for EVO."""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .db import Store
from .engine import ACTIVE_POLICY_KEY, run_optimization_cycle
from .ollama import get_ollama_status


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

    if args.command in {"cycle", "status", "history", "recover"} and not store.path.exists():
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
