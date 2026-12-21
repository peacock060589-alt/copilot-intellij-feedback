import tempfile
import unittest
from pathlib import Path

from agent_system.server import DemoDatabase, submit_job


class CanonicalAgentSystemTests(unittest.TestCase):
    def test_snapshot_job_completes_with_source_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            database = DemoDatabase(str(Path(directory) / "demo.db"))
            status, job = submit_job(
                database, "Marcus", "jobcenter", "snapshot-1", "system.snapshot"
            )

            self.assertEqual(status, 200)
            self.assertEqual(job["state"], "completed")
            self.assertEqual(job["result"]["module"], "jobcenter")
            self.assertEqual(job["result"]["scope"], "synthetic")

    def test_task_check_is_allowed_and_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            database = DemoDatabase(str(Path(directory) / "demo.db"))
            status, job = submit_job(
                database, "Marcel", "jobcenter", "task-1", "task.check"
            )

            self.assertEqual(status, 200)
            self.assertEqual(job["kind"], "task.check")
