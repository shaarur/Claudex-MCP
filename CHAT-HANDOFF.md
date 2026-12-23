# Claudex Mcp desktop handoff

## Setup and recovery

Run `handoff_preflight` with the absolute project directory before coding.
It checks Git, the baseline commit and the existing chat binding without
changing anything. If Git is missing and the owner authorizes initialization,
call `prepare_project` with `initialize_git=true`. It creates an empty
baseline without staging project files. A nested repository or an unborn
repository with staged files requires manual resolution.

In the intended Codex reviewer chat, call `bind_current_codex_chat` with
the agreed plan. This uses the MCP process's `CODEX_THREAD_ID` when available.
If the host does not pass that variable, use `bind_codex_thread` with the
actual ID from the intended Codex session. Alternatively, call
`auto_bind_codex_chat` once after opening the Codex chat in the project
folder: it detects the chat from Codex's own session files (folder + thread
ID on disk) and refuses to guess when several chats match. Never bind from
cc-haha or guess an ID. Existing bindings cannot be silently replaced.

Use `get_handoff_status` for status, time by state, repair count and the
recorded notification result. It makes no model calls. After a restart,
inspect the status before resuming work. A queued notification does not prove
the reviewer consumed it.

## Delivery and review

`submit_report` persists the report and schedules Codex notification in the
background. Its `chat_notification` may initially be `sending`; call
`wait_for_review` immediately in that case. The notification status records
the eventual result. A queued message can still wait behind an active Codex
turn. If the MCP process exits mid-send, recovery treats uncertain delivery
conservatively to avoid duplicate reviews.

The notification outbox records sending, queued, acknowledged (reviewer
claimed), and completed (review submitted). A definitely unsent notification
can retry up to three times with backoff while `wait_for_review` is active.
`retry_review_notification` and `recover_task` also check the outbox.
Queued or uncertain deliveries are never automatically resent. A busy
Codex chat may still need to finish its active turn before receiving a message.

Use `required_images` or `require_images` when creating a task that needs
visual evidence. Run `report_preflight` before submission. Missing evidence
leaves the worker lease and repair count unchanged. Reviewers use the task's
frozen plan and `get_report_image` for each required screenshot.
The diff response indicates when it was truncated so the reviewer can inspect
the remaining local files.

Plans are versioned when the binding changes. New tasks retain their plan
snapshot. Existing tasks without a snapshot continue to use their saved
criteria and the current project plan.

## Staying available between instructions

For continuous work, the worker calls `wait_for_instruction` after each
review. It waits locally, without model calls, and returns
`INSTRUCTION_READY` with the next instruction (with `repair=true` after a
FAIL), or `NEEDS_HUMAN`, `AWAITING_HUMAN_APPROVAL` or `STOP`. Every new
instruction, including a repair after a failed report or a reviewer FAIL,
gets a fresh `instruction_id`. Pass the `instruction_id` you handled last as
`last_instruction_id` when reconnecting: an unchanged instruction returns
`ALREADY_HANDLED` instead of being repeated, so a reconnect or retry never
duplicates work. After a PASS the wait keeps blocking (`WAITING`) until a new
instruction or STOP arrives. On `WAIT_TIMEOUT` nothing changed; call again
with the same ID. Tasks created before instruction IDs still work.

The planner (Codex) delivers new work with `send_instruction`, or asks the
worker to exit with `stop=true`. An instruction is only accepted while the
task is idle (`INSTRUCTION_READY`, `STOPPED` or `PASSED`); a busy worker is
never preempted. STOP is a planner request, not owner approval, and never
resumes a task that needs a human decision.

Work sent after a PASS starts a new phase. It requires explicit `criteria`
and the current Git baseline (`base_commit`, defaulting to HEAD), so the new
phase is never reviewed against the old frozen criteria, retry count or
report history. The previous phase is archived under `history` and remains
readable through `get_handoff_status`.

## Recovery and owner decisions

Ordinary FAIL reviews return scoped repair instructions without a repair
limit. The repair count remains visible. If progress requires a human
decision, use BLOCKED or the owner approval flow and pause work.
A recovery check or worker claim can resume tasks stopped solely by the
previous repair limit. Explicit human blocks still require a decision.

`recover_task` recovers expired reviewer leases within the existing retry
budget. A writer with an expired lease moves to NEEDS_HUMAN. Resume it only
after the owner confirms the old writer stopped, using
`owner_confirmed_worker_stopped=true` and a recovery note. Existing files
are preserved for the worker to inspect.

`request_owner_approval` pauses an unclaimed task. Record the owner's actual
decision with `record_owner_decision` and `owner_confirmed=true`. These flags
are caller attestations, not independent identity verification. Do not invent
owner approval.

The server does not invoke models for waiting, status, preflight or recovery.
Notifications can cause Codex to run a review. Status reports count reviewer
claims and notification attempts; provider billing remains external.

## Evidence after a blocked review

With the owner's explicit authorization, call `attach_review_evidence` with
the current `expected_report_id`, the current committed `head_commit`, and
the relative `images` paths. Set `owner_authorized=true` only after the owner
has authorized this evidence-only review. The task must be in NEEDS_HUMAN.

The new commit may only add the attached images to the reviewed revision.
Code changes, deleted files and unrelated files are rejected. The existing
coding retry count is preserved. One evidence-only review is allowed.
If it fails, the task returns to NEEDS_HUMAN. A PASS still requires evidence
for every original criterion. This tool does not approve screenshots or
start the next phase.

## Screenshot reports

The worker may commit up to 20 PNG or JPEG screenshots in the project,
for example `artifacts/phase-1-mobile.png`. Remove sensitive information
before committing. Each image is limited to 20 MiB. Prefer a few relevant,
compressed screenshots to reduce storage and review costs.

Pass project-relative paths in the optional `images` argument of
`submit_report`. The server verifies each image against the committed
revision and records its SHA-256 and size. The reviewer claims the task,
reads `get_git_diff`, then calls `get_report_image` with the same lease
token and an attached image path. The tool returns native MCP image content.
The client must support displaying image tool results for visual review.

Reload the MCP connection in both desktop apps to expose the new tools.

Open the same Git project in both desktop apps. Plan in Codex first. In the
intended Codex chat, bind the project with `bind_codex_thread`, using that
chat's thread ID and the agreed plan. A binding is stored per Git root.
Updating the plan with the same ID is allowed. Changing the bound chat requires
an explicit migration.

Give cc-haha the following prompt in the project session.

> Use Claudex Mcp for this project. Read get_project_context first
> and follow the agreed plan. Create each phase as a task with explicit
> acceptance criteria. Claim it as worker, implement it, run relevant checks,
> and commit only your changes. Submit the report with the commit ID. Check
> chat_notification. If the message was delivered or queued, call
> wait_for_review once and keep the tool call open. Do not poll with repeated
> model calls. On INSTRUCTION_READY, claim the task again and implement the
> returned next_prompt. On PASSED, proceed to the next agreed phase. On
> NEEDS_HUMAN, AWAITING_HUMAN_APPROVAL, a failed notification or WAIT_TIMEOUT,
> report the issue and stop safely. Do not use Computer Use or ask the owner
> to relay reports. Do not modify other projects.

In the bound Codex chat, review the actual local diff against the saved plan
and conversation. Claim the task as reviewer, read get_git_diff, and call
submit_review with evidence for every criterion on PASS or a scoped
next_prompt on FAIL. Use BLOCKED when owner approval is needed.

The default wait is two hours, capped at 24 hours. It uses asynchronous local
checks and makes no model calls while waiting. A client may impose a shorter
timeout or cancel the call. WAIT_TIMEOUT leaves the report in the queue.
The server uses the installed Codex command to queue and resume the bound
thread. A queued message is not proof of a completed review. If resume is
blocked by another active writer, the desktop may need to finish its current
turn before it can process the message. Check the actual task status and
notification result. No scheduled task is installed.
