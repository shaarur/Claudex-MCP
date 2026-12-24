# Claudex MCP

<p align="center">
  <img src="docs/images/dashboard-v15.jpeg" alt="Claudex MCP dashboard" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.ms.md">Bahasa Melayu</a> · <a href="README.id.md">Bahasa Indonesia</a>
</p>

**AI Agent Handoff & Review Coordinator** — a local MCP server that connects
your AI coding agents with a reviewer chat through a durable local queue,
with a live read-only dashboard.

## Why Claudex MCP exists

If you work with AI coding agents every day, you know the routine: the agent
edits code, you ask it to report what it did, you paste that report to another
chat for review, the reviewer finds problems, you paste the feedback back...
all by hand, all mixed into one chat's memory until context turns to soup.

Claudex MCP removes that relay work:

- **You stop being the messenger.** The worker submits its report against a
  real Git commit; the reviewer reads the actual committed diff and answers
  PASS or FAIL with evidence. Nothing is relayed by hand.
- **One clean memory per task.** Tasks live in a local queue, not in a chat's
  context. Started a session and its memory is a mess? Open a new chat in the
  same folder, stand by, and continue where the work left off.
- **Real accountability.** Every verdict is grounded in the committed diff,
  the audit trail is kept, and lease locks mean no two agents ever edit the
  same task at once.
- **You watch everything in one place.** A read-only dashboard shows every
  project, lock, verdict and approval gate — on your desktop or your phone.

It was built for the pairing of Claude Code (cc-haha) as the worker and Codex
Desktop as the reviewer — but the queue is agent-agnostic.

<p align="center">
  <img src="docs/images/flow-agents.jpeg" alt="Claudex MCP architecture" width="100%">
</p>

## Features

- **Task board with frozen criteria** — the planner locks acceptance criteria
  and a plan snapshot; the worker claims a lease and reports against a Git head.
- **Real evidence review** — reviewers read the actual committed diff and
  sha256-verified screenshots, then return PASS / FAIL (scoped repair) /
  NEEDS_HUMAN.
- **Read-only dashboard** — queue overview, locks, review history and projects
  on `127.0.0.1:8766`, desktop and mobile layouts.
- **Monitor from your phone** — Tailscale QR in one click, with token-gated
  tailnet access.
- **Operator skills (Claude Code plugin)** — `/claudexmcp` asks what you want
  (chips menu), then runs the right flow: wait, resume, discard, status, stop.
- **Agent-agnostic** — works with any MCP-capable coding agent.

<p align="center">
  <img src="docs/images/plugin-menu.jpeg" alt="Claudex MCP plugin menu" width="100%">
</p>

## How it works

1. The planner creates a task with frozen acceptance criteria and a plan snapshot.
2. The worker claims a lease, edits code with its normal tools, commits, and
   submits a report against a Git head (optionally with committed screenshots).
3. The server notifies the bound reviewer chat; the reviewer reads the real
   committed diff and returns PASS with evidence, or FAIL with a scoped repair.
4. `wait_for_review` / `wait_for_instruction` keep the worker available without
   model calls; the worker stops only on explicit outcomes or owner gates.

<p align="center">
  <img src="docs/images/handoff-chats.jpeg" alt="Worker and reviewer chat handoff" width="100%">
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

Register the server in your MCP client with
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
`http://<tailscale-ip>:8766` on your phone. Tailnet clients must present the
token printed by `python service.py start`; loopback on the PC needs no token.

<p align="center">
  <img src="docs/images/tailscale-qr-mobile.jpeg" alt="Tailscale QR phone monitoring" width="100%">
</p>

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
| Junie · Kiro · Trae AI | IDE agents | yes (documented) |

One Git folder = one task queue, taken in turns: lease locks allow one active
worker per task, and several tasks can queue up — but work them sequentially
to keep state clean.

## Operator skills (Claude Code plugin)

Install the bundled skills into Claude Code:

```text
/plugin marketplace add shaarur/Claudex-MCP
/plugin install claudex-mcp-tools@claudex-mcp
```

Then just type `/claudexmcp` (or say "run claudex") — it asks what you want
with a clickable menu and runs the right flow:

| Command | What it does |
|---|---|
| `/claudexmcp` | Asks the mode (chips menu: wait / run / discard / stop) |
| `/waitclaudexmcp` | Start the worker and stand by for new instructions |
| `/runclaudexmcp` | Continue a task that stopped mid-run |
| `/discardclaudexmcp` | Delete the old instruction, then stand by |
| `/statusclaudexmcp` | Read-only status report (worker, lease, verdict, dashboard) |
| `/stopclaudexmcp` | Shut down the worker & dashboard immediately |

## Security model

- The server never edits project files; the worker does, through its own tools.
- Writes are confined to the queue under `%LOCALAPPDATA%\cc-handoff\projects`.
- Git writes: only an empty baseline commit in `prepare_project` (explicit opt-in).
- Reviewers see the committed diff and sha256-verified screenshots; nothing else.
- Notifications go to the bound Codex thread via the `codex` CLI; ambiguous
  bindings are refused, never guessed.
- Client access is gated to loopback plus the tailnet (100.64/10) with a token
  for tailnet clients; everything else is refused, and non-IP Host headers are
  rejected.

## Docs

- `CLAUDEX-HANDOVER.md` — architecture, code map, validation, operating boundaries.
- `CHAT-HANDOFF.md` — the operational workflow (worker prompt, recovery, evidence).

## Version

`VERSION` holds the release version; a local pre-commit hook bumps the patch
number on project commits (enable with `git config --local core.hooksPath .githooks`).
Tags `v*` auto-publish a GitHub Release with the tag message as notes.

## License

[MIT](LICENSE)
