"""Separate-process smoke client. No ChatGPT session is represented by this test."""
import asyncio
import json
import httpx

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

async def main():
    async with httpx.AsyncClient(trust_env=False,timeout=15) as http, streamable_http_client("http://127.0.0.1:8765/mcp",http_client=http) as streams:
        async with ClientSession(streams[0],streams[1]) as client:
            init=await client.initialize()
            catalog=await client.list_tools()
            assert [t.name for t in catalog.tools]==["stockfish_analysis"]
            async def call(**args):
                result=await client.call_tool("stockfish_analysis",args)
                assert not result.isError
                return result.structuredContent or json.loads(result.content[0].text)
            win=await call(format="fen",position="7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",depth=6,multipv=2)
            assert win["status"]=="verified_engine" and win["engine"]=="Stockfish 19"
            assert len(win["positions"][0]["lines"])==2
            assert win["positions"][0]["lines"][0]["pv_san"]==["Qg7#"]
            assert win["depth_requested_cap"]==6
            game=await call(format="pgn",position="1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 *",
                            depth=8,multipv=3,critical_positions=3)
            assert game["status"]=="verified_engine" and game["plies_read"]==10
            assert game["sampled_positions"]==8 and len(game["positions"])==3
            assert all(len(p["lines"])==3 for p in game["positions"])
            bad=await call(format="fen",position="8/8/8/8/8/8/8/8 w - - 0 1",depth=6)
            assert bad["status"]=="invalid_input" and not bad["positions"]
            invalid=await client.call_tool("stockfish_analysis",{"format":"fen","position":"", "depth":21})
            assert invalid.isError
            print(json.dumps({"protocol":init.protocolVersion,"tools":[t.name for t in catalog.tools],
                "fen":win,"pgn":game,"invalid_fen":bad,"depth_above_limit_rejected":True},indent=2))

if __name__=="__main__":
    asyncio.run(main())
