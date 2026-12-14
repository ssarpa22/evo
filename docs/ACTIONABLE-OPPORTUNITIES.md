# EVO 2.3 — Actionable repository opportunities

EVO 2.3 adds a deterministic triage layer on top of the read-only repository
scanner. It turns static findings into ranked review cards with source
references, categories, and a suggested validation step.

## Run

From the repository root:

```powershell
.\\.venv\\Scripts\\python.exe -m evo repo opportunities --root . --limit 20
```

The command returns JSON containing the repository fingerprint, ranked
opportunities, exact `path:line` evidence references, and a validation
suggestion for each item. Security-sensitive and correctness signals rank
ahead of maintainability markers. Duplicate findings are removed.

## Interpretation and safety

The score is a deterministic triage heuristic, not a probability, severity
verdict, or proof of a defect. A high-ranked item still requires source review,
a reproducible test, and a measurable baseline. Unknown scanner rules receive
a conservative low-priority fallback.

The command reuses the bounded scanner and does not initialize SQLite, invoke
Ollama, execute repository code, or write into the scanned repository. It is
useful offline and on modest hardware.


## Evidence integrity

Research-cycle opportunity cards are now filtered against the findings whose
current source line, excerpt, and SHA-256 digest were re-verified in that run.
An unverified scanner signal cannot enter the research ranking. Cached runs
recompute this filtered ranking from the current scan and verification pass.


## Compare a candidate snapshot

After a human prepares a candidate copy, compare it against a clean baseline:

```powershell
.\.venv\Scripts\python.exe -m evo repo compare --baseline .\baseline --candidate .\candidate
```

The report is persisted outside both repositories under `--home/lab-runs`.
Both scans must be complete. It reports added and removed findings and whether
blocking static signals decreased without introducing new blocking signals.
This is not behavioral validation: no project code or tests are executed, and
the report never marks a behavioral improvement as proven. See
[isolated repository comparison](ISOLATED-REPOSITORY-COMPARISON.md).


## Automatic candidate patch draft

After repo prepare, EVO can rescan the candidate snapshot, rank its current findings, select the highest-ranked eligible Python finding, and ask local Ollama for an inert patch draft:

```powershell
.\.venv\Scripts\python.exe -m evo repo draft-opportunity --workspace .\workspace.json --model qwen2.5:1.5b
```

The candidate scan must be complete. The selected finding, rule, priority, evidence reference, and validation suggestion are included in the result. This command only drafts JSON under EVO's data directory: it does not edit the candidate, baseline, or source repository. Review the draft before using the separate repo apply --approve command.
