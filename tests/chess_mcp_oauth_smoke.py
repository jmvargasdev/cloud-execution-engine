"""Opt-in: HTTP integration with synthetic JWTs and the pinned Stockfish binary."""
import json
from pathlib import Path
import sys
import time

from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from starlette.testclient import TestClient

from cee.chess_mcp_oauth import OAuthConfig, SCOPE, app_for

RESOURCE = "https://chess.example.test/mcp"
ISSUER = "https://login.example.test/"
FEN = "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1"
PGN = "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 *"
CONF = OAuthConfig(RESOURCE, ISSUER, ISSUER + "keys", "synthetic-client", "synthetic-owner")


def main(binary):
    signer = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    alternate = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class Keys:
        async def get(self, kid):
            return signer.public_key() if kid == "known" else None

    def make(*, claims=None, key=signer, hdr=None):
        now = int(time.time())
        payload = dict(iss=ISSUER, aud=RESOURCE, sub=CONF.owner_subject,
                       client_id=CONF.client_id, iat=now-1, exp=now+60,
                       jti="synthetic", scope=SCOPE)
        payload.update(claims or {})
        return jwt.encode(payload, key, algorithm="RS256", headers=hdr or {"typ": "at+jwt", "kid": "known"})

    with TestClient(app_for(binary, CONF, Keys()), base_url="https://chess.example.test") as client:
        def req(method, params=None, token=None, host=None):
            headers = {"Accept": "application/json, text/event-stream",
                       "MCP-Protocol-Version": "2025-11-25"}
            if token:
                headers["Authorization"] = "Bearer " + token
            if host:
                headers["Host"] = host
            return client.post("/mcp", json=dict(jsonrpc="2.0", id=1, method=method,
                               params=params or {}), headers=headers)

        result = req("tools/list")
        assert result.status_code == 401 and "resource_metadata" in result.headers["www-authenticate"]
        metadata = client.get("/.well-known/oauth-protected-resource/mcp").json()
        assert metadata["resource"] == RESOURCE and ISSUER in metadata["authorization_servers"]
        assert metadata["scopes_supported"] == [SCOPE]
        negs = {
            "no_token": (None, 401),
            "wrong_issuer": (make(claims={"iss": "https://wrong.example.test/"}), 401),
            "wrong_audience": (make(claims={"aud": "https://wrong.example.test/mcp"}), 401),
            "wrong_subject": (make(claims={"sub": "other-user"}), 401),
            "wrong_client": (make(claims={"client_id": "other-app"}), 401),
            "bad_signature": (make(key=alternate), 401),
            "expired": (make(claims={"exp": int(time.time())-30}), 401),
            "missing_scope": (make(claims={"scope": ""}), 403),
            "id_token_profile": (make(hdr={"typ": "JWT", "kid": "known"}), 401),
            "unknown_key": (make(hdr={"typ": "at+jwt", "kid": "unknown"}), 401),
        }
        for label, (tok, expected) in negs.items():
            for method, params in (("tools/list", {}), ("tools/call", {"name":"stockfish_analysis",
                                  "arguments":{"format":"fen","position":FEN}})):
                r = req(method, params, tok)
                assert r.status_code == expected, (label, method, r.status_code, r.text)
        token = make()
        assert req("tools/list", token=token, host="wrong.example.test").status_code == 421
        tools = req("tools/list", token=token)
        assert tools.status_code == 200 and tools.json()["result"]["tools"][0]["name"] == "stockfish_analysis"

        def analyze(fmt, value, depth, multipv):
            response = req("tools/call", dict(name="stockfish_analysis",
                           arguments=dict(format=fmt, position=value, depth=depth, multipv=multipv)), token)
            body = response.json()["result"]
            assert not body.get("isError"), body
            data = body.get("structuredContent") or json.loads(body["content"][0]["text"])
            assert response.status_code == 200 and not body.get("isError")
            assert data["status"] == "verified_engine"
            return data

        result = analyze("fen", FEN, 6, 2)
        assert result["positions"][0]["lines"][0]["pv_san"] == ["Qg7#"]
        assert len(result["positions"][0]["lines"]) == 2
        pgn = analyze("pgn", PGN, 10, 3)
        assert pgn["plies_read"] == 10 and len(pgn["positions"]) == 3
        assert all(len(p["lines"]) == 3 for p in pgn["positions"])
        print(json.dumps({"denied_requests": 2*len(negs)+1, "metadata": "verified",
                          "engine": result["engine"], "mate": "Qg7#", "pgn_positions": 3}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
