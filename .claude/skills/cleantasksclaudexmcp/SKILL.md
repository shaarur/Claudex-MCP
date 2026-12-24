---
name: cleantasksclaudexmcp
description: Bulk-delete all unclaimed/stale Claudex MCP tasks in a project (everything not currently IN_PROGRESS). Use when the owner asks to clean the queue, delete all old/unclaimed tasks, or reset the task board.
arguments:
  - project
---

# Clean Tasks Claudex MCP

Wipe the task board except tasks actively being worked on.

## Step 0 — Guard
If Claudex MCP tools are not available in this session, stop and tell the
owner how to register the server; do nothing else.

## Step 1 — Show what will go
Run `list_tasks` on `$project` (or the session's Git repo) and list, numbered:
- tasks that WILL be deleted (everything not IN_PROGRESS: INSTRUCTION_READY,
  STOPPED, PASSED, NEEDS_HUMAN, blocked)
- tasks that will be KEPT (IN_PROGRESS with an active lease)

## Step 2 — Confirm
Ask: "Delete the N tasks above and keep the active one(s)?" Proceed only
after a yes. If nothing is deletable, say the queue is already clean.

## Step 3 — Delete
Call `delete_stale_tasks` once, report the result, then stand by
(poll `list_tasks` every 2–3 min for new planner tasks, like
`waitclaudexmcp` Step 3 — never stop on an empty queue).
