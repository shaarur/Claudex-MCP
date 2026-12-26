---
name: discardclaudexmcp
description: Discard the pending/old Claudex MCP instruction and stand by for a new one. Use when the owner asks to delete/cancel the old instruction, skip it, or reset and wait.
arguments:
  - project
---

# Discard Claudex MCP

Throw away the leftover instruction so the worker waits for something new.
Nothing gets executed and nothing is deleted from Git.

## Step 0 — Guard
If Claudex MCP tools are not available in this session, stop and tell the
owner how to register the server; do nothing else.

## Step 1 — Preflight
Run `handoff_preflight` on `$project` (or the session's Git repo), then
`list_tasks` and `get_handoff_status` with the selected `task_id`. Report in one sentence what will be discarded:
"<title> at stage <stage>".

## Step 2 — Confirm
Use AskUserQuestion, an equivalent interactive question tool, or numbered chat choices — e.g. options:
1. **Yes, delete & stand by** — "Task and its history are permanently deleted"
2. **No, keep it** — "Leave the task untouched; I stand by as-is"
Proceed with delete only after a yes. If there is no pending instruction,
say the queue is already clean and just go to Step 4.

## Step 3 — Discard
- **If the task is IN_PROGRESS under a lease** (including your own):
  `send_instruction` with `stop=true` first, then wait for the lease to
  clear (`get_handoff_status` shows STOPPED / no lease). Do NOT delete or
  send prompts to a busy task — the server rejects it with
  "Task is busy or waiting for a decision". Do not run any git commands
  during a discard.
- **Then `delete_task`** with the project path and task id — the task and
  its history are permanently removed and the queue is clean.

## Step 4 — Standby (the turn NEVER ends here)
- **Task available** → `wait_for_instruction` with the last `instruction_id`
  and `standby: true` (keeps waiting server-side on NEEDS_HUMAN too).
- **Queue empty** → loop on `wait_for_task` (blocks server-side ~10 min);
  on timeout say one line "Standby — menunggu task dari planner..." and call
  it again — never write a final summary or end the turn, that kills the session.
On the next real instruction: work it, commit, `submit_report`,
`wait_for_review`, and loop on FAIL until PASS, NEEDS_HUMAN, or an owner
gate. After PASS, return to this standby — the chat stops only on owner
request.
