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
