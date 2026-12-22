"""Read-only local dashboard for the Claudex Mcp queue.

Serves a loopback-only page that reads %LOCALAPPDATA%\\cc-handoff\\projects and
never writes to it. No model calls, no write endpoints. Run:

    python dashboard.py            # http://127.0.0.1:8766
    python dashboard.py --open     # also open the browser
"""
import argparse
import hashlib
import html
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

STATE = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.local' / 'share'))) / 'cc-handoff' / 'projects'
HOST = '127.0.0.1'
PORT = 8766
PENDING = ('INSTRUCTION_READY', 'IN_PROGRESS', 'READY_FOR_REVIEW', 'IN_REVIEW', 'AWAITING_HUMAN_APPROVAL')

# Paths inside a task's JSON payload that are never shown (raw lease secrets).
REDACT = {'lease_token'}


def _redact(value):
    if isinstance(value, dict):
        return {k: ('[redacted]' if k in REDACT and v else _redact(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value


def _open(path):
    return sqlite3.connect(f'file:{Path(path).as_posix()}?mode=ro', uri=True, timeout=5)


def _tables(db):
    return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _git(path, *args):
    try:
        out = subprocess.run(['git', '-C', str(path), *args], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def _mtime(*sources):
    stamp = 0
    for src in sources:
        if isinstance(src, Path) and src.exists():
            stamp = max(stamp, src.stat().st_mtime)
    return stamp


def _key(*parts):
    """Stable DOM id for a details element so its open state survives a reload."""
    return hashlib.sha256('|'.join(map(str, parts)).encode()).hexdigest()[:16]


def _when(epoch):
    return time.strftime('%Y-%m-%d %H:%M', time.localtime(epoch)) if epoch else None


def _binding_line(bound):
    """Only the binding facts that exist; older bindings have no plan version or hash."""
    if not bound:
        return '<div class="muted">No Codex chat bound</div>'
    bits = [f'Bound chat <span class="mono">{_e(bound.get("thread_id"))}</span>']
    if bound.get('plan_version') is not None:
        bits.append(f'plan v{_e(bound["plan_version"])}')
    if bound.get('plan_hash'):
        bits.append(f'hash <span class="mono">{_e(bound["plan_hash"][:12])}</span>')
    return '<div class="muted">' + ' · '.join(bits) + '</div>'


def read_task(db_path):
    """Summarize one task DB. Tolerates older schemas without a notifications table."""
    db = _open(db_path)
    try:
        tables = _tables(db)
        row = db.execute('SELECT data FROM phase WHERE id=1').fetchone() if 'phase' in tables else None
        events = [dict(id=r[0], at=r[1], status=r[2], detail=r[3]) for r in
                  db.execute('SELECT id,at,status,detail FROM events ORDER BY id')] if 'events' in tables else []
        notice = None
        if row and 'notifications' in tables:
            n = db.execute('SELECT data FROM notifications WHERE report_id=?',
                           (json.loads(row[0]).get('report_id'),)).fetchone()
            notice = json.loads(n[0]) if n else None
    finally:
        db.close()
    if not row:
        return None
    p = _redact(json.loads(row[0]))
    report = p.get('report') or {}
    review = p.get('review') or {}
    marker = db_path.parent / (str(p.get('report_id')) + '.chat-notification.json')
    if notice is None and marker.exists():
        try:
            notice = json.loads(marker.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            notice = None
    return {
        'phase_id': p.get('phase_id'), 'status': p.get('status'), 'report_id': p.get('report_id'),
        'failure_count': p.get('failure_count', 0),
        'lease_owner': p.get('lease_owner'), 'lease_until': p.get('lease_until', 0),
        'plan_version': p.get('plan_version'), 'recovery_count': p.get('recovery_count', 0),
        'approval_reason': p.get('approval_reason'), 'expired_state': p.get('expired_state'),
        'evidence_only_review': bool(p.get('evidence_only_review')),
        'evidence_review_used': bool(p.get('evidence_review_used')),
        'next_prompt': p.get('next_prompt') if p.get('status') in ('INSTRUCTION_READY', 'NEEDS_HUMAN') else None,
        'prompt': p.get('prompt'), 'criteria': p.get('criteria') or [],
        'report': {k: report.get(k) for k in ('passed', 'summary', 'checks', 'base', 'head',
                                              'changed_files', 'diff_stat') if k in report},
        'images': [{k: i.get(k) for k in ('path', 'bytes', 'sha256')} for i in report.get('images', [])],
        'review': {k: review.get(k) for k in ('verdict', 'next_prompt') if k in review},
        'evidence': review.get('evidence') or {},
        'notification': ({k: (notice or {}).get(k) for k in ('state', 'attempts') if k in notice}
                         if notice else None),
        'events': events, 'updated_at': p.get('updated_at', 0), 'db_path': str(db_path),
    }


def _task_id(key):
    """The task ID is the sha256 of its text, so it cannot be reversed; show a prefix."""
    return key[:12]


def _project_label(folder):
    """Short display name: the first words of the bound plan, else a hash prefix."""
    binding = folder / 'codex-binding.json'
    if binding.exists():
        try:
            plan = json.loads(binding.read_text(encoding='utf-8')).get('project_plan', '')
            first = next((ln.strip('# ').strip() for ln in plan.splitlines() if ln.strip()), '')
            first = first.split('.')[0].strip()
            if first:
                words = first.split()
                short = ' '.join(words[:4])
                return short + ('…' if len(words) > 4 else '')
        except (OSError, ValueError):
            pass
    return folder.name[:12]


def read_project(folder):
    tasks = []
    for db in sorted(folder.glob('*.db')):
        try:
            task = read_task(db)
        except (sqlite3.Error, OSError, ValueError):
            task = None
        if task:
            task['task_id'] = _task_id(db.stem)
            tasks.append(task)
    tasks.sort(key=lambda t: t['updated_at'], reverse=True)
    binding = folder / 'codex-binding.json'
    bound = None
    if binding.exists():
        try:
            b = json.loads(binding.read_text(encoding='utf-8'))
            bound = {'thread_id': b.get('thread_id'), 'plan_version': b.get('plan_version'),
                     'plan_hash': b.get('plan_hash')}
        except (OSError, ValueError):
            pass
    counts = {}
    for t in tasks:
        counts[t['status']] = counts.get(t['status'], 0) + 1
    return {'key': folder.name, 'label': _project_label(folder), 'bound': bound,
            'git_root': None, 'git_head': None, 'counts': counts, 'tasks': tasks,
            'pending': sum(1 for t in tasks if t['status'] in PENDING),
            'updated_at': _mtime(folder, *folder.glob('*.db'))}


def project_activity(project):
    """Recent events across a project's tasks, newest first, with the task they belong to."""
    items = []
    for t in project['tasks']:
        for e in t['events']:
            items.append({'at': e['at'], 'status': e['status'], 'detail': e['detail'],
                          'task': t['phase_id'], 'task_key': t['task_id'], 'project': project['key']})
    return items


def project_reviews(project):
    """Review outcomes per task: verdict, report, and when it was submitted."""
    items = []
    for t in project['tasks']:
        if t['review'].get('verdict') or t['report']:
            items.append({'task': t['phase_id'], 'task_key': t['task_id'], 'project': project['key'],
                          'verdict': t['review'].get('verdict'), 'status': t['status'],
                          'at': t['updated_at'], 'summary': (t['report'] or {}).get('summary')})
    return items


def collect(state=STATE):
    projects = []
    for folder in sorted(Path(state).iterdir()) if Path(state).is_dir() else []:
        if folder.is_dir():
            try:
                projects.append(read_project(folder))
            except OSError:
                continue
    projects.sort(key=lambda p: p['updated_at'], reverse=True)
    totals = {}
    for p in projects:
        for status, n in p['counts'].items():
            totals[status] = totals.get(status, 0) + n
    activity = sorted((i for p in projects for i in project_activity(p)), key=lambda i: i['at'], reverse=True)
    reviews = sorted((i for p in projects for i in project_reviews(p)), key=lambda i: i['at'], reverse=True)
    approvals = [{'task': t['phase_id'], 'project': p['key'], 'task_key': t['task_id'],
                  'reason': t['approval_reason'] or t['next_prompt'] or '', 'status': t['status']}
                 for p in projects for t in p['tasks'] if t['status'] == 'AWAITING_HUMAN_APPROVAL']
    human = [{'task': t['phase_id'], 'project': p['key'], 'task_key': t['task_id'], 'status': t['status'],
              'reason': t['approval_reason'] or t['next_prompt'] or ''}
             for p in projects for t in p['tasks'] if t['status'] == 'NEEDS_HUMAN']
    health = {}
    for p in projects:
        for t in p['tasks']:
            notice = t['notification']
            if notice and notice.get('state'):
                health[notice['state']] = health.get(notice['state'], 0) + 1
    agents = {}
    for p in projects:
        for t in p['tasks']:
            if t['lease_owner']:
                agents[t['lease_owner']] = agents.get(t['lease_owner'], 0) + 1
    return {'generated_at': time.time(), 'state_dir': str(state), 'totals': totals,
            'pending': sum(p['pending'] for p in projects), 'projects': projects,
            'activity': activity, 'reviews': reviews, 'approvals': approvals, 'human': human,
            'notification_health': health, 'agents': agents}


def project_detail(key, state=STATE):
    """Full task view for one project. The key is a folder name, never an arbitrary path."""
    if not key or '/' in key or '\\' in key or '..' in key:
        return None
    folder = Path(state) / key
    if not folder.is_dir() or folder.parent.resolve() != Path(state).resolve():
        return None
    detail = read_project(folder)
    detail['plan'] = None
    if (folder / 'codex-binding.json').exists():
        try:
            detail['plan'] = json.loads((folder / 'codex-binding.json').read_text(encoding='utf-8')).get('project_plan')
        except (OSError, ValueError):
            pass
    return detail


def resolve_project_path(key, state=STATE):
    """Map a project folder to its Git root, or None. Only real registered projects resolve.

    The queue stores no project path, so a root is only known here when the dashboard is
    started from inside the project (see main).
    """
    if not project_detail(key, state):
        return None
    try:
        return Path(_git(Path.cwd(), 'rev-parse', '--show-toplevel') or '').resolve() or None
    except OSError:
        return None


PAGE = """<!doctype html>
<html lang="en" data-theme="auto"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Claudex Mcp dashboard</title>
<style>
:root{color-scheme:light;--bg:#f4f6f9;--surface:#ffffff;--surface-2:#eaeef3;--fg:#0e1726;--muted:#52606d;
--line:#d9e0e7;--line-strong:#b7c2cc;--accent:#0d9488;--accent-fg:#ffffff;--info:#0e7490;--warn:#9a6700;
--bad:#b42318;--ok:#0f7b5f;--neutral:#52606d;--radius:10px;--gap:16px;
--font:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
--mono:ui-monospace,"SFMono-Regular","JetBrains Mono",Consolas,"Liberation Mono",monospace}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#0a1220;
--surface:#101b2c;--surface-2:#16243a;--fg:#e3ecf3;--muted:#8fa3b5;--line:#1f2f45;--line-strong:#31465f;
--accent:#2dd4bf;--accent-fg:#04201d;--info:#67c7e0;--warn:#e0b341;--bad:#f47166;--ok:#3ecf9a;--neutral:#8fa3b5}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#0a1220;--surface:#101b2c;--surface-2:#16243a;
--fg:#e3ecf3;--muted:#8fa3b5;--line:#1f2f45;--line-strong:#31465f;--accent:#2dd4bf;--accent-fg:#04201d;
--info:#67c7e0;--warn:#e0b341;--bad:#f47166;--ok:#3ecf9a;--neutral:#8fa3b5}
*{box-sizing:border-box}html{scrollbar-color:var(--line-strong) transparent}
body{margin:0;color:var(--fg);background:var(--bg);font:15px/1.55 var(--font);-webkit-font-smoothing:antialiased}
::selection{background:color-mix(in srgb,var(--accent) 30%,transparent)}
a{color:var(--info);text-underline-offset:2px}
.top{position:sticky;top:0;z-index:5;display:flex;gap:16px;align-items:center;flex-wrap:wrap;
padding:12px 20px;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(8px);
border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:10px;font-weight:650;font-size:16px;letter-spacing:-.01em}
.brand .dot{width:9px;height:9px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 4px color-mix(in srgb,var(--accent) 20%,transparent)}
.top .spacer{flex:1}
.seg{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.seg button{font:inherit;font-size:13px;padding:5px 12px;border:0;background:transparent;color:var(--muted);cursor:pointer}
.seg button[aria-pressed="true"]{background:var(--surface-2);color:var(--fg)}
.seg button:focus-visible{outline:2px solid var(--info);outline-offset:-2px}
#stamp{font-size:13px;color:var(--muted);font-variant-numeric:tabular-nums}
.layout{display:grid;grid-template-columns:216px minmax(0,1fr);gap:24px;max-width:1440px;margin:0 auto;padding:22px 20px 60px}
nav{position:sticky;top:72px;align-self:start;padding:4px 0}
nav h2{font-size:11px;text-transform:uppercase;letter-spacing:.09em;color:var(--muted);margin:0 0 6px;font-weight:600}
nav a{display:flex;justify-content:space-between;align-items:baseline;gap:8px;padding:6px 9px;border-radius:7px;
color:var(--fg);text-decoration:none;font-size:13.5px;min-width:0}
nav a .label{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
nav a .n{flex:none}
nav a:hover{background:var(--surface-2)}nav a[aria-current="page"]{background:var(--surface-2);font-weight:600}
nav .n{color:var(--muted);font-variant-numeric:tabular-nums}
nav .link{border:0;background:none;font:inherit;padding:7px 10px;width:100%;text-align:left;border-radius:8px;color:var(--info);cursor:pointer}
nav .link:hover{background:var(--surface-2)}
main{min-width:0;display:grid;gap:var(--gap)}
h1{font-size:24px;line-height:1.2;letter-spacing:-.02em;margin:0}
h2{font-size:17px;letter-spacing:-.01em;margin:0 0 10px}
h3{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:16px 0 8px;font-weight:600}
.lead{color:var(--muted);margin:6px 0 0;max-width:70ch}
.tiles{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:14px 16px}
.tile .k{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.tile .v{font-size:26px;font-weight:650;letter-spacing:-.02em;font-variant-numeric:tabular-nums;margin-top:2px}
.tile .sub{font-size:12px;color:var(--muted)}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:18px 20px}
.panel > h2:first-child{margin-top:0}
.grid2{display:grid;gap:var(--gap);grid-template-columns:repeat(auto-fit,minmax(340px,1fr))}
.empty{color:var(--muted);font-size:14px;padding:6px 0}
.muted{color:var(--muted)}
.pill{display:inline-flex;align-items:center;gap:5px;font-size:12px;line-height:1;padding:4px 9px;border-radius:999px;
border:1px solid currentColor;white-space:nowrap;font-weight:550;font-variant-numeric:tabular-nums}
.pill::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.s-PASSED{color:var(--ok)}.s-NEEDS_HUMAN{color:var(--bad)}.s-AWAITING_HUMAN_APPROVAL{color:var(--warn)}
.s-READY_FOR_REVIEW,.s-IN_REVIEW{color:var(--info)}
.s-INSTRUCTION_READY,.s-IN_PROGRESS,.s-STOPPED{color:var(--neutral)}
.counts{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}
.task{border-top:1px solid var(--line);padding:10px 0 12px}.task:first-of-type{border-top:0}
.task summary{cursor:pointer;display:flex;gap:10px;align-items:center;flex-wrap:wrap;list-style:none;min-width:0}
.task summary::-webkit-details-marker{display:none}
.task summary .title{font-weight:600;overflow-wrap:anywhere;min-width:0}
.task summary .mono{overflow-wrap:anywhere;min-width:0}
.lead.mono{overflow-wrap:anywhere}
.task summary .chev{color:var(--muted);transition:transform .15s ease}
.task[open] summary .chev{transform:rotate(90deg)}
.task summary:hover .title{text-decoration:underline;text-underline-offset:3px}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.mono,code{font-family:var(--mono);font-size:12.5px}
pre{background:var(--surface-2);border:1px solid var(--line);border-radius:8px;padding:10px 12px;overflow:auto;
max-height:260px;white-space:pre-wrap;word-break:break-word;font:12.5px/1.5 var(--mono);margin:8px 0}
table{border-collapse:collapse;width:100%;font-size:13px}
td,th{padding:5px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:550;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
tr:last-child td{border-bottom:0}
ul{margin:6px 0;padding-left:20px}li{margin:3px 0}
.plan{white-space:pre-wrap;max-height:220px;overflow:auto}
.timeline{list-style:none;margin:0;padding:0}
.timeline li{display:grid;grid-template-columns:130px minmax(0,1fr);gap:10px;padding:6px 0;border-bottom:1px solid var(--line);font-size:13px}
.timeline li:last-child{border-bottom:0}
.timeline time{color:var(--muted);font-variant-numeric:tabular-nums;font-family:var(--mono);font-size:12px}
.kv{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:4px 16px;font-size:13px}
.kv dt{color:var(--muted)}.kv dd{margin:0;min-width:0;overflow-wrap:anywhere}
.banner{display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border-radius:var(--radius);
border:1px solid var(--line);background:var(--surface)}
.banner strong{display:block;margin-bottom:2px}
.banner.warn{border-color:color-mix(in srgb,var(--warn) 50%,var(--line));background:color-mix(in srgb,var(--warn) 8%,var(--surface))}
.banner.bad{border-color:color-mix(in srgb,var(--bad) 50%,var(--line));background:color-mix(in srgb,var(--bad) 8%,var(--surface))}
.hbar{display:grid;grid-template-columns:max-content minmax(0,1fr) max-content;gap:10px;align-items:center;font-size:13px}
.hbar .bar{height:8px;border-radius:999px;background:var(--surface-2);overflow:hidden}
.hbar .bar span{display:block;height:100%;background:currentColor;border-radius:999px}
.crumbs{font-size:13px;color:var(--muted);margin-bottom:4px}.crumbs a{text-decoration:none}
.grid-lines{background:linear-gradient(var(--line) 1px,transparent 1px) 0 0/100% 56px,var(--bg)}
@media (max-width:920px){.layout{grid-template-columns:1fr;padding:16px 14px 40px}
nav{position:static;display:flex;flex-wrap:wrap;gap:6px;padding-bottom:4px}
nav h2{display:none}nav a{font-size:13px;padding:5px 9px;max-width:100%}
nav a.project{display:none}nav.more a.project{display:flex}
.top{padding:10px 14px}.timeline li{grid-template-columns:1fr}h1{font-size:21px}
.panel{padding:14px 14px}}
@media (prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important}}
</style></head><body>
<header class="top">
<span class="brand"><span class="dot" aria-hidden="true"></span>Claudex Mcp</span>
<span class="muted">read-only · no model calls</span><span class="spacer"></span>
<div class="seg" role="group" aria-label="Color theme">
<button type="button" data-theme-set="auto" aria-pressed="true">Auto</button>
<button type="button" data-theme-set="light" aria-pressed="false">Light</button>
<button type="button" data-theme-set="dark" aria-pressed="false">Dark</button></div>
<span id="stamp"></span></header>
<div class="layout">__NAV__<main id="root">__BODY__</main></div>
<script>
(function () {
  const KEY = 'claudex.dashboard.';
  const store = {
    get: k => { try { return localStorage.getItem(KEY + k); } catch (e) { return null; } },
    set: (k, v) => { try { localStorage.setItem(KEY + k, v); } catch (e) {} },
    del: k => { try { localStorage.removeItem(KEY + k); } catch (e) {} }
  };
  // Details stay open across reloads, keyed by a stable DOM id.
  document.querySelectorAll('details[data-key]').forEach(el => {
    if (store.get('open.' + el.dataset.key) === '1') el.open = true;
    el.addEventListener('toggle', () => {
      if (el.open) store.set('open.' + el.dataset.key, '1'); else store.del('open.' + el.dataset.key);
    });
  });
  // Scroll is restored after the open details above have changed the page height.
  if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
  const y = Number(store.get('scroll.' + location.pathname + location.search) || 0);
  if (y) scrollTo(0, y);
  let last = scrollY;
  addEventListener('scroll', () => { last = scrollY; }, {passive: true});
  addEventListener('beforeunload', () => store.set('scroll.' + location.pathname + location.search, last));
  // Theme: auto follows the OS, light and dark are explicit.
  const root = document.documentElement, buttons = document.querySelectorAll('[data-theme-set]');
  const apply = mode => {
    root.dataset.theme = mode;
    buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.themeSet === mode)));
    store.set('theme', mode);
  };
  apply(store.get('theme') || 'auto');
  buttons.forEach(b => b.addEventListener('click', () => apply(b.dataset.themeSet)));
  // The projects list stays folded on narrow screens until asked for.
  const toggle = document.querySelector('.projects-toggle');
  if (toggle) toggle.addEventListener('click', () => {
    const open = document.getElementById('dashboard-nav').classList.toggle('more');
    toggle.setAttribute('aria-expanded', String(open));
  });
  const stamp = __STAMP__, label = document.getElementById('stamp');
  let lastActivity = Date.now();
  ['pointerdown', 'keydown', 'wheel', 'touchstart'].forEach(type =>
    addEventListener(type, () => { lastActivity = Date.now(); }, {passive: true}));
  const show = note => label.textContent =
    'refreshed ' + new Date(stamp.generated_at * 1000).toLocaleTimeString() + note;
  show(' · next in ' + stamp.interval + 's');
  setTimeout(function tick() {
    const expanded = document.querySelectorAll('details[open]').length > 0;
    const idle = Date.now() - lastActivity > 5000;
    const why = document.hidden ? 'tab hidden' : expanded ? 'details open' : !idle ? 'interacting' : null;
    if (why) { show(' · refresh paused (' + why + ')'); return setTimeout(tick, 1000); }
    store.set('scroll.' + location.pathname + location.search, scrollY);
    location.reload();
  }, stamp.interval * 1000);
})();
</script></body></html>"""


def _e(value):
    return html.escape('' if value is None else str(value))


def _pill(status):
    return f'<span class="pill s-{_e(status)}">{_e(status)}</span>'


def _task_html(t, root=None):
    head = (f'<summary><span class="chev" aria-hidden="true">›</span>{_pill(t["status"])}'
            f'<span class="title">{_e(t["phase_id"])}</span>'
            f'<span class="muted mono">task {_e(t["task_id"])}</span></summary>')
    rows = []
    if t['lease_owner']:
        until = (time.strftime('%Y-%m-%d %H:%M', time.localtime(t['lease_until']))
                 if t['lease_until'] > 1000000000 else 'expired')
        rows.append(f'<div class="muted">Lease: {_e(t["lease_owner"])} until {_e(until)}</div>')
    if t['failure_count']:
        rows.append(f'<div class="muted">Repairs: {_e(t["failure_count"])}'
                    f'{" · recoveries " + _e(t["recovery_count"]) if t["recovery_count"] else ""}</div>')
    if t['approval_reason']:
        rows.append(f'<div><strong>Pending approval:</strong> {_e(t["approval_reason"])}</div>')
    if t['evidence_only_review'] or t['evidence_review_used']:
        rows.append('<div class="muted">Evidence-only review attached</div>')
    if t['notification']:
        rows.append(f'<div class="muted">Notification: {_e(t["notification"].get("state"))}'
                    f' (attempts {_e(t["notification"].get("attempts"))})</div>')
    else:
        rows.append('<div class="muted">Notification: none recorded</div>')
    if t['review'].get('verdict'):
        rows.append(f'<div>Review: <strong>{_e(t["review"]["verdict"])}</strong></div>')
    if t['report']:
        r = t['report']
        rows.append(f'<div class="muted">Report {_e(t["report_id"])[:12]} · '
                    f'{_e(len(r.get("changed_files") or []))} files · head '
                    f'<span class="mono">{_e((r.get("head") or "")[:10])}</span></div>')
        if r.get('summary'):
            rows.append(f'<div>{_e(r["summary"])}</div>')
    inner = []
    if t['criteria']:
        inner.append('<h3>Criteria</h3><ul>' + ''.join(f'<li>{_e(c)}</li>' for c in t['criteria']) + '</ul>')
    if t['report']:
        inner.append('<h3>Report</h3><table>' + ''.join(
            f'<tr><th>{_e(k)}</th><td>{_e(v if not isinstance(v, list) else ", ".join(map(str, v)))}</td></tr>'
            for k, v in t['report'].items()) + '</table>')
    if t['images']:
        inner.append('<h3>Screenshots</h3><ul>' + ''.join(
            f'<li class="mono">{_e(i["path"])} <span class="muted">({_e(i["bytes"])} bytes, sha256 '
            f'{_e((i["sha256"] or "")[:12])})</span></li>' for i in t['images']) + '</ul>'
            + (f'<div class="muted">Image preview is not served by this read-only dashboard.</div>'))
    if t['evidence']:
        inner.append('<h3>Review evidence</h3><table>' + ''.join(
            f'<tr><th>{_e(k)}</th><td>{_e(v)}</td></tr>' for k, v in t['evidence'].items()) + '</table>')
    if t['review'].get('next_prompt'):
        inner.append(f'<h3>Repair instruction</h3><pre>{_e(t["review"]["next_prompt"])}</pre>')
    if t['next_prompt']:
        inner.append(f'<h3>Next prompt</h3><pre>{_e(t["next_prompt"])}</pre>')
    if t['events']:
        inner.append('<h3>Timeline</h3><table><tr><th>Time</th><th>Status</th><th>Detail</th></tr>' + ''.join(
            f'<tr><td class="mono">{_e(time.strftime("%m-%d %H:%M:%S", time.localtime(e["at"])))}</td>'
            f'<td>{_e(e["status"])}</td><td>{_e(e["detail"])}</td></tr>' for e in t['events']) + '</table>')
    tail = ''.join(rows) + ''.join(inner)
    key = _key('task', t['db_path'])
    if not tail:
        return f'<div class="task" data-key="{key}">{head}</div>'
    return f'<details class="task" data-key="{key}">{head}{tail}</details>'


FILTERS = (('all', 'All'), ('pending', 'Pending'), ('needs', 'Needs attention'))


def _nav(projects, current=None, filter_name='all', approvals=0):
    """Sidebar navigation: the three sections, then one link per project."""
    links = ''
    for name, title in (('activity', 'Overview'), ('reviews', 'Reviews'), ('approvals', 'Approvals')):
        links += (f'<a href="/#{name}"{" aria-current=page" if current == name else ""}>{title}'
                  f'<span class="n">{"!" if name == "approvals" and approvals else ""}</span></a>')
    links += '<h2 style="margin-top:16px">Projects</h2>'
    for p in projects:
        query = f'?key={_e(p["key"])}' + ('' if filter_name == 'all' else f'&amp;filter={_e(filter_name)}')
        links += (f'<a class="project" href="/project{query}" title="{_e(p["label"])}"'
                  f'{" aria-current=page" if current == p["key"] else ""}>'
                  f'<span class="label">{_e(p["label"])}</span><span class="n">{_e(len(p["tasks"]))}</span></a>')
    if projects:
        # On narrow screens the rail shows only this toggle until it is opened.
        links += (f'<button type="button" class="link projects-toggle" aria-expanded="false" '
                  f'aria-controls="dashboard-nav">Projects ({_e(len(projects))})</button>')
    else:
        links += '<div class="empty">No projects yet.</div>'
    return f'<nav id="dashboard-nav" aria-label="Dashboard sections">{links}</nav>'


def _page(body, nav, stamp):
    return PAGE.replace('__NAV__', nav).replace('__BODY__', body).replace('__STAMP__', json.dumps(stamp))


def _tiles(data):
    counts = data['totals']

    def tile(title, value, sub):
        return (f'<div class="tile"><div class="k">{_e(title)}</div><div class="v">{_e(value)}</div>'
                f'<div class="sub">{_e(sub)}</div></div>')

    in_progress = counts.get('IN_PROGRESS', 0) + counts.get('IN_REVIEW', 0)
    awaiting = counts.get('READY_FOR_REVIEW', 0)
    decisions = len(data['approvals']) + len(data['human'])
    return ('<div class="tiles">'
            + tile('Active projects', len(data['projects']), 'in the queue')
            + tile('Tasks in progress', in_progress, 'claimed by worker or reviewer')
            + tile('Reports awaiting review', awaiting, 'ready for the Codex reviewer')
            + tile('Decisions awaiting owner', decisions, 'approvals and human gates')
            + '</div>')


def _activity_panel(data):
    items = data['activity'][:20]
    rows = ''.join(
        f'<li><time>{_e(_when(i["at"]) or "")}</time><span><strong>{_e(i["task"])}</strong> '
        f'<span class="muted">· {_e(i["status"])} · {_e(i["detail"])}</span></span></li>' for i in items)
    return (f'<section class="panel" id="activity"><h2>Agent activity</h2>'
            f'<p class="muted">Latest queue events across {_e(len(data["projects"]))} projects, '
            f'newest first. Workers and reviewers are the agents that claimed each task.</p>'
            + (f'<ul class="timeline">{rows}</ul>' if items else '<div class="empty">No activity yet.</div>')
            + '</section>')


def _reviews_panel(data):
    items = data['reviews'][:20]
    rows = ''.join(
        f'<li><time>{_e(_when(i["at"]) or "")}</time><span><strong>{_e(i["task"])}</strong> '
        f'<span class="muted">· {_e(i["verdict"] or "no verdict")} · {_e(i["status"])}'
        f'{" · " + _e(i["summary"][:120]) if i["summary"] else ""}</span></span></li>' for i in items)
    return (f'<section class="panel" id="reviews"><h2>Review history</h2>'
            f'<p class="muted">Each report and the reviewer verdict recorded for it.</p>'
            + (f'<ul class="timeline">{rows}</ul>' if items else '<div class="empty">No reviews yet.</div>')
            + '</section>')


def _approvals_panel(data):
    cards = ''
    for item in data['approvals']:
        cards += (f'<div class="banner warn"><div><strong>{_e(item["task"])} needs owner approval</strong>'
                  f'<div class="muted">{_e(item["reason"])}</div>'
                  f'<div class="muted mono">{_e(item["project"][:12])} · task {_e(item["task_key"])}</div></div></div>')
    for item in data['human']:
        cards += (f'<div class="banner bad"><div><strong>{_e(item["task"])} needs a human decision</strong>'
                  f'<div class="muted">{_e(item["reason"])}</div>'
                  f'<div class="muted mono">{_e(item["project"][:12])} · task {_e(item["task_key"])}</div></div></div>')
    return (f'<section class="panel" id="approvals"><h2>Pending approvals</h2>'
            + (cards or '<div class="empty">Nothing waiting for an owner decision.</div>') + '</section>')


def _health_panel(data):
    states = data['notification_health']
    total = sum(states.values())
    rows = ''
    for state, n in sorted(states.items(), key=lambda kv: -kv[1]):
        color = {'completed': 'var(--ok)', 'acknowledged': 'var(--ok)', 'queued': 'var(--info)',
                 'sending': 'var(--warn)', 'failed': 'var(--bad)', 'unknown': 'var(--bad)'}.get(state, 'var(--neutral)')
        rows += (f'<div class="hbar" style="color:{color}"><span>{_e(state)}</span>'
                 f'<span class="bar" role="img" aria-label="{_e(n)} of {_e(total)}">'
                 f'<span style="width:{round(100 * n / total)}%"></span></span>'
                 f'<span class="mono">{_e(n)}</span></div>')
    health = rows if states else (
        '<div class="empty">No review notifications recorded yet. '
        'Counts appear here once a report is submitted.</div>')
    agents = ''.join(f'<li>{_e(owner)} holds {_e(n)} lease(s)</li>' for owner, n in sorted(data['agents'].items()))
    counts = data['totals']
    total_tasks = sum(counts.values())
    breakdown = ''.join(
        f'<div class="hbar" style="color:var(--neutral)"><span>{_e(state)}</span>'
        f'<span class="bar" role="img" aria-label="{_e(n)} of {_e(total_tasks)}">'
        f'<span style="width:{round(100 * n / total_tasks)}%;background:var(--accent)"></span></span>'
        f'<span class="mono">{_e(n)}</span></div>'
        for state, n in sorted(counts.items(), key=lambda kv: -kv[1]))
    return (f'<section class="panel" id="health"><h2>MCP &amp; delivery health</h2>'
            f'<p class="muted">Delivery state of the latest review notification per task.</p>{health}'
            f'<h3>Active agents</h3>' + (f'<ul>{agents}</ul>' if agents else
                                        '<div class="empty">No active leases.</div>')
            + f'<h3>Tasks by state</h3>'
            + (breakdown or '<div class="empty">No tasks in the queue.</div>') + '</section>')


def _project_cards(data, root=None):
    cards = []
    for p in data['projects']:
        counts = ''.join(f'<span class="pill s-{_e(s)}">{_e(s)} {_e(n)}</span>' for s, n in sorted(p['counts'].items()))
        bound = _binding_line(p['bound'])
        tasks = ''.join(_task_html(t, root) for t in p['tasks']) or '<div class="empty">No tasks.</div>'
        cards.append(f'<section class="panel"><h2><a href="/project?key={_e(p["key"])}">{_e(p["label"])}</a></h2>'
                     f'{bound}<div class="counts">{counts or "<span class=muted>no tasks</span>"}</div>'
                     f'{tasks}</section>')
    return ''.join(cards)


def render_index(data, interval=15, root=None):
    body = (
        f'<div><h1>Queue overview</h1><p class="lead">{_e(len(data["projects"]))} projects · '
        f'{_e(data["pending"])} pending · queue at <span class="mono">{_e(data["state_dir"])}</span>. '
        f'The page refreshes only when idle, and open details and scroll position are kept.</p></div>'
        + _tiles(data)
        + f'<div class="grid2">{_health_panel(data)}{_activity_panel(data)}</div>'
        + f'<div class="grid2">{_approvals_panel(data)}{_reviews_panel(data)}</div>'
        + '<h2 style="margin-top:8px">Projects</h2>'
        + (_project_cards(data, root) or '<div class="panel empty">No projects in the queue.</div>'))
    return _page(body, _nav(data['projects'], approvals=len(data['approvals'])),
                 {'generated_at': data['generated_at'], 'interval': interval})


def render_project(detail, interval=15, root=None, filter_name='all'):
    """One project with a status filter. Filtering never changes stored state."""
    counts = ''.join(f'<span class="pill s-{_e(s)}">{_e(s)} {_e(n)}</span>' for s, n in sorted(detail['counts'].items()))
    bound = _binding_line(detail['bound'])

    def keep(t):
        if filter_name == 'pending':
            return t['status'] in PENDING
        if filter_name == 'needs':
            return t['status'] in ('NEEDS_HUMAN', 'AWAITING_HUMAN_APPROVAL')
        return True

    tabs = ''.join(f'<a class="pill" style="text-decoration:none;color:inherit" '
                   f'href="/project?key={_e(detail["key"])}{"" if name == "all" else "&amp;filter=" + name}"'
                   f'{" aria-current=page" if name == filter_name else ""}>{_e(title)}</a>'
                   for name, title in FILTERS)
    tasks = ''.join(_task_html(t, root) for t in detail['tasks'] if keep(t)) or '<div class="empty">No tasks match.</div>'
    plan = (f'<details class="task" data-key="{_e(_key("plan", detail["key"]))}">'
            f'<summary><span class="chev" aria-hidden="true">›</span><span class="title">Agreed project plan</span>'
            f'</summary><pre class="plan">{_e(detail["plan"])}</pre></details>' if detail.get('plan') else '')
    body = (f'<div><div class="crumbs"><a href="/">Overview</a> / Project</div>'
            f'<h1>{_e(detail["label"])}</h1><p class="lead mono">{_e(detail["key"])}</p>{bound}</div>'
            f'<section class="panel"><div class="counts">{counts or "<span class=muted>no tasks</span>"}</div>'
            f'<div class="row" style="margin:4px 0 12px">{tabs}</div>{plan}{tasks}</section>')
    return _page(body, _nav([detail], current=detail['key'], filter_name=filter_name,
                            approvals=detail['counts'].get('AWAITING_HUMAN_APPROVAL', 0)),
                 {'generated_at': time.time(), 'interval': interval})


def make_handler(state=STATE, interval=15, root=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype='text/html; charset=utf-8'):
            data = body.encode('utf-8') if isinstance(body, str) else body
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(data)

        def _host_ok(self):
            host = (self.headers.get('Host') or '').split(':')[0].strip('[]')
            return host in (HOST, 'localhost')

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, 'Loopback access only.', 'text/plain; charset=utf-8')
            url = urlparse(self.path)
            if url.path == '/':
                return self._send(200, render_index(collect(state), interval, root))
            if url.path == '/project':
                query = parse_qs(url.query)
                key = query.get('key', [''])[0]
                filter_name = query.get('filter', ['all'])[0]
                detail = project_detail(key, state)
                if not detail:
                    return self._send(404, 'Unknown project.', 'text/plain; charset=utf-8')
                if filter_name not in dict(FILTERS):
                    filter_name = 'all'
                return self._send(200, render_project(detail, interval, root, filter_name))
            return self._send(404, 'Not found.', 'text/plain; charset=utf-8')

        def do_POST(self):
            return self._send(405, 'Read-only dashboard.', 'text/plain; charset=utf-8')

        do_PUT = do_DELETE = do_PATCH = do_POST

    return Handler


def serve(port=PORT, state=STATE, interval=15, root=None):
    httpd = ThreadingHTTPServer((HOST, port), make_handler(state, interval, root))
    return httpd


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only local dashboard for the Claudex Mcp queue.')
    parser.add_argument('--port', type=int, default=PORT)
    parser.add_argument('--interval', type=int, default=15, help='browser refresh seconds')
    parser.add_argument('--state', default=str(STATE), help='queue state directory')
    parser.add_argument('--open', action='store_true', help='open the browser')
    args = parser.parse_args(argv)
    httpd = serve(args.port, Path(args.state), max(2, args.interval))
    url = f'http://{HOST}:{httpd.server_address[1]}/'
    print(f'Dashboard (read-only): {url}  ·  queue: {args.state}', flush=True)
    if args.open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
