import json
import hashlib
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from cee.jobs import JobError, JobManager
from cee.orchestrator import RejectedRequest, resolve

GOOD = b'{"engine_id":"vtracer","fixture_id":"skimage-coffee"}'
DIGEST = hashlib.sha256(b"synthetic result").hexdigest()

class JobTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "jobs.sqlite3"
        self.jobs = JobManager(self.db)

    def submit(self, key="fixture-1"):
        return self.jobs.submit(GOOD, key)["job_id"]

    def test_contract_and_restart(self):
        ident = self.submit()
        self.jobs.transition(ident,"running")
        self.jobs.transition(ident,"succeeded",output_sha256=DIGEST)
        job = JobManager(self.db).get(ident)
        self.assertEqual(job["contract_version"],1)
        self.assertEqual(job["output_sha256"],DIGEST)
        self.assertEqual([e["state"] for e in job["events"]],["queued","running","succeeded"])
        self.assertTrue(all(e["at_utc"].endswith("+00:00") for e in job["events"]))
        canonical = json.dumps(job["plan"], sort_keys=True,separators=(",",":"))
        self.assertEqual(job["plan_sha256"],hashlib.sha256(canonical.encode()).hexdigest())

    def test_idempotent_after_completion(self):
        ident = self.submit()
        self.jobs.transition(ident,"cancelled")
        retry = self.jobs.submit(b'{ "fixture_id":"skimage-coffee","engine_id":"vtracer" }',"fixture-1")
        self.assertEqual((retry["job_id"],retry["state"],len(retry["events"])),(ident,"cancelled",2))
        self.assertNotEqual(ident,self.submit("fixture-2"))

    def test_conflict_after_catalog_change(self):
        ident = self.submit()
        with patch("cee.jobs.resolve", return_value=replace(resolve(GOOD),registry_version="0.2.0")):
            with self.assertRaisesRegex(JobError,"idempotency_conflict"):
                self.submit()
        self.assertEqual(len(self.jobs.get(ident)["events"]),1)

    def test_concurrent_duplicate(self):
        gate=Barrier(2)
        def send():
            gate.wait(timeout=3)
            return self.submit()
        with ThreadPoolExecutor(max_workers=2) as pool:
            a,b = pool.submit(send),pool.submit(send)
            ident=a.result(timeout=7)
            self.assertEqual(ident,b.result(timeout=7))
        self.assertEqual(len(self.jobs.get(ident)["events"]),1)

    def test_terminal_and_illegal_transitions(self):
        ident = self.submit()
        with self.assertRaisesRegex(JobError,"invalid_transition"):
            self.jobs.transition(ident,"succeeded",output_sha256=DIGEST)
        self.jobs.transition(ident,"cancelled")
        with self.assertRaisesRegex(JobError,"invalid_transition"):
            self.jobs.transition(ident,"running")
        self.assertEqual(len(self.jobs.get(ident)["events"]),2)

    def test_failed_and_output_validation(self):
        ident = self.submit()
        self.jobs.transition(ident,"running")
        for state, data in [("succeeded",{}),("failed",{"error_code":"raw worker detail"}),
                            ("failed",{"error_code":"timeout","output_sha256":DIGEST})]:
            with self.subTest(state=state,data=data):
                with self.assertRaises(JobError):
                    self.jobs.transition(ident,state,**data)
        row = self.jobs.transition(ident,"failed",error_code="timeout")
        self.assertIsNone(row["output_sha256"])
        self.assertEqual((row["error_code"],len(row["events"])),("timeout",3))

    def test_failures_roll_back(self):
        ident=self.submit()
        with patch.object(self.jobs,"_event",side_effect=sqlite3.OperationalError("test")):
            with self.assertRaises(sqlite3.OperationalError):
                self.jobs.transition(ident,"running")
        self.assertEqual((self.jobs.get(ident)["state"],len(self.jobs.get(ident)["events"])),("queued",1))

    def test_bad_submission_leaves_no_jobs(self):
        with self.assertRaises(RejectedRequest):
            self.jobs.submit(b"{}","fixture-1")
        with self.assertRaisesRegex(JobError,"invalid_request_key"):
            self.jobs.submit(GOOD,"Not a valid key")
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM jobs").fetchone()[0],0)

    def test_unknown_and_invalid_id(self):
        with self.assertRaisesRegex(JobError,"job_not_found"):
            self.jobs.get("0"*32)
        with self.assertRaisesRegex(JobError,"invalid_job_id"):
            self.jobs.get("bad")

    def test_unknown_schema_fails_closed(self):
        with sqlite3.connect(self.db) as conn:
            conn.execute("PRAGMA user_version=2")
        with self.assertRaisesRegex(JobError,"unsupported_database"):
            JobManager(self.db)
