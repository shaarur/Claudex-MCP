# AUDIT.md — Claudex Mcp Quality Scorecard

## Quality Score: 9.1/10
Last checked: 2026-12-24 15:05
Tests passing: 83/83 (70 pytest + 13 vitest)
Console errors on live dashboard: 0
AI smell: 0 items remaining

## Inventory

| Surface | Count | Status |
|---|---|---|
| MCP tools (global_server.py) | 30 | pass (covered by pytest) |
| Dashboard API endpoints (/api/queue, /api/diff, /api/image, /api/tailscale) | 4 | pass |
| Static SPA + SPA fallback | 1 | pass |
| UI components (src/components) | 15 | pass (13 vitest + manual click-through) |
| Queue core (queue_core.py) | — | pass |

## Issue Log

### 1. Dashboard favicon 404 (console error on every load)
- Observed: `GET /favicon.ico → 404` on every page load.
- Fix (1 attempt): inline SVG data-URI icon in `index.html`, rebuilt dist.
- Verified: fresh navigation, console 0 errors. PASS.

### 2. All audit-log timestamps showed "unknown"
- Observed: every entry in the inspector's Activity Log showed "unknown" instead of a time.
- Cause: queue events table stores its time in column `at`; the dashboard only looked for
  `created_at/ts/timestamp/occurred_at`, and the frontend cannot parse raw epoch floats.
- Fix (1 attempt): `normalize_events` now reads `at` and converts epoch seconds to ISO UTC.
- Verified: 127/127 live events have timestamps; inspector shows "2026-12-22 05:07 UTC".
  Regression assertion added to test_dashboard.py. PASS.

### 3. delete_stale_tasks KeyError 'id' (fixed earlier today, same session)
- Cause: tool read `p['id']`; payload key is `phase_id`. Force-delete always failed.
- Fix: 3 sites use `p['phase_id']`. Covered by suite. PASS.

## Security Review (Phase 8+10)
- Access gating: loopback only; tailnet clients require `X-Dashboard-Token` (secrets.token_hex).
  Host header validated. PASS.
- Path traversal: null-byte/backslash/`..` rejected; static files resolved and checked with
  `is_within(dist)`; image paths validated against the committed git tree + sha256. Verified
  live: `--path-as-is /../etc/passwd → 403`, encoded traversal → Forbidden. PASS.
- Read-only: all mutating HTTP verbs return 405. PASS.
- Note (accepted): tailnet token may be supplied via `?token=` query param for phone access;
  it can appear in local logs (logging disabled unless CLAUDEX_DASHBOARD_LOG=1). Accepted trade-off.

## Performance (Phase 9)
- Snapshot cache added today: cached requests ~2.5 ms vs 50–200 ms rebuild; invalidated by
  any queue/binding file change. UI polls every 15 s with in-flight guard and pause rules. PASS.

## Proof Round
- Fresh full-page screenshot of dashboard home: `.deep-audit/screenshots/dashboard-home.png`
- Inspector screenshot (diff + criteria + fixed timestamps): `inspector-activity-log.png`
- Live endpoint probes: queue 200, unknown diff/image 400 (graceful), unknown api 404,
  traversal 403, SPA fallback 200 (serves index.html, not files). All as designed.
- Console errors: 0. Tests: 83/83.

## Needs Human
- None.

## Last Session
Date: 2026-12-24 15:05
Phase: Full audit (0,1,2,5,8,9,10 condensed)
Progress: 2 new bugs fixed (favicon, event timestamps) + earlier phase_id fix verified
Next: nothing outstanding; rerun audit after next feature batch
Quality score: 9.1/10
