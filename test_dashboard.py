import http.client
import hashlib
import json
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
        self.state = Path(tmp.name) / 'projects'
        self.folder = self.state / 'project-key'
        self.folder.mkdir(parents=True)
        self.now = 1000.0
        self.q = Queue(self.folder / 'task-key.db', clock=lambda: self.now)
        self.q.create('phase-1', 'Implement greeting', ['correct output', 'docstring'])

    def snapshot(self):
        return dashboard.collect_queue_snapshot(self.state)

    def worker_report(self):
        w = self.q.claim('worker', 'cc-test')
        self.q.report(w['lease_token'], 'report-1', {'head': 'abc', 'passed': True,
                                                     'summary': 'done', 'images': []})
        return w

    def test_real_queue_tables_are_read(self):
        # The live queue keeps one task per DB in the single-row phase table.
        data = self.snapshot()
        self.assertEqual((data['source'], data['projectCount'], len(data['tasks'])), ('sqlite-ro', 1, 1))
        task = data['tasks'][0]
        self.assertEqual((task['id'], task['projectKey'], task['title']), ('phase-1', 'project-key', 'Implement greeting'))
        self.assertEqual(len(task['criteria']), 2)
        self.assertTrue(data['events'])
        self.assertTrue(data['events'][0]['ts'].startswith('1970-01-01T00:16:40'))  # clock=1000.0 as ISO UTC
        self.assertEqual(data['errors'], [])

    def test_snapshot_cache_hits_until_queue_changes(self):
        first = dashboard.cached_queue_snapshot(self.state)
        second = dashboard.cached_queue_snapshot(self.state)
        self.assertIs(second, first)
        self.q.claim('worker', 'cc-test')  # writes to the db -> signature must change
        third = dashboard.cached_queue_snapshot(self.state)
        self.assertIsNot(third, first)

    def test_report_and_status_are_mapped(self):
        self.worker_report()
        task = self.snapshot()['tasks'][0]
        self.assertEqual(task['status'], 'READY_FOR_REVIEW')
        self.assertEqual(task['summary'], 'done')
        self.assertTrue(any('Report accepted' in e['msg'] for e in task['audit']))

    def test_descriptions_are_short(self):
        long_prompt = ('Create index.html only. Make a simple welcome page with a heading, a paragraph '
                       'and a link, then add more and more detail that nobody reads on a card.')
        self.q.send_instruction(long_prompt)
        task = self.snapshot()['tasks'][0]
        self.assertEqual(task['title'], 'Create index.html only')
        self.assertLessEqual(len(task['summary']), 101)
        self.assertLessEqual(len(task['title']), 101)

    def test_binding_plan_title_and_lock_state(self):
        (self.folder / 'codex-binding.json').write_text(json.dumps({
            'thread_id': '01a29903-358d-7dd3-acc0-4c7fff8dd9aa',
            'project_plan': 'Claudex Mcp self-maintenance. Extra detail follows.',
            'plan_hash': 'abcdef1234567890', 'plan_version': 2}), encoding='utf-8')
        project = self.snapshot()['projects'][0]
        self.assertEqual(project['bindingState'], 'Plan Locked')
        self.assertEqual(project['planTitle'], 'Claudex Mcp self-maintenance')
        self.assertEqual(project['bindingCode'], 'abcdef1234567890'[:16])

    def test_project_name_uses_registered_git_folder(self):
        (self.folder / 'project.json').write_text(json.dumps({'root': 'C:/work/Meko'}), encoding='utf-8')
        self.assertEqual(self.snapshot()['projects'][0]['projectName'], 'Meko')

    def test_lease_token_is_never_exposed(self):
        w = self.q.claim('worker', 'cc-test')
        task = self.snapshot()['tasks'][0]
        self.assertEqual(task['leaseHolder'], 'cc-test')
        self.assertEqual(task['lastHeartbeatAt'], '1000.0')
        text = json.dumps(self.snapshot())
        self.assertNotIn(w['lease_token'], text)
        self.assertNotIn('lease_token', text)

    def test_missing_queue_dir_is_handled(self):
        data = dashboard.collect_queue_snapshot(self.state / 'missing')
        self.assertEqual((data['source'], data['queueDirExists'], data['tasks']), ('unavailable', False, []))

    def test_static_path_cannot_escape_dist(self):
        dist = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__('shutil').rmtree(dist, ignore_errors=True))
        (dist / 'index.html').write_text('<html>ok</html>', encoding='utf-8')
        (dist.parent / 'secret.txt').write_text('secret', encoding='utf-8')
        port, httpd = self.serve(dist_dir=dist)
        status, body = self.get(port, '/../secret.txt')
        self.assertIn(status, (403, 404))
        self.assertNotIn(b'secret', body)
        self.assertEqual(self.get(port, '/')[0], 200)

    def serve(self, dist_dir=None):
        handler = dashboard.make_handler(self.state, dist_dir or Path('missing-dist'))
        httpd = dashboard.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        return httpd.server_address[1], httpd

    def get(self, port, path, host=None, method='GET'):
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        self.addCleanup(conn.close)
        conn.request(method, path, headers={'Host': host or f'127.0.0.1:{port}'})
        response = conn.getresponse()
        return response.status, response.read()

    def test_serves_api_loopback_only(self):
        port, _ = self.serve()
        status, body = self.get(port, '/api/queue')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)['tasks'][0]['id'], 'phase-1')
        self.assertEqual(self.get(port, '/api/queue', host='evil.example')[0], 403)
        self.assertEqual(self.get(port, '/api/other')[0], 404)

    def test_tailscale_address_classification(self):
        self.assertTrue(dashboard.is_tailscale_address('100.100.100.100'))
        self.assertTrue(dashboard.is_tailscale_address('100.64.1.2'))
        self.assertFalse(dashboard.is_tailscale_address('192.168.1.1'))
        self.assertFalse(dashboard.is_tailscale_address('127.0.0.1'))
        self.assertFalse(dashboard.is_tailscale_address('8.8.8.8'))
        self.assertFalse(dashboard.is_tailscale_address('localhost'))

    def test_tailscale_host_header_is_accepted(self):
        port, _ = self.serve()
        self.assertEqual(self.get(port, '/api/queue', host=f'100.100.100.100:{port}')[0], 200)
        self.assertEqual(self.get(port, '/api/queue', host=f'192.168.1.5:{port}')[0], 403)

    def test_token_gate_helpers_and_version(self):
        self.assertFalse(dashboard.token_ok(None, 'abc'))
        self.assertFalse(dashboard.token_ok('abc', None))
        self.assertFalse(dashboard.token_ok('abc', 'abc '))
        self.assertTrue(dashboard.token_ok('abc', 'abc'))
        self.assertEqual(dashboard.read_repo_version(), (dashboard.Path(__file__).parent / 'VERSION').read_text().strip())

    def test_tailscale_endpoint_reports_availability(self):
        dashboard._TAILSCALE_CACHE.update(at=0.0, payload={'available': False})
        original = dashboard.subprocess.run
        self.addCleanup(setattr, dashboard.subprocess, 'run', original)

        def fake_run(cmd, **kwargs):
            import types
            return types.SimpleNamespace(stdout=json.dumps({'Self': {'TailscaleIPs': ['100.100.100.100']}}))

        dashboard.subprocess.run = fake_run
        port, _ = self.serve()
        status, body = self.get(port, '/api/tailscale')
        self.assertEqual((status, json.loads(body)),
                         (200, {'available': True, 'ip': '100.100.100.100', 'url': f'http://100.100.100.100:{port}/'}))

        # unavailable: tailscale binary missing or no IP
        dashboard._TAILSCALE_CACHE.update(at=0.0, payload={'available': False})
        dashboard.subprocess.run = lambda cmd, **kwargs: (_ for _ in ()).throw(FileNotFoundError())
        status, body = self.get(port, '/api/tailscale')
        self.assertEqual((status, json.loads(body)), (200, {'available': False}))

    def test_write_methods_are_rejected(self):
        port, _ = self.serve()
        for method in ('POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'):
            self.assertEqual(self.get(port, '/api/queue', method=method)[0], 405, method)

    def test_owner_decision_requires_same_origin_token_and_current_question(self):
        project = 'a' * 64
        task = 'MEKO-PHASE-1-A7K2'
        folder = self.state / project
        folder.mkdir()
        (folder / 'codex-binding.json').write_text(json.dumps({
            'project_plan': 'Keep payment flow simple', 'plan_version': 1}), encoding='utf-8')
        queue = Queue(folder / (hashlib.sha256(task.encode()).hexdigest() + '.db'))
        queue.create(task, 'Choose provider', ['Owner decides'])
        pending = queue.request_approval('Keep current payment provider?')
        request_id = pending['approval_request_id']
        port, _ = self.serve()
        session = json.loads(self.get(port, '/api/owner-session')[1])['csrf']
        payload = json.dumps({'project': project, 'task': task, 'requestId': request_id,
                              'choice': 'approve', 'note': 'Keep the existing provider'})

        def post(origin, csrf, request_body=payload):
            conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
            self.addCleanup(conn.close)
            conn.request('POST', '/api/owner-decision', body=request_body,
                         headers={'Host': f'127.0.0.1:{port}', 'Origin': origin,
                                  'X-Claudex-CSRF': csrf, 'Content-Type': 'application/json'})
            response = conn.getresponse()
            return response.status, json.loads(response.read())

        self.assertEqual(post('http://evil.example', session)[0], 403)
        self.assertEqual(post(f'http://127.0.0.1:{port}', 'wrong')[0], 403)
        stale = payload.replace(request_id, '0' * 32)
        self.assertEqual(post(f'http://127.0.0.1:{port}', session, stale)[0], 409)
        self.assertEqual(queue.status()['status'], 'AWAITING_HUMAN_APPROVAL')
        status, result = post(f'http://127.0.0.1:{port}', session)
        self.assertEqual((status, result['status']), (200, 'INSTRUCTION_READY'))
        self.assertTrue(result['planRecorded'])
        self.assertEqual(queue.status()['owner_decision']['note'], 'Keep the existing provider')
        self.assertEqual(post(f'http://127.0.0.1:{port}', session)[0], 200)
        binding = json.loads((folder / 'codex-binding.json').read_text(encoding='utf-8'))
        self.assertEqual(binding['plan_version'], 2)
        self.assertIn('Keep the existing provider', binding['project_plan'])

    def register_repo(self):
        import subprocess
        root = Path(tempfile.mkdtemp()) / 'repo'
        root.mkdir(parents=True)
        subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
        subprocess.run(['git', '-C', str(root), '-c', 'user.name=t', '-c', 'user.email=t@t',
                        '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', 'base'], check=True)
        base = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'],
                              capture_output=True, text=True, check=True).stdout.strip()
        (root / 'artifacts').mkdir()
        (root / 'artifacts' / 'screen.txt').write_bytes(b'\x89PNG\r\n\x1a\nhello')
        subprocess.run(['git', '-C', str(root), 'add', 'artifacts/screen.txt'], check=True)
        subprocess.run(['git', '-C', str(root), '-c', 'user.name=t', '-c', 'user.email=t@t',
                        '-c', 'commit.gpgsign=false', 'commit', '-qm', 'report'], check=True)
        head = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'],
                              capture_output=True, text=True, check=True).stdout.strip()
        import hashlib
        (self.folder / 'project.json').write_text(json.dumps({'root': str(root)}), encoding='utf-8')
        return base, head, hashlib.sha256(b'\x89PNG\r\n\x1a\nhello').hexdigest(), root

    def report_with_diff(self, base, head, **extra):
        w = self.q.claim('worker', 'w')
        self.q.report(w['lease_token'], 'sub', dict({'passed': True, 'base': base, 'head': head}, **extra))

    def test_diff_endpoint_serves_the_reviewed_diff(self):
        base, head, _, root = self.register_repo()
        self.report_with_diff(base, head)
        port, _ = self.serve()
        key = 'project-key'
        status, body = self.get(port, f'/api/diff?project={key}&task=task-key')
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data['head'], head)
        self.assertIn('screen.txt', data['diff'])

    def test_image_endpoint_serves_committed_screenshots_only(self):
        base, head, sha, root = self.register_repo()
        self.report_with_diff(base, head, images=[{'path': 'artifacts/screen.txt', 'format': 'png',
                                                   'sha256': sha, 'bytes': 15}])
        port, _ = self.serve()
        status, body = self.get(port, '/api/image?project=project-key&task=task-key&path=artifacts/screen.txt')
        self.assertEqual(status, 200)
        self.assertEqual(body, b'\x89PNG\r\n\x1a\nhello')
        # Not attached to the report: refused even though it is committed.
        status, _ = self.get(port, '/api/image?project=project-key&task=task-key&path=../service.py')
        self.assertEqual(status, 400)

    def test_diff_endpoint_refuses_unregistered_project(self):
        port, _ = self.serve()
        status, body = self.get(port, '/api/diff?project=project-key&task=task-key')
        self.assertEqual(status, 400)
        self.assertIn('error', json.loads(body))


if __name__ == '__main__':
    unittest.main()
