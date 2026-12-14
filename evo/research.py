"""Evidence-grounded, persistent and bounded repository research cycles.

The research ledger lives outside the scanned repository. It records drafts and
human decisions only; it never edits source files or executes proposal content.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .generation import MockProposalGenerator, OllamaProposalGenerator
from .repository_scan import scan_repository
from .opportunities import prioritize_findings

MAX_CONTEXT_FINDINGS = 8
MAX_CONTEXT_CHARS = 5_000
MAX_MEMORY_BYTES = 5_000_000
MAX_MEMORY_EVENTS = 10_000


class ResearchIntegrityError(ValueError):
    """The append-only research ledger or evidence could not be verified."""


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class ResearchMemory:
    """Small append-only JSONL ledger with a verifiable SHA-256 hash chain."""

    def __init__(self, home: str | Path):
        self.home = Path(home).expanduser()
        self.path = self.home / "research-memory.jsonl"

    def events(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        if self.path.stat().st_size > MAX_MEMORY_BYTES:
            raise ResearchIntegrityError(
                f"research ledger exceeds the {MAX_MEMORY_BYTES}-byte safety limit"
            )
        events: list[dict[str, Any]] = []
        previous = "0" * 64
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            if len(lines) > MAX_MEMORY_EVENTS:
                raise ResearchIntegrityError(
                    f"research ledger exceeds the {MAX_MEMORY_EVENTS}-event safety limit"
                )
            for number, line in enumerate(lines, 1):
                row = json.loads(line)
                if not isinstance(row, dict) or set(row) != {"seq", "prev_hash", "event", "hash"}:
                    raise ResearchIntegrityError(f"invalid ledger record at line {number}")
                expected = _digest(_canonical({
                    "seq": row["seq"], "prev_hash": row["prev_hash"], "event": row["event"]
                }))
                if row["seq"] != number or row["prev_hash"] != previous or row["hash"] != expected:
                    raise ResearchIntegrityError(f"ledger hash chain failed at line {number}")
                if not isinstance(row["event"], dict):
                    raise ResearchIntegrityError(f"invalid ledger event at line {number}")
                events.append(row["event"])
                previous = row["hash"]
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError, KeyError) as exc:
            raise ResearchIntegrityError(f"could not read research ledger: {exc}") from exc
        return events

    def append(self, event: dict[str, Any]) -> None:
        events = self.events()
        if len(events) >= MAX_MEMORY_EVENTS:
            raise ResearchIntegrityError(
                f"research ledger reached the {MAX_MEMORY_EVENTS}-event safety limit"
            )
        previous = "0" * 64
        if self.path.exists() and self.path.stat().st_size:
            lines = self.path.read_text(encoding="utf-8").splitlines()
            if not lines:
                raise ResearchIntegrityError("research ledger contains no valid records")
            last = json.loads(lines[-1])
            previous = last["hash"]
        row = {
            "seq": len(events) + 1,
            "prev_hash": previous,
            "event": event,
        }
        row["hash"] = _digest(_canonical(row))
        encoded = _canonical(row) + "\n"
        current_size = self.path.stat().st_size if self.path.exists() else 0
        if current_size + len(encoded.encode("utf-8")) > MAX_MEMORY_BYTES:
            raise ResearchIntegrityError(
                f"research ledger would exceed the {MAX_MEMORY_BYTES}-byte safety limit"
            )
        self.home.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(encoded)
            handle.flush()

    def prior_research(self) -> list[dict[str, Any]]:
        return [event for event in self.events() if event.get("type") == "research"]

    def prior_decisions(self) -> list[dict[str, Any]]:
        return [event for event in self.events() if event.get("type") == "decision"]


def _verified_findings(root: Path, report: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    verified: list[dict[str, Any]] = []
    priorities = {"error": 0, "warning": 1, "info": 2}
    for finding in sorted(
        report["findings"],
        key=lambda item: (priorities.get(item["severity"], 3), item["path"], item["line"]),
    ):
        relative = Path(finding["path"])
        candidate = (root / relative).resolve()
        try:
            candidate.relative_to(root.resolve())
            lines = candidate.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        line = finding["line"]
        if not isinstance(line, int) or line < 1 or line > len(lines):
            continue
        current_excerpt = lines[line - 1].strip()[:240]
        if current_excerpt != finding["evidence"]:
            continue
        if _digest(current_excerpt) != finding["evidence_sha256"]:
            continue
        verified.append({
            "ref": f"{relative.as_posix()}:{line}",
            "rule_id": finding["rule_id"],
            "severity": finding["severity"],
            "message": finding["message"],
            "evidence": current_excerpt,
            "evidence_sha256": finding["evidence_sha256"],
        })
        if len(verified) >= limit:
            break
    return verified


def _evidence_context(findings: list[dict[str, Any]]) -> tuple[str, tuple[str, ...]]:
    sections = []
    refs = []
    for item in findings:
        refs.append(item["ref"])
        sections.append(
            f'[{item["ref"]}] rule={item["rule_id"]} severity={item["severity"]}\n'
            f'message={item["message"]}\nsource={item["evidence"]}\n'
            f'sha256={item["evidence_sha256"]}'
        )
    context = "\n\n".join(sections)
    if len(context) > MAX_CONTEXT_CHARS:
        context = context[:MAX_CONTEXT_CHARS]
        # Never require a citation whose complete evidence was truncated.
        refs = [ref for ref in refs if f"[{ref}]" in context]
    return context, tuple(refs)


def run_research_cycle(
    root: str | Path,
    home: str | Path,
    *,
    provider: str = "ollama",
    model: str | None = None,
    max_findings: int = MAX_CONTEXT_FINDINGS,
    problem: str = "Identify one high-value, measurable improvement supported by this repository evidence.",
) -> dict[str, Any]:
    if provider not in {"mock", "ollama"}:
        raise ValueError("provider must be mock or ollama")
    if isinstance(max_findings, bool) or not 1 <= max_findings <= MAX_CONTEXT_FINDINGS:
        raise ValueError(f"max_findings must be between 1 and {MAX_CONTEXT_FINDINGS}")
    base = Path(root).expanduser().resolve()
    memory_home = Path(home).expanduser().resolve()
    try:
        memory_home.relative_to(base)
    except ValueError:
        pass
    else:
        raise ValueError("research memory directory must be outside the scanned repository")
    report = scan_repository(base)
    findings = _verified_findings(base, report, max_findings)
    verified_refs = {item["ref"] for item in findings}
    verified_report = dict(report)
    verified_report["findings"] = [
        item for item in report["findings"]
        if (Path(item["path"]).as_posix() + ":" + str(item["line"])) in verified_refs
    ]
    opportunities = prioritize_findings(
        verified_report, limit=max_findings
    )["opportunities"]
    # Re-scan after line verification to detect edits that occurred during the
    # evidence read. Never generate from a mixed repository snapshot.
    confirmation = scan_repository(base)
    if confirmation["repository_fingerprint"] != report["repository_fingerprint"]:
        raise ResearchIntegrityError("repository changed during evidence verification; rerun the cycle")
    memory = ResearchMemory(memory_home)
    previous = memory.prior_research()
    scan_complete = report["inventory"]["files_skipped"] == 0
    reusable_statuses = {"draft", "no-evidence"} if scan_complete else {"partial-scan"}
    prior = next(
        (event for event in reversed(previous)
         if event.get("repository_fingerprint") == report["repository_fingerprint"]
         and event.get("status") in reusable_statuses),
        None,
    )
    if prior is not None:
        prior_status = "unchanged" if prior.get("status") == "draft" else prior.get("status", "unchanged")
        return {
            "status": prior_status,
            "run_id": prior["run_id"],
            "repository_fingerprint": report["repository_fingerprint"],
            "verified_findings": len(findings),
            "proposal": prior.get("proposal"),
            "opportunities": opportunities,
            "message": "This exact repository fingerprint was already researched; no duplicate proposal generated.",
        }

    run_id = str(uuid.uuid4())
    proposal_payload = None
    refs: tuple[str, ...] = ()
    context, refs = _evidence_context(findings)
    if findings and scan_complete:
        prior_decisions = memory.prior_decisions()
        lessons = [
            f'{item.get("decision")}: {item.get("rationale", "")[:180]}'
            for item in prior_decisions[-5:]
        ]
        if lessons:
            context += "\n\nPrior human review lessons (avoid repeating rejected reasoning):\n" + "\n".join(lessons)
            context = context[:MAX_CONTEXT_CHARS]
        if provider == "ollama":
            # Confirm the source tree again immediately before handing evidence
            # to the model; generated output remains an inert draft.
            latest = scan_repository(base)
            if latest["repository_fingerprint"] != report["repository_fingerprint"]:
                raise ResearchIntegrityError("repository changed before proposal generation; rerun the cycle")
            if not model:
                raise ValueError("--model is required with --provider ollama")
            generator = OllamaProposalGenerator(model)
            proposal = generator.generate(problem, research_context=context, required_refs=refs)
        else:
            cited_problem = problem + " Verified evidence: " + ", ".join(refs)
            proposal = MockProposalGenerator().generate(cited_problem)
        proposal_payload = proposal.to_payload()

    event = {
        "type": "research",
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "repository_root_name": base.name,
        "repository_fingerprint": report["repository_fingerprint"],
        "scanner_version": report["scanner_version"],
        "finding_count": report["finding_count"],
        "verified_findings": findings,
        "opportunities": opportunities,
        "proposal": proposal_payload,
        "provider": provider if proposal_payload else None,
        "model": model if provider == "ollama" and proposal_payload else None,
        "status": (
            "draft" if proposal_payload else
            "partial-scan" if not scan_complete else "no-evidence"
        ),
    }
    memory.append(event)
    return {
        "status": event["status"],
        "run_id": run_id,
        "repository_fingerprint": report["repository_fingerprint"],
        "finding_count": report["finding_count"],
        "verified_findings": len(findings),
        "scan_complete": scan_complete,
        "evidence_refs": list(refs),
        "opportunities": opportunities,
        "proposal": proposal_payload,
        "memory_file": str(memory.path),
        "safety": {
            "source_repository_modified": False,
            "proposal_executed": False,
            "human_approval_required": True,
        },
    }


def record_decision(home: str | Path, run_id: str, decision: str,
                    actor: str, rationale: str) -> dict[str, Any]:
    if decision not in {"accept", "reject", "revise"}:
        raise ValueError("decision must be accept, reject, or revise")
    if not isinstance(actor, str) or not actor.strip() or len(actor) > 80:
        raise ValueError("actor must contain 1-80 characters")
    if not isinstance(rationale, str) or not rationale.strip() or len(rationale) > 2_000:
        raise ValueError("rationale must contain 1-2000 characters")
    memory = ResearchMemory(home)
    source_run = next(
        (event for event in memory.prior_research() if event.get("run_id") == run_id),
        None,
    )
    if source_run is None:
        raise ValueError("research run not found")
    if not source_run.get("proposal"):
        raise ValueError("research run has no proposal draft to review")
    event = {
        "type": "decision",
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "decision": decision,
        "actor": actor.strip(),
        "rationale": rationale.strip(),
    }
    memory.append(event)
    return event


def research_history(home: str | Path, limit: int = 20) -> list[dict[str, Any]]:
    if isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    events = ResearchMemory(home).events()
    return events[-limit:]


def run_research_loop(root: str | Path, home: str | Path, *, cycles: int,
                      interval_seconds: int, provider: str, model: str | None,
                      max_findings: int, problem: str) -> list[dict[str, Any]]:
    if isinstance(cycles, bool) or not 1 <= cycles <= 25:
        raise ValueError("cycles must be between 1 and 25")
    if isinstance(interval_seconds, bool) or not 0 <= interval_seconds <= 3600:
        raise ValueError("interval must be between 0 and 3600 seconds")
    results = []
    for index in range(cycles):
        results.append(run_research_cycle(
            root, home, provider=provider, model=model,
            max_findings=max_findings, problem=problem,
        ))
        if index + 1 < cycles and interval_seconds:
            time.sleep(interval_seconds)
    return results
