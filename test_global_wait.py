import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import global_server as g


class BlockingWaitTests(unittest.TestCase):
    def test_report_returns_notification_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                  '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', 'baseline')
            with patch.object(g, 'STATE', Path(tmp) / 'state'), patch.object(
                g, 'notify_bound_chat', return_value={'delivered': False, 'queued': True}
            ) as notify:
                g.create_task(str(root), 'phase', 'Implement', ['Works'])
                _, q = g.queue_for(str(root), 'phase')
                worker = q.claim('worker', 'test')
                head = g.git(root, 'rev-parse', 'HEAD').strip()
                args = (str(root), 'phase', worker['lease_token'], 'first', head, 'Done', 'Checked')
                first = g.submit_report(*args)
                second = g.submit_report(*args)
                self.assertIn(first['chat_notification']['state'], ('sending', 'queued'))
                self.assertIn(second['chat_notification']['state'], ('sending', 'queued'))
                deadline = time.monotonic() + 5
                while q.notification_status(first['report_id'])['state'] == 'sending' and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertEqual(q.notification_status(first['report_id'])['state'], 'queued')
                notify.assert_called_once()

    def test_stdio_wait_and_concurrent_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                  '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', 'baseline')
            old_state = g.STATE
            g.STATE = Path(tmp) / 'cc-handoff' / 'projects'
            try:
                g.create_task(str(root), 'phase', 'Implement example', ['Works'])
                _, q = g.queue_for(str(root), 'phase')
                worker = q.claim('worker', 'test')
                head = g.git(root, 'rev-parse', 'HEAD').strip()
                q.report(worker['lease_token'], 'first', dict(g.snapshot(root, head, head), passed=True))
                asyncio.run(self.exercise(root, q, tmp))
            finally:
                g.STATE = old_state

    async def exercise(self, root, q, tmp):
        env = dict(os.environ, LOCALAPPDATA=tmp)
        params = StdioServerParameters(command=sys.executable,
            args=['-X', 'utf8', str(Path(g.__file__).resolve())], env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=15)) as session:
                await session.initialize()
                args = dict(project_path=str(root), task_id='phase')
                pending = asyncio.create_task(session.call_tool('wait_for_review', dict(args, timeout_seconds=10)))
                await asyncio.sleep(0.5)
                status = await session.call_tool('get_task_status', args)
                self.assertFalse(status.isError)
                self.assertFalse(pending.done())
                reviewer = q.claim('reviewer', 'test')
                q.review(reviewer['lease_token'], reviewer['report_id'], 'PASS', {'Works': 'verified'}, '')
                result = await pending
                self.assertFalse(result.isError)
                payload = result.structuredContent or json.loads(result.content[0].text)
                self.assertEqual(payload['status'], 'PASSED')

    def test_stdio_instruction_wait_timeout_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                  '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', 'baseline')
            old_state = g.STATE
            g.STATE = Path(tmp) / 'cc-handoff' / 'projects'
            try:
                g.create_task(str(root), 'phase', 'Implement example', ['Works'])
                asyncio.run(self.exercise_instructions(root, tmp))
            finally:
                g.STATE = old_state

    async def exercise_instructions(self, root, tmp):
        env = dict(os.environ, LOCALAPPDATA=tmp)
        params = StdioServerParameters(command=sys.executable,
            args=['-X', 'utf8', str(Path(g.__file__).resolve())], env=env)
        _, q = g.queue_for(str(root), 'phase')
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=30)) as session:
                await session.initialize()
                args = dict(project_path=str(root), task_id='phase')

                async def wait(**extra):
                    result = await session.call_tool('wait_for_instruction', dict(args, **extra))
                    self.assertFalse(result.isError)
                    return result.structuredContent or json.loads(result.content[0].text)

                first = await wait(timeout_seconds=5)
                self.assertEqual((first['status'], first['instruction']), ('INSTRUCTION_READY', 'Implement example'))
                self.assertEqual((await wait(timeout_seconds=1, last_instruction_id=first['instruction_id']))['wait_result'],
                                 'WAIT_TIMEOUT')
                pending = asyncio.create_task(wait(timeout_seconds=10, last_instruction_id=first['instruction_id']))
                await asyncio.sleep(0.5)
                sent = await session.call_tool('send_instruction', dict(args, prompt='Phase two: smaller scope'))
                self.assertFalse(sent.isError)
                second = await pending
                self.assertEqual((second['status'], second['instruction'], second['repair']),
                                 ('INSTRUCTION_READY', 'Phase two: smaller scope', False))
                await session.call_tool('send_instruction', dict(args, stop=True))
                stopped = await wait(timeout_seconds=5, last_instruction_id=second['instruction_id'])
                self.assertEqual(stopped['status'], 'STOP')
                self.assertEqual(q.status()['status'], 'STOPPED')

    def test_stdio_wait_after_pass_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                  '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', 'baseline')
            old_state = g.STATE
            g.STATE = Path(tmp) / 'cc-handoff' / 'projects'
            try:
                g.create_task(str(root), 'phase', 'Implement example', ['Works'])
                asyncio.run(self.exercise_after_pass(root, tmp))
            finally:
                g.STATE = old_state

    async def exercise_after_pass(self, root, tmp):
        env = dict(os.environ, LOCALAPPDATA=tmp)
        params = StdioServerParameters(command=sys.executable,
            args=['-X', 'utf8', str(Path(g.__file__).resolve())], env=env)
        _, q = g.queue_for(str(root), 'phase')
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=30)) as session:
                await session.initialize()
                args = dict(project_path=str(root), task_id='phase')

                async def wait(**extra):
                    result = await session.call_tool('wait_for_instruction', dict(args, **extra))
                    self.assertFalse(result.isError)
                    return result.structuredContent or json.loads(result.content[0].text)

                handled = (await wait(timeout_seconds=5))['instruction_id']
                w = q.claim('worker', 'test')
                q.report(w['lease_token'], 'first', {'head': g.git(root, 'rev-parse', 'HEAD').strip(), 'passed': True})
                reviewer = q.claim('reviewer', 'test')
                q.review(reviewer['lease_token'], reviewer['report_id'], 'PASS', {'Works': 'checked'}, '')
                g.bind_codex_thread(str(root), '12345678-1234-1234-1234-123456789abc', 'Updated agreed plan')
                # After PASS the worker keeps waiting instead of returning immediately.
                self.assertEqual((await wait(timeout_seconds=1, last_instruction_id=handled))['wait_result'], 'WAIT_TIMEOUT')
                pending = asyncio.create_task(wait(timeout_seconds=10, last_instruction_id=handled))
                await asyncio.sleep(0.5)
                sent = await session.call_tool('send_instruction', dict(
                    args, prompt='Phase two: next feature', criteria=['next feature works']))
                self.assertFalse(sent.isError)
                resumed = await pending
                self.assertEqual((resumed['status'], resumed['instruction']), ('INSTRUCTION_READY', 'Phase two: next feature'))
                self.assertEqual(q.status()['criteria'], ['next feature works'])
                self.assertEqual(q.status()['base_commit'], g.git(root, 'rev-parse', 'HEAD').strip())
                self.assertEqual(q.status()['plan_snapshot'], 'Updated agreed plan')
                self.assertEqual(q.status()['prompt'], 'Phase two: next feature')


    def test_standby_wait_blocks_on_needs_human(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                  '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', 'baseline')
            with patch.object(g, 'STATE', Path(tmp) / 'state'):
                g.create_task(str(root), 'phase', 'Implement example', ['Works'])
                _, q = g.queue_for(str(root), 'phase')
                worker = q.claim('worker', 'test')
                # NEEDS_HUMAN now only exists as a legacy state; inject it directly.
                with q.transaction() as (db, phase):
                    phase.update(status='NEEDS_HUMAN')
                    q.save(db, phase, 'Legacy human gate')
                self.assertEqual(q.status()['status'], 'NEEDS_HUMAN')
                # Default (non-standby): the worker is told immediately so it can report to the owner.
                view = asyncio.run(g.wait_for_instruction(str(root), 'phase', worker.get('instruction_id', '')))
                self.assertEqual(view['status'], 'NEEDS_HUMAN')
                # Standby: unchanged owner decision must not bounce the model.
                held = asyncio.run(g.wait_for_instruction(str(root), 'phase', worker.get('instruction_id', ''),
                                                          timeout_seconds=1, standby=True))
                self.assertEqual((held['status'], held['wait_result']), ('NEEDS_HUMAN', 'WAIT_TIMEOUT'))
                # Once the owner acts (here: stop request), the standby wait ends immediately.
                q.send_instruction(stop=True)
                resumed = asyncio.run(g.wait_for_instruction(str(root), 'phase', worker.get('instruction_id', ''),
                                                             timeout_seconds=5, standby=True))
                self.assertEqual(resumed['status'], 'STOP')


if __name__ == '__main__':
    unittest.main()
