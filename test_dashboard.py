import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

import dashboard
from queue_core import Queue


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.folder = self.state / 'project-key'
        self.folder.mkdir()
        self.now = 1000.0
        self.q = Queue(self.folder / 'task-key.db', clock=lambda: self.now)
        self.q.create('phase-1', 'Implement greeting', ['correct output', 'docstring'])

    def worker_report(self):
        w = self.q.claim('worker', 'cc-test')
        self.q.report(w['lease_token'], 'report-1', {'head': 'abc', 'passed': True,
                                                     'summary': 'done', 'images': []})
        return w

    def test_counts_and_task_summary(self):
        self.worker_report()
        data = dashboard.collect(self.state)
        self.assertEqual(data['totals'], {'READY_FOR_REVIEW': 1})
        self.assertEqual(data['pending'], 1)
        task = data['projects'][0]['tasks'][0]
        self.assertEqual(task['phase_id'], 'phase-1')
        self.assertEqual(task['task_id'], 'task-key')
        self.assertEqual(task['report']['summary'], 'done')
        self.assertTrue(task['events'])

    def test_lease_token_is_never_exposed(self):
        w = self.q.claim('worker', 'cc-test')
        data = dashboard.collect(self.state)
        self.assertNotIn(w['lease_token'], json.dumps(data))
        self.assertNotIn('lease_token', json.dumps(data))

    def test_old_schema_without_notifications_table(self):
        db = sqlite3.connect(self.q.path)
        db.execute('DROP TABLE notifications')
        db.commit()
        db.close()
        task = dashboard.collect(self.state)['projects'][0]['tasks'][0]
        self.assertIsNone(task['notification'])

    def test_project_key_cannot_escape_state_dir(self):
        self.assertIsNone(dashboard.project_detail('..', self.state))
        self.assertIsNone(dashboard.project_detail('missing', self.state))
        self.assertIsNone(dashboard.project_detail(str(self.state), self.state))
        self.assertEqual(dashboard.project_detail('project-key', self.state)['label'], 'project-key')

    def test_html_is_escaped(self):
        other = self.state / 'other'
        other.mkdir()
        (other / 'codex-binding.json').write_text(json.dumps({'thread_id': 'x', 'project_plan': '<b>plan</b>\nrest'}),
                                                 encoding='utf-8')
        page = dashboard.render_index(dashboard.collect(self.state))
        self.assertIn('&lt;b&gt;plan&lt;/b&gt;', page)
        self.assertNotIn('<b>plan</b>', page)

    def test_refresh_pauses_while_reading(self):
        page = dashboard.render_index(dashboard.collect(self.state))
        # Auto-refresh waits for an idle page instead of reloading on a timer.
        self.assertIn("details[open]", page)
        self.assertIn('refresh paused', page)
        self.assertIn('document.hidden', page)
        self.assertNotIn('setTimeout(() => location.reload()', page)

    def serve(self):
        httpd = dashboard.serve(0, self.state)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        return httpd.server_address[1]

    def get(self, port, path, host='127.0.0.1'):
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        self.addCleanup(conn.close)
        conn.request('GET', path, headers={'Host': host})
        return conn.getresponse()

    def test_serves_loopback_pages_only(self):
        port = self.serve()
        ok = self.get(port, '/')
        self.assertEqual(ok.status, 200)
        self.assertIn(b'phase-1', ok.read())
        self.assertEqual(self.get(port, '/', host='evil.example').status, 403)
        self.assertEqual(self.get(port, '/project?key=..').status, 404)
        detail = self.get(port, '/project?key=project-key')
        self.assertEqual(detail.status, 200)
        self.assertIn(b'Implement greeting', detail.read())

    def test_write_methods_are_rejected(self):
        port = self.serve()
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        self.addCleanup(conn.close)
        conn.request('POST', '/', body=b'{}')
        self.assertEqual(conn.getresponse().status, 405)


if __name__ == '__main__':
    unittest.main()
