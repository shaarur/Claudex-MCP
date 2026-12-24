---
name: runclaudexmcp
description: Resume the Claudex MCP worker on an instruction that was already given but stopped mid-run. Use when the owner asks to continue/restart a previously assigned Claudex MCP task.
arguments:
  - project
---

# Run Claudex MCP

Resume a previously issued instruction that stopped mid-run — continue, do
not restart from scratch.

## Step 0 — Guard
If Claudex MCP tools are not available in this session, stop and tell the
owner how to register the server; do nothing else.

## Step 1 — Preflight
Run `handoff_preflight` on `$project` (or the session's Git repo), then
`get_handoff_status`. State in one sentence which task is unfinished and at
what stage it stopped (unclaimed / lease held / report submitted / FAIL).

## Step 2 — Confirm with the owner
Use AskUserQuestion (chips; numbered fallback) for every question here:
- If several instructions stopped mid-run, list them as options
  ("1. <title> — <stage>", "2. …") and let the owner pick.
- Single task: options like **1. Resume '<title>'** — "continue from stage
  <stage>" / **2. No, stand by** — "leave it untouched".
Proceed only after a yes. If no unfinished instruction exists, say so and
suggest `/waitclaudexmcp` instead — never invent a task.

## Step 3 — Recover
- Lease expired / worker died → `recover_task` (owner must confirm the old
  worker is stopped).
- Report already submitted → `wait_for_review` and handle the verdict first;
  do not redo finished work.
- FAIL with `next_prompt` → that is the resume point.

## Step 4 — Continue, then stand by
Claim as worker and finish the instruction against the same criteria, commit,
`submit_report`, `wait_for_review`, and loop on FAIL until PASS,
NEEDS_HUMAN, or an owner gate. After PASS, do NOT end the session — return
to standby polling (like `waitclaudexmcp` Step 3) and keep waiting for the
next instruction. The chat stops only on owner request (`/stopclaudexmcp`).
