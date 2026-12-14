# EVO isolated repository comparison

EVO can create a pair of verified workspaces from the current repository:

```powershell
.\.venv\Scripts\python.exe -m evo repo prepare --root .
```

The command creates separate `baseline` and editable `candidate` copies under
`--home\lab-workspaces`, verifies their fingerprints, and stores a manifest
under `--home\lab-runs`. Common dependency/build directories, Git metadata,
symlinks, and likely secret files (`.env*`, private keys and credential files)
are excluded. The source repository is checked before and after copying; a
concurrent change aborts preparation.

After making a change only inside the candidate directory, compare the two
paths returned by `repo prepare`:

```powershell
.\.venv\Scripts\python.exe -m evo repo compare --baseline "RUTA_BASELINE" --candidate "RUTA_CANDIDATE"
```

The compare command runs the bounded Python scanner on both directories,
rejects incomplete scans, compares exact finding identities and severity
counts, and stores a JSON report under `--home\lab-runs`. It does not initialize
SQLite, call Ollama, use the network, execute project code, or modify either
input.

A lower count of warning/error signals is only a static review signal. It does
not prove behavior is preserved, tests pass, or runtime performance improved.
The report explicitly keeps `behavioral_improvement_proven` false.

The existing `evo.lab` registered benchmark remains allowlisted and
in-process. This comparison deliberately does not add arbitrary shell or
proposal-driven command execution. A future behavioral runner needs a separately
reviewed OS-level sandbox and explicit human authorization.


## Draft a patch with local Ollama

A draft can be generated from a candidate-relative Python path and a verified
line number. The model receives a bounded excerpt around that line, the exact
candidate file digest, and a narrowly scoped problem statement:

```powershell
.\\.venv\\Scripts\\python.exe -m evo repo draft-patch --workspace "PATH_TO_WORKSPACE_JSON" --path "evo/module.py" --line 77 --problem "Handle the expected exception without swallowing unexpected failures."
```

The command uses only a numeric-loopback Ollama endpoint. It validates the
returned schema, fixed target path and digest, exact single occurrence of the
old text within the evidence window, and Python syntax after replacement.
The generated JSON is stored outside the workspace under `--home\\lab-runs`.
It does not modify source, baseline, or candidate. The draft must be reviewed
before passing it to the separate `repo apply --approve` command below.
A syntax-valid patch is not proof of behavioral correctness.

## Apply one approved change to the candidate

EVO accepts a deliberately small JSON patch format. It is not a diff parser and
does not execute the patch as code. Example:

```json
{
  "schema_version": "1.0",
  "path": "evo/example.py",
  "expected_sha256": "SHA256_OF_THE_CURRENT_CANDIDATE_FILE",
  "old_text": "exact text that must occur once",
  "new_text": "replacement text"
}
```

Apply it only after reviewing the patch and workspace manifest:

```powershell
.\.venv\Scripts\python.exe -m evo repo apply --workspace "PATH_TO_WORKSPACE_JSON" --patch ".\candidate-patch.json" --approve
```

The command requires the explicit `--approve` flag, a matching whole-file
SHA-256 precondition, exactly one occurrence of the old text, a regular
non-symlink `.py` target inside the candidate, and a UTF-8 file within 1 MB.
It creates a backup and an audit report under `--home\lab-runs`. The baseline
and original source are not changed. Only one file replacement is accepted per
patch document. This is a controlled candidate edit, not a sandbox; code is
not executed. Run the static comparison afterward, then perform tests manually
in a separately controlled environment.


## Run candidate unittest suite with explicit approval

EVO can invoke one fixed Python unittest-discovery command against the candidate copy. This is opt-in and never happens during patch drafting or static compare:

```powershell
.\.venv\Scripts\python.exe -m evo repo validate --workspace "PATH_TO_WORKSPACE_JSON" --approve-execution --timeout 60
```

The runner uses the current Python interpreter, `-I`, a reduced environment, no shell, a wall-time limit (1–120 seconds), and a combined output limit. It stores the command, exit code, duration, bounded logs, and safety metadata under `--home\lab-runs`. A nonzero test exit, timeout, or output overflow is reported as a failed validation. It does not run a command supplied by the model.

**Important security boundary:** test files and imported candidate modules are arbitrary repository code. They run with the current user's OS permissions. This runner does not block network access, subprocess creation, or filesystem access, and is not an OS sandbox. Use it only for repositories and tests you trust. The original source and baseline are not intentionally edited by EVO, but test code itself may attempt to access host resources. The explicit `--approve-execution` flag is required every time. For untrusted repositories, do not use this runner; use a separately configured OS sandbox or VM.


## Run one complete reviewed candidate experiment

After creating a workspace and drafting/reviewing a patch, one command can apply it to the candidate, compare static scanner signals, run the same unittest protocol against baseline and candidate, and persist a combined report:

```powershell
.\.venv\Scripts\python.exe -m evo repo experiment --workspace "PATH_TO_WORKSPACE_JSON" --patch "PATH_TO_REVIEWED_PATCH.json" --approve-patch --approve-execution --timeout 60
```

Both approval flags are mandatory. The patch is applied only to the candidate and backed up. Baseline and original source are not modified by EVO. Tests execute arbitrary repository code with the user's OS permissions; this is **not an OS sandbox**. Use only with trusted repositories. A failed candidate remains in the workspace for inspection; EVO does not automatically roll back, merge, or deploy. The combined report is saved under `--home\lab-runs`.
