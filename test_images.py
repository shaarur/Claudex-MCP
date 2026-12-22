import asyncio
import base64
import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import global_server as g

PNG = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII='
)


class ImageTests(unittest.TestCase):
    def test_committed_image_over_mcp(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            root.mkdir()
            g.git(root, 'init', '-q')
            def commit(message):
                g.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                      '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', message)
            commit('baseline')
            (root / 'screen.png').write_bytes(PNG)
            g.git(root, 'add', 'screen.png')
            commit('screenshot')
            with patch.object(g, 'STATE', Path(tmp) / 'cc-handoff' / 'projects'), patch.object(
                g, 'notify_bound_chat', return_value={'queued': True}
            ):
                g.create_task(str(root), 'phase', 'Review screenshot', ['Works'])
                _, q = g.queue_for(str(root), 'phase')
                worker = q.claim('worker', 'test')
                head = g.git(root, 'rev-parse', 'HEAD').strip()
                result = g.submit_report(str(root), 'phase', worker['lease_token'], 'first',
                                         head, 'Screenshot', 'Checked', ['screen.png'])
                self.assertEqual(result['report']['images'][0]['bytes'], len(PNG))
                reviewer = q.claim('reviewer', 'test')
                asyncio.run(self.read_image(root, tmp, reviewer['lease_token']))
                with patch.object(g, 'MAX_IMAGE_BYTES', len(PNG) - 1):
                    with self.assertRaisesRegex(g.QueueError, 'exceeds'):
                        g.report_image(root, head, 'screen.png')
                with self.assertRaisesRegex(g.QueueError, 'at most 20'):
                    g.submit_report(str(root), 'phase', worker['lease_token'], 'too-many',
                                    head, 'Screenshots', 'Checked', [str(i) + '.png' for i in range(21)])
                for name in ('../screen.png', '/screen.png', 'missing.png', 'screen.svg'):
                    with self.assertRaises(g.QueueError):
                        g.report_image(root, head, name)

    async def read_image(self, root, tmp, token):
        params = StdioServerParameters(command=sys.executable,
            args=['-X', 'utf8', str(Path(g.__file__).resolve())],
            env=dict(os.environ, LOCALAPPDATA=tmp))
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=15)) as session:
                await session.initialize()
                args = dict(project_path=str(root), task_id='phase', lease_token=token)
                result = await session.call_tool('get_report_image', dict(args, image_path='screen.png'))
                self.assertFalse(result.isError, result.content)
                self.assertEqual(result.content[0].type, 'image')
                self.assertEqual(base64.b64decode(result.content[0].data), PNG)
                denied = await session.call_tool('get_report_image', dict(args, image_path='other.png'))
                self.assertTrue(denied.isError)


if __name__ == '__main__':
    unittest.main()
