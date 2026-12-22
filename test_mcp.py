import asyncio
import json
import sys
from datetime import timedelta
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from trial_project import Trial, GOOD_SOURCE, CRITERIA


@asynccontextmanager
async def client(root, role):
    params = StdioServerParameters(command=sys.executable, args=[
        str(Path(__file__).with_name('server.py')), '--trial', str(root),
        '--role', role, '--owner', 'protocol-test-' + role])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=20)) as session:
            await session.initialize()
            yield session


async def call(session, name, **args):
    result = await session.call_tool(name, args)
    if result.isError:
        raise RuntimeError(str(result.content))
    if result.structuredContent is not None:
        return result.structuredContent
    return json.loads(result.content[0].text)


class ProtocolTests(unittest.TestCase):
    def test_real_stdio_roundtrip_and_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            trial = Trial.create(Path(tmp) / 'protocol')
            asyncio.run(self.roundtrip(trial))

    async def roundtrip(self, trial):
        async with client(trial.root, 'worker') as worker:
            names = {t.name for t in (await worker.list_tools()).tools}
            self.assertNotIn('submit_review', names)
            task = await call(worker, 'get_next_instruction')
            # Good behavior but deliberately missing the requested docstring.
            source = GOOD_SOURCE.replace('    """Greet a trimmed name, using friend when it is blank."""\n', '')
            await call(worker, 'write_project_file', lease_token=task['lease_token'], path='greeting.py', content=source)
            report = await call(worker, 'submit_report', lease_token=task['lease_token'], submission_id='first', summary='First attempt')
            self.assertEqual(report['status'], 'READY_FOR_REVIEW')
        async with client(trial.root, 'reviewer') as reviewer:
            names = {t.name for t in (await reviewer.list_tools()).tools}
            self.assertNotIn('write_project_file', names)
            task = await call(reviewer, 'get_pending_review')
            diff = await call(reviewer, 'get_git_diff', lease_token=task['lease_token'])
            self.assertNotIn('"""', diff['source'])
            await call(reviewer, 'submit_review', lease_token=task['lease_token'], report_id=task['report_id'],
                       verdict='FAIL', evidence={}, next_prompt='Add the required concise docstring; keep behavior unchanged.')
        async with client(trial.root, 'worker') as worker:
            task = await call(worker, 'get_next_instruction')
            self.assertIn('docstring', task['next_prompt'])
            await call(worker, 'write_project_file', lease_token=task['lease_token'], path='greeting.py', content=GOOD_SOURCE)
            await call(worker, 'submit_report', lease_token=task['lease_token'], submission_id='fixed', summary='Added docstring')
        async with client(trial.root, 'reviewer') as reviewer:
            task = await call(reviewer, 'get_pending_review')
            await call(reviewer, 'get_git_diff', lease_token=task['lease_token'])
            result = await call(reviewer, 'submit_review', lease_token=task['lease_token'], report_id=task['report_id'],
                                verdict='PASS', evidence=dict.fromkeys(CRITERIA, 'Checked committed source and scan'), next_prompt='')
            self.assertEqual(result['status'], 'PASSED')


if __name__ == '__main__':
    unittest.main()
