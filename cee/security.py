"""Local security boundary for public benchmark fixtures, not a sandbox or API."""
import hashlib
import json
import os
import re
import sqlite3
import stat
from dataclasses import dataclass

from .jobs import JobError
from .orchestrator import RejectedRequest

# Server-side policy: never accept a user-provided path or command vector.
ARTIFACTS = frozenset({"report.json"})
MAX_ARTIFACT_BYTES = 1024 * 1024
TOKEN = re.compile(r"[a-z0-9_-]{1,64}")

@dataclass(frozen=True)
class Admission:
    accepted: bool
    code: str
    job_id: str | None = None

    def audit_json(self) -> str:
        # Caller logs this fixed schema, never the raw request, key or traceback.
        return json.dumps({"event": "cee.admission", "decision": self.code},
                          separators=(",", ":"))

def admit(jobs, raw: bytes, token: str) -> Admission:
    """Backend-only; token is an opaque request key, not a credential."""
    if type(token) is not str or not TOKEN.fullmatch(token):
        return Admission(False, "invalid_request")
    key = hashlib.sha256(("cee-admission-v1:" + token).encode("ascii")).hexdigest()
    try:
        job = jobs.submit(raw, key)
    except RejectedRequest:
        return Admission(False, "request_denied")
    except JobError as exc:
        code = "duplicate_conflict" if str(exc) == "idempotency_conflict" else "request_denied"
        return Admission(False, code)
    except (OSError, ValueError, sqlite3.Error, RecursionError):
        return Admission(False, "unavailable")
    return Admission(True, "accepted", job["job_id"])

def artifact_sha256(job_directory_fd: int, filename: str) -> str:
    """Fingerprint a fixed report from a trusted, already-open per-job directory.

    Linux-only. The caller owns the directory descriptor and must isolate
    writers or stop the trusted worker before collecting output.
    """
    if type(filename) is not str or filename not in ARTIFACTS:
        raise ValueError("artifact_denied")
    try:
        if not stat.S_ISDIR(os.fstat(job_directory_fd).st_mode):
            raise ValueError("artifact_denied")
        fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                     dir_fd=job_directory_fd)
        with os.fdopen(fd,"rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
                raise ValueError("artifact_denied")
            if before.st_size > MAX_ARTIFACT_BYTES:
                raise ValueError("artifact_too_large")
            content = stream.read(MAX_ARTIFACT_BYTES + 1)
            after = os.fstat(stream.fileno())
            if len(content) > MAX_ARTIFACT_BYTES:
                raise ValueError("artifact_too_large")
            if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                    after.st_size, after.st_mtime_ns, after.st_ctime_ns) or len(content) != before.st_size:
                raise ValueError("artifact_changed")
    except OSError:
        raise ValueError("artifact_denied") from None
    return hashlib.sha256(content).hexdigest()
