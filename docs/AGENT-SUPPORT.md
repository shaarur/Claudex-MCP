# Claudex MCP 1.6.0 agent support

Claudex uses one local Git project queue for two roles: planner/reviewer and
coding worker. The MCP protocol is shared; the client's CLI, permissions and
session lifecycle remain client-specific.

| Local client | MCP queue | Planner/reviewer | Worker | Review alert |
| --- | --- | --- | --- | --- |
| Claude Code | stdio | Queue polling | Queue polling | Queue polling |
| Codex | stdio | Queue polling | Queue polling | Bound Codex chat push or polling |
| GitHub Copilot CLI | stdio | Queue polling | Queue polling | Queue polling |
| Cursor local IDE/CLI | stdio | Queue polling | Queue polling | Queue polling |
| OpenCode | stdio | Queue polling | Queue polling | Queue polling |

Register this repository's `global_server.py` as a local stdio MCP server in
each chosen client. Run it with the same Python environment as `requirements.txt`.
Both clients must use the same local user profile and absolute Git project path.
Cloud-hosted agents cannot reach this local stdio server unless they run on the
same machine or a separate remote transport is added.

Start in the planner/reviewer client. Call `handoff_preflight`, then
`configure_agents` with the owner-approved plan and the two chosen agent IDs:
`claude-code`, `codex`, `copilot-cli`, `cursor`, or `opencode`. Record later
owner decisions with `append_plan_decision`, naming the conversation source
and optional attachment paths or links. `get_plan_ledger` shows every source.
Create work with `create_planned_task`. The worker calls `wait_for_task`,
claims the task, commits the changes, sends `submit_report`, and waits for
review. A non-Codex reviewer calls `wait_for_review_task`, claims the report,
reads `get_git_diff`, inspects evidence, and calls `submit_review`. After a
verdict, `get_owner_report` supplies plain-language progress and evidence
locations for the owner.
The dashboard owner inbox can answer a pending question directly. It records
the answer in the task queue and versioned plan. Agent heartbeat times are
signals from MCP calls, not proof that an external application is alive.

The bundled Claude Code plugin provides `/claudexmcp` for a worker and
`/reviewclaudexmcp` for a planner/reviewer. Other clients can follow the
same workflow through their MCP tools and instructions.

## Session boundary

Queue data, plan versions and reports survive a client exit. Standby calls
hold an *open* client turn but cannot restart an application that has exited.
Version 1.6.0 does not launch or resume all five clients automatically. On a
reconnected client, read the queue and Git state before claiming work. An
expired writer lease requires owner confirmation that the old worker stopped.

## Evidence

PNG and JPEG report images are verified against committed Git blobs and can be
opened in the dashboard. `evidence_files` accepts committed MP4, WebM, PDF and
TXT paths. These are references for a reviewer with a suitable local or MCP
media tool; Claudex does not inspect their contents automatically. The owner
report provides paths when inline display is unavailable.
