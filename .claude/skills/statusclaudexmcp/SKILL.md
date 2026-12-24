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
- `get_handoff_status` → task stage, lease holder, verdicts.
- Run `python service.py status` → dashboard running / pid / url.

## Step 2 — Report
Answer in a short table or list:

| What | Value |
|---|---|
| Project / binding | … |
| Active task & stage | … |
| Worker lease | who, remaining TTL |
| Last verdict | PASS / FAIL / — |
| Dashboard | running on 127.0.0.1:8766 or stopped |

End with one suggested next action (e.g. "resume is possible — say
`/claudexmcp` and pick Run / resume"). Do not take any action.
