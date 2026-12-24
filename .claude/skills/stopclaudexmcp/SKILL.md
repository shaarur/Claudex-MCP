---
name: stopclaudexmcp
description: Immediately stop the Claudex MCP worker and its dashboard service. Use when the owner asks to stop/turn off Claudex MCP.
---

# Stop Claudex MCP

Stop everything Claudex MCP related on this machine, immediately.

1. If a worker loop is active in this session, finish the current step only
   up to a safe point (do not leave a half-written commit), then exit it.
   Do not claim new work.
2. If this session holds a task lease, release it cleanly: either submit the
   report if work is complete, or tell the owner the task is paused mid-run
   and note the stage (so `/runclaudexmcp` can resume later).
3. Send `send_instruction` with `stop=true` for any waiting worker task
   owned by this session, if one exists.
4. Stop the dashboard service:

   ```powershell
   python service.py stop
   ```

   This is the only supported way it goes down. Verify with
   `python service.py status` (expect `"running": false`).

5. Report to the owner: what was running, what was stopped, and any task
   left mid-flight with its stage for later resume.
