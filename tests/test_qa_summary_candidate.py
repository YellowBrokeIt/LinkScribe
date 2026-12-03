import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from qa_summary_candidate import run_bounded


@unittest.skipUnless(sys.platform == 'linux', 'Linux process accounting')
class SupervisorTests(unittest.TestCase):
    def run_child(self, script, **kwargs):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'report.json'
            before = os.sched_getaffinity(0)
            result = run_bounded([sys.executable, '-c', script], path, interval=0.03, **kwargs)
            self.assertEqual(result, json.loads(path.read_text()))
            self.assertEqual(before, os.sched_getaffinity(0))
            self.assertTrue(result['cleanup_complete'], result)
            self.assertLessEqual(len(result['cpu_affinity']), 4)
            return result

    def test_success(self):
        result = self.run_child('import time; time.sleep(.15)')
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['exit_code'], 0)
        self.assertGreater(result['samples'], 1)
        self.assertGreater(result['peak_rss_bytes'], 0)

    def test_exit_failure(self):
        self.assertEqual(self.run_child('raise SystemExit(7)')['status'], 'child_failure')

    def test_deadline(self):
        self.assertEqual(self.run_child('import time; time.sleep(20)', deadline=.15)['status'], 'deadline')

    def test_rss_limit(self):
        result = self.run_child('import time; x = bytearray(96 * 1024**2); time.sleep(20)', rss_limit=80 * 1024**2)
        self.assertEqual(result['status'], 'rss_limit')
        self.assertGreater(result['peak_rss_bytes'], result['rss_limit_bytes'])

    def test_leaked_child(self):
        result = self.run_child('import subprocess,sys; subprocess.Popen([sys.executable,"-c","import time; time.sleep(20)"])')
        self.assertEqual(result['status'], 'leaked_process')

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'report.json'
            path.write_text('retained')
            with self.assertRaises(FileExistsError):
                run_bounded([sys.executable, '-c', 'raise SystemExit(9)'], path)
            self.assertEqual(path.read_text(), 'retained')


if __name__ == '__main__':
    unittest.main()
