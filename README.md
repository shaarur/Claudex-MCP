# Claudex MCP

**AI Agent Handoff & Review Coordinator**

<p align="center"><img src="docs/images/promo-hero.jpeg" alt="Claudex MCP v1.6.0 — planner, reviewer and coding worker connected through the local task queue" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a></p>

Plan · Code · Review · Repeat. Claudex MCP coordinates a planner/reviewer and a coding worker through a durable local task queue. The owner gives the plan once, follows progress in a live dashboard, and steps in only when a decision is needed.

## Why Claudex MCP exists

One AI chat writing code and then grading its own work is a weak loop: the same context that produced the bug decides whether it passed. Splitting the work across two agents fixes that, but chat-to-chat handoff is fragile — a copied plan, a lost commit, a review that silently never happened.

Claudex MCP exists to make that split durable:

- **Separate the doer from the judge.** The agent that codes is never the agent that approves.
- **Freeze the plan before work starts.** Acceptance criteria are locked when a task is created, so scope cannot drift mid-flight.
- **Review committed work, not chat claims.** The reviewer inspects the real Git diff and attached evidence.
- **Survive restarts.** Queue state, leases and the plan ledger live on disk. Closing a client does not lose the project.
- **Keep the human in charge.** The owner approves the plan and answers decisions; agents wait instead of guessing.

## Key features

- **Two clear roles.** A planner/reviewer and a coding worker per Git project, each on any supported agent.
- **A plan that survives chat sessions.** Approved plan and later decisions are recorded with their sources; every task freezes its own criteria and plan snapshot.
- **A verifiable review loop.** The worker commits and reports; the reviewer checks the committed diff and evidence, then returns PASS, FAIL with a focused repair, or an owner decision request.
- **An owner-friendly dashboard.** Simple view for progress and decisions, Advanced view for technical detail. Short task IDs such as `MEKO-PHASE-1-A7K2`.
- **Standby and recovery.** Queue state persists across client exits; a connected worker waits for work or review without repeated model calls.

## Supported agents

Any agent client that can register a local **stdio MCP server** can join a project as the planner/reviewer or the coding worker. The agent IDs below are the values passed to `configure_agents`:

| Agent | Agent ID | Typical role |
| --- | --- | --- |
| Claude Code | `claude-code` | Planner/reviewer or coding worker |
| Codex | `codex` | Planner/reviewer (push notifications) or coding worker |
| GitHub Copilot CLI | `copilot-cli` | Coding worker |
| Cursor | `cursor` | Planner/reviewer or coding worker |
| OpenCode | `opencode` | Coding worker |

<p align="center"><img src="docs/images/promo-roles.jpeg" alt="A Claude Code coding worker and a Codex reviewer chat exchanging submit_report and submit_review through the Claudex MCP server" width="100%"></p>

Both roles may run the same agent or different agents on the same machine and user profile. See [Agent support and session behavior](docs/AGENT-SUPPORT.md) for per-client notes.

## How the handoff works

<p align="center"><img src="docs/images/promo-workflow.jpeg" alt="Owner, reviewer, server and coding agent with PASSED, SEND REPORT, FAIL and NEEDS_HUMAN outcomes" width="100%"></p>

```text
Owner plan and decisions
         ↓
Planner/reviewer → planned task with frozen criteria
         ↓
Coding worker → Git commit + report + evidence
         ↓
Planner/reviewer → PASS / FAIL / owner decision
         ↓
Owner dashboard + readable report; worker waits for the next task
```

- **PASSED** — the committed work met every criterion; the task is approved.
- **SEND REPORT** — the worker commits, attaches evidence, and submits for review.
- **FAIL** — the reviewer returns a focused repair request; the worker fixes and resubmits.
- **NEEDS_HUMAN** — the reviewer escalates a decision to the owner instead of guessing.

The reviewer can inspect committed PNG/JPEG screenshots directly. MP4, WebM, PDF, and TXT evidence is attached by committed path and must be opened with a suitable tool before claiming it was reviewed. Only a reviewer bound to a Codex chat can receive a push alert; other clients poll the queue. Standby cannot keep an agent app alive after that app exits. Reconnect, inspect queue and Git state, then resume; an expired worker lease requires owner confirmation before takeover.

## Quick start

**Requirements:** Git, Python 3.10+, and two local MCP-capable agent sessions. Node.js 20.19+ or 22.12+ is needed only if you rebuild the dashboard.

1. Install the server:

   ```powershell
   git clone https://github.com/shaarur/Claudex-MCP.git
   cd Claudex-MCP
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. In **each** chosen agent client, register a local **stdio MCP server** named `claudex-mcp`. Set its command to the absolute path of `<Claudex-MCP>\.venv\Scripts\python.exe` and its argument to the absolute path of `<Claudex-MCP>\global_server.py`. Use the same machine, user profile, and Python environment for both clients. Replace `<Claudex-MCP>` with your actual checkout path. On macOS/Linux, use `<Claudex-MCP>/.venv/bin/python`.

3. Open the **Git root of the project you want to build** in both agent sessions. Give every MCP call that project's absolute path. The planner/reviewer calls `handoff_preflight`, then `configure_agents` with the chosen agent IDs, the full owner-approved plan, and its source. Call `get_plan_ledger` to check recorded decisions.

4. The planner creates work with `create_planned_task` (instruction, acceptance criteria, and phase). The worker calls `wait_for_task`, claims the task, codes, commits, checks `report_preflight`, and calls `submit_report`. The reviewer calls `wait_for_review_task`, claims the review, checks `get_git_diff` and evidence, and calls `submit_review`. On FAIL, the worker follows the returned repair instructions and resubmits. On PASS, it returns to standby.

5. View the dashboard at [http://127.0.0.1:8766](http://127.0.0.1:8766). It starts when the MCP server connects. To run it separately, use `python service.py start`; check with `python service.py status`, and stop with `python service.py stop`. The dashboard's owner inbox records answers to pending questions. `get_owner_report` provides a readable progress report and image or file paths.

## Claude Code plugin

The bundled plugin adds worker and reviewer skills plus an interactive onboarding menu. In Claude Code, run:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

<p align="center"><img src="docs/images/promo-before-after.jpeg" alt="Claudex MCP plugin AskUserQuestion menu with worker, reviewer, status and standby options" width="100%"></p>

Then use `/claudexmcp` for worker operations or `/reviewclaudexmcp` for reviewer operations. Register the MCP server separately as described above.

## Dashboard

<p align="center"><img src="docs/images/dashboard-v16.png" alt="Claudex MCP v1.6.0 dashboard" width="100%"></p>

Tasks use short IDs such as `MEKO-PHASE-1-A7K2`. Simple view shows projects, progress, completed work, and decisions; Advanced view exposes leases, retries and technical details.

## Where data lives

Queue and plan data are stored locally under `%LOCALAPPDATA%\cc-handoff\projects` on Windows. Keep runtime state, caches, and local configuration out of Git.

## Release and documentation

- [v1.6.0 changelog](CHANGELOG.md)
- [Agent support and session behavior](docs/AGENT-SUPPORT.md)
- [Owner-approved v1.6.0 scope](docs/OWNER-PLAN-1.6.md)
- [MIT license](LICENSE)
