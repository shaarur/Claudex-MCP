import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from trial_project import Trial, CRITERIA, GOOD_SOURCE
from trial import tick


class RunnerTests(unittest.TestCase):
    def test_finished_queue_never_launches_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Trial.create(Path(tmp) / 'trial')
            w = t.queue.claim('worker', 'test')
            t.write(w['lease_token'], 'greeting.py', GOOD_SOURCE)
            t.submit(w['lease_token'], 'one', '')
            r = t.queue.claim('reviewer', 'test')
            t.review(r['lease_token'], r['report_id'], 'PASS', dict.fromkeys(CRITERIA, 'verified'), '')
            with patch('trial.subprocess.Popen') as popen:
                self.assertFalse(tick(t))
                popen.assert_not_called()

    def test_second_controller_does_not_launch_model(self):
        from trial import controller_lock
        with tempfile.TemporaryDirectory() as tmp:
            t = Trial.create(Path(tmp) / 'trial')
            with controller_lock(t.root) as locked:
                self.assertTrue(locked)
                with patch('trial.subprocess.Popen') as popen:
                    self.assertFalse(tick(t))
                    popen.assert_not_called()

    def test_busy_live_runner_does_not_block_other_controller(self):
        from trial import controller_lock, live
        with tempfile.TemporaryDirectory() as tmp:
            t = Trial.create(Path(tmp) / 'trial')
            with controller_lock(t.root):
                live(t)
            self.assertEqual(t.queue.status()['status'], 'INSTRUCTION_READY')


if __name__ == '__main__':
    unittest.main()
