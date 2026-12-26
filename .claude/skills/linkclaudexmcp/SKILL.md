---
name: linkclaudexmcp
description: Reconnect a worker chat to an existing Claudex project after the previous worker session stopped.
arguments:
  - project
---

# Reconnect a Claudex worker

Check `handoff_preflight`, `get_project_context` and `list_tasks` using the
project's absolute Git root. A worker chat does not bind or replace the
planner/reviewer. Report the current task and project state in one plain
sentence, then continue the existing plan.

If an active worker lease belongs to another live session, wait. An expired
lease requires owner confirmation that the old worker stopped; call
`recover_task` with that confirmation, inspect Git state, and only then claim
the task. Never infer that an expired lease stopped the old process.

If a ready task exists, claim it, work against its frozen criteria, commit,
run `report_preflight`, call `submit_report`, then `wait_for_review`. On FAIL,
follow the scoped repair prompt. On PASS, call `wait_for_task` again. If the
queue is empty, call `wait_for_task` repeatedly; a timeout is not a stop
request. Only the owner or an owner gate ends the ongoing work.

This standby loop keeps an open client turn, but cannot restart a closed app.
After a client restart, inspect queue and Git state before resuming.
