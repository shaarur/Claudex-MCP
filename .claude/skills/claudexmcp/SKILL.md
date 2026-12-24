---
name: claudexmcp
description: Claudex MCP control — asks which mode to run (wait/standby, resume a stopped task, or stop everything). Use when the owner mentions Claudex MCP in any way (run, start, standby, continue, resume, stop).
---

# Claudex MCP

One entry point for all Claudex MCP modes. Never guess the mode.

1. Ask the owner which mode (AskUserQuestion, exactly these options):
   - **Wait / standby** — start the worker and stand by for new instructions
   - **Run / resume** — continue an instruction that stopped mid-run
   - **Stop** — stop the worker and dashboard immediately
2. Execute the matching skill's full flow:
   - Wait → follow `waitclaudexmcp`
   - Run → follow `runclaudexmcp`
   - Stop → follow `stopclaudexmcp`
3. Stop only on PASS+STOP, NEEDS_HUMAN, an owner gate, or the owner saying
   stop. Never invent tasks and never leave a task mid-flight without
   reporting its stage.
