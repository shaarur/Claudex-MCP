import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import global_server as g


class SetupTests(unittest.TestCase):
    def test_generic_agents_and_short_task_id(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(g, 'STATE', Path(tmp) / 'state'):
            root = Path(tmp) / 'Meko'
            root.mkdir()
            g.prepare_project(str(root), initialize_git=True)
            configured = g.configure_agents(str(root), 'opencode', 'claude-code', 'Build Meko checkout',
                                            plan_source='Owner planning chat',
                                            plan_attachments=['docs/checkout.png'])
            self.assertEqual(configured['notification'], 'queue-poll')
            with self.assertRaisesRegex(g.QueueError, 'another reviewer'):
                g.bind_codex_thread(str(root), '01a29903-358d-7dd3-acc0-4c7fff8dd9aa', 'Wrong reviewer')
            decision = g.append_plan_decision(str(root), 'Use the existing payment provider', 'Owner chat, phase discussion')
            self.assertEqual(decision['plan_version'], configured['plan_version'] + 1)
            self.assertIn('Use the existing payment provider', g.get_project_context(str(root))['project_plan'])
            ledger = g.get_plan_ledger(str(root))
            self.assertEqual([entry['source'] for entry in ledger['sources']],
                             ['Owner planning chat', 'Owner chat, phase discussion'])
            self.assertEqual(ledger['sources'][0]['attachments'], ['docs/checkout.png'])
            self.assertTrue(g.handoff_preflight(str(root))['ready'])
            created = g.create_planned_task(str(root), 'Add payment', ['Payment works'], 1)
            self.assertRegex(created['phase_id'], r'^MEKO-PHASE-1-[A-Z2-9]{4}$')
            self.assertEqual(g.list_tasks(str(root))[0]['phase_id'], created['phase_id'])
            second = g.create_planned_task(str(root), 'Add receipt', ['Receipt works'], 2)
            worker = g.claim_task(str(root), created['phase_id'], 'worker', 'first')
            self.assertTrue(worker)
            self.assertEqual(g.claim_task(str(root), second['phase_id'], 'worker', 'second'), {})
            with self.assertRaisesRegex(g.QueueError, 'owner confirmation'):
                g.delete_task(str(root), second['phase_id'])
            with self.assertRaisesRegex(g.QueueError, 'active worker'):
                g.delete_task(str(root), created['phase_id'], owner_confirmed=True)
            self.assertTrue(g.delete_task(str(root), second['phase_id'], owner_confirmed=True)['deleted'])
            self.assertEqual([p['phase_id'] for p in g.list_tasks(str(root))], [created['phase_id']])
            with self.assertRaises(g.QueueError):
                g.configure_agents(str(root), 'unknown', 'codex', 'Plan')
            self.assertEqual(g.notify_bound_chat(root, created['phase_id'], 'report')['mode'], 'queue-poll')
            (root / 'walkthrough.mp4').write_bytes(b'video evidence placeholder')
            g.git(root, 'add', 'walkthrough.mp4')
            g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                  '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Add evidence')
            head = g.git(root, 'rev-parse', 'HEAD').strip()
            preflight = g.report_preflight(str(root), created['phase_id'], head,
                                           evidence_files=['walkthrough.mp4'])
            self.assertEqual(preflight['evidence_files'], ['walkthrough.mp4'])
            g.submit_report(str(root), created['phase_id'], worker['lease_token'], 'first-report',
                            head, 'Payment screen built', 'Checked the screen',
                            evidence_files=['walkthrough.mp4'])
            owner_report = g.get_owner_report(str(root), created['phase_id'])
            self.assertEqual(owner_report['progress'], 'Payment screen built')
            self.assertEqual(owner_report['evidence_files'][0]['path'], 'walkthrough.mp4')
            self.assertTrue(g.wait_for_review_task(str(root), timeout_sec=10)['ready'])
            reviewer = g.claim_task(str(root), created['phase_id'], 'reviewer', 'opencode')
            waiting = g.request_review_owner_decision(str(root), created['phase_id'],
                                                      reviewer['lease_token'], 'Change payment provider?')
            self.assertEqual(waiting['status'], 'AWAITING_HUMAN_APPROVAL')
            self.assertEqual(g.record_owner_decision(str(root), created['phase_id'], True,
                                                     'Keep original provider', owner_confirmed=True)['status'],
                             'READY_FOR_REVIEW')
            self.assertIn('Keep original provider', g.get_plan_ledger(str(root))['project_plan'])

    def test_prepare_never_stages_existing_files_and_binds_actual_environment_id(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(g, 'STATE', Path(tmp) / 'state'):
            root = Path(tmp) / 'repo'
            root.mkdir()
            (root / 'existing.txt').write_text('keep', encoding='utf-8')
            self.assertFalse(g.handoff_preflight(str(root))['ready'])
            self.assertFalse(g.prepare_project(str(root))['ready'])
            self.assertFalse((root / '.git').exists())
            prepared = g.prepare_project(str(root), initialize_git=True)
            self.assertTrue(prepared['head'])
            self.assertFalse(prepared['bound'])
            self.assertEqual(g.git(root, 'ls-tree', '--name-only', 'HEAD').strip(), '')
            self.assertEqual((root / 'existing.txt').read_text(encoding='utf-8'), 'keep')
            thread = '01a29903-358d-7dd3-acc0-4c7fff8dd9aa'
            with patch.dict(os.environ, {'CODEX_THREAD_ID': thread}):
                self.assertTrue(g.bind_current_codex_chat(str(root), 'Agreed plan')['bound'])
            self.assertTrue(g.handoff_preflight(str(root))['ready'])
            with self.assertRaises(g.QueueError):
                g.bind_codex_thread(str(root), '01a29903-358d-7dd3-acc0-4c7fff8dd9ab', 'Other plan')

    def test_missing_id_and_nested_repo_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(g, 'STATE', Path(tmp) / 'state'):
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.prepare_project(str(root), initialize_git=True)
            nested = root / 'nested'
            nested.mkdir()
            with self.assertRaises(g.QueueError):
                g.prepare_project(str(nested), initialize_git=True)
            with patch.dict(os.environ, {'CODEX_THREAD_ID': ''}):
                with self.assertRaises(g.QueueError):
                    g.bind_current_codex_chat(str(root), 'Plan')


if __name__ == '__main__':
    unittest.main()
