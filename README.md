# Claudex MCP

<p align="center">
  <img src="docs/images/hero-dashboard.jpeg" alt="Claudex MCP dashboard hero" width="100%">
</p>

**AI Agent Handoff, Task Board & Review Dashboard** — a local MCP server that
connects a coding agent (the worker) with a review agent (the planner/reviewer)
through a durable local queue, so neither has to relay reports to you by hand.

Built for the pairing of Claude Code (cc-haha) as the worker and Codex Desktop
as the reviewer, but the queue itself is agent-agnostic.

## Features

- **Task board with frozen criteria** — the planner locks acceptance criteria
  and a plan snapshot; the worker claims a lease and reports against a Git head.
- **Real evidence review** — reviewers read the actual committed diff and
  sha256-verified screenshots, then return PASS / FAIL (scoped repair) /
  NEEDS_HUMAN.
- **Read-only dashboard** — live queue overview, locks, review history and
  projects on `127.0.0.1:8766` (desktop and mobile layouts).
- **Monitor from your phone** — Tailscale QR in one click.
- **Operator skills** — Claude Code plugin with `/claudexmcp` mode menu.
- **Agent-agnostic** — works with any MCP-capable coding agent.

<p align="center">
  <img src="docs/images/dashboard-overview.jpeg" alt="Dashboard overview" width="80%">
</p>

## How it works

<p align="center">
  <img src="docs/images/handoff-flow.jpeg" alt="Handoff flow diagram" width="80%">
</p>

```
worker (cc-haha) ──claim/report──▶ SQLite queue ◀──review── planner (Codex)
                                        │
                                        ▼
                          read-only dashboard (127.0.0.1:8766)
```

1. The planner creates a task with frozen acceptance criteria and a plan snapshot.
2. The worker claims a lease, edits code with its normal tools, commits, and
   submits a report against a Git head (optionally with committed screenshots).
3. The server notifies the bound reviewer chat; the reviewer reads the real
   committed diff and returns PASS with evidence, or FAIL with a scoped repair.
4. `wait_for_review` / `wait_for_instruction` keep the worker available without
   model calls; the worker stops only on explicit outcomes or owner gates.

<p align="center">
  <img src="docs/images/review-loop.jpeg" alt="Coding agent and reviewer chat handoff" width="80%">
</p>

## Install

Requirements: Python 3.10+, Git, Node 18+ (only to rebuild the dashboard).

```powershell
git clone https://github.com/shaarur/Claudex-MCP.git
cd Claudex-MCP
python -m pip install -r requirements.txt
python -m unittest -q test_v2 test_evidence_review test_images test_global_wait test_queue test_setup test_dashboard test_instruction_wait test_service test_notification_delivery
npm install && npx vite build   # dashboard frontend
```

Register the server in your MCP client (both desktop apps) with
`claudex-mcp` → `global_server.py` (stdio). For a new project: open the Git
root, bind the planner chat with `auto_bind_codex_chat` (or `bind_codex_thread`),
then `create_task` and `claim_task` as worker.

## Dashboard

```powershell
python service.py start     # managed on 127.0.0.1:8766, opens the browser once
python service.py status
python service.py backup    # zip the queue state
python service.py stop      # explicit stop is the only way it goes down
```

GET/HEAD only, SQLite opened `mode=ro`, lease tokens redacted.
Endpoints: `/api/queue`, `/api/diff` (the reviewed diff), `/api/image`
(committed report screenshots only, sha256-checked against the stored report)
and `/api/tailscale` (local Tailscale detection for the phone QR).

## Monitor from your phone (Tailscale)

Install [Tailscale](https://tailscale.com/download) on the PC and your phone
(same account), then click the phone icon in the dashboard Topbar: it detects
the local Tailscale IP and shows a QR code that opens
`http://<tailscale-ip>:8766` on your phone. Connections from the tailnet
(100.64/10) are accepted; everything outside loopback is still refused.

## Using with other agents

The queue is agent-agnostic: any MCP client can act as the worker or the
planner — register the server and call `create_task` / `claim_task` /
`submit_report` / `submit_review` as usual. Built-in chat notification and
auto-binding target Codex Desktop via the `codex` CLI; with other reviewers,
poll the queue manually (`get_task_status` / `get_git_diff` → `submit_review`).

Coding agents that work as the worker (requirement: a stdio MCP client plus
terminal and file-edit tools — no special integration needed):

| Agent | Type | MCP |
|---|---|---|
| Claude Code (cc-haha) | CLI | the reference pairing |
| Cline | VS Code / JetBrains / CLI | yes (stdio) |
| Roo Code | VS Code (Cline fork) | yes (stdio) |
| OpenCode | CLI | yes (stdio) |
| Cursor | IDE | yes |
| Windsurf (Cascade) | IDE | yes (stdio) |
| OpenHands | coding agent | yes |
| Warp | CLI | yes |
| GitHub Copilot agent | coding agent | yes |

Any other MCP-compatible agent works the same way: point it at
`global_server.py` (stdio), then follow the worker loop in `CHAT-HANDOFF.md`
(claim → edit → commit → `submit_report` → `wait_for_review`). Agents that
stray from that loop get FAIL verdicts and rework, like any worker.

## Operator skills (Claude Code plugin)

Install the bundled skills into Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

Gives you `/claudexmcp` (asks which mode: wait / resume / stop) plus
`/waitclaudexmcp` (standby for new instructions), `/runclaudexmcp` (resume a
task that stopped mid-run) and `/stopclaudexmcp` (stop worker and dashboard).

## Security model

- The server never edits project files; the worker does, through its own tools.
- Writes are confined to the queue under `%LOCALAPPDATA%\cc-handoff\projects`.
- Git writes: only an empty baseline commit in `prepare_project` (explicit opt-in).
- Reviewers see the committed diff and sha256-verified screenshots; nothing else.
- Notifications go to the bound Codex thread via the `codex` CLI; ambiguous
  bindings are refused, never guessed.
- Client access is gated to loopback plus the tailnet (100.64/10); everything
  else is refused, and non-IP Host headers are rejected.

## Docs

- `CLAUDEX-HANDOVER.md` — architecture, code map, validation, operating boundaries.
- `CHAT-HANDOFF.md` — the operational workflow (worker prompt, recovery, evidence).

## Version

`VERSION` holds the release version; a local pre-commit hook bumps the patch
number on project commits (enable with `git config --local core.hooksPath .githooks`).

## License

[MIT](LICENSE)
