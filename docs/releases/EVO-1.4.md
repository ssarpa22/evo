# EVO 1.4.0 — Local proposal generation

## Delivered

- Provider-neutral `ProposalGenerator` protocol.
- Deterministic offline mock provider for tests and no-model workflows.
- Optional Ollama adapter restricted to numeric loopback over plain HTTP.
- Disabled proxy routing and HTTP redirects.
- Bounded generation timeout, prompt size, response size, and output tokens.
- Strict JSON parsing, duplicate-key rejection, exact proposal contract validation, and provider provenance override.
- Generated proposals remain in-memory, inert, and unapproved; persistence still requires an explicit user action.
- Release readiness probe for the offline generation contract.

## Limits

A local model may hallucinate or generate poor proposals. Prompt instructions are not a security boundary. The parser validates structure, not truth or safety. Human review remains mandatory. No remote model provider is supported.
