"""Read-only local dashboard for the Claudex Mcp queue.

Serves a loopback-only page that reads %LOCALAPPDATA%\\cc-handoff\\projects and
never writes to it. No model calls, no write endpoints. Run:

    python dashboard.py            # http://127.0.0.1:8766
    python dashboard.py --open     # also open the browser
"""
import argparse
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
        'failure_count': p.get('failure_count', 0), 'max_retries': p.get('max_retries'),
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
    binding = folder / 'codex-binding.json'
    if binding.exists():
        try:
            plan = json.loads(binding.read_text(encoding='utf-8')).get('project_plan', '')
            first = next((ln.strip('# ').strip() for ln in plan.splitlines() if ln.strip()), '')
            if first:
                return first[:60]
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
    return {'generated_at': time.time(), 'state_dir': str(state), 'totals': totals,
            'pending': sum(p['pending'] for p in projects), 'projects': projects}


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
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Claudex Mcp dashboard</title>
<style>
:root{color-scheme:light dark;--fg:#1b1b1f;--muted:#5f6368;--bg:#fbfbfd;--card:#fff;--line:#e3e3e8;
--ok:#1a7f37;--warn:#9a6700;--bad:#b42318;--info:#0b5cad}
@media (prefers-color-scheme:dark){:root{--fg:#e8e8ea;--muted:#a0a3a8;--bg:#16171a;--card:#1e1f23;
--line:#33353b;--ok:#4ac26b;--warn:#d4a72c;--bad:#f97066;--info:#6cb6ff}}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,Segoe UI,sans-serif;color:var(--fg);background:var(--bg)}
header{padding:16px 20px;border-bottom:1px solid var(--line);display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}
h1{font-size:18px;margin:0}h2{font-size:15px;margin:0 0 8px}h3{font-size:13px;margin:12px 0 6px;color:var(--muted);
text-transform:uppercase;letter-spacing:.04em}
main{padding:16px 20px;display:grid;gap:16px;grid-template-columns:repeat(auto-fill,minmax(320px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px}
.muted{color:var(--muted)}.counts{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}
.pill{font-size:12px;padding:1px 8px;border-radius:999px;border:1px solid var(--line);white-space:nowrap}
.s-PASSED{color:var(--ok);border-color:var(--ok)}.s-NEEDS_HUMAN{color:var(--bad);border-color:var(--bad)}
.s-AWAITING_HUMAN_APPROVAL{color:var(--warn);border-color:var(--warn)}
.s-READY_FOR_REVIEW,.s-IN_REVIEW{color:var(--info);border-color:var(--info)}
.s-INSTRUCTION_READY,.s-IN_PROGRESS{color:var(--muted)}
.task{border-top:1px solid var(--line);padding:10px 0}.task:first-of-type{border-top:0}
.task summary{cursor:pointer;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.task summary::-webkit-details-marker{display:none}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
code,.mono{font-family:ui-monospace,Consolas,monospace;font-size:12px}
pre{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px;overflow:auto;max-height:240px;
white-space:pre-wrap;word-break:break-word;font-size:12px}
table{border-collapse:collapse;width:100%;font-size:12px}td,th{padding:3px 6px;border-bottom:1px solid var(--line);
text-align:left;vertical-align:top}th{color:var(--muted);font-weight:500}
ul{margin:4px 0;padding-left:18px}li{margin:2px 0}
a{color:var(--info)}
.plan{white-space:pre-wrap;max-height:200px;overflow:auto}
</style></head><body>
<header><h1>Claudex Mcp</h1><span class="muted">read-only · no model calls</span>
<span class="muted" id="stamp"></span></header>
<main id="root">__BODY__</main>
<script>
const stamp = __STAMP__;
const label = document.getElementById('stamp');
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
  location.reload();
}, stamp.interval * 1000);
</script></body></html>"""


def _e(value):
    return html.escape('' if value is None else str(value))


def _pill(status):
    return f'<span class="pill s-{_e(status)}">{_e(status)}</span>'


def _task_html(t, root=None):
    head = (f'<div class="row">{_pill(t["status"])}<strong>{_e(t["phase_id"])}</strong>'
            f'<span class="muted mono">task {_e(t["task_id"])}</span></div>')
    rows = []
    if t['lease_owner']:
        until = (time.strftime('%Y-%m-%d %H:%M', time.localtime(t['lease_until']))
                 if t['lease_until'] > 1000000000 else 'expired')
        rows.append(f'<div class="muted">Lease: {_e(t["lease_owner"])} until {_e(until)}</div>')
    if t['failure_count']:
        rows.append(f'<div class="muted">Repairs: {_e(t["failure_count"])}/{_e(t["max_retries"])}'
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
    if not tail:
        return f'<div class="task">{head}</div>'
    return f'<details class="task"><summary>{head}</summary>{tail}</details>'


def render_index(data, interval=15, root=None):
    cards = []
    for p in data['projects']:
        counts = ''.join(f'<span class="pill s-{_e(s)}">{_e(s)} {_e(n)}</span>' for s, n in sorted(p['counts'].items()))
        bound = (f'<div class="muted">Bound chat <span class="mono">{_e(p["bound"]["thread_id"])}</span>'
                 f' · plan v{_e(p["bound"].get("plan_version"))}</div>' if p['bound'] else
                 '<div class="muted">No Codex chat bound</div>')
        tasks = ''.join(_task_html(t, root) for t in p['tasks']) or '<div class="muted">No tasks.</div>'
        cards.append(f'<section class="card"><h2><a href="/project?key={_e(p["key"])}">{_e(p["label"])}</a></h2>'
                     f'{bound}<div class="counts">{counts or "<span class=muted>no tasks</span>"}</div>'
                     f'{tasks}</section>')
    totals = ''.join(f'<span class="pill s-{_e(s)}">{_e(s)} {_e(n)}</span>' for s, n in sorted(data['totals'].items()))
    summary = (f'<div class="card" style="grid-column:1/-1"><h2>Summary</h2>'
               f'<div class="counts">{totals or "<span class=muted>empty queue</span>"}</div>'
               f'<div class="muted">{_e(len(data["projects"]))} projects · {_e(data["pending"])} pending'
               f' · queue at <span class="mono">{_e(data["state_dir"])}</span></div></div>')
    body = summary + (''.join(cards) or '<div class="muted">No projects in the queue.</div>')
    return (PAGE.replace('__BODY__', body)
            .replace('__STAMP__', json.dumps({'generated_at': data['generated_at'], 'interval': interval})))


def render_project(detail, interval=15, root=None):
    counts = ''.join(f'<span class="pill s-{_e(s)}">{_e(s)} {_e(n)}</span>' for s, n in sorted(detail['counts'].items()))
    bound = (f'<div class="muted">Bound chat <span class="mono">{_e(detail["bound"]["thread_id"])}</span>'
             f' · plan v{_e(detail["bound"].get("plan_version"))} · hash '
             f'<span class="mono">{_e((detail["bound"].get("plan_hash") or "")[:12])}</span></div>'
             if detail['bound'] else '<div class="muted">No Codex chat bound</div>')
    plan = (f'<details class="task"><summary class="muted">Agreed project plan</summary>'
            f'<pre class="plan">{_e(detail["plan"])}</pre></details>' if detail.get('plan') else '')
    tasks = ''.join(_task_html(t, root) for t in detail['tasks']) or '<div class="muted">No tasks.</div>'
    body = (f'<section class="card" style="grid-column:1/-1"><h2>{_e(detail["label"])}</h2>'
            f'<div class="muted mono">{_e(detail["key"])}</div>{bound}<div class="counts">{counts}</div>'
            f'<p><a href="/">← all projects</a></p>{plan}{tasks}</section>')
    return (PAGE.replace('__BODY__', body)
            .replace('__STAMP__', json.dumps({'generated_at': time.time(), 'interval': interval})))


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
                key = parse_qs(url.query).get('key', [''])[0]
                detail = project_detail(key, state)
                if not detail:
                    return self._send(404, 'Unknown project.', 'text/plain; charset=utf-8')
                return self._send(200, render_project(detail, interval, root))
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
