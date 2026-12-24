---
name: claudexmcp
description: Claudex MCP control — asks which mode to run (wait/standby, resume a stopped task, or stop everything) before doing anything. Use when the owner mentions Claudex MCP in any way (run, start, standby, continue, resume, stop).
arguments:
  - project
---

# Claudex MCP

Entry point. Never act before confirming with the owner.

## Step 0 — Guard
If Claudex MCP tools (`handoff_preflight`, `claim_task`, `wait_for_instruction`,
`submit_report`) are NOT available in this session: stop and tell the owner to
register the server (`claudex-mcp` → `global_server.py`, stdio) in the MCP
config and reload. Do not attempt anything else.

## Step 1 — Ask before acting
Use AskUserQuestion. First give a one-line intro, e.g.:
"Claudex MCP memantau task AI agent melalui dashboard. Apa yang anda nak buat?"
Then ask:

1. **Mode** (exactly these options, with these descriptions):
   - **Run / resume** — "Sambung task yang berhenti separuh jalan: kerja, commit, submit untuk review"
   - **Wait / standby** — "Mula worker dan tunggu arahan baharu; arahan lama dibiarkan dahulu"
   - **Stop** — "Matikan worker & dashboard serta-merta"
2. **Project** — the project path. If `$project` was given, confirm it; if this
   session's cwd is the right Git repo, offer it as the default; otherwise ask.

## Step 2 — Execute
Follow the chosen skill's full flow: `waitclaudexmcp`, `runclaudexmcp`, or
`stopclaudexmcp`. In every state, end your reply by stating what happens next.
Never invent tasks and never leave a task mid-flight without reporting its stage.
