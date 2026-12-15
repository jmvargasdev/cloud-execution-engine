import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cee.jobs import JobManager
from cee.security import MAX_ARTIFACT_BYTES, admit, artifact_sha256

GOOD = b'{"engine_id":"vtracer","fixture_id":"skimage-coffee"}'

class SecurityTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.jobs=JobManager(self.root/"jobs.sqlite3")
        self.output=self.root/"output"
        self.output.mkdir()
        self.fd=os.open(self.output,os.O_RDONLY|os.O_DIRECTORY)
        self.addCleanup(os.close,self.fd)

    def test_public_fixture_and_replay(self):
        a=admit(self.jobs,GOOD,"public-fixture")
        self.assertTrue(a.accepted)
        self.assertEqual(a.job_id,admit(self.jobs,GOOD,"public-fixture").job_id)
        self.assertEqual(self.jobs.get(a.job_id)["state"],"queued")

    def test_unknown_fixtures_and_nonstandard_envelopes(self):
        for request in [b'{}',GOOD.replace(b"skimage-coffee",b"private-asset"),
                        GOOD.replace(b"vtracer",b"engine-not-cataloged")]:
            with self.subTest(request=request):
                self.assertFalse(admit(self.jobs,request,"synthetic").accepted)

    def test_reject_caller_command_and_shell_metacharacters(self):
        for request in [b'{"engine_id":"vtracer","fixture_id":"skimage-coffee","command":["ignored"]}',
                        GOOD.replace(b"vtracer",b"vtracer;")]:
            with self.subTest(request=request):
                self.assertFalse(admit(self.jobs,request,"synthetic").accepted)

    def test_no_raw_detail_in_audit(self):
        with patch.object(self.jobs,"submit",side_effect=OSError("synthetic-canary")):
            a=admit(self.jobs,GOOD,"opaque-synthetic")
        self.assertFalse(a.accepted)
        self.assertEqual(json.loads(a.audit_json()),{"event":"cee.admission","decision":"unavailable"})
        self.assertFalse(admit(self.jobs,GOOD,"synthetic\nnewline").accepted)

    def test_artifact_digest(self):
        b=b'{"example":"synthetic"}'
        (self.output/"report.json").write_bytes(b)
        self.assertEqual(artifact_sha256(self.fd,"report.json"),hashlib.sha256(b).hexdigest())

    def test_path_with_parent_absolute_or_subdirectory_rejected(self):
        for name in ("../report.json","/report.json","other/report.json","other.json"):
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError,"artifact_denied"):
                    artifact_sha256(self.fd,name)

    def test_symlink_and_hardlink_rejected(self):
        outside=self.root/"synthetic.json"
        outside.write_text("{}")
        target=self.output/"report.json"
        target.symlink_to(outside)
        with self.assertRaisesRegex(ValueError,"artifact_denied"):
            artifact_sha256(self.fd,"report.json")
        target.unlink()
        os.link(outside,target)
        with self.assertRaisesRegex(ValueError,"artifact_denied"):
            artifact_sha256(self.fd,"report.json")

    def test_nonregular_and_large_files(self):
        p=self.output/"report.json"
        p.mkdir()
        with self.assertRaisesRegex(ValueError,"artifact_denied"):
            artifact_sha256(self.fd,p.name)
        p.rmdir()
        with p.open("wb") as stream:
            stream.truncate(MAX_ARTIFACT_BYTES+1)
        with self.assertRaisesRegex(ValueError,"artifact_too_large"):
            artifact_sha256(self.fd,p.name)
