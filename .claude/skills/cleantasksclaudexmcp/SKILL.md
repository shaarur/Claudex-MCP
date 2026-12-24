---
name: cleantasksclaudexmcp
description: Bulk-delete stale/unclaimed Claudex MCP tasks in a project — optionally including IN_PROGRESS ones with active leases (force). Use when the owner asks to clean the queue, delete all old/unclaimed tasks, force-delete everything, or reset the task board.
arguments:
  - project
---

# Clean Tasks Claudex MCP

Wipe the task board — either everything except active work (default), or
absolutely everything with `force` (including IN_PROGRESS tasks with live
leases — use when the owner says the active task is itself the problem).

## Step 0 — Guard
If Claudex MCP tools are not available in this session, stop and tell the
owner how to register the server; do nothing else.

## Step 1 — Show what will go
Run `list_tasks` on `$project` (or the session's Git repo). Report in this
exact compact format — human-readable lease times, no raw epochs, no
"Not checked / Risk" footnotes:

```
Task board (N tasks):
- <task_id> — <status> — lease: <Worker/Reviewer> until <HH:MM local> (<Xh Ym left>) [KEEP/DELETE]
Result: <k> to delete, <m> kept.

What happens next: <one line — e.g. "Choose Clean stale only or Force below; after delete I stand by for new tasks.">
```

Then classify, numbered:
- **stale** — everything not IN_PROGRESS (INSTRUCTION_READY, STOPPED, PASSED,
  NEEDS_HUMAN)
- **active** — IN_PROGRESS tasks with a live lease (these are the ones the
  owner may consider "the problem": a dead worker still holding a lease)

## Step 2 — Confirm scope
Use AskUserQuestion (chips; also number the options and accept a bare
number as the answer):
1. **Clean stale only** — delete stale, keep active (default)
2. **Force: delete everything** — including the active IN_PROGRESS task(s)
Proceed only after a yes. If nothing is deletable in the chosen scope, say
the queue is already clean.

## Step 3 — Delete
Call `delete_stale_tasks` (with `force: true` only for option 2), report the
result, then stand by (loop on `wait_for_task` like `waitclaudexmcp` Step 3
— the turn never ends on an empty queue).
