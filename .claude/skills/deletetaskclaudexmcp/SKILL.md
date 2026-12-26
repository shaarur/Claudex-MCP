---
name: deletetaskclaudexmcp
description: List Claudex tasks, let the owner select a specific task to delete, confirm the exact selection, then return to standby.
arguments:
  - project
---

# Delete a Claudex task

Run `handoff_preflight`, then `list_tasks` for the project's Git root. Show each task's ID, owner-facing title (`prompt`) and status. Ask the owner to select one task by ID or number. Use `AskUserQuestion`, an equivalent interactive tool, or numbered chat choices. Never infer a selection from silence.

Show the selected task again and ask for explicit confirmation that its queue record and review history will be deleted. Git files and commits are not deleted. If a worker or reviewer has an active lease, do not delete it: ask the owner to stop that session first and wait for the lease to clear. Do not force-delete a live task through this skill.

Call `delete_task` with the exact selected ID and `owner_confirmed=true`. Report the returned result, then call `wait_for_task` repeatedly to stand by for new work. On timeout, wait again without ending the turn. If deletion fails, report the reason and do not claim success.
