# EVO roadmap after 1.0

EVO 1.0 establishes a governed research workflow. The next versions should deepen the evidence and isolation model rather than increase autonomy prematurely.

## 1.1 — Persistent workflow integration (implemented in this branch)
- Connect proposal, fingerprint, review, accepted human decision, and plan IDs in a durable SQLite workflow record.
- Persist each workflow transition in an append-only, SHA-256 hash-chained event log.
- Resume by reading the last committed state after process restarts; each transition and event append is one SQLite transaction.
- Export/import versioned JSON snapshots with hash-chain verification and idempotent re-import.
- Imports require the referenced proposal, review, accepted decision, and plan to already exist locally.
- Evidence references are stored as opaque identifiers; EVO does not yet prove that an external evidence record exists.
- Keep every transition explicit; no scheduler, background worker, or automatic execution.

## 1.2 — Measurement quality (implemented in this branch)
- Immutable benchmark manifests with metric direction, unit, workload/environment/dataset fingerprints, baseline/candidate revisions, repetitions, warmups, and seed.
- Canonical SHA-256 protocol fingerprints and append-only SQLite registry.
- Exploratory/holdout roles with single-use holdout claims through the registry API.
- Paired descriptive summaries with median, quartiles, MAD, wins/losses/ties, and strict sample/value validation.
- No significance or causal claims; registry controls are application-level guardrails, not an OS security boundary.

## 1.3 — Bounded worker process (implemented in this branch; not an OS sandbox)
- Run only the fixed built-in experiment operation in a separate Python process.
- Use strict JSON stdin/stdout, no shell, reduced environment, output validation, and a hard wall-timeout.
- Add real child-process tests plus timeout, startup, exit, and malformed-response tests.
- Network, filesystem, CPU, and memory isolation remain unimplemented; arbitrary proposal code remains disabled.

## 1.4 — OS-enforced worker isolation (not implemented)
- Threat-model the worker before implementation.
- Use a separate low-privilege OS identity, temporary workspace, strict filesystem allowlist, disabled network, and OS-enforced CPU/memory/time limits.
- Ensure no secrets or user profile directories are mounted into the worker.
- Add kill/recovery tests and verify cleanup on Windows and Linux.
- Keep proposal-generated code disabled until the isolation checks pass independently.

## 1.4 — Optional local model adapter (implemented in this branch)
- Provider-neutral proposal generation interface and deterministic offline mock.
- Optional Ollama generation restricted to numeric loopback; redirects and proxies disabled.
- Strict JSON proposal contract, duplicate-key rejection, bounded timeout/output, and provenance override.
- Generation returns an inert in-memory proposal; it never stores or approves its own output.
- Remote model providers and tool calling remain out of scope.

## 1.5 — Human-operated integration
- Generate reviewable patch artifacts only after an experiment has evidence.
- Require explicit approval before applying patches, creating branches, opening PRs, merging, or deploying.
- Default to no secrets, no network, and no external side effects.
- Keep deployment and payment actions outside EVO's authority.

## Release principles
- Evidence before claims.
- Human approval before external side effects.
- No arbitrary code execution without independently validated isolation.
- No model-weight modification claims.
- Every experiment must be reproducible, bounded, and reversible.


## 2.0 — Governed local research platform (release candidate in this branch)
- Consolidates persistent research workflows, measurement/holdout integrity, bounded process execution, and optional local proposal generation.
- Adds CLI entry points for inert proposal generation and local release readiness checks.
- Keeps generated proposals untrusted, unapproved, and non-executable.
- Does not claim OS sandboxing, model-weight changes, autonomous approvals, or repository/deployment authority.
- The next major security milestone is independently tested OS-enforced worker isolation before considering any user-supplied code execution.
