---
name: stopclaudexmcp
description: Immediately stop the Claudex MCP worker and its dashboard service. Use when the owner asks to stop/turn off Claudex MCP.
---

# Stop Claudex MCP

Stop everything Claudex MCP related, immediately. This one does not ask —
stopping is always safe.

1. If a worker loop is active in this session, finish only up to a safe point
   (no half-written commits), then exit it. Do not claim new work.
2. If this session holds a task lease, note the stage in your report so
   `/runclaudexmcp` can resume later; submit the report only if work is done.
3. Send `send_instruction` with `stop=true` for any waiting worker task owned
   by this session, if one exists.
4. Stop the dashboard: `python service.py stop`, then verify with
   `python service.py status` (`"running": false`).
5. Report: what was running, what stopped, any task left mid-flight and its stage.
