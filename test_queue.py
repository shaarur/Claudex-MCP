import concurrent.futures
import tempfile
import unittest
from pathlib import Path

from queue_core import Queue, QueueError


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = 1000.0
        self.q = Queue(Path(self.tmp.name) / 'queue.db', clock=lambda: self.now)
        self.q.create('trial', 'Implement greeting', ['correct output', 'docstring'])

    def worker(self):
        return self.q.claim('worker', 'cc-test')

    def ready(self):
        w = self.worker()
        self.q.report(w['lease_token'], 'report-1', {'head': 'abc', 'passed': True})
        return self.q.claim('reviewer', 'codex-test')

    def test_only_one_concurrent_claim(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            claims = list(pool.map(lambda i: self.q.claim('worker', str(i)), range(8)))
        self.assertEqual(sum(c is not None for c in claims), 1)

    def test_gate_failures_also_exhaust_retry_budget(self):
        for attempt in range(3):
            w = self.worker()
            self.q.report(w['lease_token'], str(attempt), {'passed': False, 'errors': 'test failed'})
        self.assertEqual(self.q.status()['status'], 'NEEDS_HUMAN')
        self.assertIsNone(self.worker())

    def test_report_retry_is_idempotent(self):
        w = self.worker()
        first = self.q.report(w['lease_token'], 'same', {'passed': False})
        again = self.q.report(w['lease_token'], 'same', {'passed': False})
        self.assertEqual(first, again)
        self.assertEqual(self.q.status()['failure_count'], 1)
        with self.assertRaises(QueueError):
            self.q.report(w['lease_token'], 'same', {'passed': True})

    def test_review_requires_all_acceptance_evidence(self):
        r = self.ready()
        with self.assertRaises(QueueError):
            self.q.review(r['lease_token'], r['report_id'], 'PASS', {'correct output': 'checked'}, '')
        self.assertEqual(self.q.status()['status'], 'IN_REVIEW')

    def test_pass_and_duplicate_review(self):
        r = self.ready()
        evidence = {'correct output': 'checked', 'docstring': 'checked'}
        a = self.q.review(r['lease_token'], r['report_id'], 'PASS', evidence, '')
        b = self.q.review(r['lease_token'], r['report_id'], 'PASS', evidence, '')
        self.assertEqual(a, b)
        self.assertEqual(a['status'], 'PASSED')

    def test_fail_returns_scoped_instruction(self):
        r = self.ready()
        self.q.review(r['lease_token'], r['report_id'], 'FAIL', {}, 'Add docstring only')
        self.assertEqual(self.worker()['next_prompt'], 'Add docstring only')

    def test_expired_reviewer_cannot_submit_after_reclaim(self):
        r = self.ready()
        self.now += 301
        self.q.recover()
        fresh = self.q.claim('reviewer', 'new-reviewer')
        self.assertNotEqual(r['lease_token'], fresh['lease_token'])
        with self.assertRaises(QueueError):
            self.q.review(r['lease_token'], r['report_id'], 'FAIL', {}, 'old')

    def test_expired_writer_requires_human_not_second_writer(self):
        self.worker()
        self.now += 14401
        self.q.recover()
        self.assertEqual(self.q.status()['status'], 'NEEDS_HUMAN')
        self.assertIsNone(self.worker())

    def test_heartbeat_extends_only_current_lease(self):
        w = self.worker()
        self.now += 200
        self.q.heartbeat(w['lease_token'])
        self.now += 200
        self.q.recover()
        self.assertEqual(self.q.status()['status'], 'IN_PROGRESS')

    def test_stale_report_version_rejected(self):
        r = self.ready()
        with self.assertRaises(QueueError):
            self.q.review(r['lease_token'], 'wrong-report', 'FAIL', {}, 'fix')

    def test_protected_change_needs_separate_human_approval(self):
        w = self.worker()
        self.q.report(w['lease_token'], 'protected', {'passed': True, 'protected': True})
        r = self.q.claim('reviewer', 'reviewer')
        self.q.review(r['lease_token'], r['report_id'], 'PASS',
                      {'correct output': 'checked', 'docstring': 'checked'}, '')
        self.assertEqual(self.q.status()['status'], 'AWAITING_HUMAN_APPROVAL')
        self.q.human_decision(True, 'Reviewed locally')
        self.assertEqual(self.q.status()['status'], 'PASSED')

    def test_state_persists_across_restart(self):
        self.worker()
        reopened = Queue(self.q.path, clock=lambda: self.now)
        self.assertEqual(reopened.status()['status'], 'IN_PROGRESS')
        self.assertEqual(len(reopened.events()), 2)


if __name__ == '__main__':
    unittest.main()
