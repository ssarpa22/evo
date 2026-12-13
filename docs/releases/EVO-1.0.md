# EVO 1.0.0 — First governed research engine release

EVO 1.0 consolidates the 0.2–0.9 foundations into a versioned package with a release-readiness API.

## Included capabilities

- Deterministic synthetic optimization benchmark with a separate holdout.
- Strict proposal intake, fingerprint deduplication, versioned lexical evaluation, immutable review/decision/plan history.
- A fixed allowlisted in-process benchmark runner; no arbitrary proposal code.
- Paired repeated-measurement evidence summaries with configured minimum sample enforcement.
- Append-only, hash-chained local evidence memory.
- Explicit human-gated workflow transitions with auditable rationale and evidence references.
- Read-only release checks covering package version, Python version, runner allowlist, evidence policy, approval gate, and evidence-ledger integrity.
- Package version and project metadata set to 1.0.0.

## Release validation

Run the full test suite and the release check from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -c "from evo.release import run_release_check; import json; print(json.dumps(run_release_check(), indent=2))"
```

The release check is read-only and creates only a temporary evidence database. It does not run the benchmark, call a model, or change the user's EVO database.

## Explicit non-goals

1.0 is a stable foundation, not an autonomous self-modifying agent. It does not modify model weights, generate or execute arbitrary code, install dependencies, access secrets, use the network, create worktrees, merge pull requests, or deploy software. The in-process runner is not an OS sandbox. Production execution of user-supplied code remains blocked until a separately reviewed worker isolation design with OS-enforced resource and network controls exists.

The engine's current optimizer still targets a synthetic retry-policy workload. The evidence evaluator summarizes supplied measurements but does not prove causality, independence, or real-world generalization.
