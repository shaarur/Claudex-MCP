import tempfile
import unittest
from pathlib import Path

from queue_core import Queue, QueueError


class InstructionWaitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = [1000.0]
        self.q = Queue(Path(tmp.name) / 'q.db', clock=lambda: self.now[0])
        self.q.create('phase', 'First plan', ['works'])

    def test_new_instruction_is_delivered_once(self):
        first = self.q.instruction_status()
        self.assertEqual((first['status'], first['instruction']), ('INSTRUCTION_READY', 'First plan'))
        token = first['instruction_id']
        self.assertEqual(self.q.instruction_status(token)['status'], 'ALREADY_HANDLED')
        # A reconnect without the token still sees the pending instruction; nothing is lost.
        self.assertEqual(self.q.instruction_status()['instruction_id'], token)

    def test_planner_instruction_replaces_idle_prompt(self):
        token = self.q.instruction_status()['instruction_id']
        view = self.q.send_instruction('Phase two: add tests')
        self.assertNotEqual(view['instruction_id'], token)
        self.assertEqual(self.q.instruction_status(token)['instruction'], 'Phase two: add tests')

    def test_repair_after_fail_is_a_new_instruction(self):
        w = self.q.claim('worker', 'worker')
        self.q.report(w['lease_token'], 'one', {'passed': False, 'errors': 'broken'})
        view = self.q.instruction_status()
        self.assertTrue(view['repair'])
        self.assertIn('broken', view['instruction'])
        self.assertEqual(view['failure_count'], 1)

    def test_stop_and_restart(self):
        self.q.send_instruction(stop=True)
        self.assertEqual(self.q.instruction_status()['status'], 'STOP')
        self.q.send_instruction('Resume with a smaller scope')
        self.assertEqual(self.q.instruction_status()['status'], 'INSTRUCTION_READY')

    def test_busy_task_rejects_planner_instruction(self):
        self.q.claim('worker', 'worker')
        with self.assertRaisesRegex(QueueError, 'busy'):
            self.q.send_instruction('Sneak in new work')
        # Stop is still allowed and does not preempt the running writer.
        self.assertEqual(self.q.send_instruction(stop=True)['status'], 'IN_PROGRESS')
        self.assertEqual(self.q.instruction_status()['status'], 'STOP')

    def test_human_states_end_the_wait(self):
        self.q.request_approval('Confirm scope')
        view = self.q.instruction_status()
        self.assertEqual((view['status'], view['approval_reason']), ('AWAITING_HUMAN_APPROVAL', 'Confirm scope'))
        self.q.human_decision(True, 'Owner approved')
        self.assertEqual(self.q.instruction_status()['status'], 'INSTRUCTION_READY')

    def test_expired_writer_needs_human_not_new_worker(self):
        self.assertTrue(self.q.claim('worker', 'worker'))
        self.now[0] += 14401
        self.q.recover()
        self.assertEqual(self.q.instruction_status()['status'], 'NEEDS_HUMAN')
        self.assertIsNone(self.q.claim('worker', 'second-worker'))


if __name__ == '__main__':
    unittest.main()
