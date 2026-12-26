import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import global_server as g
from queue_core import Queue, QueueError


class AutoBindTests(unittest.TestCase):
    def write_session(self, sessions, thread_id, cwd, plan):
        folder = sessions / '2026' / '12' / '23'
        folder.mkdir(parents=True, exist_ok=True)
        session = folder / f'rollout-2026-12-23T00-00-00-{thread_id}_{thread_id}.jsonl'
        session.write_text(json.dumps({'payload': {'id': thread_id, 'cwd': cwd, 'type': 'session_meta'}}) + '\n'
                           + json.dumps({'payload': {'type': 'message', 'role': 'user',
                                                     'content': [{'text': plan}]}}) + '\n', encoding='utf-8')
        return session

    def test_auto_binds_the_chat_opened_on_this_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            sessions = Path(tmp) / 'sessions'
            self.write_session(sessions, '01a29903-358d-7dd3-acc0-4c7fff8dd9aa', str(root), 'Plan from the chat.')
            with patch.object(g, 'STATE', Path(tmp) / 'state'), patch.object(g, 'CODEX_SESSIONS', sessions):
                result = g.auto_bind_codex_chat(str(root))
            self.assertTrue(result['bound'])
            self.assertEqual(result['thread_id'], '01a29903-358d-7dd3-acc0-4c7fff8dd9aa')
            with patch.object(g, 'STATE', Path(tmp) / 'state'):
                self.assertIn('Plan from the chat.', g.get_project_context(str(root))['project_plan'])

    def test_refuses_to_guess_between_two_chats(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            sessions = Path(tmp) / 'sessions'
            self.write_session(sessions, '01a29903-358d-7dd3-acc0-4c7fff8dd9aa', str(root), 'Plan A')
            self.write_session(sessions, '01a29903-358d-7dd3-acc0-4c7fff8dd9bb', str(root), 'Plan B')
            with patch.object(g, 'STATE', Path(tmp) / 'state'), patch.object(g, 'CODEX_SESSIONS', sessions):
                with self.assertRaisesRegex(QueueError, 'bind one manually'):
                    g.auto_bind_codex_chat(str(root))


class V2Tests(unittest.TestCase):
    def test_queue_and_root_cache_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            with patch.object(g, 'STATE', Path(tmp) / 'state'):
                first_root, first_q = g.queue_for(str(root), 'phase')
                second_root, second_q = g.queue_for(str(root), 'phase')
            self.assertEqual(first_root, second_root)
            self.assertIs(first_q, second_q)

    def test_dashboard_opens_once_per_launch(self):
        cases = [({'verified': True, 'started': True, 'url': 'http://127.0.0.1:8766/'}, None, True),
                 ({'verified': True, 'started': False, 'url': 'http://127.0.0.1:8766/'}, None, False),
                 ({'verified': False, 'started': True, 'url': 'http://127.0.0.1:8766/'}, None, False),
                 ({'verified': True, 'started': True, 'url': 'http://127.0.0.1:8766/'}, 'off', False)]
        for result, flag, expected in cases:
            with self.subTest(result=result, flag=flag), \
                    patch.object(g.service, 'start', return_value=result), \
                    patch.object(g.webbrowser, 'open') as opened, \
                    patch.dict(g.os.environ, {'CLAUDEX_DASHBOARD_OPEN': flag} if flag else {}):
                g.start_dashboard()
                self.assertEqual(opened.called, expected)

    def test_notification_ack_retry_and_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [100.0]
            q = Queue(Path(tmp) / 'q.db', clock=lambda: now[0])
            q.create('p', 'work', ['works'])
            w = q.claim('worker', 'worker')
            p = q.report(w['lease_token'], 'one', {'passed': True})
            rid = p['report_id']
            self.assertEqual(q.notification_begin(rid)['attempts'], 1)
            q.notification_finish(rid, {'safe_to_retry': True})
            self.assertIsNone(q.notification_begin(rid))
            now[0] += 16
            self.assertEqual(q.notification_begin(rid)['attempts'], 2)
            q.notification_finish(rid, {'queued': True})
            self.assertIsNone(q.notification_begin(rid))
            r = q.claim('reviewer', 'reviewer')
            self.assertEqual(q.notification_status(rid)['state'], 'acknowledged')
            q.review(r['lease_token'], rid, 'PASS', {'works': 'verified'}, '')
            self.assertEqual(q.notification_status(rid)['state'], 'completed')

            q2 = Queue(Path(tmp) / 'other.db', clock=lambda: now[0])
            q2.create('p', 'work', ['works'])
            w = q2.claim('worker', 'worker')
            rid = q2.report(w['lease_token'], 'one', {'passed': True})['report_id']
            q2.notification_begin(rid)
            now[0] += 61
            self.assertIsNone(q2.notification_begin(rid))
            self.assertEqual(q2.notification_status(rid)['state'], 'unknown')

    def test_owner_gate_and_stopped_worker_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [100.0]
            q = Queue(Path(tmp) / 'q.db', clock=lambda: now[0])
            q.create('p', 'work', ['works'])
            q.request_approval('Confirm scope')
            self.assertIsNone(q.claim('worker', 'worker'))
            self.assertEqual(q.human_decision(True, 'Owner approved')['status'], 'INSTRUCTION_READY')
            q.claim('worker', 'worker')
            now[0] += 14401
            self.assertEqual(q.recover()['status'], 'NEEDS_HUMAN')
            self.assertEqual(q.resume_stopped_worker('Owner confirmed old worker stopped')['status'], 'INSTRUCTION_READY')

    def test_visual_pass_requires_image_retrieval(self):
        with tempfile.TemporaryDirectory() as tmp:
            q = Queue(Path(tmp) / 'q.db')
            q.create('p', 'work', ['visual'], metadata={'required_images': ['screen.png']})
            w = q.claim('worker', 'worker')
            p = q.report(w['lease_token'], 'one', {'passed': True, 'images': [{'path': 'screen.png'}]})
            r = q.claim('reviewer', 'reviewer')
            with self.assertRaisesRegex(QueueError, 'Fetch required'):
                q.review(r['lease_token'], p['report_id'], 'PASS', {'visual': 'checked'}, '')
            q.image_fetched(r['lease_token'], 'screen.png')
            self.assertEqual(q.review(r['lease_token'], p['report_id'], 'PASS',
                                      {'visual': 'checked'}, '')['status'], 'PASSED')

    def test_plan_and_evidence_preflight(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(g, 'STATE', Path(tmp) / 'state'):
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.prepare_project(str(root), initialize_git=True)
            thread = '01a29903-358d-7dd3-acc0-4c7fff8dd9aa'
            one = g.bind_codex_thread(str(root), thread, 'Plan one')
            g.create_task(str(root), 'phase', 'Work', ['Visual'], required_images=['artifacts/screen.png'])
            two = g.bind_codex_thread(str(root), thread, 'Plan two')
            self.assertGreater(two['plan_version'], one['plan_version'])
            _, q = g.queue_for(str(root), 'phase')
            self.assertEqual(q.status()['plan_hash'], one['plan_hash'])
            worker = q.claim('worker', 'worker')
            head = g.git(root, 'rev-parse', 'HEAD').strip()
            with self.assertRaisesRegex(QueueError, 'Missing required images'):
                g.report_preflight(str(root), 'phase', head)
            with self.assertRaises(QueueError):
                g.submit_report(str(root), 'phase', worker['lease_token'], 'one', head, 'Done', 'Tests')
            self.assertEqual(q.status()['status'], 'IN_PROGRESS')
            self.assertEqual(q.status()['failure_count'], 0)


if __name__ == '__main__':
    unittest.main()
