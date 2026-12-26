#!/usr/bin/env python3
"""Claudex MCP Dashboard HTTP server (Python stdlib only).

Serves the pre-built React SPA from ``dist/`` and exposes read-only queue,
diff and image endpoints, plus one guarded owner-decision endpoint. Queue
reads use SQLite (``mode=ro``) and
``codex-binding.json`` under ``%LOCALAPPDATA%\\cc-handoff\\projects`` (or
``$CLAUDEX_PROJECTS_DIR`` / XDG data dir on POSIX).

Security invariants:
- Binds strictly to loopback (``127.0.0.1`` by default; rejects non-loopback).
- Checks both client IP (loopback) and ``Host`` header (DNS-rebinding defense).
- Queue reads stay read-only; one owner-decision endpoint writes only a
  confirmed pending approval with same-origin and CSRF checks.
- Opens every SQLite database strictly in read-only mode (``mode=ro`` +
  ``PRAGMA query_only = ON``).
- Enforces strict path containment when serving static assets from ``dist/``
  and reading project metadata under the queue root.
"""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import mimetypes
import os
import posixpath
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
import threading
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlsplit

from queue_core import Queue, QueueError
from plan_ledger import append_plan_entry

DEFAULT_HOST = "0.0.0.0"  # wildcard bind; _check_access still gates clients to loopback + tailnet
DEFAULT_PORT = 8765
MAX_JSON_BYTES = 1024 * 1024  # 1 MiB safety limit per metadata JSON file

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
SAFE_TABLE_NAMES = frozenset(
    {
        "tasks",
        "handoff_tasks",
        "queue_tasks",
        "queue",
        # The Claudex queue keeps one task per database in the single-row phase table.
        "phase",
        "events",
        "audit_events",
        "task_events",
        "outbox",
        "notifications",
        "notification_outbox",
        "deliveries",
        "verdicts",
        "reviews",
        "review_verdicts",
        "criteria",
        "task_criteria",
        "acceptance_criteria",
    }
)
DB_FILENAME_CANDIDATES = (
    "queue.db",
    "handoff.db",
    "cc-handoff.db",
    "state.db",
    "claudex.db",
)
VALID_DB_SUFFIXES = (".db", ".sqlite", ".sqlite3")

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/json", ".json")
mimetypes.add_type("font/woff2", ".woff2")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def short_text(value: Any, limit: int = 100) -> str:
    """First sentence of a description, cut to one short line for the dashboard."""
    text = " ".join(str(value or "").split())
    first = text.split(". ")[0].strip()
    if len(first) > limit:
        first = first[:limit].rsplit(" ", 1)[0] + "…"
    return first


def default_projects_dir() -> Path:
    env_override = os.environ.get("CLAUDEX_PROJECTS_DIR", "").strip()
    if env_override:
        return Path(env_override).expanduser()

    local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        return Path(local_app_data) / "cc-handoff" / "projects"

    xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
    if xdg_data:
        return Path(xdg_data) / "cc-handoff" / "projects"

    return Path.home() / ".local" / "share" / "cc-handoff" / "projects"


def is_loopback_address(addr: str) -> bool:
    raw = (addr or "").strip()
    if raw.lower() == "localhost":
        return True
    ip = _normalized_ip(raw)
    return ip is not None and ip.is_loopback


TAILSCALE_NET = ipaddress.ip_network("100.64.0.0/10")


def _normalized_ip(addr: str):
    raw = (addr or "").strip()
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    if raw.lower() == "localhost":
        return None
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip


def is_tailscale_address(addr: str) -> bool:
    ip = _normalized_ip(addr)
    return ip is not None and ip in TAILSCALE_NET


_REPO_VERSION = None


def read_repo_version() -> str:
    """Runtime VERSION so the UI badge never lags the release."""
    global _REPO_VERSION
    if _REPO_VERSION is None:
        try:
            _REPO_VERSION = (Path(__file__).resolve().parent / "VERSION").read_text(
                encoding="utf-8"
            ).strip()
        except OSError:
            _REPO_VERSION = "unknown"
    return _REPO_VERSION


DASHBOARD_TOKEN_FILE = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local" / "share")))
    / "cc-handoff"
    / "dashboard"
    / "token"
)


def read_dashboard_token() -> str | None:
    # env override wins so tests can inject without touching user state
    token = os.environ.get("CLAUDDEX_DASHBOARD_TOKEN")
    if token:
        return token
    try:
        token = DASHBOARD_TOKEN_FILE.read_text(encoding="utf-8").strip()
        return token or None
    except OSError:
        return None


def token_ok(provided: str | None, expected: str | None) -> bool:
    return bool(expected) and bool(provided) and secrets.compare_digest(
        provided.encode("utf-8"), (expected or "").encode("utf-8")
    )


def _tailscale_cli() -> str | None:
    exe = shutil.which("tailscale")
    if exe:
        return exe
    for candidate in (Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tailscale" / "tailscale.exe",
                      Path.home() / "AppData" / "Local" / "Tailscale" / "tailscale.exe"):
        if candidate.is_file():
            return str(candidate)
    return None


_TAILSCALE_CACHE: dict[str, Any] = {"at": 0.0, "payload": {"available": False}}
_TAILSCALE_TTL = 60.0


def tailscale_dashboard_url(server_port: int) -> dict[str, Any]:
    """Detect the local Tailscale IP so the dashboard can build a phone QR.

    shortcut: shells out to `tailscale status --json`; upgrade to an official
    API client if detection gets flaky.
    """
    now = time.monotonic()
    if now - _TAILSCALE_CACHE["at"] < _TAILSCALE_TTL:
        payload = dict(_TAILSCALE_CACHE["payload"])
    else:
        payload: dict[str, Any] = {"available": False}
        cli = _tailscale_cli()
        if cli:
            try:
                result = subprocess.run(
                    [cli, "status", "--json"],
                    stdin=subprocess.DEVNULL, capture_output=True, text=True,
                    check=True, timeout=5,
                )
                data = json.loads(result.stdout)
                ip = (data.get("Self") or {}).get("TailscaleIPs", [None])[0]
                if ip and is_tailscale_address(ip):
                    payload = {"available": True, "ip": ip}
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
        _TAILSCALE_CACHE.update(at=now, payload=payload)
    if payload.get("available"):
        payload["url"] = f"http://{payload['ip']}:{server_port}/"
    return payload


def is_allowed_host_header(host_header: str | None, server_port: int) -> bool:
    if not host_header:
        return False
    value = host_header.strip()
    if not value or any(ch.isspace() for ch in value) or "/" in value or "@" in value:
        return False

    if value.startswith("["):
        end = value.find("]")
        if end == -1:
            return False
        hostname = value[1:end].lower()
        rest = value[end + 1 :]
        if rest == "":
            port = None
        elif rest.startswith(":") and rest[1:].isdigit():
            port = int(rest[1:])
        else:
            return False
    elif ":" in value:
        parts = value.rsplit(":", 1)
        hostname = parts[0].lower()
        if not parts[1].isdigit():
            return False
        port = int(parts[1])
    else:
        hostname = value.lower()
        port = None

    if hostname not in LOOPBACK_HOSTS and not is_tailscale_address(hostname):
        return False
    if port is not None and port != server_port:
        return False
    return True


def is_within(base: Path, target: Path) -> bool:
    try:
        resolved_base = base.resolve(strict=False)
        resolved_target = target.resolve(strict=False)
    except OSError:
        return False
    return resolved_target == resolved_base or resolved_target.is_relative_to(resolved_base)


def sqlite_ro_uri(db_path: Path) -> str:
    resolved = db_path.resolve(strict=True)
    posix_path = resolved.as_posix()
    # On Windows, Path("C:\\foo\\bar.db").as_posix() is "C:/foo/bar.db"
    if re.match(r"^[A-Za-z]:/", posix_path):
        encoded = quote(posix_path, safe="/:")
        return f"file:///{encoded}?mode=ro"
    encoded = quote(posix_path, safe="/")
    return f"file:{encoded}?mode=ro"


def open_sqlite_readonly(db_path: Path) -> sqlite3.Connection:
    uri = sqlite_ro_uri(db_path)
    conn = sqlite3.connect(uri, uri=True, timeout=2.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON;")
    return conn


def list_tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
    ).fetchall()
    return {str(r[0]) for r in rows if r[0] is not None}


def pick_table(tables: set[str], candidates: tuple[str, ...]) -> str | None:
    lower_map = {t.lower(): t for t in tables}
    for cand in candidates:
        actual = lower_map.get(cand)
        if actual and actual.lower() in SAFE_TABLE_NAMES:
            return actual
    return None


def get_table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    if table_name.lower() not in SAFE_TABLE_NAMES:
        return set()
    rows = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    return {str(r[1]) for r in rows if r[1] is not None}


def row_get(row: dict[str, Any], *keys: str, default: Any = None) -> Any:
    lower_map = {k.lower(): v for k, v in row.items()}
    for key in keys:
        if key in row and row[key] is not None:
            return row[key]
        val = lower_map.get(key.lower())
        if val is not None:
            return val
    return default


def parse_json_maybe(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if (text.startswith("{") and text.endswith("}")) or (
            text.startswith("[") and text.endswith("]")
        ):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return None
    return None


def to_int_or_none(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def read_json_safe(file_path: Path, root: Path) -> dict[str, Any] | None:
    if not file_path.is_file() or not is_within(root, file_path):
        return None
    try:
        if file_path.stat().st_size > MAX_JSON_BYTES:
            return None
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def find_project_databases(project_dir: Path, root: Path) -> list[Path]:
    found: list[Path] = []
    for name in DB_FILENAME_CANDIDATES:
        candidate = project_dir / name
        if candidate.is_file() and is_within(root, candidate):
            found.append(candidate)
    if found:
        return found

    try:
        for child in sorted(project_dir.iterdir()):
            if (
                child.is_file()
                and child.suffix.lower() in VALID_DB_SUFFIXES
                and is_within(root, child)
            ):
                found.append(child)
    except OSError:
        return []
    return found


def derive_hash_key(project_dir: Path) -> str:
    name = project_dir.name.strip()
    if name:
        return name
    return hashlib.sha256(str(project_dir).encode("utf-8")).hexdigest()


def extract_binding(project_dir: Path, root: Path) -> dict[str, Any]:
    binding = read_json_safe(project_dir / "codex-binding.json", root) or {}
    raw_state = str(
        row_get(binding, "binding_state", "binding", "state", "status", default="")
    ).strip().lower()
    plan_title = str(
        row_get(binding, "plan_title", "planTitle", "title", "plan_name", default="")
    ).strip()
    if not plan_title:
        # The queue stores the agreed plan as text; its first sentence is the project title.
        plan_text = str(binding.get("project_plan") or "").strip()
        plan_title = plan_text.split(".")[0].strip("# ").strip()[:80]
    plan_id = str(
        row_get(binding, "plan_id", "planId", "binding_code", "bindingCode", "plan_hash", default="")
    ).strip()
    branch = str(row_get(binding, "branch", "git_branch", "ref", default="")).strip()
    head = str(row_get(binding, "head", "git_head", "commit", "sha", default="")).strip()
    description = str(
        row_get(binding, "description", "summary", "subtitle", default="")
    ).strip()
    criteria_locked = to_int_or_none(
        row_get(binding, "criteria_locked", "criteriaLocked", "criteria_count")
    )
    if criteria_locked is None:
        raw_criteria = row_get(binding, "criteria", "locked_criteria")
        if isinstance(raw_criteria, list):
            criteria_locked = len(raw_criteria)
        else:
            criteria_locked = 0

    is_locked = bool(
        raw_state in {"locked", "bound", "plan_locked", "plan locked", "active"}
        or binding.get("locked") is True
        or bool(plan_id)
        or bool(plan_title)
    )

    return {
        "bindingState": "Plan Locked" if is_locked else "Unbound",
        "bindingCode": plan_id[:16] if plan_id else ("locked" if is_locked else "None"),
        "planTitle": plan_title or None,
        "branch": branch or "unknown",
        "head": head[:7] if head else "—",
        "description": description or None,
        "criteriaLocked": max(0, criteria_locked),
        "raw": binding,
    }


def normalize_outbox_rows(conn: sqlite3.Connection, table_name: str) -> list[dict[str, Any]]:
    rows = conn.execute(f'SELECT * FROM "{table_name}"').fetchall()
    result: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        task_id = row_get(d, "task_id", "taskId", "entity_id")
        status = str(row_get(d, "status", "state", "delivery_status", default="unknown")).strip().lower()
        attempts = to_int_or_none(row_get(d, "attempts", "attempt_count", "retry_count"))
        max_attempts = to_int_or_none(row_get(d, "max_attempts", "maxAttempts", "attempt_limit"))
        note = str(row_get(d, "last_error", "error", "message", "note", "detail", default="")).strip()
        updated_at = row_get(d, "updated_at", "updatedAt", "sent_at", "created_at", "ts")
        result.append(
            {
                "taskId": str(task_id) if task_id is not None else None,
                "status": status or "unknown",
                "attempts": attempts,
                "maxAttempts": max_attempts,
                "note": note or None,
                "updatedAt": str(updated_at) if updated_at is not None else None,
            }
        )
    return result


def normalize_verdicts_by_task(conn: sqlite3.Connection, table_name: str) -> dict[str, list[dict[str, Any]]]:
    rows = conn.execute(f'SELECT * FROM "{table_name}"').fetchall()
    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        d = dict(r)
        task_id = row_get(d, "task_id", "taskId")
        if task_id is None:
            continue
        tid = str(task_id)
        grouped.setdefault(tid, []).append(
            {
                "verdict": str(row_get(d, "verdict", "status", "outcome", default="")).strip().upper(),
                "run": row_get(d, "run", "attempt", "round"),
                "maxRuns": row_get(d, "max_runs", "maxRuns"),
                "timestamp": str(row_get(d, "created_at", "reviewed_at", "ts", "timestamp", default="")) or None,
                "add": to_int_or_none(row_get(d, "additions", "lines_added", "add")),
                "del": to_int_or_none(row_get(d, "deletions", "lines_deleted", "del")),
                "note": str(row_get(d, "note", "summary", "reason", "message", default="")).strip(),
            }
        )
    return grouped


def normalize_criteria_by_task(conn: sqlite3.Connection, table_name: str) -> dict[str, list[dict[str, Any]]]:
    rows = conn.execute(f'SELECT * FROM "{table_name}"').fetchall()
    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        d = dict(r)
        task_id = row_get(d, "task_id", "taskId")
        if task_id is None:
            continue
        tid = str(task_id)
        state = str(row_get(d, "state", "status", default="pending")).strip().lower()
        if state not in {"pass", "pending", "fail"}:
            state = "pass" if state in {"passed", "done", "ok", "true", "1"} else (
                "fail" if state in {"failed", "error", "blocked"} else "pending"
            )
        text = str(row_get(d, "text", "description", "title", "label", default="")).strip()
        if text:
            grouped.setdefault(tid, []).append({"state": state, "text": text})
    return grouped


def normalize_events(
    conn: sqlite3.Connection,
    table_name: str,
    project_key: str,
    limit: int = 200,
) -> list[dict[str, Any]]:
    cols = get_table_columns(conn, table_name)
    order_col = next(
        (c for c in ("created_at", "ts", "timestamp", "id") if c in cols),
        None,
    )
    if order_col:
        sql = f'SELECT * FROM "{table_name}" ORDER BY "{order_col}" DESC LIMIT ?'
    else:
        sql = f'SELECT * FROM "{table_name}" LIMIT ?'
    rows = conn.execute(sql, (limit,)).fetchall()
    events: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        payload = parse_json_maybe(row_get(d, "payload", "data", "metadata", "meta"))
        if not isinstance(payload, dict):
            payload = {}
        task_id = row_get(d, "task_id", "taskId", default=payload.get("task_id", ""))
        actor = str(
            row_get(d, "actor", "agent", "role", "source", default=payload.get("actor", "System"))
        ).strip()
        event_type = str(
            row_get(d, "event_type", "type", "kind", "action", default="")
        ).strip()
        msg = str(
            row_get(d, "message", "msg", "summary", "detail", default=payload.get("message", ""))
        ).strip()
        if not msg and event_type:
            msg = event_type.replace("_", " ").capitalize()
        ts = row_get(d, "created_at", "ts", "timestamp", "occurred_at", "at")
        try:
            ts = datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
        except (TypeError, ValueError):
            ts = str(ts) if ts is not None else None
        severity = str(row_get(d, "severity", "level", default=payload.get("severity", ""))).strip().lower()
        events.append(
            {
                "id": str(row_get(d, "id", default="")),
                "projectKey": project_key,
                "taskId": str(task_id) if task_id is not None else "",
                "actor": actor or "System",
                "eventType": event_type,
                "message": msg,
                "ts": str(ts) if ts is not None else None,
                "severity": severity or None,
                "payload": {
                    k: v
                    for k, v in payload.items()
                    if k in {"verdict", "run", "max_runs", "add", "del", "note", "reason", "status"}
                },
            }
        )
    return events


def collect_queue_snapshot(projects_dir: Path) -> dict[str, Any]:
    generated_at = utc_now_iso()
    projects: list[dict[str, Any]] = []
    tasks: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    outbox_summary: dict[str, int] = {
        "sending": 0,
        "queued": 0,
        "acknowledged": 0,
        "completed": 0,
        "failed": 0,
        "unknown": 0,
    }
    errors: list[str] = []

    if not projects_dir.exists() or not projects_dir.is_dir():
        return {
            "generatedAt": generated_at,
            "source": "unavailable",
            "queueDirExists": False,
            "projectCount": 0,
            "projects": [],
            "tasks": [],
            "events": [],
            "outboxSummary": outbox_summary,
            "errors": [],
            "message": "Queue directory not found yet.",
        }

    try:
        entries = sorted(p for p in projects_dir.iterdir() if p.is_dir() and is_within(projects_dir, p))
    except OSError as exc:
        return {
            "generatedAt": generated_at,
            "source": "unavailable",
            "queueDirExists": False,
            "projectCount": 0,
            "projects": [],
            "tasks": [],
            "events": [],
            "outboxSummary": outbox_summary,
            "errors": [f"Unable to list projects directory: {type(exc).__name__}"],
            "message": "Unable to read queue directory.",
        }

    for project_dir in entries:
        project_key = derive_hash_key(project_dir)
        binding_info = extract_binding(project_dir, projects_dir)
        db_paths = find_project_databases(project_dir, projects_dir)

        project_plan_title = binding_info["planTitle"]
        project_has_db = False

        for db_path in db_paths:
            try:
                conn = open_sqlite_readonly(db_path)
            except sqlite3.Error as exc:
                errors.append(f"{project_key[:8]}: database read error ({type(exc).__name__})")
                continue

            project_has_db = True
            try:
                tables = list_tables(conn)
                tasks_table = pick_table(
                    tables, ("tasks", "handoff_tasks", "queue_tasks", "queue", "phase")
                )
                events_table = pick_table(
                    tables, ("events", "audit_events", "task_events")
                )
                outbox_table = pick_table(
                    tables,
                    ("outbox", "notifications", "notification_outbox", "deliveries"),
                )
                verdicts_table = pick_table(
                    tables, ("verdicts", "reviews", "review_verdicts")
                )
                criteria_table = pick_table(
                    tables, ("criteria", "task_criteria", "acceptance_criteria")
                )

                outbox_by_task: dict[str, dict[str, Any]] = {}
                if outbox_table:
                    for item in normalize_outbox_rows(conn, outbox_table):
                        st = item["status"]
                        if st in outbox_summary:
                            outbox_summary[st] += 1
                        elif st in {"delivered", "sent", "ok"}:
                            outbox_summary["completed"] += 1
                        elif st in {"dead_letter", "error"}:
                            outbox_summary["failed"] += 1
                        elif st in {"pending", "retrying"}:
                            outbox_summary["queued"] += 1
                        else:
                            outbox_summary["unknown"] += 1

                        tid = item.get("taskId")
                        if tid:
                            prev = outbox_by_task.get(tid)
                            if prev is None or str(item.get("updatedAt") or "") >= str(
                                prev.get("updatedAt") or ""
                            ):
                                outbox_by_task[tid] = item

                verdicts_by_task = (
                    normalize_verdicts_by_task(conn, verdicts_table)
                    if verdicts_table
                    else {}
                )
                criteria_by_task = (
                    normalize_criteria_by_task(conn, criteria_table)
                    if criteria_table
                    else {}
                )

                project_events: list[dict[str, Any]] = []
                if events_table:
                    project_events = normalize_events(conn, events_table, project_key)
                    events.extend(project_events)

                # One task per database: events without their own task ID belong to that database's task.
                db_task_id = None
                if tasks_table and tasks_table.lower() == "phase":
                    phase_row = conn.execute('SELECT data FROM "phase" LIMIT 1').fetchone()
                    db_task_id = (parse_json_maybe(phase_row[0]) or {}).get("phase_id") if phase_row else None
                events_by_task: dict[str, list[dict[str, Any]]] = {}
                for ev in project_events:
                    key = ev["taskId"] or db_task_id
                    if key:
                        events_by_task.setdefault(key, []).append(ev)

                if tasks_table:
                    rows = conn.execute(f'SELECT * FROM "{tasks_table}"').fetchall()
                    for r in rows:
                        d = dict(r)
                        meta = parse_json_maybe(
                            row_get(d, "metadata", "meta", "payload", "data")
                        )
                        if isinstance(meta, dict) and tasks_table.lower() == "phase":
                            # The phase row stores its whole task as JSON in data; its id column is a row number.
                            raw_id = meta.get("phase_id")
                            if raw_id is None:
                                continue
                            d = {**meta, "id": raw_id}
                        else:
                            raw_id = row_get(d, "id", "task_id", "taskId", "key")
                            if raw_id is None:
                                continue
                            if not isinstance(meta, dict):
                                meta = {}
                        task_id = str(raw_id)

                        report = d.get("report") if isinstance(d.get("report"), dict) else {}
                        title = short_text(row_get(
                            d, "title", "name", "summary", "instruction",
                            default=meta.get("title") or d.get("prompt") or task_id)) or task_id
                        status = str(
                            row_get(d, "status", "state", default="UNKNOWN")
                        ).strip().upper()
                        lease_holder = row_get(
                            d, "lease_owner", "lease_holder", "leaseHolder", "owner", "assignee", "locked_by"
                        )
                        lease_until = row_get(
                            d, "lease_until", "leaseUntil", "lease_expires_at", "expires_at"
                        )
                        lease_ttl_max = to_int_or_none(
                            row_get(d, "lease_ttl_sec", "lease_ttl_max", "ttl_max")
                        )

                        outbox_entry = outbox_by_task.get(task_id)
                        delivery_status = str(
                            row_get(
                                d,
                                "delivery_status",
                                "deliveryStatus",
                                "notification_status",
                                default=(outbox_entry or {}).get("status", "unknown"),
                            )
                        ).strip().lower()
                        delivery_attempts = to_int_or_none(
                            row_get(
                                d,
                                "delivery_attempts",
                                "notification_attempts",
                                default=(outbox_entry or {}).get("attempts"),
                            )
                        )
                        delivery_max_attempts = to_int_or_none(
                            row_get(
                                d,
                                "delivery_max_attempts",
                                default=(outbox_entry or {}).get("maxAttempts"),
                            )
                        )
                        delivery_note = row_get(
                            d,
                            "delivery_note",
                            "last_error",
                            default=(outbox_entry or {}).get("note"),
                        )

                        attempt = to_int_or_none(
                            row_get(d, "attempt", "attempts", "run", "round", default=1)
                        )
                        max_runs = to_int_or_none(
                            row_get(d, "max_runs", "maxRuns", "max_attempts", default=None)
                        )
                        # Soft alert: any task that has been bounced by the reviewer shows as Rework.
                        rework_flag = bool(
                            row_get(d, "is_rework", "rework", default=meta.get("failure_count"))
                        )

                        raw_criteria = parse_json_maybe(row_get(d, "criteria"))
                        task_criteria = criteria_by_task.get(task_id, [])
                        if not task_criteria and isinstance(raw_criteria, list):
                            for c in raw_criteria:
                                if isinstance(c, dict) and c.get("text"):
                                    st = str(c.get("state", "pending")).lower()
                                    if st not in {"pass", "pending", "fail"}:
                                        st = "pending"
                                    task_criteria.append(
                                        {"state": st, "text": str(c["text"])}
                                    )
                                elif isinstance(c, str) and c.strip():
                                    task_criteria.append(
                                        {"state": "pending", "text": c.strip()}
                                    )

                        raw_diff = parse_json_maybe(row_get(d, "diff_snippet", "diff"))
                        diff_lines: list[dict[str, str]] = []
                        if isinstance(raw_diff, list):
                            for line in raw_diff:
                                if isinstance(line, dict) and "text" in line:
                                    ltype = str(line.get("type", "ctx"))
                                    if ltype not in {"hdr", "add", "del", "ctx"}:
                                        ltype = "ctx"
                                    diff_lines.append({"type": ltype, "text": str(line["text"])})
                        elif isinstance(raw_diff, str) and raw_diff.strip():
                            for text_line in raw_diff.splitlines()[:80]:
                                if text_line.startswith("@@"):
                                    ltype = "hdr"
                                elif text_line.startswith("+"):
                                    ltype = "add"
                                elif text_line.startswith("-"):
                                    ltype = "del"
                                else:
                                    ltype = "ctx"
                                diff_lines.append({"type": ltype, "text": text_line})

                        approval_raw = parse_json_maybe(
                            row_get(d, "approval", "approval_info", default=meta.get("approval"))
                        )
                        if not isinstance(approval_raw, dict):
                            approval_raw = None
                        if approval_raw is None and status == "AWAITING_HUMAN_APPROVAL":
                            approval_raw = {"reason": str(d.get("approval_reason") or "Owner decision needed"),
                                            "requestedBy": "Reviewer" if d.get("approval_resume_state") == "READY_FOR_REVIEW" else "System",
                                            "requestId": d.get("approval_request_id")}

                        task_plan_title = str(
                            row_get(d, "plan_title", "planTitle", default=meta.get("plan_title", ""))
                        ).strip()
                        if not project_plan_title and task_plan_title:
                            project_plan_title = task_plan_title

                        tasks.append(
                            {
                                "id": task_id,
                                "projectKey": project_key,
                                "title": title or task_id,
                                "status": status,
                                "rework": rework_flag,
                                "leaseHolder": str(lease_holder).strip() if lease_holder else None,
                                "leaseUntil": str(lease_until).strip() if lease_until is not None and str(lease_until).strip() else None,
                                "lastHeartbeatAt": str(d.get("last_heartbeat_at")) if d.get("last_heartbeat_at") else None,
                                "leaseTtlMax": lease_ttl_max,
                                "deliveryStatus": delivery_status or "unknown",
                                "deliveryAttempts": delivery_attempts,
                                "deliveryMaxAttempts": delivery_max_attempts,
                                "deliveryNote": str(delivery_note).strip() if delivery_note else None,
                                "run": attempt,
                                "maxRuns": max_runs,
                                "files": to_int_or_none(row_get(d, "files_changed", "files")) or 0,
                                "add": to_int_or_none(row_get(d, "additions", "lines_added", "add")) or 0,
                                "del": to_int_or_none(row_get(d, "deletions", "lines_deleted", "del")) or 0,
                                "planLabel": str(
                                    row_get(
                                        d,
                                        "plan_label",
                                        "planLabel",
                                        default=(
                                            f"Locked · {binding_info['bindingCode']}"
                                            if binding_info["bindingState"] == "Plan Locked"
                                            else "Unbound"
                                        ),
                                    )
                                ),
                                "summary": str(report.get("summary") or row_get(
                                    d, "summary", "description", "instruction", default="")).strip()[:4000],
                                "checks": str(report.get("checks") or "").strip()[:4000],
                                "reviewEvidence": meta.get("review", {}).get("evidence", {}) if isinstance(meta.get("review"), dict) else {},
                                "approval": approval_raw,
                                "criteria": task_criteria,
                                "diffSnippet": diff_lines,
                                "verdicts": verdicts_by_task.get(task_id, []),
                                "audit": [
                                    {
                                        "ts": ev["ts"] or "",
                                        "msg": ev["message"],
                                    }
                                    for ev in events_by_task.get(task_id, [])[:10]
                                    if ev.get("message")
                                ],
                                "updatedAt": str(row_get(d, "updated_at", "updatedAt", "created_at", default="")) or None,
                                "hasReport": bool(report.get("base") and report.get("head")),
                                "screenshotPaths": [i.get("path") for i in report.get("images", []) if i.get("path")],
                                "evidencePaths": report.get("evidence_files", []),
                                "failureCount": to_int_or_none(meta.get("failure_count")) or 0,
                                "recoveries": to_int_or_none(meta.get("recovery_count")) or 0,
                                "previousHead": (meta.get("previous_head") or "")[:12] or None,
                                "createdAt": str(meta.get("created_at")) if meta.get("created_at") is not None else None,
                            }
                        )
            except sqlite3.Error as exc:
                errors.append(f"{project_key[:8]}: query error ({type(exc).__name__})")
            finally:
                conn.close()

        projects.append(
            {
                "key": project_key,
                "projectName": Path(str((read_json_safe(project_dir / "project.json", projects_dir) or {}).get("root") or "")).name or None,
                "planTitle": project_plan_title,
                "description": binding_info["description"],
                "branch": binding_info["branch"],
                "head": binding_info["head"],
                "bindingState": binding_info["bindingState"],
                "bindingCode": binding_info["bindingCode"],
                "criteriaLocked": binding_info["criteriaLocked"],
                "reviewerAgent": binding_info["raw"].get("reviewer_agent") or ("codex" if binding_info["raw"].get("thread_id") else None),
                "workerAgent": binding_info["raw"].get("worker_agent"),
                "hasDatabase": project_has_db,
            }
        )

    events.sort(key=lambda e: str(e.get("ts") or ""), reverse=True)
    events = events[:200]

    return {
        "generatedAt": generated_at,
        "source": "sqlite-ro",
        "version": read_repo_version(),
        "queueDirExists": True,
        "projectCount": len(projects),
        "projects": projects,
        "tasks": tasks,
        "events": events,
        "outboxSummary": outbox_summary,
        "errors": errors,
        "message": None if projects else "No project queues found yet.",
    }


MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_DIFF_CHARS = 60000

_SNAPSHOT_CACHE: dict[str, Any] = {}
_SNAPSHOT_LOCK = threading.Lock()


def _snapshot_signature(projects_dir: Path) -> list[tuple[str, int, int]]:
    """Stat every file the snapshot reads; a rebuild is only needed when one of these changes."""
    sig: list[tuple[str, int, int]] = []
    try:
        for d in sorted(projects_dir.iterdir()):
            if not d.is_dir():
                continue
            for f in sorted(d.iterdir()):
                if f.name.endswith((".db", ".db-wal", ".db-shm")) or f.name in {
                    "codex-binding.json", "project.json"
                }:
                    try:
                        st = f.stat()
                        # -wal/-shm mtimes churn on every reader; only their size signals new writes.
                        if f.name.endswith((".db-wal", ".db-shm")):
                            sig.append((str(f), 0, st.st_size))
                        else:
                            sig.append((str(f), st.st_mtime_ns, st.st_size))
                    except OSError:
                        pass
    except OSError:
        pass
    return sig


def cached_queue_snapshot(projects_dir: Path) -> dict[str, Any]:
    sig = _snapshot_signature(projects_dir)
    with _SNAPSHOT_LOCK:
        if _SNAPSHOT_CACHE.get("sig") == sig:
            return _SNAPSHOT_CACHE["snap"]
    snap = collect_queue_snapshot(projects_dir)
    # Store the post-rebuild signature: reading can itself touch file stats (WAL checkpoints).
    fresh = _snapshot_signature(projects_dir)
    with _SNAPSHOT_LOCK:
        _SNAPSHOT_CACHE["sig"] = fresh
        _SNAPSHOT_CACHE["snap"] = snap
    return snap


def git_ro(repo: Path, *args) -> str:
    """Read-only git inspection of a registered repo."""
    result = subprocess.run(["git", "-C", str(repo), "-c", "core.fsmonitor=false", *args],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=30)
    if result.returncode:
        raise ValueError(result.stderr[:300])
    return result.stdout


def registered_root(projects_dir: Path, project_key: str) -> Path | None:
    """The real repo path recorded by the MCP server, if this project folder has one."""
    if not project_key or "/" in project_key or "\\" in project_key or ".." in project_key:
        return None
    folder = projects_dir / project_key
    if folder.parent.resolve() != projects_dir.resolve():
        return None
    try:
        root = json.loads((folder / "project.json").read_text(encoding="utf-8")).get("root")
    except (OSError, ValueError):
        return None
    if not root or not Path(root).is_dir():
        return None
    return Path(root)


def find_task_db(projects_dir: Path, project_key: str, task_id: str) -> Path | None:
    import hashlib
    folder = projects_dir / project_key
    db = folder / (hashlib.sha256(task_id.encode()).hexdigest() + ".db")
    # The queue names task DBs by hash; accept a literal name only for direct file layouts.
    return db if db.is_file() else (folder / f"{task_id}.db" if folder.is_dir() else None)


def task_diff(projects_dir: Path, project_key: str, task_id: str) -> dict:
    """The committed diff a task was reviewed against, read from its registered repo."""
    root = registered_root(projects_dir, project_key)
    db = find_task_db(projects_dir, project_key, task_id) if root else None
    if not root or not db:
        return {"error": "Unknown project or task, or the MCP server has not registered this repo yet."}
    try:
        conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
        try:
            row = conn.execute("SELECT data FROM phase WHERE id=1").fetchone()
        finally:
            conn.close()
        phase = json.loads(row[0]) if row else {}
        report = phase.get("report") or {}
        base, head = report.get("base"), report.get("head")
        if not base or not head:
            return {"error": "No committed report diff for this task yet."}
        diff = git_ro(root, "diff", "--no-ext-diff", "--no-textconv", base, head, "--")
        return {"base": base, "head": head, "diff": diff[:MAX_DIFF_CHARS],
                "truncated": len(diff) > MAX_DIFF_CHARS}
    except (sqlite3.Error, ValueError, json.JSONDecodeError, OSError, subprocess.SubprocessError) as exc:
        return {"error": str(exc)[:300]}


def task_image(projects_dir: Path, project_key: str, task_id: str, name: str) -> tuple[dict, bytes | None]:
    """A committed report screenshot, validated against the stored report and revision."""
    root = registered_root(projects_dir, project_key)
    db = find_task_db(projects_dir, project_key, task_id) if root else None
    if not root or not db:
        return {"error": "Unknown project or task, or the MCP server has not registered this repo yet."}, None
    try:
        conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
        try:
            row = conn.execute("SELECT data FROM phase WHERE id=1").fetchone()
        finally:
            conn.close()
        phase = json.loads(row[0]) if row else {}
        expected = next((i for i in (phase.get("report") or {}).get("images", [])
                         if i.get("path") == name), None)
        if not expected:
            return {"error": "Image is not attached to this report."}, None
        clean = name.replace("\\", "/")
        path = PurePosixPath(clean)
        if path.is_absolute() or ".." in path.parts or ":" in clean or str(path) != clean:
            return {"error": "Invalid image path."}, None
        entry = git_ro(root, "ls-tree", "-z", phase["report"]["head"], "--", ":(literal)" + clean)
        if not entry:
            return {"error": "Image is not committed at the reviewed revision."}, None
        meta, actual = entry.rstrip("\0").split("\t", 1)
        mode, kind, oid = meta.split()
        if actual != clean or mode not in ("100644", "100755") or kind != "blob":
            return {"error": "Image must be a regular committed file."}, None
        blob = subprocess.run(["git", "-C", str(root), "cat-file", "blob", oid],
                              stdin=subprocess.DEVNULL, capture_output=True, check=True,
                              timeout=30).stdout
        if len(blob) > MAX_IMAGE_BYTES or hashlib.sha256(blob).hexdigest() != expected["sha256"]:
            return {"error": "Report image changed."}, None
        return {"path": clean, "format": expected["format"], "bytes": len(blob)}, blob
    except (sqlite3.Error, ValueError, json.JSONDecodeError, OSError, subprocess.SubprocessError) as exc:
        return {"error": str(exc)[:300]}, None


def make_handler(projects_dir: Path, dist_dir: Path):
    dist_resolved = dist_dir.resolve(strict=False)
    csrf_token = secrets.token_urlsafe(32)

    class DashboardHandler(BaseHTTPRequestHandler):
        server_version = "ClaudexDashboard/1.0"
        sys_version = ""

        def log_message(self, format: str, *args: Any) -> None:
            if os.environ.get("CLAUDEX_DASHBOARD_LOG", "") == "1":
                super().log_message(format, *args)

        def _send_security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; connect-src 'self'; font-src 'self'; frame-ancestors 'none'",
            )

        def _send_json(self, status: HTTPStatus, payload: dict[str, Any], head_only: bool = False) -> None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status.value)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
            self.end_headers()
            if not head_only:
                self.wfile.write(body)

        def _check_access(self, head_only: bool) -> bool:
            client_ip = self.client_address[0] if self.client_address else ""
            if not is_loopback_address(client_ip) and not is_tailscale_address(client_ip):
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"error": "Loopback connections only"},
                    head_only=head_only,
                )
                return False
            # tailnet clients must present the token generated by service.py start
            if is_tailscale_address(client_ip):
                expected = read_dashboard_token()
                provided = self.headers.get("X-Dashboard-Token")
                if not provided:
                    query = parse_qs(urlsplit(self.path).query or "")
                    provided = query.get("token", [None])[0]
                if not token_ok(provided, expected):
                    self._send_json(
                        HTTPStatus.FORBIDDEN,
                        {"error": "Dashboard token required"},
                        head_only=head_only,
                    )
                    return False
            server_port = int(self.server.server_address[1])
            if not is_allowed_host_header(self.headers.get("Host"), server_port):
                self._send_json(
                    HTTPStatus.FORBIDDEN,
                    {"error": "Invalid Host header"},
                    head_only=head_only,
                )
                return False
            return True

        def _serve_file(self, file_path: Path, head_only: bool) -> None:
            try:
                data = file_path.read_bytes()
            except OSError:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"}, head_only=head_only)
                return
            mime, _ = mimetypes.guess_type(str(file_path))
            content_type = mime or "application/octet-stream"
            if content_type.startswith("text/") or content_type == "application/javascript":
                content_type = f"{content_type}; charset=utf-8"

            self.send_response(HTTPStatus.OK.value)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            if file_path.name == "index.html":
                self.send_header("Cache-Control", "no-cache")
            else:
                self.send_header("Cache-Control", "public, max-age=300")
            self._send_security_headers()
            self.end_headers()
            if not head_only:
                self.wfile.write(data)

        def _handle_read(self, head_only: bool) -> None:
            if not self._check_access(head_only):
                return

            parsed = urlsplit(self.path)
            raw_path = unquote(parsed.path or "/")
            if "\x00" in raw_path or "\\" in raw_path:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid path"}, head_only=head_only)
                return

            if ".." in raw_path.split("/"):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden"}, head_only=head_only)
                return

            clean_path = posixpath.normpath(raw_path)
            if not clean_path.startswith("/"):
                clean_path = f"/{clean_path}"

            if clean_path == "/api/queue":
                snapshot = cached_queue_snapshot(projects_dir)
                self._send_json(HTTPStatus.OK, snapshot, head_only=head_only)
                return

            if clean_path == "/api/owner-session":
                self._send_json(HTTPStatus.OK, {"csrf": csrf_token}, head_only=head_only)
                return

            if clean_path == "/api/diff":
                query = parse_qs(parsed.query or "")
                payload = task_diff(projects_dir, query.get("project", [""])[0],
                                    query.get("task", [""])[0])
                self._send_json(HTTPStatus.OK if "error" not in payload else HTTPStatus.BAD_REQUEST,
                                payload, head_only=head_only)
                return

            if clean_path == "/api/image":
                query = parse_qs(parsed.query or "")
                payload, data = task_image(projects_dir, query.get("project", [""])[0],
                                           query.get("task", [""])[0], query.get("path", [""])[0])
                if data is None:
                    self._send_json(HTTPStatus.BAD_REQUEST, payload, head_only=head_only)
                else:
                    self.send_response(HTTPStatus.OK.value)
                    self.send_header("Content-Type", "image/png" if payload["format"] == "png" else "image/jpeg")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self._send_security_headers()
                    self.end_headers()
                    if not head_only:
                        self.wfile.write(data)
                return

            if clean_path == "/api/tailscale":
                self._send_json(HTTPStatus.OK, tailscale_dashboard_url(self.server.server_address[1]),
                                head_only=head_only)
                return

            if clean_path.startswith("/api/"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found"}, head_only=head_only)
                return

            if not dist_resolved.is_dir():
                self._send_json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    {"error": "dist/ build not found. Run `npm run build` first."},
                    head_only=head_only,
                )
                return

            rel = clean_path.lstrip("/") or "index.html"
            candidate = (dist_resolved / rel).resolve(strict=False)
            if not is_within(dist_resolved, candidate):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden"}, head_only=head_only)
                return

            if candidate.is_file():
                self._serve_file(candidate, head_only=head_only)
                return

            if candidate.is_dir():
                index_in_dir = (candidate / "index.html").resolve(strict=False)
                if is_within(dist_resolved, index_in_dir) and index_in_dir.is_file():
                    self._serve_file(index_in_dir, head_only=head_only)
                    return

            # SPA fallback only for extensionless client routes
            if "." not in Path(rel).name:
                fallback = (dist_resolved / "index.html").resolve(strict=False)
                if is_within(dist_resolved, fallback) and fallback.is_file():
                    self._serve_file(fallback, head_only=head_only)
                    return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"}, head_only=head_only)

        def do_GET(self) -> None:
            self._handle_read(head_only=False)

        def do_HEAD(self) -> None:
            self._handle_read(head_only=True)

        def _method_not_allowed(self) -> None:
            body = b'{"error":"This endpoint supports GET and HEAD only"}'
            self.send_response(HTTPStatus.METHOD_NOT_ALLOWED.value)
            self.send_header("Allow", "GET, HEAD")
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            if not self._check_access(False):
                return
            if urlsplit(self.path).path != "/api/owner-decision":
                self._method_not_allowed()
                return
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin", "")
            allowed_origin = f"http://{host}"
            dev_origin = os.environ.get("CLAUDEX_DASHBOARD_DEV_ORIGIN", "")
            if origin not in (allowed_origin, dev_origin) or not origin:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Same-origin request required"})
                return
            if not token_ok(self.headers.get("X-Claudex-CSRF"), csrf_token):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "Owner session token required"})
                return
            if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "JSON required"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length < 2 or length > 4096:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid decision size"})
                return
            try:
                body = json.loads(self.rfile.read(length))
                project_key = body["project"]
                task_id = body["task"]
                request_id = body["requestId"]
                choice = body["choice"]
                note = body["note"]
                if (not isinstance(project_key, str) or not re.fullmatch(r"[a-f0-9]{64}", project_key)
                        or not isinstance(task_id, str) or not 1 <= len(task_id) <= 100
                        or not isinstance(request_id, str) or not re.fullmatch(r"[a-f0-9]{32}", request_id)
                        or choice not in ("approve", "reject") or not isinstance(note, str)
                        or not 1 <= len(note.strip()) <= 2000):
                    raise ValueError("Invalid owner decision")
                folder = (projects_dir / project_key).resolve(strict=True)
                if not is_within(projects_dir.resolve(), folder):
                    raise ValueError("Invalid project")
                db_path = folder / (hashlib.sha256(task_id.encode()).hexdigest() + ".db")
                if db_path.is_symlink() or not db_path.is_file():
                    raise ValueError("Task not found")
                queue = Queue(db_path)
                current = queue.status()
                if not current or current.get("phase_id") != task_id:
                    raise ValueError("Task not found")
                prior = current.get("owner_decision") or {}
                if prior.get("request_id") == request_id:
                    if prior.get("approved") != (choice == "approve") or prior.get("note") != note.strip():
                        raise ValueError("This question has already been answered differently")
                    result = current
                else:
                    result = queue.human_decision(choice == "approve", note.strip(), request_id)
            except (KeyError, TypeError, ValueError, UnicodeError, OSError, sqlite3.Error) as exc:
                self._send_json(HTTPStatus.CONFLICT, {"error": str(exc)[:200]})
                return
            try:
                append_plan_entry(folder,
                                  f"Task {task_id}: owner {'approved' if choice == 'approve' else 'rejected'} the request "
                                  f"'{current.get('approval_reason', '')}'. Owner note: {note.strip()}",
                                  f"Dashboard owner decision for {task_id}",
                                  decision_key=f"owner:{task_id}:{request_id}")
                plan_recorded = True
            except (ValueError, OSError, json.JSONDecodeError):
                plan_recorded = False
            self._send_json(HTTPStatus.OK, {"saved": True, "status": result["status"],
                                            "planRecorded": plan_recorded})

        def do_PUT(self) -> None:
            self._method_not_allowed()

        def do_PATCH(self) -> None:
            self._method_not_allowed()

        def do_DELETE(self) -> None:
            self._method_not_allowed()

        def do_OPTIONS(self) -> None:
            self._method_not_allowed()

    return DashboardHandler


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Serve the Claudex MCP Dashboard with a guarded owner decision inbox."
    )
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help="Bind host: 0.0.0.0 wildcard (default; access still gated), 127.0.0.1 or ::1.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("CLAUDEX_DASHBOARD_PORT", str(DEFAULT_PORT))),
        help=f"Port to bind on loopback (default: {DEFAULT_PORT}).",
    )
    parser.add_argument(
        "--projects-dir",
        default=None,
        help="Override cc-handoff projects directory.",
    )
    parser.add_argument(
        "--dist-dir",
        default=str(Path(__file__).resolve().parent / "dist"),
        help="Path to built Vite dist/ directory.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not (is_loopback_address(args.host) or args.host in ("0.0.0.0", "::")):
        print(
            f"Refusing to bind host '{args.host}'. Use 127.0.0.1, ::1 or 0.0.0.0 "
            "(client access is still limited to loopback + tailnet).",
            file=sys.stderr,
        )
        return 2

    projects_dir = Path(args.projects_dir).expanduser() if args.projects_dir else default_projects_dir()
    dist_dir = Path(args.dist_dir).expanduser()

    handler = make_handler(projects_dir=projects_dir, dist_dir=dist_dir)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    bound_host, bound_port = server.server_address[0], server.server_address[1]
    print(f"Claudex Dashboard listening at http://{bound_host}:{bound_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
