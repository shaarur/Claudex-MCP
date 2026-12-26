import json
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

    def test_failed_report_repair_has_new_id(self):
        handled = self.q.instruction_status()['instruction_id']
        w = self.q.claim('worker', 'worker')
        self.q.report(w['lease_token'], 'one', {'passed': False, 'errors': 'broken'})
        view = self.q.instruction_status(handled)
        self.assertTrue(view['repair'])
        self.assertIn('broken', view['instruction'])
        self.assertEqual(view['failure_count'], 1)
        self.assertNotEqual(view['instruction_id'], handled)

    def test_reviewer_fail_repair_has_new_id(self):
        handled = self.q.instruction_status()['instruction_id']
        w = self.q.claim('worker', 'worker')
        self.q.report(w['lease_token'], 'one', {'passed': True})
        r = self.q.claim('reviewer', 'reviewer')
        self.q.review(r['lease_token'], r['report_id'], 'FAIL', {}, 'Add the docstring')
        view = self.q.instruction_status(handled)
        self.assertEqual((view['status'], view['instruction'], view['repair']),
                         ('INSTRUCTION_READY', 'Add the docstring', True))
        self.assertNotEqual(view['instruction_id'], handled)

    def test_waiting_after_pass_blocks_until_new_instruction(self):
        handled = self.q.instruction_status()['instruction_id']
        w = self.q.claim('worker', 'worker')
        self.q.report(w['lease_token'], 'one', {'passed': True})
        r = self.q.claim('reviewer', 'reviewer')
        self.q.review(r['lease_token'], r['report_id'], 'PASS', {'works': 'checked'}, '')
        self.assertEqual(self.q.instruction_status(handled)['status'], 'WAITING')
        fresh = self.q.send_instruction('Next phase', criteria=['next'], base_commit='abc123')
        view = self.q.instruction_status(handled)
        self.assertEqual((view['status'], view['instruction']), ('INSTRUCTION_READY', 'Next phase'))
        self.assertEqual(view['instruction_id'], fresh['instruction_id'])

    def drop_instruction_id(self):
        with self.q.transaction() as (db, p):
            p.pop('instruction_id')
            db.execute('UPDATE phase SET data=? WHERE id=1', (json.dumps(p),))

    def test_legacy_task_gets_one_stable_id(self):
        self.drop_instruction_id()
        first = self.q.instruction_status()
        self.assertEqual(first['instruction'], 'First plan')
        self.assertTrue(first['instruction_id'])
        # The assigned ID is persisted, so handing it back is acknowledged.
        self.assertEqual(self.q.instruction_status(first['instruction_id'])['status'], 'ALREADY_HANDLED')
        self.assertEqual(self.q.instruction_status()['instruction_id'], first['instruction_id'])
        # Nothing pending while the worker is busy, and the ID survives it.
        self.q.claim('worker', 'worker')
        self.assertEqual(self.q.instruction_status(first['instruction_id'])['status'], 'IN_PROGRESS')
        self.assertEqual(self.q.status()['instruction_id'], first['instruction_id'])

    def pass_first_phase(self):
        handled = self.q.instruction_status()['instruction_id']
        w = self.q.claim('worker', 'worker')
        self.q.report(w['lease_token'], 'one', {'passed': True})
        r = self.q.claim('reviewer', 'reviewer')
        self.q.review(r['lease_token'], r['report_id'], 'PASS', {'works': 'checked'}, '')
        return handled

    def test_second_phase_starts_with_fresh_state(self):
        handled = self.pass_first_phase()
        with self.assertRaisesRegex(QueueError, 'explicit criteria'):
            self.q.send_instruction('Phase two without criteria')
        self.q.send_instruction('Phase two', criteria=['New goal'], base_commit='def456')
        p = self.q.status()
        self.assertEqual((p['status'], p['criteria'], p['base_commit'], p['failure_count'],
                          p['report'], p['review']), ('INSTRUCTION_READY', ['New goal'], 'def456', 0, None, None))
        view = self.q.instruction_status(handled)
        self.assertEqual((view['instruction'], view['repair']), ('Phase two', False))
        archived = p['history'][-1]
        self.assertEqual((archived['criteria'], archived['report']['passed'], archived['review']['verdict']),
                         (['works'], True, 'PASS'))
        self.assertTrue(archived['report_id'])
        # The new phase reviews against its own criteria.
        w = self.q.claim('worker', 'worker')
        self.q.report(w['lease_token'], 'two', {'passed': True})
        r = self.q.claim('reviewer', 'reviewer')
        with self.assertRaisesRegex(QueueError, 'every frozen criterion'):
            self.q.review(r['lease_token'], r['report_id'], 'PASS', {'works': 'stale'}, '')
        self.assertEqual(self.q.review(r['lease_token'], r['report_id'], 'PASS', {'New goal': 'checked'}, '')['status'],
                         'PASSED')

    def test_new_phase_uses_current_plan_and_image_requirements(self):
        self.pass_first_phase()
        with self.q.transaction() as (db, p):
            p.update(plan_snapshot='old plan', plan_hash='old', plan_version=1,
                     required_images=['old.png'], require_images=True)
            db.execute('UPDATE phase SET data=? WHERE id=1', (json.dumps(p),))
        self.q.send_instruction('New prompt', criteria=['new'], base_commit='abc123',
                                context={'plan_snapshot': 'new plan', 'plan_hash': 'new', 'plan_version': 2})
        p = self.q.status()
        self.assertEqual((p['prompt'], p['plan_snapshot'], p['plan_hash'], p['plan_version']),
                         ('New prompt', 'new plan', 'new', 2))
        self.assertEqual((p['required_images'], p['require_images']), ([], False))
        self.assertEqual((p['history'][-1]['plan_snapshot'], p['history'][-1]['required_images']),
                         ('old plan', ['old.png']))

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

    def test_expired_writer_waits_for_owner_before_new_worker(self):
        self.assertTrue(self.q.claim('worker', 'worker'))
        self.now[0] += 14401
        self.q.recover()
        view = self.q.instruction_status()
        self.assertEqual(view['status'], 'NEEDS_HUMAN')
        self.assertIn('resubmit for review', self.q.status()['next_prompt'])
        self.assertIsNone(self.q.claim('worker', 'second-worker'))
        self.q.resume_stopped_worker('Owner verified the old writer stopped')
        self.assertTrue(self.q.claim('worker', 'second-worker'))


if __name__ == '__main__':
    unittest.main()
