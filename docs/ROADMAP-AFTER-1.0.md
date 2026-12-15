# EVO roadmap after 1.0

EVO 1.0 establishes a governed research workflow. The next versions should deepen the evidence and isolation model rather than increase autonomy prematurely.

## 1.1 — Persistent workflow integration
_Status: workflow persistence, ID linking, and export/verify are implemented on `feat/evo-1.1-workflow-persistence`; import/restore and interrupted multi-step recovery tests remain._
- Connect proposal reviews, human decisions, experiment plans, workflow events, and evidence records through stable IDs.
- Add schema migration and recovery tests for interrupted multi-step workflows.
- Add export/import with integrity verification and explicit backup/restore behavior.
- Keep every transition explicit; no background execution.

## 1.2 — Measurement quality
- Define benchmark manifests with metric direction, unit, environment fingerprint, baseline protocol, and dataset version.
- Add repeatability checks and robust outlier reporting.
- Separate exploratory measurements from holdout acceptance evidence.
- Never infer significance from a small sample or synthetic benchmark.

## 1.3 — Real worker isolation design
- Threat-model the worker before implementation.
- Use a separate OS process with a temporary workspace, strict filesystem allowlist, disabled network, and OS-enforced CPU/memory/time limits.
- Ensure no secrets or user profile directories are mounted into the worker.
- Add kill/recovery tests and verify cleanup on Windows and Linux.
- Keep proposal-generated code disabled until the isolation checks pass independently.

## 1.4 — Optional model adapters
- Add a provider-neutral interface and a deterministic mock provider first.
- Keep local model use optional and user-triggered.
- Treat every model output as untrusted proposal data.
- Add provenance, prompt/version tracking, cost/resource limits, and graceful failure handling.
- Never let a model approve its own output.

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
