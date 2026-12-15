import importlib.util
import tempfile
import unittest
from pathlib import Path
from cee.ifc_smoke import benchmark, inspect_model, make

@unittest.skipUnless(importlib.util.find_spec("ifcopenshell"),"optional pinned IfcOpenShell")
class IfcTests(unittest.TestCase):
    def test_round_trip_and_negatives(self):
        with tempfile.TemporaryDirectory() as d:
            r=benchmark(Path(d)/"job")
            self.assertEqual(r["positive"]["mesh_footprint_m2"],150)
            self.assertEqual(r["positive"]["schema_diagnostics"],0)
            self.assertEqual(set(r["negative"]),{"wrong_size","wrong_units"})

    def test_regeneration_preserves_semantics(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=[Path(d)/(s+".ifc") for s in ("a","b")]
            make(a);make(b)
            x=inspect_model(a);y=inspect_model(b)
            x.pop("artifact_sha256");y.pop("artifact_sha256")
            self.assertEqual(x,y)
