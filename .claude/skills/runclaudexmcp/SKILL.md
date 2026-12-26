---
name: runclaudexmcp
description: Resume a previously assigned Claudex coding task from its saved queue and Git state.
arguments:
  - project
---

# Resume Claudex work

Run `handoff_preflight`, `get_project_context` and `list_tasks` on the absolute
Git root. Use `get_handoff_status` with a selected task ID. If the owner named
a task, use that ID. If several unfinished tasks are eligible and none was
named, show their short IDs and ask which one to resume using `AskUserQuestion`,
an equivalent tool, or numbered chat choices. If one unfinished task exists,
continue it without another confirmation.

If a report was already submitted, call `wait_for_review`; do not repeat the
coding work. On FAIL, follow the saved `next_prompt`. If a worker lease expired,
require owner confirmation that the previous process stopped before
`recover_task` and a new claim. Inspect Git state to preserve partial work.

Finish against frozen criteria, commit, call `report_preflight`, then
`submit_report` and `wait_for_review`. Repeat scoped repairs until PASS or an
owner gate. After PASS, call `wait_for_task` repeatedly to stand by for new
work. An empty queue or timeout does not end the turn.
