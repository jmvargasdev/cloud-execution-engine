import importlib.util
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

@unittest.skipUnless(importlib.util.find_spec("openbb_core"),"optional OpenBB Core")
class OpenBBTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from cee import openbb_smoke
        self.m=openbb_smoke
        self.raw=[{"lastupdated":"2025-01-01","sourceid":"2"},[
            {"date":y,"value":i+1,"indicator":{"id":"NY.GDP.MKTP.CD"},"countryiso3code":"DOM"}
            for i,y in enumerate(("2024","2022","2023"))]]

    def source(self):
        return self.raw,datetime(2026,1,1,tzinfo=timezone.utc),12

    async def test_openbb_fetcher_pipeline(self):
        with patch.object(self.m,"download",side_effect=self.source):
            r=await self.m.run()
        self.assertEqual(r["status"],"verified_public_data")
        self.assertEqual([x["observation_year"] for x in r["rows"]],[2022,2023,2024])
        self.assertTrue(all(x["unit"]=="current USD" and x["request_latency_ms"]==12 for x in r["rows"]))

    async def test_source_unavailable(self):
        with patch.object(self.m,"urlopen",side_effect=TimeoutError):
            with self.assertRaisesRegex(self.m.Unavailable,"source_unavailable"):
                await self.m.run()

    async def test_duplicate_null_and_unknown_data_rejected(self):
        import copy
        good=copy.deepcopy(self.raw)
        for field,value in [("date","2022"),("value",None),("value",float("inf")),("countryiso3code","USA")]:
            self.raw=copy.deepcopy(good)
            self.raw[1][0][field]=value
            with self.subTest(field=field,value=value):
                with patch.object(self.m,"download",side_effect=self.source):
                    with self.assertRaisesRegex(self.m.BadSchema,"unexpected_source_schema"):
                        await self.m.run()
