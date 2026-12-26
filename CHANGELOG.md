# Changelog

## [1.6.0] - 2026-12-26

### Added

- Project-level planner/reviewer and coding worker selection for five local clients: Claude Code, Codex, GitHub Copilot CLI, Cursor, and OpenCode.
- Versioned owner plan and decision ledger, with conversation sources, attachment references, and task-specific plan snapshots.
- Short generated task IDs, for example `MEKO-PHASE-1-A7K2`.
- Queue polling for non-Codex reviewers, readable owner reports, and committed media references alongside screenshot evidence.
- Owner decision inbox on the dashboard, plus agent heartbeat and lease signals.
- Task selection and deletion flow, reviewer skill, and standby/recovery guidance in the Claude Code plugin.

### Changed

- Kept the dashboard's dark visual style while making Simple the default owner view and moving technical details to Advanced.
- Reworked the English, Malay, and Indonesian READMEs with installation and end-to-end usage instructions.
- Updated the README cover image for the v1.6.0 dashboard.
- Removed obsolete audit notes, old dashboard images, and outdated built assets.

### Operational limits

- The task queue, plans, and reports persist across client exits, but Claudex does not restart an exited agent application.
- Push notification to a bound chat is available for a Codex reviewer. Other reviewers poll the queue.
- Video and document evidence is recorded by Git path; a reviewer needs a suitable tool to inspect its contents.
