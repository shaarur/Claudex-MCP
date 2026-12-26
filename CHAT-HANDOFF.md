# Claudex MCP 1.6.0 handoff

## Start a project

Use the same absolute Git root in both selected local MCP clients. Register
`global_server.py` as a stdio MCP server in each client. Call
`handoff_preflight`, then `configure_agents` with the owner's chosen
planner/reviewer, coding worker and agreed plan. Supported client IDs are
`claude-code`, `codex`, `copilot-cli`, `cursor` and `opencode`. Only a Codex
reviewer can bind a Codex chat thread for push alerts. Other reviewers poll
`wait_for_review_task`.

The plan and later owner decisions persist outside chat in the local queue.
Call `get_plan_ledger` to inspect sources and attachments, and
`append_plan_decision` with a source for each approved addition. Existing
tasks retain their frozen plan snapshot and criteria. Create a task with
`create_planned_task` for an ID like `MEKO-PHASE-1-A7K2`.

## Work and review

The worker calls `wait_for_task`, claims a ready task, reads its frozen scope,
edits and commits project changes, runs `report_preflight`, and calls
`submit_report` with a summary, checks, Git head and any evidence paths. The
worker then calls `wait_for_review`. On FAIL it follows the scoped repair
instruction and resubmits. On PASS it calls `wait_for_task` again.

The reviewer calls `wait_for_review_task`, claims a submitted report, reads
`get_git_diff`, opens required screenshots with `get_report_image`, and opens
other committed media with an available local or MCP tool. It calls
`submit_review` with PASS evidence for every criterion or FAIL and a scoped
repair prompt. If scope requires a new owner decision, call
`request_review_owner_decision` and wait for an actual answer. Use
`get_owner_report` to give the owner readable progress, outcome, screenshots
or media paths, and the next step.

## Recovery and standby

Queue data, plan versions and reports survive a client exit. Waiting tools do
not make model calls, but they cannot keep a closed application running or
restore an exited model session. On reconnect, read queue status and Git state
before resuming. If a worker lease expires, `recover_task` moves the task to
`NEEDS_HUMAN`; confirm the old worker has stopped before resuming it. An
expired reviewer lease can return to the review queue.

For deletion, list tasks, let the owner select exact IDs and confirm them,
then call `delete_task` separately. Active work and review cannot be deleted.
After deletion, return to `wait_for_task` standby.

## Dashboard and limits

`python service.py start` starts the dashboard. Simple mode is the default;
Advanced reveals technical details. Queue, diff and image reads remain
read-only. The owner decision inbox alone may answer a pending question,
using a same-origin, CSRF-checked POST. Its answer is saved to the task and
versioned plan. Agent signal times describe recent MCP calls, not confirmed
external process liveness.

`evidence_files` records committed MP4, WebM, PDF or TXT paths. Claudex
validates their Git presence but does not inspect their contents. Reviewer
clients need an appropriate media tool. See `docs/AGENT-SUPPORT.md` for exact
client capabilities and setup boundaries.
