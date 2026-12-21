import tempfile
import unittest
from pathlib import Path

from agent_system.server import DemoDatabase, ROLES, submit_job


class DemoDatabaseTests(unittest.TestCase):
    def test_job_is_idempotent_for_same_owner_module_and_key(self):
        with tempfile.TemporaryDirectory() as directory:
            database = DemoDatabase(str(Path(directory) / "demo.db"))
            first = database.create_job(
                "Marcus",
                "aia",
                "system.snapshot",
                "key-1",
                "completed",
                {"checked": "ok"},
            )
            found = database.find_job("Marcus", "aia", "key-1")

            self.assertEqual(first["id"], found["id"])
            self.assertEqual(found["state"], "completed")
            self.assertIsNone(database.find_job("Marcel", "jobcenter", "key-1"))

    def test_role_matrix_is_separated(self):
        self.assertIn("aia", ROLES["Marcus"]["modules"])
        self.assertIn("jobcenter", ROLES["Marcus"]["modules"])
        self.assertEqual(ROLES["Marcel"]["modules"], ("jobcenter",))
        self.assertFalse(ROLES["Auditor"]["write"])

    def test_submit_job_checks_module_owner_and_read_only_role(self):
        with tempfile.TemporaryDirectory() as directory:
            database = DemoDatabase(str(Path(directory) / "demo.db"))

            denied_module = submit_job(
                database, "Marcel", "aia", "key-1", "system.snapshot"
            )
            read_only = submit_job(
                database, "Auditor", "aia", "key-2", "system.snapshot"
            )
            allowed = submit_job(
                database, "Marcus", "aia", "key-3", "system.snapshot"
            )

            self.assertEqual(denied_module[0], 403)
            self.assertEqual(read_only[0], 403)
            self.assertEqual(allowed[0], 200)
            self.assertEqual(allowed[1]["state"], "completed")

    def test_submit_job_blocks_external_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            database = DemoDatabase(str(Path(directory) / "demo.db"))
            status, job = submit_job(
                database, "Marcus", "aia", "mail-key", "mail.send"
            )

            self.assertEqual(status, 200)
            self.assertEqual(job["state"], "approval_required")
            self.assertIsNone(job["result"])

    def test_submit_job_is_idempotent_and_conflicts_on_changed_kind(self):
        with tempfile.TemporaryDirectory() as directory:
            database = DemoDatabase(str(Path(directory) / "demo.db"))
            _, first = submit_job(
                database, "Marcus", "aia", "key-1", "system.snapshot"
            )
            _, repeated = submit_job(
                database, "Marcus", "aia", "key-1", "system.snapshot"
            )
            conflict_status, _ = submit_job(
                database, "Marcus", "aia", "key-1", "task.check"
            )

            self.assertEqual(first["id"], repeated["id"])
            self.assertEqual(conflict_status, 409)


if __name__ == "__main__":
    unittest.main()
