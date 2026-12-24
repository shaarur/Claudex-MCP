---
name: linkclaudexmcp
description: Link a NEW chat to an existing Claudex MCP project as its worker (old worker chat was stopped). The Codex reviewer chat stays untouched. Use when the owner says link/attach/reconnect this chat to the project.
arguments:
  - project
---

# Link Claudex MCP

Attach THIS chat to the project's task queue as the new worker, after an old
worker chat was stopped. Only the worker side changes — the Codex reviewer
binding is never touched.

## Step 0 — Guard
If Claudex MCP tools are not available in this session, stop and tell the
owner how to register the server; do nothing else.

## Step 1 — Preflight
Run `handoff_preflight` on `$project` (or the session's Git repo), then read
the queue: use `get_handoff_status` only when a task exists (it errors
without a task_id) — otherwise fall back to `list_tasks` /
`get_project_context`. Report one line: Git state, binding state, and what
is in the queue (in-progress tasks, leases, last verdict).

## Step 2 — Link rules
- **Worker link = nothing to bind.** This chat becomes the worker simply by
  claiming leases. Do NOT run `auto_bind_codex_chat` / `bind_codex_thread` —
  the reviewer binding belongs to the Codex chat and must stay as-is.
- **Old lease still held?** Report who holds it. If it is a dead session and
  the owner confirms, `recover_task` to take it over; otherwise wait.
- **Pending instruction exists?** Tell the owner and ask: work it now, or
  discard first (`/discardclaudexmcp`).

## Step 3 — Standby (the turn NEVER ends here)
- **Task available** → claim it, work, commit, `submit_report`, `wait_for_review`.
- **Queue empty / project unbound** → do NOT write a final summary and do NOT
  end your turn — an ended turn kills the session. Instead loop forever:
  call `wait_for_task` (blocks server-side ~10 min, no model calls); on
  `ready: true` claim the task and work it; on timeout, say one short line
  "Standby — menunggu task dari planner..." and call `wait_for_task` again.
  After PASS return to this standby. The session only ends on
  `/stopclaudexmcp` or an owner gate.
