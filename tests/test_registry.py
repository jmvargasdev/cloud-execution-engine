import copy
import json
import tempfile
import unittest
from pathlib import Path

from cee.registry import CATALOG, MAX_BYTES, load_registry, validate

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_registry()

    def test_canonical_catalog(self):
        self.assertEqual(self.catalog["engines"][0]["status"], "benchmark_only")
        root = CATALOG.parent.parent
        dep = (root / "requirements.txt").read_text(encoding="utf-8")
        self.assertIn("vtracer==0.6.15", dep.splitlines())
        self.assertTrue((root / "benchmark.py").is_file())

    def test_duplicate_id(self):
        self.catalog["engines"].append(copy.deepcopy(self.catalog["engines"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate(self.catalog)

    def test_bad_definition_fields(self):
        for key, bad in [
            ("id","unknown"), ("version","0.6.16"), ("license","proprietary"),
            ("license_url","https://example.com"), ("source_url","https://example.com"),
            ("dependencies_file","other.txt"), ("command",["python","other.py"]),
            ("status","production"), ("fixtures",[]), ("limits",{"timeout_seconds":15})
        ]:
            with self.subTest(key=key):
                obj = copy.deepcopy(self.catalog)
                obj["engines"][0][key] = bad
                with self.assertRaises(ValueError):
                    validate(obj)

    def test_limits(self):
        for key, bad in [("timeout_seconds",601),("timeout_seconds",True),
                         ("max_active_jobs",2),("artifact_retention_days",4),("timeout_seconds",0)]:
            with self.subTest(key=key,bad=bad):
                obj = copy.deepcopy(self.catalog)
                obj["engines"][0]["limits"][key] = bad
                with self.assertRaises(ValueError):
                    validate(obj)

    def test_schema(self):
        for obj in [[],{},dict(self.catalog,schema_version=True),dict(self.catalog,registry_version="latest"),
                    dict(self.catalog,engines=[]),dict(self.catalog,mystery=True)]:
            with self.subTest(obj=obj):
                with self.assertRaises(ValueError):
                    validate(obj)

    def test_json_on_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            for data in [b"{",b'{"schema_version":1,"schema_version":2}',b" "* (MAX_BYTES+1)]:
                with self.subTest(length=len(data)):
                    path.write_bytes(data)
                    with self.assertRaises(ValueError):
                        load_registry(path)
            path.write_text(json.dumps(self.catalog),encoding="utf-8")
            self.assertEqual(load_registry(path),self.catalog)

if __name__ == "__main__":
    unittest.main()
