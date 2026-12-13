# EVO 0.9 — Governed workflow orchestration

Adds a deterministic workflow state machine covering received → reviewed → accepted → planned → approved → completed, with explicit rejected and blocked paths. Approval requires a human-approval flag; completion requires a reference to recorded evidence. Every transition records actor, rationale, sequence, previous hash, and event hash. History verification detects ordinary event tampering.

This is deliberately an explicit, caller-driven state machine. It has no background scheduler, no automatic polling, no model invocation, no command execution, no code checkout, and no merge/deploy capability. A state of `approved` is workflow authorization metadata, not permission to run arbitrary code.
