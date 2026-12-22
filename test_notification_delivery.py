import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import global_server as g
from queue_core import Queue


class NotificationDeliveryTests(unittest.TestCase):
    def test_scheduling_does_not_wait_for_codex_or_duplicate_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            q = Queue(Path(tmp) / 'task.db')
            q.create('phase', 'Work', ['works'])
            w = q.claim('worker', 'worker')
            report = q.report(w['lease_token'], 'one', {'passed': True})
            entered, release = threading.Event(), threading.Event()

            def slow_delivery(*args, **kwargs):
                entered.set()
                release.wait(5)
                return {'queued': True, 'delivered': True}

            with patch.object(g, 'notify_bound_chat', side_effect=slow_delivery) as notify:
                try:
                    notice = g.schedule_notification(Path(tmp), q, 'phase', report['report_id'])
                    self.assertTrue(entered.wait(2))
                    self.assertEqual(notice['state'], 'sending')
                    again = g.schedule_notification(Path(tmp), q, 'phase', report['report_id'])
                    self.assertEqual(again['state'], 'sending')
                    self.assertEqual(notify.call_count, 1)
                finally:
                    release.set()
                deadline = time.monotonic() + 3
                while q.notification_status(report['report_id'])['state'] == 'sending' and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertEqual(q.notification_status(report['report_id'])['state'], 'queued')


if __name__ == '__main__':
    unittest.main()
