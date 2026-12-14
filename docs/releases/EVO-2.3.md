# EVO 2.3.0 — Actionable repository opportunities

## Included

- Deterministic ranking of static repository findings.
- Priority scores, review categories, exact evidence references, and validation suggestions.
- Duplicate finding suppression and bounded result count.
- CLI command: `evo repo opportunities --root . --limit 20`.
- Release readiness probe for ranking behavior.
- Offline operation; no database initialization, model call, source execution, or repository writes.

## Validation status

Implementation and tests are committed to the feature branch. Local Windows/Linux
matrix results have not yet been collected. The release is not considered
validated until the focused tests and release check pass on the user's machine.

## Limits

Scores are transparent heuristics, not probabilities or proof of defects.
Findings remain unverified static signals. EVO does not edit, execute, approve,
merge, or deploy proposed changes.
