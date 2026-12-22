import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import global_server as g


class SetupTests(unittest.TestCase):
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
