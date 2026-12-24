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
Use AskUserQuestion so the modes appear as clickable chips; also number them
in the question text ("1. Run / resume …") and accept a bare number (1–4) or
the mode name as the answer, so clients without the chip UI still work.
First give a one-line intro, e.g.:
"Claudex MCP tracks your AI agent tasks through the dashboard. What would you like to do?"
Then ask:

1. **Mode** — always show ALL FIVE options, in this order, with these
   descriptions (never omit any, even if it seems irrelevant):
   - **Wait / standby** — "Start the worker and wait for new instructions; leave the old one untouched"
   - **Run / resume** — "Continue the task that stopped halfway: work, commit, submit for review"
   - **New link** — "Attach this new chat to the project as its worker (old worker chat stopped); the Codex reviewer chat stays untouched"
   - **Discard & wait** — "Delete the old instruction, then stand by for a new one"
   - **Stop** — "Shut down the worker & dashboard immediately"
2. **Project** — the project path. If `$project` was given, confirm it; if this
   session's cwd is the right Git repo, offer it as the default; otherwise ask.

## Step 2 — Execute
Follow the chosen skill's full flow: `waitclaudexmcp`, `runclaudexmcp`,
`linkclaudexmcp`, `discardclaudexmcp`, `cleantasksclaudexmcp`, or
`stopclaudexmcp`.

## Turn-end rules (prevent silent session death)
The turn may ONLY end when:
- the owner chose **Stop** (stopclaudexmcp), or
- a step genuinely needs owner input (confirmation question asked, or
  NEEDS_HUMAN reached), or
- the owner invoked `/statusclaudexmcp` (one-shot report by design).
Everything else — standby, waiting for a task, post-PASS idle — stays inside
the turn via the `wait_for_task` loop (see waitclaudexmcp Step 3). Never end
a turn with just a status message like "waiting for the planner..." — that
kills the session.
