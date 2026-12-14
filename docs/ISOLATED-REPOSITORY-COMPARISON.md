# EVO isolated repository comparison

EVO can now compare two source snapshots without executing either one:

```powershell
.\.venv\Scripts\python.exe -m evo repo compare --baseline .\baseline --candidate .\candidate
```

The command runs the bounded Python scanner on both directories, rejects
incomplete scans, compares exact finding identities and severity counts, and
stores a JSON report under `--home\lab-runs`. It does not initialize SQLite,
call Ollama, use the network, execute project code, or modify either input.

A lower count of warning/error signals is only a static review signal. It does
not prove behavior is preserved, tests pass, or runtime performance improved.
The report explicitly keeps `behavioral_improvement_proven` false.

The existing `evo.lab` registered benchmark remains allowlisted and
in-process. This comparison deliberately does not add arbitrary shell or
proposal-driven command execution. A future behavioral runner needs a separately
reviewed OS-level sandbox and explicit human authorization.
