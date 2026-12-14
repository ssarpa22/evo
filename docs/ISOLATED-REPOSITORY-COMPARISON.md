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
