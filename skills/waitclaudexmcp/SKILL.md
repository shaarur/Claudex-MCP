---
name: waitclaudexmcp
description: Start the Claudex MCP worker loop for this project and stand by in wait_for_instruction mode, ready to claim and execute new tasks. Use when the owner says to run/standby/wait on Claudex MCP.
---

# Wait Claudex MCP

Put this project's Claudex MCP worker into standby: connected, idle, waiting
for new instructions without burning model calls.

1. Run `handoff_preflight` with the absolute Git project path. Fix what it
   reports (Git state, binding) before continuing; call `get_project_context`
   and follow the agreed plan.
2. `claim_task` as worker. If no task is available, go straight to step 3.
3. Call `wait_for_instruction` (pass the last `instruction_id` if one was
   already received). This is the standby state — no model calls happen while
   waiting.
4. On `INSTRUCTION_READY`: claim as worker again, then execute the
   instruction with normal project tools:
   - Follow the instruction's acceptance criteria exactly.
   - Edit files, `git commit` (the pre-commit hook bumps VERSION), then
     `submit_report` with the head commit.
   - Call `wait_for_review`. On PASS, return to step 3. On FAIL, fix per
     `next_prompt` and resubmit. On NEEDS_HUMAN or a scope change, stop and
     tell the owner.
5. Stop only on PASSED+STOP, explicit `stop=true`, or an owner gate. To
   switch off later, use `/stopclaudexmcp`.
