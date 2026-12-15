"""CEE-05.7: a single public World Bank dataset through OpenBB Core Fetcher."""
import asyncio
import json
import math
import sys
import time
from datetime import date, datetime, timezone
from importlib.metadata import version
from typing import Literal
from urllib.error import URLError
from urllib.request import Request, urlopen

from openbb_core.provider.abstract.data import Data
from openbb_core.provider.abstract.fetcher import Fetcher
from openbb_core.provider.abstract.query_params import QueryParams

CORE_VERSION = "2.0.0"
URL = ("https://api.worldbank.org/v2/country/DOM/indicator/NY.GDP.MKTP.CD"
       "?date=2022%3A2024&format=json&per_page=3")
LIMIT = 65536
YEARS = {"2022", "2023", "2024"}

class Unavailable(RuntimeError):
    pass

class BadSchema(ValueError):
    pass

class GDPQuery(QueryParams):
    indicator: Literal["NY.GDP.MKTP.CD"] = "NY.GDP.MKTP.CD"
    country: Literal["DOM"] = "DOM"

class GDPRow(Data):
    observation_year: int
    value: float
    unit: Literal["current USD"] = "current USD"
    indicator: Literal["NY.GDP.MKTP.CD"] = "NY.GDP.MKTP.CD"
    country: Literal["DOM"] = "DOM"
    source_url: str
    source_last_updated: date
    fetched_at_utc: datetime
    request_latency_ms: int

def download():
    started = time.monotonic_ns()
    try:
        request = Request(URL, headers={"Accept":"application/json","User-Agent":"CEE-public-WDI-smoke/1"})
        with urlopen(request, timeout=12) as response:
            if response.geturl() != URL or response.status != 200:
                raise Unavailable("source_unavailable")
            raw = response.read(LIMIT+1)
    except (OSError, URLError):
        raise Unavailable("source_unavailable") from None
    if len(raw) > LIMIT:
        raise BadSchema("unexpected_source_schema")
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        raise BadSchema("unexpected_source_schema") from None
    return payload, datetime.now(timezone.utc), (time.monotonic_ns()-started)//1_000_000

class WorldBankGDPFetcher(Fetcher[GDPQuery, list[GDPRow]]):
    require_credentials = False

    @staticmethod
    def transform_query(params):
        if type(params) is not dict or set(params)-{"indicator","country"}:
            raise BadSchema("unsupported_fixture")
        return GDPQuery(**params)

    @staticmethod
    def extract_data(query,credentials):
        if credentials is not None:
            raise BadSchema("credentials_not_supported")
        return download()

    @staticmethod
    def transform_data(query,data,**kwargs):
        payload, fetched, latency = data
        try:
            if type(payload) is not list or len(payload)!=2:
                raise ValueError
            meta,rows=payload
            updated=date.fromisoformat(meta["lastupdated"])
            if meta["sourceid"]!="2" or type(rows) is not list or len(rows)!=3:
                raise ValueError
            found=set()
            out=[]
            for x in rows:
                year=x["date"]
                value=x["value"]
                if (x["indicator"]["id"]!=query.indicator or x["countryiso3code"]!=query.country
                    or year not in YEARS or year in found or type(value) not in (int,float)
                    or not math.isfinite(value) or value<0):
                    raise ValueError
                found.add(year)
                out.append(GDPRow(observation_year=int(year),value=value,
                        source_url=URL,source_last_updated=updated,
                        fetched_at_utc=fetched,request_latency_ms=latency))
        except (ValueError, KeyError, TypeError, OverflowError):
            raise BadSchema("unexpected_source_schema") from None
        return sorted(out,key=lambda x:x.observation_year)

async def run():
    if version("openbb-core")!=CORE_VERSION:
        raise BadSchema("unsupported_openbb_version")
    rows=await WorldBankGDPFetcher.fetch_data({},credentials=None)
    return {"schema_version":1,"status":"verified_public_data","openbb_core":CORE_VERSION,
            "provider":"World Bank WDI","rows":[r.model_dump(mode="json") for r in rows]}

def main():
    try:
        out=asyncio.run(run())
    except Unavailable:
        print('{"schema_version":1,"status":"source_unavailable","rows":[]}')
        return 2
    except BadSchema:
        print('{"schema_version":1,"status":"schema_rejected","rows":[]}')
        return 3
    print(json.dumps(out,indent=2))
    return 0

if __name__=="__main__":
    sys.exit(main())
