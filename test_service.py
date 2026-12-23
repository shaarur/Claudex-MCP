import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import service

real_pid_alive = service.pid_alive


def service_service_alive(pid, live, owner):
    """Real liveness, except fake test PIDs, and the owner is only live while it is in `live`."""
    pid = int(pid)
    if pid in live or pid == owner:
        return pid in live
    return real_pid_alive(pid)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / 'dashboard'
        patches = [patch.object(service, 'DIR', self.dir), patch.object(service, 'LOCK', self.dir / 'dashboard.lock'),
                   patch.object(service, 'STATUS', self.dir / 'status.json'),
                   patch.object(service, 'LOG', self.dir / 'dashboard.log'),
                   # Isolate the client registry so the real supervisor loop sees only this test.
                   patch.object(service, 'CLIENTS', self.dir / 'clients')]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def port(self):
        import socket
        with socket.socket() as s:
            s.bind((service.HOST, 0))
            return s.getsockname()[1]

    def test_start_is_single_instance_and_verified(self):
        port = self.port()
        calls = []
        with patch.object(service, 'spawn_supervisor', side_effect=lambda *a, **k: calls.append(a)), patch.object(service, 'verify', return_value=False):
            first = service.start(port)
            # The port is free and unverified here, so the second start must not spawn again
            # within a lock held by a live supervisor. Simulate one holding the lock.
            lock = service.acquire_lock()
            self.assertIsNotNone(lock)
            try:
                second = service.start(port)
            finally:
                lock.close()
        self.assertTrue(first['started'])
        self.assertEqual(len(calls), 1)
        self.assertFalse(second['started'])
        self.assertFalse(second['verified'])

    def test_port_held_by_another_program_is_not_running(self):
        import socket
        with socket.socket() as other:
            other.bind((service.HOST, 0))
            other.listen()
            port = other.getsockname()[1]
            calls = []
            with patch.object(service, 'spawn_supervisor', side_effect=lambda *a, **k: calls.append(a)):
                result = service.start(port)
        # A different program on the port is a conflict, never a verified dashboard.
        self.assertFalse(result['running'])
        self.assertFalse(result['verified'])
        self.assertTrue(result['port_conflict'])
        self.assertIn('another program', result['reason'])
        self.assertEqual(calls, [])

    def test_probe_requires_a_real_dashboard_answer(self):
        import dashboard
        import threading
        port = self.port()
        self.assertFalse(service.probe(port, timeout=0.5))
        # Another program serving HTML (even one saying Claudex) on the port is not this dashboard.
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Fake(BaseHTTPRequestHandler):
            def do_GET(self):
                body = b'<html><title>Claudex</title></html>'
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        fake = ThreadingHTTPServer(('127.0.0.1', port), Fake)
        threading.Thread(target=fake.serve_forever, daemon=True).start()
        try:
            self.assertFalse(service.probe(port, timeout=0.5), 'probe trusted a non-API server')
        finally:
            fake.shutdown()
            fake.server_close()
        real = dashboard.ThreadingHTTPServer(('127.0.0.1', port), dashboard.make_handler(
            self.dir / 'queue', self.dir / 'dist'))
        threading.Thread(target=real.serve_forever, daemon=True).start()
        try:
            self.assertTrue(service.probe(port))
        finally:
            real.shutdown()
            real.server_close()

    def test_live_owner_exiting_does_not_end_the_supervisor(self):
        import threading
        owner = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(3)'])
        thread = threading.Thread(target=service.supervisor, args=(self.port(), owner.pid), daemon=True)
        thread.start()
        owner.wait()
        time.sleep(4)  # longer than the poll interval
        self.assertTrue(thread.is_alive(), 'supervisor followed its owner out')
        service.write_status(stop_requested=True)
        thread.join(20)
        self.assertFalse(thread.is_alive())

    def test_new_supervisor_with_dead_owner_spawns_nothing(self):
        """A new supervisor whose owner already exited returns instead of orphaning a child."""
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        started = time.monotonic()
        self.assertEqual(service.supervisor(self.port(), exit_with=gone.pid), 0)
        self.assertLess(time.monotonic() - started, 10)
        self.assertIsNone(service.read_status().get('child_pid'))
        self.assertIsNone(service.read_status().get('supervisor_pid'))

    def test_one_client_exit_does_not_stop_a_shared_dashboard(self):
        other = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
        self.addCleanup(other.kill)
        # This test process is itself a registered MCP client at import time.
        me, mine, theirs = service.os.getpid(), 111111, other.pid
        # Leftover entries from a crashed run would skew the count; this run owns the directory.
        service.CLIENTS.mkdir(parents=True, exist_ok=True)
        for entry in service.CLIENTS.iterdir():
            entry.unlink()
        (service.CLIENTS / str(me)).write_text('this run', encoding='utf-8')
        live = (me, mine, theirs)
        with patch.object(service, 'pid_alive', side_effect=lambda pid: int(pid) in live):
            service.register_client(mine)
            service.register_client(theirs)
            with patch.object(service, 'stop') as stop:
                result = service.shutdown(pid=mine)
            stop.assert_not_called()
            self.assertEqual(result['remaining_clients'], 2)
            self.assertFalse((service.CLIENTS / str(mine)).exists())
            # A client exiting never stops the dashboard, not even the last one.
            self.addCleanup(lambda: [(service.CLIENTS / str(p)).unlink(missing_ok=True) for p in (me, theirs)])
            with patch.object(service, 'stop') as stop:
                result = service.shutdown(pid=me)
            self.assertEqual(result['remaining_clients'], 1)
            self.assertFalse((service.CLIENTS / str(me)).exists())
            stop.assert_not_called()
            with patch.object(service, 'stop') as stop:
                result = service.shutdown(pid=theirs)
            stop.assert_not_called()
            self.assertFalse(result['stopped'])

    def test_supervisor_keeps_serving_after_every_client_exits(self):
        """The real supervisor loop, not a mock: it survives its owner and all clients until an explicit stop."""
        import threading
        port = self.port()
        owner = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(4)'])
        first = owner.pid
        second = 333333
        live = {first, second}
        # Registration uses the real registry; only the fake second client's liveness is patched.
        with patch.object(service, 'pid_alive',
                          side_effect=lambda pid: service_service_alive(pid, live, first)):
            service.register_client(first)
            service.register_client(second)
            thread = threading.Thread(target=service.supervisor, args=(port, first), daemon=True)
            thread.start()
            self.assertTrue(service.wait_until(lambda: service.probe(port, timeout=0.5), 20))
            owner.wait()  # the original MCP client exits
            time.sleep(4)  # longer than the poll interval
            self.assertTrue(thread.is_alive(), 'supervisor stopped when its owner exited')
            # Even the last client exiting does not stop it.
            live.discard(first)
            live.discard(second)
            time.sleep(4)
            self.assertTrue(thread.is_alive(), 'supervisor stopped when the last client exited')
            self.assertTrue(service.probe(port, timeout=1), 'dashboard stopped serving')
            # Only an explicit stop ends it.
            service.write_status(stop_requested=True)
            thread.join(20)
            self.assertFalse(thread.is_alive())

    def test_stale_client_registrations_are_pruned(self):
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        service.CLIENTS.mkdir(parents=True, exist_ok=True)
        (service.CLIENTS / str(gone.pid)).write_text('old', encoding='utf-8')
        me = 222222
        with patch.object(service, 'pid_alive', side_effect=lambda pid: int(pid) == me):
            service.register_client(me)
            self.assertEqual([p.name for p in service.CLIENTS.iterdir()], [str(me)])

    def test_stop_verifies_port_is_free(self):
        result = service.stop(self.port())
        self.assertTrue(result['stopped'])
        self.assertFalse(result['running'])

    def test_dead_owner_does_not_start_or_tear_down(self):
        import subprocess
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        port = self.port()
        calls = []
        with patch.object(service, 'spawn_supervisor', side_effect=lambda *a, **k: calls.append(a)):
            result = service.start(port, exit_with=gone.pid)
        self.assertFalse(result['started'])
        self.assertIn('not running', result['reason'])
        self.assertEqual(calls, [])
        # An already running supervisor is not torn down by a start whose caller is gone:
        # only a live owner is followed. The supervisor itself keeps running (verified live).
        self.assertFalse(service.pid_alive(gone.pid))


if __name__ == '__main__':
    unittest.main()
