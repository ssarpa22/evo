# EVO 2.2 — Research cycle

EVO 2.2 connects deterministic repository inspection to optional local model
generation, persistent research memory, and a bounded repeatable loop.

## One research cycle

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m evo --home "$env:LOCALAPPDATA\EVO" research run --root . --provider ollama --model qwen2.5:1.5b
```

The cycle:

1. Scans Python files using the read-only repository scanner.
2. Reopens each candidate source line and verifies its excerpt and SHA-256.
3. Sends at most eight verified findings (and at most 5,000 characters) to Ollama.
4. Requires the generated proposal to cite at least one verified `path:line`.
5. Stores the report, proposal draft, repository fingerprint, and provenance in
   `research-memory.jsonl` under EVO's data directory, outside the scanned repo.

Use `--provider mock` to test the flow without starting Ollama. The mock is a
plumbing test, not an AI quality evaluation.

## Bounded repeat loop

```powershell
.\.venv\Scripts\python.exe -m evo --home "$env:LOCALAPPDATA\EVO" research loop --root . --provider ollama --model qwen2.5:1.5b --cycles 3 --interval 60
```

The loop is deliberately bounded to 25 cycles and a maximum interval of one
hour. It re-scans the repository each cycle. An unchanged repository fingerprint
is not sent to the model again; the loop reports that the previous research is
already recorded. It does not edit source files or run generated code.

## Memory and human feedback

```powershell
.\.venv\Scripts\python.exe -m evo --home "$env:LOCALAPPDATA\EVO" research history
.\.venv\Scripts\python.exe -m evo --home "$env:LOCALAPPDATA\EVO" research decide RUN_ID reject --actor "reviewer" --rationale "The evidence does not establish a measurable problem."
```

The JSONL ledger is append-only at the application level, capped at 5 MB and 10,000 events, and uses a SHA-256
hash chain to detect accidental or unsophisticated tampering. This is not a
signature, secure audit service, or protection against an attacker who can
rewrite the entire file. Human decisions are appended, never overwritten.
Recent decision rationales are supplied as bounded context in later research
runs so the model can avoid repeating previously rejected reasoning.

## Safety and limitations

- No source code, repository metadata, or EVO SQLite database is modified by a
  research cycle.
- The memory file is stored under the explicit `--home` directory; EVO rejects
  configurations that resolve inside the scanned repository.
- Model output remains an inert draft. It is not automatically added to the
  proposal database, accepted, planned, executed, committed, merged, or deployed.
- Evidence verification proves that the cited line still matches the scanner
  excerpt and digest; it does not prove that the static signal is a defect.
- A repository fingerprint deduplicates identical source trees. Re-run after
  source changes to create a new research record.
- The loop is a bounded polling command, not a background service or scheduler.
- Ollama structured output constrains the response format; EVO independently
  validates the proposal contract and evidence citations. See the
  [Ollama structured output documentation](https://ollama.com/blog/structured-outputs).
