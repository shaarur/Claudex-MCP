# Claudex Mcp — maintainer handover

## Mission

cc-haha is the coding worker. Codex Desktop is the planner and reviewer.
Claudex Mcp connects them through a local queue so the owner can follow the
same project plan without relaying reports. The owner approves changes of
scope and sensitive actions. Keep the project global across Git projects.

## Source and installation

The installed server is `global_server.py` in this repository (clone it
anywhere; queue data stays under `%LOCALAPPDATA%\cc-handoff\projects`).

The desktop MCP entries are named `claudex-mcp` in
`~/.claude.json` and `~/.codex/config.toml`. Both point at the same
Python executable and server script. Reload the MCP connection after changes.
Do not print or copy other configuration entries or credentials.

This directory is not currently a Git repository. Do not initialize Git,
stage trial data or move the installed server without owner authorization.
For a future Git migration, preserve the configured absolute path or update
both entries with backups. Exclude local state, logs, generated files and
private data before staging.

## Code map

| File | Responsibility |
|---|---|
| `global_server.py` | FastMCP STDIO tools, Git snapshots, plan binding, evidence validation, Codex notifications, dashboard registration |
| `queue_core.py` | SQLite state machine, leases, idempotency, notification outbox, instruction wait and owner gates |
| `service.py` | Managed dashboard lifecycle (single instance, crash recovery, explicit stop) and queue backup |
| `dashboard.py` | Read-only HTTP server: the built React dashboard, `/api/queue`, `/api/diff`, `/api/image` |
| `src/`, `dist/` | The React dashboard source and its committed build |
| `test_*.py` | Offline unit and real STDIO protocol tests |
| `CHAT-HANDOFF.md` | Current setup, review, image and recovery workflow |
| `GLOBAL.md` | Installation and naming summary |

The queue is under `%LOCALAPPDATA%\cc-handoff\projects`, partitioned by
Git root and task ID. Preserve this directory. It contains project plans,
task history and Codex bindings. Never edit live SQLite state by hand.
The old `cc-handoff` directory name remains for compatibility.

## Current behavior

- `handoff_preflight` checks Git, baseline and binding. `prepare_project`
  initializes Git only when explicitly requested and never stages user files.
- `bind_current_codex_chat` uses the server's CODEX_THREAD_ID when available.
  Otherwise bind the actual intended thread via `bind_codex_thread`.
  Bindings cannot be silently replaced. Plans have hashes and versions.
- `create_task` freezes the plan and acceptance criteria. Optional
  `required_images` and `require_images` enforce evidence requirements.
- The worker claims a lease, edits and commits its own changes, runs
  `report_preflight` and calls `submit_report`. The reviewer claims the
  report, reads `get_git_diff` and submits evidence or a scoped repair.
- `wait_for_review` waits locally. Notifications are tracked through
  sending, queued, acknowledged and completed. Definitely unsent messages
  can retry with backoff up to three attempts. Unknown or queued messages
  are not blindly resent.
- PNG/JPEG screenshots must be committed regular files. Up to 20 files,
  20 MiB each, are supported. `get_report_image` returns native MCP image
  content. Required images must be fetched before PASS. Fetching does not
  establish that a human inspected the image.
- `attach_review_evidence` permits one owner-authorized evidence-only
  review from NEEDS_HUMAN. It rejects code changes and preserves the
  coding retry count.
- `recover_task` handles expired reviewer leases. A writer whose lease
  expired requires owner confirmation that the old worker stopped before
  resuming. `request_owner_approval` and `record_owner_decision` record
  decisions. Confirmation flags are caller attestations.
- `get_handoff_status` reports timings, repair counts, plan version and
  notification state. No model is called for status or waiting. A queued
  Codex message can still wait behind an active writer.
- `wait_for_instruction` keeps the worker available between phases. Each
  instruction carries an `instruction_id`; a reconnect passes the last one
  handled and gets `ALREADY_HANDLED` instead of a repeat. `send_instruction`
  delivers planner instructions or a STOP to an idle task only. New work
  after PASS needs explicit criteria and the current Git baseline and is
  archived in `history`. Timeout, STOP and expired-lease recovery do not
  create tasks, claims or reports.

## Validation

From this directory run:

```powershell
python -m unittest -q test_v2 test_evidence_review test_images test_global_wait test_queue test_setup test_dashboard test_instruction_wait test_service test_notification_delivery
```

The latest run passed 55 tests, including STDIO image transfer, STDIO
instruction waiting (timeout, resume, STOP), dashboard endpoints, service
lifecycle and simulated notification and recovery cases. Tests use temporary
repositories and mocked notifications.
Desktop delivery after a restart has not been proven end to end.
Python may emit a Pydantic lifespan warning during tests.

## Next work — local dashboard

The owner liked the dashboard concept. No dashboard has been built yet.
Start with a read-only localhost dashboard at `127.0.0.1:8766` that reads the
existing queue without changing it. Show projects, tasks, timelines,
notification acknowledgments, reviews, screenshots, pending approvals and
counts. Refresh locally without model calls. Prefer the Python standard
library and simple HTML/CSS/JS. Keep the dashboard separate from STDIO
transport so stdout remains reserved for MCP.

Validate image paths against the stored report and Git revision. Do not expose
arbitrary files, secrets, raw lease tokens or full logs. Bind to loopback,
validate origins and avoid write endpoints in the first version. Owner
approval actions can be planned separately with authentication and CSRF
protection. Do not add cloud hosting, paid APIs, deployment or new model calls.

## Operating boundaries

Only modify Claudex Mcp files in this directory for maintenance. Do not modify
MekoChat, Dify, other projects, desktop chat bindings or live task state without
an explicit owner decision. No push, deployment or paid model test by default.
Use temporary Git repositories for tests. Report changes, test results,
limitations and the next decision in the cc-haha session.
