# Claudex MCP 1.6.0 maintainer handover

Claudex is a local MCP queue between an owner-selected planner/reviewer and
coding worker. Five client IDs are supported: Claude Code, Codex, GitHub
Copilot CLI, Cursor local and OpenCode. The queue and dashboard are provider
neutral; only Codex has the existing bound-chat push integration. See
`docs/AGENT-SUPPORT.md` for the exact support boundary.

| File | Responsibility |
| --- | --- |
| `global_server.py` | MCP tools, project bindings, Git and evidence checks, review notification |
| `queue_core.py` | SQLite task state, leases, review verdicts, owner gates, standby waits |
| `service.py` | Dashboard service lifecycle and queue backup |
| `dashboard.py` | Read-only queue API, owner decision endpoint and static frontend |
| `plan_ledger.py` | Versioned plan sources, attachments and owner decisions |
| `src/`, `dist/` | Dashboard source and committed build |
| `skills/`, `.claude/skills/` | Claude Code operator flows |
| `test_*.py` | Queue, MCP, dashboard and service checks |

The live state lives under `%LOCALAPPDATA%\cc-handoff\projects`, keyed by Git
root and task ID. Its existing directory and binding filename are retained
for compatibility. Never commit this state, caches, private configuration or
credentials. Use the same Python environment and absolute server path for
both client registrations.

## Flow

1. `handoff_preflight` checks Git and binding. `configure_agents` stores the
   selected roles and full agreed plan. `append_plan_decision` adds later
   owner-approved decisions with a source. Plans are hashed and versioned.
2. `create_planned_task` creates a short project/phase ID and freezes criteria
   and plan snapshot. One worker can hold a lease in a Git project at a time.
3. The worker commits its changes and calls `report_preflight` and
   `submit_report`. The reviewer claims the report, reads `get_git_diff` and
   required images/media, and submits PASS evidence or FAIL repair steps.
4. `get_owner_report` and the dashboard expose readable progress, outcome,
   screenshots or media paths, and the next step. An owner decision pauses
   work; the dashboard can answer a pending question and record it in the
   task and plan ledger. Approval is an explicit caller attestation.
5. After PASS, the worker waits for another task. If its lease expires, the
   queue requires owner confirmation that the old writer stopped before a
   replacement worker can claim it. A client exit cannot be reversed by MCP.

Codex chat alerts use the existing notification outbox. All other reviewers
poll `wait_for_review_task`. Dashboard queue reads use read-only SQLite
connections and redact lease tokens. Its owner decision POST requires a
same-origin CSRF token; no other dashboard writes are exposed. PNG/JPEG images are verified committed blobs;
MP4/WebM/PDF/TXT evidence is a committed path only, to be inspected by the
reviewer's own media-capable tool.

## Validation

Run `python -m unittest discover -q`, `npm run lint`, `npm test -- --run`, and
`npm run build` from the repository. The 1.6.0 local run passed 76 Python and
13 frontend tests. These tests do not prove live end-to-end execution in all
five external agent applications. Automatic process restart for those clients
is outside the current implementation.

`VERSION` holds the release version. The local pre-commit hook increments a
patch for ordinary commits; an explicitly requested minor release should
stage its new `VERSION`. Enable the hook in a new checkout with
`git config --local core.hooksPath .githooks`.
