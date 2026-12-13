# Proposal generation with a local model (EVO 1.4)

## Providers

EVO exposes a small `ProposalGenerator` protocol with two implementations:

- `MockProposalGenerator`: deterministic, offline, suitable for tests and first-run checks.
- `OllamaProposalGenerator`: optional generation using an Ollama server bound to numeric loopback (`127.0.0.1` or `::1`) over plain HTTP.

No cloud provider or remote endpoint is supported by this adapter.

## Example

```python
from evo.generation import OllamaProposalGenerator

generator = OllamaProposalGenerator("qwen2.5:3b", timeout_seconds=90)
proposal = generator.generate("The application repeats expensive validation.")
print(proposal.to_payload())
```

Generation only returns a validated `Proposal` object. It does not save it to SQLite. A person can inspect the output and explicitly pass it to the existing `proposal add` workflow.

## Controls

- Only numeric loopback endpoints are accepted; DNS hostnames, HTTPS, credentials, paths, and remote hosts are rejected.
- HTTP redirects and proxy routing are disabled.
- Requests are non-streaming JSON with a bounded output token budget and explicit keep-alive setting.
- Model response size is capped at 64 KiB and output must pass the exact proposal contract, including duplicate-key rejection.
- `created_by` is overwritten by EVO with the configured local model name.
- Model output is untrusted data. It cannot approve itself, execute commands, write files, or call tools.
- Generation timeout is bounded; the model is unloaded after each call by default (`keep_alive="0"`).

## Limitations

A local model can hallucinate, produce low-quality hypotheses, or follow malicious instructions embedded in a problem statement. Prompt wording is not a security boundary. The strict parser prevents malformed data from entering the proposal workflow, but does not prove factual correctness or safety. Human review remains mandatory.

Ollama must be installed and started separately. The deterministic mock works without it.
