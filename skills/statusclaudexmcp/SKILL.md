---
name: statusclaudexmcp
description: Report Claudex MCP status (worker, active task, lease, dashboard) without starting or stopping anything. Use when the owner asks for status/check/what is running.
arguments:
  - project
---

# Status Claudex MCP

Read-only status report. No mode changes, no claiming, no stopping.

## Step 0 — Guard
If Claudex MCP tools are not available in this session, say so and give the
registration hint (`claudex-mcp` → `global_server.py`, stdio); nothing else.

## Step 1 — Collect
- `handoff_preflight` on `$project` (or the session's Git repo) → Git state,
  baseline, binding.
- `list_tasks` first; for a selected task call `get_handoff_status` with its `task_id` → task stage, lease holder, verdicts. If there is no task, report an empty queue.
- Run `python service.py status` → dashboard running / pid / url.

## Step 2 — Report
Answer in this exact compact format — human-readable times (HH:MM local +
remaining), no raw epoch timestamps, no "Not checked / Risk" footnotes:

```
Claudex status — <project name>
- Binding: <Plan Locked / Unbound> (<codex thread short id or —>)
- Task: <task_id> — <status> — stage <stage>
- Lease: <Worker/Reviewer> until <HH:MM> (<Xh Ym left>) or "none"
- Last verdict: <PASS / FAIL / none>
- Dashboard: running at 127.0.0.1:8766 / stopped

Next: <one suggested action>
```

End with that one suggested next action (e.g. "Resume is possible — say
`/claudexmcp` and pick Run / resume"). Do not take any action.
