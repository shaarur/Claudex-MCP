---
name: waitclaudexmcp
description: Start the Claudex MCP worker and stand by for new instructions, reporting any leftover instruction first. Use when the owner says to run/standby/wait on Claudex MCP.
arguments:
  - project
---

# Wait Claudex MCP

Put the worker into standby, with a clean handoff: report leftover state
before working anything.

## Step 0 — Guard
If Claudex MCP tools are not available in this session, stop and tell the
owner how to register the server; do nothing else.

## Step 1 — Preflight
Run `handoff_preflight` on `$project` (or the session's Git repo). Then read
the queue: use `get_handoff_status` only when a task exists (it errors
without a task_id) — otherwise `list_tasks` / `get_project_context`. Report
in one sentence what the queue looks like.

## Step 2 — Leftover state? Ask first
- **Queue clean (no unfinished instruction)** → go straight to standby.
- **An old instruction is pending or half-done** → ask the owner:
  "Ada arahan lama: <title>. Buat sekarang, atau buang dan standby?"
  Only work it after the owner agrees (or hand off to `runclaudexmcp`).
- **Another session holds the lease** → report it and stand by anyway; do
  not touch that task.

## Step 3 — Standby (the turn NEVER ends here)
- **Task available / instruction pending** → `wait_for_instruction` with the
  last `instruction_id` and `standby: true` (idle, no model calls while
  waiting — it keeps waiting server-side even while the task sits in
  NEEDS_HUMAN / AWAITING_HUMAN_APPROVAL until the owner acts).
- If a standby call returns NEEDS_HUMAN or AWAITING_HUMAN_APPROVAL (only
  happens with `standby: false` or on WAIT_TIMEOUT), report it to the owner
  in one line, then immediately call `wait_for_instruction` again with the
  same `instruction_id` and `standby: true`.
- **Queue empty / project unbound** → do NOT write a final summary and do NOT
  end your turn — an ended turn kills the session. Instead loop forever:
  call `wait_for_task` (blocks server-side up to ~10 min, no model calls);
  on `ready: true` claim the task and work it; on timeout, say one short
  line "Standby — menunggu task dari planner..." and call `wait_for_task`
  again.

## Step 4 — New instruction arrives
Claim as worker and execute with normal tools against the instruction's
criteria: edit, `git commit`, `submit_report` with the head commit,
`wait_for_review`. On PASS return to Step 3. On FAIL fix per `next_prompt`
and resubmit. On NEEDS_HUMAN or a scope change, stop and tell the owner.
Stop entirely only on PASSED+STOP, explicit `stop=true`, or an owner gate
(use `/stopclaudexmcp`).
