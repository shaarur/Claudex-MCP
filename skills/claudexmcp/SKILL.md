---
name: claudexmcp
description: State-aware Claudex MCP entry point for a coding worker. Inspect the project first, then work, resume, wait, report status, or stop. Use when the owner asks to start or manage Claudex.
arguments:
  - project
---

# Claudex MCP

Use the Git root of `$project` or the current project. Check `handoff_preflight`, then `list_tasks`; use `get_handoff_status` only with a selected `task_id`. Read `get_project_context` before working. Do not change the reviewer binding from a worker chat.

Explain the current state in one sentence and offer only relevant actions. If the owner explicitly asked to start, resume, check status, or stop, carry out that action without asking for a redundant mode choice.

- No claimable task: stand by with `wait_for_task`; after timeout call it again. A waiting turn must not end with a final answer.
- One ready task: claim as worker, inspect existing Git state, work against its frozen criteria, commit, call `report_preflight`, then `submit_report` and `wait_for_review`.
- During a long coding step, call `heartbeat` at milestones (about every 10 minutes) with the active lease token. The dashboard shows the last signal, not guaranteed process liveness.
- Several ready tasks: present their short IDs, titles and statuses; ask which to work first.
- Report waiting for review: call `wait_for_review`; do not repeat the coding work.
- FAIL: follow the scoped `next_prompt`, submit a new report, and wait for review.
- PASS: report completion, then return to `wait_for_task` standby.
- Owner gate or unclear change of scope: ask the owner and wait for an actual answer.
- Expired worker lease: do not take over until the owner confirms the old worker stopped; then call `recover_task` and inspect Git state.
- Explicit stop: follow `stopclaudexmcp`.
- Delete request: follow `deletetaskclaudexmcp`.

Use `AskUserQuestion` if available, otherwise an equivalent interactive question tool, otherwise numbered chat choices. Never treat silence as confirmation. Technical status, lease and IDs belong in optional details; lead with the owner's instruction and project name.

The MCP queue survives session interruption. A skill cannot keep a client process alive after its host exits; on restart, read queue and Git state before resuming.
