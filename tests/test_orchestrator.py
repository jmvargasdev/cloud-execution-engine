import json
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from cee.orchestrator import REQUEST_LIMIT, RejectedRequest, resolve

GOOD = b'{"engine_id":"vtracer","fixture_id":"skimage-coffee"}'

class Tests(unittest.TestCase):
    def test_allowlisted_plan(self):
        a = resolve(GOOD)
        b = resolve(b'{ "fixture_id":"skimage-coffee","engine_id":"vtracer" }')
        self.assertEqual(a, b)
        self.assertEqual((a.engine_id, a.engine_version), ("vtracer", "0.6.15"))
        self.assertEqual(a.command, ("python", "benchmark.py"))
        self.assertEqual(a.dependencies_file, "requirements.txt")
        self.assertEqual(a.mode, "benchmark_only")
        self.assertEqual((a.timeout_seconds, a.max_active_jobs, a.artifact_retention_days), (600,1,3))
        with self.assertRaises(FrozenInstanceError):
            a.engine_id = "anything"

    def test_no_command_or_runtime_overrides(self):
        for key, value in {
            "command":["python","other.py"], "args":["extra"], "path":"example",
            "env":{"TEST":"fixture"}, "timeout_seconds":601, "max_active_jobs":2,
        }.items():
            with self.subTest(key=key):
                self.rejection(json.dumps(dict(json.loads(GOOD), **{key:value})).encode(), "invalid_request")

    def test_unknown_engine(self):
        self.rejection(GOOD.replace(b"vtracer",b"unknown"), "engine_not_allowed")

    def test_unknown_fixture(self):
        self.rejection(GOOD.replace(b"skimage-coffee",b"unknown"), "fixture_not_allowed")

    def test_invalid_identifiers(self):
        for token in [b'""', b'"BAD"', b'2', b'null', b'"just/a/path"']:
            with self.subTest(token=token):
                self.rejection(GOOD.replace(b'"vtracer"',token), "invalid_identifier")

    def test_bad_envelope(self):
        for raw in [b'{', b'[]', b'{"engine_id":"vtracer","engine_id":"unknown","fixture_id":"skimage-coffee"}',
                    b' ' * (REQUEST_LIMIT+1), b'\xff', b'['*1500+b']']:
            with self.subTest(length=len(raw)):
                self.rejection(raw, "invalid_request")

    def test_catalog_failure(self):
        with patch("cee.orchestrator.load_registry", side_effect=ValueError("private detail")):
            with self.assertRaises(ValueError):
                resolve(GOOD)

    def test_cli(self):
        cmd = [sys.executable, "-B", "-m", "cee.orchestrator"]
        a = subprocess.run(cmd, input=GOOD, capture_output=True, timeout=3)
        self.assertEqual((a.returncode, a.stderr), (0,b""))
        self.assertEqual(json.loads(a.stdout)["command"],["python","benchmark.py"])
        b = subprocess.run(cmd, input=GOOD.replace(b"vtracer",b"unknown"), capture_output=True, timeout=3)
        self.assertEqual((b.returncode,b.stdout,b.stderr),(2,b"",b"engine_not_allowed\n"))

    def rejection(self, raw, code):
        with self.assertRaisesRegex(RejectedRequest, "^"+code+"$"):
            resolve(raw)

if __name__ == "__main__":
    unittest.main()
