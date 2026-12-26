---
name: cleantasksclaudexmcp
description: Show Claudex tasks and help the owner remove selected completed or idle tasks.
arguments:
  - project
---

# Clean Claudex tasks

Check `handoff_preflight`, then call `list_tasks` for the project's Git root.
Show the short ID, owner-facing instruction and status for each task. Ask the
owner which specific IDs to delete. Use `AskUserQuestion` when available, an
equivalent question tool, or numbered chat choices. Do not infer a selection
from silence.

Repeat the selected IDs and explain that their queue records and review history
will be deleted; Git commits and project files remain. Require explicit owner
confirmation for those IDs. An active `IN_PROGRESS` or `IN_REVIEW` task must not
be deleted. Ask the owner to stop its agent and wait for the lease to clear.

Call `delete_task` separately for each confirmed ID with `owner_confirmed=true`. Report exactly which IDs
were deleted or refused. Then call `wait_for_task` repeatedly to stand by for
new work. On timeout, call it again without ending the turn.
