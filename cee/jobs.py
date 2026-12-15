"""CEE-05.3: single-node job ledger. Does not start motors or store artifacts."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from uuid import uuid4

from .orchestrator import resolve

CONTRACT_VERSION = 1
KEY = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
HEX = re.compile(r"[0-9a-f]{64}")
JOB_ID = re.compile(r"[0-9a-f]{32}")
NEXT = {"queued": {"running", "cancelled"},
        "running": {"succeeded", "failed", "cancelled"}}
ERRORS = {"engine_error", "timeout", "invalid_output"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY, request_key TEXT NOT NULL UNIQUE,
    plan_sha256 TEXT NOT NULL, plan_json TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('queued','running','succeeded','failed','cancelled')),
    output_sha256 TEXT, error_code TEXT
);
CREATE TABLE IF NOT EXISTS events (
    sequence INTEGER PRIMARY KEY, job_id TEXT NOT NULL REFERENCES jobs(id),
    state TEXT NOT NULL, at_utc TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS events_job_idx ON events(job_id, sequence);
"""

class JobError(ValueError):
    """Stable error code, no caller input included."""

def checked(value, pattern, error):
    if type(value) is not str or not pattern.fullmatch(value):
        raise JobError(error)

class JobManager:
    """Backend-only API. The database path comes from trusted configuration."""
    def __init__(self, db_path):
        self.db_path = db_path
        with closing(self._connect()) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                db.executescript("BEGIN IMMEDIATE;" + SCHEMA + "PRAGMA user_version=1;COMMIT;")
            elif version != CONTRACT_VERSION:
                raise JobError("unsupported_database")

    def _connect(self):
        db = sqlite3.connect(self.db_path, isolation_level=None, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def _write(self):
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @staticmethod
    def _event(db, job_id, state):
        db.execute("INSERT INTO events(job_id,state,at_utc) VALUES (?,?,?)",
                   (job_id, state, datetime.now(timezone.utc).isoformat()))

    @staticmethod
    def _read(db, job_id):
        row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise JobError("job_not_found")
        events = db.execute("SELECT sequence,state,at_utc FROM events WHERE job_id=? ORDER BY sequence",
                            (job_id,))
        return {"contract_version": CONTRACT_VERSION, "job_id": row["id"],
                "plan": json.loads(row["plan_json"]), "plan_sha256": row["plan_sha256"],
                "state": row["state"], "output_sha256": row["output_sha256"],
                "error_code": row["error_code"], "events": [dict(e) for e in events]}

    def submit(self, request: bytes, request_key: str) -> dict:
        checked(request_key, KEY, "invalid_request_key")
        plan = json.dumps(asdict(resolve(request)), sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(plan.encode("utf-8")).hexdigest()
        with self._write() as db:
            prior = db.execute("SELECT id,plan_sha256 FROM jobs WHERE request_key=?",
                               (request_key,)).fetchone()
            if prior is not None:
                if prior["plan_sha256"] != digest:
                    raise JobError("idempotency_conflict")
                return self._read(db, prior["id"])
            job_id = uuid4().hex
            db.execute("INSERT INTO jobs(id,request_key,plan_sha256,plan_json,state) VALUES (?,?,?,?,?)",
                       (job_id, request_key, digest, plan, "queued"))
            self._event(db, job_id, "queued")
            return self._read(db, job_id)

    def get(self, job_id: str) -> dict:
        checked(job_id, JOB_ID, "invalid_job_id")
        with closing(self._connect()) as db:
            db.execute("BEGIN")  # snapshots the state and history together
            return self._read(db, job_id)

    def transition(self, job_id: str, state: str, *, output_sha256=None, error_code=None) -> dict:
        """Internal worker only. Caller must have verified output bytes separately."""
        checked(job_id, JOB_ID, "invalid_job_id")
        if type(state) is not str:
            raise JobError("invalid_state")
        if state == "succeeded":
            checked(output_sha256, HEX, "invalid_output_digest")
        elif output_sha256 is not None:
            raise JobError("unexpected_output_digest")
        if state == "failed":
            if type(error_code) is not str or error_code not in ERRORS:
                raise JobError("invalid_error_code")
        elif error_code is not None:
            raise JobError("unexpected_error_code")
        with self._write() as db:
            prior = self._read(db, job_id)
            if state not in NEXT.get(prior["state"], set()):
                raise JobError("invalid_transition")
            db.execute("UPDATE jobs SET state=?,output_sha256=?,error_code=? WHERE id=?",
                       (state, output_sha256, error_code, job_id))
            self._event(db, job_id, state)
            return self._read(db, job_id)
