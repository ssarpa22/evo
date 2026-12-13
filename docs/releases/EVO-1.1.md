# EVO 1.1 — Persistent research workflows

EVO 1.1 connects the proposal/review/decision/plan records already stored by EVO
with a durable workflow record. It is a persistence and governance release, not
an autonomous agent release.

## What is linked

Each workflow stores stable references to:
- proposal ID and content fingerprint;
- immutable review ID;
- latest accepted human decision ID;
- non-executable experiment plan ID.

A workflow can only be started when the proposal has a latest accepted decision
and a plan tied to that exact decision and review. Starting twice for the same
proposal and plan returns the existing workflow.

## Lifecycle

A new workflow starts at `planned`, because proposal intake, review, acceptance,
and plan creation have already happened in their respective existing records.

Allowed transitions:
- `planned -> approved`: requires the explicit `--human-approval` flag;
- `approved -> completed`: requires a non-empty evidence reference;
- `approved -> blocked`;
- `blocked -> planned`: after a human records the reason for resuming.

Every transition requires an actor and rationale. Every event is appended in the
same SQLite transaction that updates the current workflow state. Event rows are
protected against ordinary UPDATE and DELETE operations by SQLite triggers.
A SHA-256 chain detects accidental or unsophisticated tampering; it is not
tamper-proof against an owner who can rewrite the database and recompute hashes.

The evidence reference is currently an opaque identifier. EVO does not yet
verify that the referenced record exists in the separate evidence ledger or
that its measurement is scientifically valid.

## Commands

After creating and accepting a proposal and generating its draft plan:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow start ID_DE_PROPUESTA
.\\.venv\\Scripts\\python.exe -m evo workflow list
.\\.venv\\Scripts\\python.exe -m evo workflow show ID_DE_WORKFLOW
```

Approve the plan explicitly:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow transition ID_DE_WORKFLOW approved --actor "tu usuario" --rationale "Revisé el plan y sus límites." --human-approval
```

Complete only after reviewing and recording evidence:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow transition ID_DE_WORKFLOW completed --actor "tu usuario" --rationale "Revisé los resultados adjuntos." --evidence-ref "evidence-record:IDENTIFICADOR"
.\\.venv\\Scripts\\python.exe -m evo workflow verify ID_DE_WORKFLOW
```

Block and resume a workflow:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow transition ID_DE_WORKFLOW blocked --actor "tu usuario" --rationale "La medición necesita repetirse."
.\\.venv\\Scripts\\python.exe -m evo workflow transition ID_DE_WORKFLOW planned --actor "tu usuario" --rationale "La medición fue corregida; vuelve a revisión."
```

Export and import:

```powershell
.\\.venv\\Scripts\\python.exe -m evo workflow export ID_DE_WORKFLOW --file .\\workflow-backup.json
.\\.venv\\Scripts\\python.exe -m evo workflow import --file .\\workflow-backup.json
```

Exports are versioned JSON envelopes. Import verifies the event chain and is
idempotent for an identical workflow ID. The destination database must already
contain the same proposal, review, accepted decision, and plan IDs; this is a
workflow transfer, not a full database backup or migration.

## Recovery and failure behavior

There is no background worker to recover. A process interruption during a
transition leaves either the old state or the fully committed new state because
the event insert and state update share a SQLite transaction. On restart, use
`workflow list` or `workflow show` to continue from the last committed state.
An invalid hash chain blocks further transitions and export.

## Explicit non-goals

- No scheduler, polling loop, autonomous proposal generation, or background work.
- No execution of proposal-supplied code or shell commands.
- No automatic approval, merge, deployment, network access, or secret access.
- No claim that a stored evidence reference proves the evidence is valid.
- No model-weight modification or self-training of ChatGPT.
