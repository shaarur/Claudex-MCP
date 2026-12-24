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
`get_handoff_status`. Report in one sentence what will be discarded:
"<title> at stage <stage>".

## Step 2 — Confirm
Ask: "Discard '<title>' and stand by? The instruction stays in history but
will not be worked." Proceed only after a yes. If there is no pending
instruction, say the queue is already clean and just go to Step 4.

## Step 3 — Discard
- **If the task is IN_PROGRESS under a lease** (including your own):
  `send_instruction` with `stop=true` first, then wait for the lease to
  clear (`get_handoff_status` shows STOPPED / no lease). Do NOT send the
  reset prompt to a busy task — the server rejects it with
  "Task is busy or waiting for a decision". Do not run any git commands
  during a discard.
- **Then**, as planner, `send_instruction` with a short reset prompt such
  as: "DISCARDED — skip this instruction. Stand by; new instructions will
  follow." This supersedes the old pending instruction in the queue.

## Step 4 — Standby (never stop on an empty queue)
- **Task available** → `wait_for_instruction` with the last `instruction_id`.
- **Queue empty** → poll `list_tasks` every 30–60s ("Standby — menunggu task
  dari planner...") and keep the loop running.
On the next real instruction: work it, commit, `submit_report`,
`wait_for_review`, and loop on FAIL until PASS, NEEDS_HUMAN, or an owner
gate. After PASS, return to this standby — the chat stops only on owner
request.
