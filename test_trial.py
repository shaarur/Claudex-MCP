import tempfile
import unittest
from pathlib import Path

from queue_core import QueueError
from trial_project import Trial, GOOD_SOURCE, CRITERIA


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.t = Trial.create(Path(self.temp.name) / 'sandbox')
        self.w = self.t.queue.claim('worker', 'test')

    def test_write_outside_allowed_file_rejected(self):
        for path in ('../secret.txt', '.git/config', 'tests.py', 'C:/outside.py'):
            with self.assertRaises(QueueError):
                self.t.write(self.w['lease_token'], path, 'no')

    def test_real_checkpoint_scan_and_review(self):
        self.t.write(self.w['lease_token'], 'greeting.py', GOOD_SOURCE)
        result = self.t.submit(self.w['lease_token'], 'one', 'implemented')
        self.assertEqual(result['status'], 'READY_FOR_REVIEW')
        self.assertTrue(result['report']['head'])
        r = self.t.queue.claim('reviewer', 'review')
        diff = self.t.inspect(r['lease_token'])
        self.assertIn('friend', diff['source'])
        self.assertIn('greeting.py', diff['diff'])
        self.t.review(r['lease_token'], r['report_id'], 'PASS', dict.fromkeys(CRITERIA, 'verified'), '')
        self.assertEqual(self.t.queue.status()['status'], 'PASSED')

    def test_invalid_source_bounces_without_reviewer(self):
        self.t.write(self.w['lease_token'], 'greeting.py', 'def greet(:\n')
        result = self.t.submit(self.w['lease_token'], 'one', 'attempt')
        self.assertEqual(result['status'], 'INSTRUCTION_READY')
        self.assertIsNone(self.t.queue.claim('reviewer', 'review'))

    def test_scan_rejects_import_before_execution(self):
        self.t.write(self.w['lease_token'], 'greeting.py', 'import os\ndef greet(name): return name\n')
        self.assertEqual(self.t.submit(self.w['lease_token'], 'x', '')['status'], 'INSTRUCTION_READY')

    def test_worktree_change_invalidates_review(self):
        self.t.write(self.w['lease_token'], 'greeting.py', GOOD_SOURCE)
        self.t.submit(self.w['lease_token'], 'x', '')
        r = self.t.queue.claim('reviewer', 'review')
        (self.t.repo / 'greeting.py').write_text('changed externally', encoding='utf-8')
        with self.assertRaises(QueueError):
            self.t.review(r['lease_token'], r['report_id'], 'PASS', dict.fromkeys(CRITERIA, 'verified'), '')

    def test_existing_directory_never_overwritten(self):
        with self.assertRaises(QueueError):
            Trial.create(self.t.root)

    def test_scope_violation_never_committed(self):
        (self.t.repo / 'extra.txt').write_text('outside scope')
        with self.assertRaises(QueueError):
            self.t.submit(self.w['lease_token'], 'x', '')


if __name__ == '__main__':
    unittest.main()
