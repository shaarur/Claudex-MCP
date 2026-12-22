# Claudex Mcp

The global `claudex-mcp` entry in `~/.claude.json` and
`~/.codex/config.toml` points to `global_server.py`. Reload the MCP
connection in both desktop apps after changing its configuration.

Each tool accepts an absolute Git project path. Queues and plans are stored
per Git root under `%LOCALAPPDATA%\cc-handoff\projects`. Existing bindings
and task history remain available after the name change.

See [CHAT-HANDOFF.md](CHAT-HANDOFF.md) for setup and the worker prompt.
`wait_for_review` waits locally without model calls. Notification delivery
still depends on the bound Codex chat and its availability.

Reports may include up to 20 committed PNG/JPEG files, at most 20 MiB
each, using the `images` argument of `submit_report`. Reviewers can
retrieve native MCP image content with `get_report_image`. See
[CHAT-HANDOFF.md](CHAT-HANDOFF.md) for the workflow.
