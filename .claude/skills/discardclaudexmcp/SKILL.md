---
name: discardclaudexmcp
description: Discard the pending/old Claudex MCP instruction and stand by for a new one. Use when the owner asks to delete/cancel the old instruction, skip it, or reset and wait.
arguments:
  - project
---

# Discard Claudex MCP

Throw away the leftover instruction so the worker waits for something new.
Nothing gets executed and nothing is deleted from Git.

## Step 0 — Guard
If Claudex MCP tools are not available in this session, stop and tell the
owner how to register the server; do nothing else.

## Step 1 — Preflight
Run `handoff_preflight` on `$project` (or the session's Git repo), then
`get_handoff_status`. Report in one sentence what will be discarded:
"<title> at stage <stage>".

## Step 2 — Confirm
Ask: "Discard '<title>' and stand by? The instruction stays in history but
will not be worked." Proceed only after a yes. If there is no pending
instruction, say the queue is already clean and just go to Step 4.

## Step 3 — Discard
As planner, `send_instruction` with a short reset prompt such as:
"DISCARDED — skip this instruction. Stand by; new instructions will follow."
This supersedes the old pending instruction in the queue.

## Step 4 — Standby
Claim as worker if needed, then `wait_for_instruction` with the last
`instruction_id`. On the next real instruction: work it, commit,
`submit_report`, `wait_for_review`, and loop on FAIL until PASS,
NEEDS_HUMAN, or an owner gate.
