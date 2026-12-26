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

    def test_gate_failures_keep_returning_repair_instructions(self):
        for attempt in range(5):
            w = self.worker()
            self.q.report(w['lease_token'], str(attempt), {'passed': False, 'errors': 'test failed'})
        self.assertEqual(self.q.status()['status'], 'INSTRUCTION_READY')
        self.assertEqual(self.q.status()['failure_count'], 5)
        self.assertIsNotNone(self.worker())

    def test_legacy_retry_limit_does_not_stop_reviewer_repairs(self):
        with self.q.transaction() as (db, phase):
            phase['max_retries'] = 2
            self.q.save(db, phase, 'Legacy task fixture')
        for attempt in range(5):
            worker = self.worker()
            report = self.q.report(worker['lease_token'], str(attempt), {'passed': True})
            reviewer = self.q.claim('reviewer', 'codex-test')
            result = self.q.review(reviewer['lease_token'], report['report_id'], 'FAIL', {}, 'Fix the issue')
            self.assertEqual(result['status'], 'INSTRUCTION_READY')
        worker = self.worker()
        report = self.q.report(worker['lease_token'], 'last', {'passed': True})
        reviewer = self.q.claim('reviewer', 'codex-test')
        evidence = {'correct output': 'checked', 'docstring': 'checked'}
        self.assertEqual(self.q.review(reviewer['lease_token'], report['report_id'], 'PASS', evidence, '')['status'],
                         'PASSED')

    def test_report_retry_is_idempotent(self):
        w = self.worker()
        first = self.q.report(w['lease_token'], 'same', {'passed': False})
        again = self.q.report(w['lease_token'], 'same', {'passed': False})
        self.assertEqual(first, again)
        self.assertEqual(self.q.status()['failure_count'], 1)
        with self.assertRaises(QueueError):
            self.q.report(w['lease_token'], 'same', {'passed': True})

    def test_recovery_resumes_old_retry_limit_but_keeps_explicit_human_block(self):
        for detail, expected in (('Review: FAIL', 'INSTRUCTION_READY'), ('Review: BLOCKED', 'NEEDS_HUMAN')):
            with self.subTest(detail=detail):
                with self.q.transaction() as (db, phase):
                    phase.update(status='NEEDS_HUMAN', max_retries=2, failure_count=3,
                                 next_prompt='Existing repair instructions')
                    self.q.save(db, phase, detail)
                result = self.q.recover()
                self.assertEqual(result['status'], expected)
                self.assertEqual(result['next_prompt'], 'Existing repair instructions')
                self.assertEqual(result['failure_count'], 3)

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

    def test_expired_writer_requires_owner_confirmation(self):
        self.worker()
        self.now += 14401
        self.q.recover()
        self.assertEqual(self.q.status()['status'], 'NEEDS_HUMAN')
        self.assertIsNone(self.q.claim('worker', 'new-worker'))
        self.assertEqual(self.q.resume_stopped_worker('Owner confirmed old session stopped')['status'], 'INSTRUCTION_READY')
        self.assertTrue(self.worker())

    def test_heartbeat_extends_only_current_lease(self):
        w = self.worker()
        first_signal = self.q.status()['last_heartbeat_at']
        self.now += 200
        self.q.heartbeat(w['lease_token'])
        self.assertEqual(self.q.status()['last_heartbeat_at'], first_signal + 200)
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
        self.assertTrue(self.q.status()['approval_request_id'])
        self.assertIn('Protected changes', self.q.status()['approval_reason'])
        self.q.human_decision(True, 'Reviewed locally')
        self.assertEqual(self.q.status()['status'], 'PASSED')

    def test_state_persists_across_restart(self):
        self.worker()
        reopened = Queue(self.q.path, clock=lambda: self.now)
        self.assertEqual(reopened.status()['status'], 'IN_PROGRESS')
        self.assertEqual(len(reopened.events()), 2)



    def test_transaction_recreates_schema_after_external_delete(self):
        # Another server process deletes the db while this process holds a cached Queue;
        # the queue must degrade to "Create the task first", not crash on a missing table.
        self.worker()
        self.q.path.unlink()
        with self.q.transaction() as (db, phase):
            self.assertIsNone(phase)
        self.assertIsNone(self.q.status())
        with self.assertRaises(QueueError):
            self.q.send_instruction(prompt='Resend')

    def test_bounce_records_previous_head_and_drain_stops_idle_worker(self):
        w = self.worker()
        head = 'abc123'
        with self.q.transaction() as (db, phase):
            phase['report'] = {'head': head}
            self.q.save(db, phase, 'synthetic report')
        self.q.report(w['lease_token'], 'report-1', {'head': head, 'passed': True})
        r = self.q.claim('reviewer', 'rev')
        self.q.review(r['lease_token'], r['report_id'], 'FAIL', {}, 'fix it')
        p = self.q.status()
        self.assertEqual(p['previous_head'], head)
        self.assertEqual(p['failure_count'], 1)
        self.q.send_instruction(drain=True)
        view = self.q.instruction_status()
        self.assertEqual((view['status'], view.get('drain')), ('STOP', True))
if __name__ == '__main__':
    unittest.main()
