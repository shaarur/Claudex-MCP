"""Managed lifecycle for the read-only dashboard.

Keeps exactly one dashboard running on loopback, independent of the coding
session:

    service.py start    # spawn a detached supervisor and verify it serves
    service.py status   # real HTTP check plus the recorded process
    service.py stop     # explicit owner stop
    service.py run      # the supervisor loop (internal)

The supervisor holds an OS file lock for its whole life, so a second start
cannot create a duplicate. It restarts a crashed server child with backoff
and exits on stop, another instance taking over, or --exit-with <pid> (the
MCP server process) ending, but only when no other MCP client still uses it.
State lives in %LOCALAPPDATA%\\cc-handoff\\dashboard.
"""
import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HOST = '127.0.0.1'
PORT = 8766
DIR = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.local' / 'share'))) / 'cc-handoff' / 'dashboard'
LOCK = DIR / 'dashboard.lock'
STATUS = DIR / 'status.json'
LOG = DIR / 'dashboard.log'
CLIENTS = DIR / 'clients'
HERE = Path(__file__).resolve().parent
BACKOFF = [1, 2, 5, 10, 30]


def url(port=PORT):
    return f'http://{HOST}:{port}/'


def probe(port=PORT, timeout=2):
    """Real service status: does this dashboard's API answer on loopback?

    The API check identifies the dashboard even when dist/ is not built yet,
    so another program that happens to serve HTML on the port is not trusted.
    """
    try:
        with urllib.request.urlopen(url(port) + 'api/queue', timeout=timeout) as response:
            return response.status == 200 and 'generatedAt' in json.loads(response.read())
    except (OSError, ValueError):
        return False


def read_status():
    try:
        return json.loads(STATUS.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def write_status(**values):
    DIR.mkdir(parents=True, exist_ok=True)
    data = dict(read_status(), updated_at=time.time(), **values)
    temp = STATUS.with_name(STATUS.name + '.tmp')
    temp.write_text(json.dumps(data), encoding='utf-8')
    os.replace(temp, STATUS)


def pid_alive(pid):
    if not pid:
        return False
    if os.name == 'nt':
        # os.kill(pid, 0) succeeds for a just-exited PID on Windows, so open the process.
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == 259
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def port_in_use(port=PORT):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((HOST, port)) == 0


def acquire_lock():
    """Return an open handle holding the exclusive lock, or None if another instance has it."""
    DIR.mkdir(parents=True, exist_ok=True)
    handle = open(LOCK, 'a+')
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def wait_until(predicate, seconds, step=0.2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return predicate()


def verify(seconds=8, port=PORT):
    """Only report running after a real HTTP answer."""
    return wait_until(lambda: probe(port), seconds)


# --- MCP client registrations -------------------------------------------------

def register_client(pid=None):
    """Record this MCP server as a dashboard user so another client's exit cannot stop it."""
    pid = pid or os.getpid()
    CLIENTS.mkdir(parents=True, exist_ok=True)
    (CLIENTS / str(pid)).write_text(str(time.time()), encoding='utf-8')
    for stale in CLIENTS.iterdir():
        if stale.stem != str(pid) and not pid_alive(int(stale.stem)):
            stale.unlink(missing_ok=True)
    return pid


def unregister_client(pid=None):
    """Drop this client; return how many other live MCP clients still use the dashboard."""
    pid = pid or os.getpid()
    (CLIENTS / str(pid)).unlink(missing_ok=True)
    return live_clients()


def live_clients():
    """Registered MCP clients that are still running, pruning the rest."""
    count = 0
    for entry in CLIENTS.iterdir() if CLIENTS.is_dir() else []:
        if pid_alive(int(entry.stem)):
            count += 1
        else:
            entry.unlink(missing_ok=True)
    return count


def owner_gone(follow):
    """Only an explicit stop ends the dashboard.

    It used to also end when the MCP client that started it exited, which made the
    dashboard disappear whenever a coding session ended. Now a dead owner is simply
    forgotten: the supervisor keeps serving (and recovering the child) until
    service.py stop or dashboard_stop is called.
    """
    return False


# --- lifecycle ---------------------------------------------------------------

def spawn_supervisor(port=PORT, exit_with=None):
    DIR.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, '-X', 'utf8', str(HERE / 'service.py'), 'run', '--port', str(port)]
    if exit_with:
        command += ['--exit-with', str(exit_with)]
    options = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   cwd=str(HERE), close_fds=True)
    if os.name == 'nt':
        # Its own process group survives this MCP process and the coding session.
        options['creationflags'] = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    else:
        options['start_new_session'] = True
    subprocess.Popen(command, **options)


def ensure_token():
    """Tailnet access token: generated once, shown on start, required by non-loopback clients."""
    token_file = DIR / 'token'
    try:
        existing = token_file.read_text(encoding='utf-8').strip()
    except OSError:
        existing = ''
    if existing:
        return existing
    import secrets
    token = secrets.token_hex(8)
    DIR.mkdir(parents=True, exist_ok=True)
    token_file.write_text(token + '\n', encoding='utf-8')
    return token


def start(port=PORT, exit_with=None, spawn=None):
    """Start once, or report the verified running instance. Never creates a duplicate."""
    if probe(port):
        return {'running': True, 'verified': True, 'url': url(port), 'started': False,
                'pid': read_status().get('supervisor_pid')}
    if port_in_use(port):
        # Another program owns the port: not verified as the dashboard, so not running.
        return {'running': False, 'verified': False, 'url': url(port), 'started': False, 'port_conflict': True,
                'reason': f'Port {port} is used by another program; the dashboard was not started.'}
    if exit_with and not pid_alive(int(exit_with)):
        # Never start a supervisor that would immediately exit because its owner is gone.
        return {'running': False, 'verified': False, 'url': url(port), 'started': False,
                'reason': f'The process to follow ({exit_with}) is not running; the dashboard was not started.'}
    lock = acquire_lock()
    if lock is None:
        # A supervisor exists but is still booting or restarting.
        ok = verify(8, port)
        return {'running': ok, 'verified': ok, 'url': url(port), 'started': False,
                'pid': read_status().get('supervisor_pid'),
                'reason': None if ok else 'A dashboard supervisor is starting but has not answered yet.'}
    lock.close()
    (spawn or spawn_supervisor)(port, exit_with)
    ok = verify(8, port)
    result = {'running': ok, 'verified': ok, 'url': url(port), 'started': True,
              'pid': read_status().get('supervisor_pid'),
              'reason': None if ok else 'Started, but no verified HTTP answer yet; check the dashboard log.'}
    try:
        result['tailnet_token'] = ensure_token()
    except OSError:
        pass
    return result


def stop(port=PORT):
    """Explicit owner stop: ask the supervisor to exit and verify the port is free."""
    info = read_status()
    pid = info.get('supervisor_pid')
    if pid and pid_alive(pid):
        write_status(stop_requested=True)
        wait_until(lambda: not pid_alive(pid), 15)
    still = probe(port) or port_in_use(port)
    return {'running': still, 'stopped': not still, 'pid': pid}


def shutdown(port=PORT, pid=None):
    """Called when one MCP client exits. Only an explicit stop ends the dashboard."""
    return {'stopped': False, 'remaining_clients': unregister_client(pid)}


def _install_stop_signals(event):
    def handler(*_):
        event.set()
    for name in ('SIGTERM', 'SIGINT', 'SIGBREAK'):
        sig = getattr(signal, name, None)
        if sig is not None:
            try:
                signal.signal(sig, handler)
            except (OSError, ValueError):
                pass


def supervisor(port=PORT, exit_with=None):
    """Hold the lock, keep the server child alive, and exit only for a reason."""
    handle = acquire_lock()
    if handle is None:
        return 0
    import threading
    event = threading.Event()
    _install_stop_signals(event)
    if exit_with and not pid_alive(int(exit_with)):
        # A new supervisor whose owner is already gone would only spawn a child to orphan it.
        handle.close()
        return 0
    child = None
    restarts = 0
    follow = int(exit_with) if exit_with else None
    write_status(supervisor_pid=os.getpid(), port=port, started_at=time.time(),
                 stop_requested=False, child_pid=None, crashes=0)
    try:
        while not event.is_set():
            if read_status().get('stop_requested'):
                break
            if owner_gone(follow):
                break
            if child is None or child.poll() is not None:
                if child is not None:
                    restarts += 1
                    pause = BACKOFF[min(restarts, len(BACKOFF)) - 1]
                    write_status(child_pid=None, crashes=restarts, last_crash_at=time.time())
                    if event.wait(pause):
                        break
                    if read_status().get('stop_requested') or owner_gone(follow):
                        break
                with open(LOG, 'ab') as log:
                    child = subprocess.Popen([sys.executable, '-X', 'utf8', str(HERE / 'dashboard.py'),
                                              '--port', str(port)], stdin=subprocess.DEVNULL,
                                             stdout=log, stderr=log, cwd=str(HERE),
                                             creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                write_status(child_pid=child.pid, crashes=restarts, last_start_at=time.time())
            event.wait(1)
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(10)
            except subprocess.TimeoutExpired:
                child.kill()
        write_status(supervisor_pid=None, child_pid=None)
        handle.close()
    return 0


def backup_queue(source=None, dest=None):
    """Zip the queue state (plans, bindings, task history) so it survives a bad disk."""
    import zipfile
    source = Path(source or DIR.parent / 'projects')
    if not source.is_dir():
        return {'backed_up': False, 'reason': f'Queue directory not found: {source}'}
    dest = Path(dest or source.parent / 'backups')
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / ('cc-handoff-' + time.strftime('%Y%m%d-%H%M%S') + '.zip')
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in source.rglob('*'):
            if path.is_file() and not path.name.endswith(('-wal', '-shm', '.lock', '.tmp')):
                archive.write(path, path.relative_to(source))
    return {'backed_up': True, 'path': str(target), 'files': len(target and zipfile.ZipFile(target).namelist())}


def main(argv=None):
    parser = argparse.ArgumentParser(description='Managed lifecycle for the read-only dashboard.')
    parser.add_argument('command', choices=['start', 'status', 'stop', 'run', 'backup'])
    parser.add_argument('--port', type=int, default=PORT)
    parser.add_argument('--exit-with', type=int, default=None, help='exit when this process ends')
    parser.add_argument('--dest', default=None, help='backup output directory')
    args = parser.parse_args(argv)
    if args.command == 'start':
        result = start(args.port, args.exit_with)
    elif args.command == 'status':
        info = read_status()
        running = probe(args.port)
        result = {'running': running, 'verified': running, 'url': url(args.port),
                  'pid': info.get('supervisor_pid'), 'child_pid': info.get('child_pid'),
                  'crashes': info.get('crashes', 0), 'stop_requested': info.get('stop_requested', False),
                  'port_in_use_by_other': (not running) and port_in_use(args.port)}
    elif args.command == 'stop':
        result = stop(args.port)
    elif args.command == 'backup':
        result = backup_queue(dest=args.dest)
    else:
        return supervisor(args.port, args.exit_with)
    print(json.dumps(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
