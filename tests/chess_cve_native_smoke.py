"""Opt-in cloud rehearsal: authenticated MCP wire, exact UI metadata, Stockfish 19."""
import json
import sys
import time
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.testclient import TestClient

from cee.chess_mcp_oauth import SCOPE, app_for
from cee.cve_mcp import RESOURCE, MIME
from chess_mcp_oauth_smoke import CONF, FEN, PGN, RESOURCE as AUD, ISSUER

def main():
    signer=rsa.generate_private_key(public_exponent=65537,key_size=2048)

    class Keys:
        async def get(self,kid):
            return signer.public_key() if kid=="cve-key" else None

    now=int(time.time())
    def token(**overrides):
        claims=dict(iss=ISSUER,aud=AUD,sub=CONF.owner_subject,client_id=CONF.client_id,
                    iat=now-1,exp=now+90,jti="synthetic-cve",scope=SCOPE)
        claims.update(overrides)
        return jwt.encode(claims,signer,algorithm="RS256",headers={"typ":"at+jwt","kid":"cve-key"})

    with TestClient(app_for(Path(sys.argv[1]),CONF,Keys(),cve_enabled=True),
                    base_url="https://chess.example.test") as client:
        def invoke(method, params, bearer):
            headers={"Accept":"application/json, text/event-stream","MCP-Protocol-Version":"2025-11-25"}
            if bearer:
                headers["Authorization"]="Bearer "+bearer
            return client.post("/mcp",json={"jsonrpc":"2.0","id":11,"method":method,"params":params},headers=headers)

        denied=0
        params={"name":"cve_board","arguments":{"format":"fen","position":FEN}}
        for bearer,status in ((None,401),(token(sub="not-owner"),401),(token(scope=""),403)):
            for method, payload in (("tools/list",{}),("resources/read",{"uri":RESOURCE}),("tools/call",params)):
                r=invoke(method,payload,bearer)
                assert r.status_code==status,(method,r.status_code)
                denied+=1

        access=token()
        def result(method,params):
            r=invoke(method,params,access)
            assert r.status_code==200,(method,r.status_code)
            data=r.json()["result"]
            assert not data.get("isError"),str(data)[:400]
            return data

        tools={x["name"]:x for x in result("tools/list",{})["tools"]}
        assert {"cve_board","stockfish_analysis","cve_evaluate"}==set(tools)
        assert tools["cve_board"]["_meta"]["ui"]["resourceUri"]==RESOURCE
        assert tools["stockfish_analysis"]["_meta"]["openai/widgetAccessible"]
        asset=result("resources/read",{"uri":RESOURCE})["contents"][0]
        assert asset["mimeType"]==MIME and asset["_meta"]["ui"]["domain"]=="https://chess.example.test"
        assert asset["_meta"]["ui"]["csp"]["connectDomains"]==[]
        assert "Chess Visual Engine" in asset["text"] and len(asset["text"])>300_000

        def board(fmt,position,**options):
            return result("tools/call",{"name":"cve_board","arguments":
                          dict(format=fmt,position=position,depth=8,multipv=2,**options)})["structuredContent"]
        data=board("pgn",PGN,overlays=[dict(ply=6,source="mcep",origin="a6",target="b5",label="a6 ataca b5")])
        assert data["status"]=="ready" and data["position"]==PGN and data["overlays"][0]["source"]=="mcep"
        ev=data["engine_evidence"]
        assert ev["plies_read"]==10 and len(ev["positions"])==4 and ev["engine"]=="Stockfish 19"
        assert all(0<len(x["lines"])<=2 for x in ev["positions"])
        p=ev["positions"][0]
        import chess
        b=chess.Board(p["fen"]); b.push_uci(p["lines"][0]["pv_uci"][0]); alternative=b.fen()
        rerun_payload=result("tools/call",{"name":"stockfish_analysis","arguments":
                     dict(format="fen",position=alternative,depth=7,multipv=2)})
        rerun=rerun_payload.get("structuredContent") or json.loads(rerun_payload["content"][0]["text"])
        assert rerun["status"]=="verified_engine" and rerun["positions"][0]["fen"]==alternative
        assert tools["cve_evaluate"]["_meta"]["ui"]["visibility"]==["app"]
        args=dict(request_id="esa-1-1",fen=alternative,depth=7,multipv=2)
        for bearer,status in ((None,401),(token(sub="not-owner"),401),(token(scope=""),403)):
            r=invoke("tools/call",{"name":"cve_evaluate","arguments":args},bearer)
            assert r.status_code==status
            denied+=1
        response=result("tools/call",{"name":"cve_evaluate","arguments":args})
        wrapped=response["structuredContent"]
        assert all(wrapped[k]==v for k,v in args.items())
        assert wrapped["kind"]=="cve_evaluation" and wrapped["version"]==1
        assert wrapped["engine_evidence"]["positions"][0]["fen"]==alternative
        assert wrapped["engine_evidence"]["perspective"]=="white"
        if len(sys.argv)>2:
            Path(sys.argv[2]).write_text(json.dumps(wrapped),encoding="utf-8")


        pure=board("fen",FEN,mode="pure",overlays=[dict(ply=0,source="csr",target="g7",label="Ejemplo")])
        assert not pure["overlays"] and pure["engine_evidence"]["positions"][0]["lines"][0]["pv_san"]==["Qg7#"]
        print(json.dumps({"negative_requests":denied,"authorized_tools":list(tools),"ui_mime":asset["mimeType"],
                          "ui_bytes":len(asset["text"].encode()),"fen_mate":"Qg7#","pgn_plies":10,
                          "pgn_critical":4,"verified_branch":alternative,"chatgpt_host_test":False}))

if __name__=="__main__":
    main()
