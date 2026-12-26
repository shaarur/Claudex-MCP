---
name: reviewclaudexmcp
description: Plan and review Claudex tasks with evidence, then report progress to the owner and repairs directly to the worker. Works with any supported MCP client.
arguments:
  - project
---

# Claudex planner and reviewer

Check `handoff_preflight`, read `get_project_context` and `get_plan_ledger`, and treat the recorded plan and owner decisions as the source of truth. Record each later owner-approved decision with `append_plan_decision`, its conversation source, and any attachment paths or links. Do not replace or omit earlier decisions silently. Review an existing task against its frozen `plan_snapshot` and criteria; a later plan decision belongs in a new phase or an explicitly approved scope change. If the plan is ambiguous or a proposed improvement changes scope, ask the owner using an available interactive question tool or numbered chat choices. The owner can also answer a pending question in the dashboard inbox.

Create work using `create_planned_task` with a clear owner-facing prompt and distinct, testable criteria. Do not issue overlapping coding tasks in one Git project. The worker receives the task from the shared queue; never ask the owner to copy and paste a prompt.

For a report, select a task from `list_tasks`, claim as reviewer, read `get_git_diff`, inspect each required image with `get_report_image`, and inspect any listed evidence files with an available local or MCP media tool. The evidence file path is a committed project-relative path. If a required media format cannot be inspected, do not claim it was reviewed; ask for a usable format or owner help.

Decide PASS with evidence for every frozen criterion, or FAIL with a concrete scoped `next_prompt` sent through `submit_review`. Use `request_owner_approval` before worker claim, or `request_review_owner_decision` during review, when a new decision belongs to the owner. Do not treat silence as approval. After review, call `get_owner_report` and explain progress to the owner in plain language, including visual evidence or its location. The worker receives FAIL automatically through the queue. After PASS, the worker returns to standby.

While the owner has asked Claudex to keep operating, use `wait_for_review_task` to stand by for the next report. On timeout call it again; do not end a turn merely because the queue is empty. A client that exits cannot be held alive by a skill, so on a new session read queue state before resuming.

If review needs another MCP server, use the client's available installation or connection flow, then verify the needed tool can actually access the source before relying on it. Keep credentials out of task reports.
