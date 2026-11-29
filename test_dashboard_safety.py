import tempfile
import unittest
from pathlib import Path

from dashboard_safety import allowed_host, valid_csrf, log_tail, parse_job_log


class DashboardSafetyTest(unittest.TestCase):
    def test_loopback_hosts_only(self):
        for host in ('localhost','LOCALHOST:8080','127.0.0.1:8080','[::1]:8080'):
            self.assertTrue(allowed_host(host),host)
        for host in ('invalid','127.0.0.1:0','127.0.0.1:99999','localhost.example','localhost:abc','localhost:8080:1',''):
            self.assertFalse(allowed_host(host),host)

    def test_csrf_handles_non_ascii_without_exception(self):
        self.assertTrue(valid_csrf('abc','abc'))
        for token in ('абв','',None,123,'wrong'):
            self.assertFalse(valid_csrf(token,'abc'))

    def test_invalid_progress_does_not_replace_valid_state(self):
        data=parse_job_log('CF_PROGRESS 3 10\nCF_PROGRESS -1 10\nCF_PROGRESS 11 10\nCF_STAGE {"stage":"render","detail":"local"}\nCF_STAGE null\nlog')
        self.assertEqual((data['done'],data['total']),(3,10))
        self.assertEqual(data['stage'],'render')
        self.assertEqual(data['log'],'log')

    def test_missing_or_truncated_log(self):
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'job.log'
            self.assertEqual(log_tail(file),('',None))
            file.write_bytes(b'x'*100+b'\nlast\n')
            log,age=log_tail(file,limit=15)
            self.assertEqual(log,'last\n')
            self.assertGreaterEqual(age,0)
