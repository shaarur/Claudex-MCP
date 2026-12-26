---
name: waitclaudexmcp
description: Keep a Claudex coding worker ready for assigned tasks and resume existing queue work.
arguments:
  - project
---

# Claudex worker standby

Run `handoff_preflight`, `get_project_context` and `list_tasks` on the absolute
Git root. Report the current project state in one sentence. A ready task that
matches the recorded plan is already assigned; continue it without asking the
owner to repeat the instruction. If several tasks are ready, work them in
queue order, one at a time. If scope is unclear or an owner decision is
pending, ask the owner with `AskUserQuestion`, an equivalent tool, or numbered
chat choices. Never infer an answer from silence.

Call `wait_for_task` when no task is claimable. On a timeout, call it again.
When ready, claim as worker, inspect Git state and frozen criteria, implement,
commit, call `report_preflight`, then `submit_report` and `wait_for_review`.
On FAIL, follow `next_prompt` and resubmit. On PASS, return to `wait_for_task`.
Do not end the turn merely because the queue is empty.

If a previous worker lease has expired, do not take it over until the owner
confirms that process stopped; use `recover_task` and inspect Git state.
An open standby turn cannot restart a client application that has exited.
