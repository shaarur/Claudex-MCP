"""Durable, versioned owner plan entries shared by MCP and dashboard."""
import hashlib
import json
import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def plan_lock(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / '.plan.lock').open('a+b') as lock:
        if lock.tell() == 0:
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            lock.seek(0)
            if os.name == 'nt':
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def validate_attachments(attachments):
    items = attachments or []
    if (not isinstance(items, list) or len(items) > 20
            or any(not isinstance(item, str) or not item.strip() or len(item) > 500
                   or any(ord(char) < 32 for char in item) for item in items)):
        raise ValueError('Provide up to 20 file paths or links for plan evidence')
    return [item.strip() for item in items]


def save_binding(folder: Path, data: dict):
    target = folder / 'codex-binding.json'
    temp = folder / ('binding-' + uuid.uuid4().hex + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    os.replace(temp, target)


def append_plan_entry(folder: Path, decision: str, source: str,
                      attachments=None, decision_key: str = '') -> dict:
    if not decision.strip() or not source.strip():
        raise ValueError('Decision and conversation source are required')
    files = validate_attachments(attachments)
    target = folder / 'codex-binding.json'
    with plan_lock(folder):
        if not target.exists():
            raise ValueError('Configure project agents and initial plan first')
        data = json.loads(target.read_text(encoding='utf-8'))
        entries = list(data.get('plan_sources') or [])
        if decision_key:
            prior = next((item for item in entries if item.get('decision_key') == decision_key), None)
            if prior:
                return {'plan_hash': prior['plan_hash'], 'plan_version': prior['version'],
                        'source': prior['source'], 'already_recorded': True}
        addition = f'\n\nDecision from {source.strip()[:200]}:\n{decision.strip()}'
        updated = (data.get('project_plan') or '') + addition
        if len(updated) > 60000:
            raise ValueError('Plan exceeds 60000 characters; archive and reconfigure deliberately')
        digest = hashlib.sha256(updated.encode()).hexdigest()
        plans = folder / 'plans'
        plans.mkdir(exist_ok=True)
        (plans / (digest + '.txt')).write_text(updated, encoding='utf-8')
        version = data.get('plan_version', 0) + 1
        entries.append({'version': version, 'plan_hash': digest,
                        'source': source.strip()[:200], 'at': time.time(),
                        'decision': decision.strip(), 'attachments': files,
                        'decision_key': decision_key or None})
        data.update(project_plan=updated, plan_hash=digest, plan_version=version,
                    plan_sources=entries)
        save_binding(folder, data)
        return {'plan_hash': digest, 'plan_version': version, 'source': source.strip()[:200]}
