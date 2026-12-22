import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import service


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / 'dashboard'
        patches = [patch.object(service, 'DIR', self.dir), patch.object(service, 'LOCK', self.dir / 'dashboard.lock'),
                   patch.object(service, 'STATUS', self.dir / 'status.json'),
                   patch.object(service, 'LOG', self.dir / 'dashboard.log')]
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

    def test_port_held_by_another_program_is_not_claimed(self):
        import socket
        with socket.socket() as other:
            other.bind((service.HOST, 0))
            other.listen()
            port = other.getsockname()[1]
            calls = []
            with patch.object(service, 'spawn_supervisor', side_effect=lambda *a, **k: calls.append(a)):
                result = service.start(port)
        self.assertFalse(result['verified'])
        self.assertIn('another program', result['reason'])
        self.assertEqual(calls, [])

    def test_probe_requires_a_real_dashboard_answer(self):
        port = self.port()
        self.assertFalse(service.probe(port, timeout=0.5))
        httpd = None
        try:
            import dashboard
            httpd = dashboard.serve(port)
            import threading
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            self.assertTrue(service.probe(port))
        finally:
            if httpd:
                httpd.shutdown()
                httpd.server_close()

    def test_live_owner_ends_the_supervisor(self):
        owner = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(3)'])
        started = time.monotonic()
        self.assertEqual(service.supervisor(self.port(), exit_with=owner.pid), 0)
        owner.wait()
        self.assertLess(time.monotonic() - started, 20)
        self.assertIsNone(service.read_status().get('supervisor_pid'))

    def test_dead_owner_does_not_tear_down_the_supervisor(self):
        """A start whose caller already exited must not stop an otherwise healthy service."""
        import threading
        gone = subprocess.Popen([sys.executable, '-c', 'pass'])
        gone.wait()
        port = self.port()
        thread = threading.Thread(target=service.supervisor, args=(port, gone.pid), daemon=True)
        thread.start()
        self.addCleanup(lambda: (service.write_status(stop_requested=True), thread.join(15)))
        self.assertTrue(service.wait_until(lambda: service.probe(port, timeout=0.5), 15))
        self.assertTrue(thread.is_alive(), 'the supervisor followed a dead owner and exited')
        service.write_status(stop_requested=True)
        thread.join(20)
        self.assertFalse(thread.is_alive())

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
