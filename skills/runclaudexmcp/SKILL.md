---
name: runclaudexmcp
description: Resume the Claudex MCP worker on an instruction that was already given but stopped mid-run. Use when the owner asks to continue/restart a previously assigned Claudex MCP task.
---

# Run Claudex MCP

Resume work on a previously issued Claudex MCP instruction that stopped
mid-run (session ended, worker died, owner interrupted).

1. Run `handoff_preflight` with the absolute Git project path, then
   `get_handoff_status` for the task. Read what stage it reached:
   unclaimed / claimed with an active lease / report submitted awaiting
   review / FAIL with a repair prompt.
2. Recover state before touching code:
   - Lease expired or worker died → `recover_task` (owner must confirm the
     old worker is stopped; ask if unsure).
   - Report already submitted → `wait_for_review` and handle the verdict
     first; do not redo finished work.
   - FAIL with `next_prompt` → that is the resume point.
3. Claim as worker and continue the instruction from where it stopped,
   against the same acceptance criteria and base commit as before.
4. Commit and `submit_report` against the new head, `wait_for_review`, and
   loop on FAIL until PASS, NEEDS_HUMAN, or an owner gate.

If no prior instruction can be found, tell the owner and offer
`/waitclaudexmcp` instead of inventing a task.
