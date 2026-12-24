import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import global_server as g
from test_images import PNG


class EvidenceReviewTests(unittest.TestCase):
    def test_review_verdicts_bounce_back_to_worker(self):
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
            for verdict, note in (('FAIL', 'Provide screenshot'), ('BLOCKED', 'Owner must provide screenshot')):
                worker = q.claim('worker', 'test')
                report = q.report(worker['lease_token'], verdict.lower(),
                                  dict(g.snapshot(root, base, code), passed=True))
                reviewer = q.claim('reviewer', 'test')
                result = q.review(reviewer['lease_token'], report['report_id'], verdict, {}, note)
                # No human parking: every non-PASS verdict sends the worker another round.
                self.assertEqual(result['status'], 'INSTRUCTION_READY')
                self.assertIn(note, q.status()['next_prompt'])
            self.assertEqual(q.status()['failure_count'], 2)


if __name__ == '__main__':
    unittest.main()
