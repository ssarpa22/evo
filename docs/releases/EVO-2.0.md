# EVO 2.0.0 — Governed local research platform

EVO 2.0 consolidates the 1.1–1.4 milestones into a coherent local research workflow while preserving explicit limits on execution and autonomy.

## Included capabilities

- Persistent SQLite workflows connecting proposal, immutable review, human acceptance, and non-executable plan records.
- Append-only hash-chained workflow event history with verification and versioned export/import.
- Immutable measurement manifests with canonical SHA-256 fingerprints and distinct exploratory/holdout roles.
- Single-use holdout claims and paired descriptive summaries with robust spread reporting.
- Bounded child-process execution for one fixed, built-in benchmark operation; strict JSON IPC, reduced environment, hard wall timeout, and failure validation.
- Provider-neutral proposal generation, deterministic offline mock, and optional loopback-only Ollama adapter.
- CLI command `evo proposal generate` that returns a validated inert draft without initializing or modifying the database.
- CLI command `evo release-check` that runs local readiness probes without initializing the user's database.
- Expanded tests and release documentation across Windows/Linux and Python 3.12/3.13.

## What EVO 2.0 is not

- It does not modify ChatGPT or any hosted model's weights.
- It does not execute proposal-generated code or arbitrary commands.
- The child process is not an OS sandbox; network, filesystem, CPU, and memory restrictions are not enforced by the kernel.
- Holdout registry controls are application-level guardrails; a process with direct database access can bypass them.
- Local model output is untrusted and may be false. Prompt wording is not a security boundary.
- No background scheduler, autonomous approval, repository mutation, merge, deployment, or paid external action is included.

## Validation

Run:

```powershell
.\.venv\Scripts\python.exe -m compileall -q evo tests
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m evo release-check
```

Release readiness checks are local contract probes, not a security audit or production certification. Merge the stacked PRs in order, and run the full suite locally on Windows before treating the release as integrated.
