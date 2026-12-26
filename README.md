# Claudex MCP

<p align="center"><img src="docs/images/dashboard-v16.png" alt="Claudex MCP v1.6.0 dashboard" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a></p>

**Plan · Code · Review · Repeat.** Claudex MCP coordinates a planner/reviewer and a coding worker through a durable local task queue. The owner gives the plan once, follows progress in a live dashboard, and steps in when a decision is needed.

## What you get

- **Two clear roles.** Select a planner/reviewer and a coding worker per Git project. Both roles can use Claude Code, Codex, GitHub Copilot CLI, Cursor, or OpenCode through local MCP connections.
- **A plan that survives chat sessions.** Record the owner's approved plan and later decisions with their sources. Every task freezes its own criteria and plan snapshot.
- **A verifiable review loop.** The worker commits code and submits a report; the reviewer examines the committed diff and available evidence, then returns PASS, FAIL with a focused repair request, or an owner decision request.
- **An owner-friendly dashboard.** Simple view shows projects, progress, completed work, and decisions. Advanced view exposes technical details. Tasks use short IDs such as `MEKO-PHASE-1-A7K2`.
- **Standby and recovery.** Queue state persists across client exits. A connected worker can wait for new work or review without repeated model calls.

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

3. Open the **Git root of the project you want to build** in both agent sessions. Give every MCP call that project's absolute path. The planner/reviewer calls `handoff_preflight`, then `configure_agents` with the chosen agent IDs (`claude-code`, `codex`, `copilot-cli`, `cursor`, or `opencode`), the full owner-approved plan, and its source. Call `get_plan_ledger` to check recorded decisions.

4. The planner creates work with `create_planned_task` (instruction, acceptance criteria, and phase). The worker calls `wait_for_task`, claims the task, codes, commits, checks `report_preflight`, and calls `submit_report`. The reviewer calls `wait_for_review_task`, claims the review, checks `get_git_diff` and evidence, and calls `submit_review`. On FAIL, the worker follows the returned repair instructions and resubmits. On PASS, it returns to standby.

5. View the dashboard at [http://127.0.0.1:8766](http://127.0.0.1:8766). It starts when the MCP server connects. To run it separately, use `python service.py start`; check with `python service.py status`, and stop with `python service.py stop`. The dashboard's owner inbox records answers to pending questions. `get_owner_report` provides a readable progress report and image or file paths.

The bundled Claude Code plugin adds worker and reviewer skills. In Claude Code, run:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

Then use `/claudexmcp` for worker operations or `/reviewclaudexmcp` for reviewer operations. Register the MCP server separately as described above.

## How the handoff works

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

The reviewer can inspect committed PNG/JPEG screenshots. MP4, WebM, PDF, and TXT evidence is attached by committed path and must be opened with a suitable tool before claiming it was reviewed. Only a reviewer bound to a Codex chat can receive a push alert; other clients poll the queue. Standby cannot keep an agent app alive after that app exits. Reconnect, inspect queue and Git state, then resume; an expired worker lease requires owner confirmation before takeover.

Queue and plan data are stored locally under `%LOCALAPPDATA%\cc-handoff\projects` on Windows. Keep runtime state, caches, and local configuration out of Git.

## Release and documentation

- [v1.6.0 changelog](CHANGELOG.md)
- [Agent support and session behavior](docs/AGENT-SUPPORT.md)
- [Owner-approved v1.6.0 scope](docs/OWNER-PLAN-1.6.md)
- [MIT license](LICENSE)
