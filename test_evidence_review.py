import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import global_server as g
from test_images import PNG


class EvidenceReviewTests(unittest.TestCase):
    def test_only_evidence_can_reopen_and_never_grants_another_repair(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(g, 'STATE', Path(tmp) / 'state'), patch.object(
            g, 'notify_bound_chat', return_value={'queued': True}
        ):
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')

            def commit(message):
                g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                      '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', message)
                return g.git(root, 'rev-parse', 'HEAD').strip()

            base = commit('baseline')
            g.create_task(str(root), 'phase', 'Build', ['Visual check'])
            (root / 'app.txt').write_text('code', encoding='utf-8')
            g.git(root, 'add', 'app.txt')
            code = commit('implementation')
            _, q = g.queue_for(str(root), 'phase')
            for i in range(3):
                worker = q.claim('worker', 'test')
                report = q.report(worker['lease_token'], str(i),
                                  dict(g.snapshot(root, base, code), passed=True))
                reviewer = q.claim('reviewer', 'test')
                q.review(reviewer['lease_token'], report['report_id'], 'FAIL', {}, 'Provide screenshot')
            worker = q.claim('worker', 'test')
            report = q.report(worker['lease_token'], 'human-gate',
                              dict(g.snapshot(root, base, code), passed=True))
            reviewer = q.claim('reviewer', 'test')
            q.review(reviewer['lease_token'], report['report_id'], 'BLOCKED', {}, 'Owner must provide screenshot')
            old = q.status()
            self.assertEqual(old['status'], 'NEEDS_HUMAN')
            (root / 'screen.png').write_bytes(PNG)
            g.git(root, 'add', 'screen.png')
            image_head = commit('screenshots')
            args = (str(root), 'phase', old['report_id'], image_head, ['screen.png'])
            with self.assertRaises(g.QueueError):
                g.attach_review_evidence(*args)

            (root / 'app.txt').write_text('changed code', encoding='utf-8')
            g.git(root, 'add', 'app.txt')
            bad_head = commit('code change')
            with self.assertRaisesRegex(g.QueueError, 'Only added'):
                g.attach_review_evidence(str(root), 'phase', old['report_id'], bad_head,
                                         ['screen.png'], owner_authorized=True)
            g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                  '-c', 'commit.gpgsign=false', 'revert', '--no-edit', bad_head)
            image_head = g.git(root, 'rev-parse', 'HEAD').strip()
            args = (str(root), 'phase', old['report_id'], image_head, ['screen.png'])
            result = g.attach_review_evidence(*args, owner_authorized=True)
            self.assertEqual(result['status'], 'READY_FOR_REVIEW')
            self.assertEqual(result['failure_count'], 3)
            self.assertEqual(result['report']['code_head'], code)
            self.assertEqual(result['report']['images'][0]['path'], 'screen.png')
            self.assertIsNone(q.claim('worker', 'test'))
            reviewer = q.claim('reviewer', 'test')
            rejected = q.review(reviewer['lease_token'], result['report_id'], 'FAIL', {}, 'Image unclear')
            self.assertEqual(rejected['status'], 'NEEDS_HUMAN')
            self.assertEqual(rejected['failure_count'], 3)
            with self.assertRaises(g.QueueError):
                g.attach_review_evidence(str(root), 'phase', result['report_id'], image_head,
                                         ['screen.png'], owner_authorized=True)


if __name__ == '__main__':
    unittest.main()
