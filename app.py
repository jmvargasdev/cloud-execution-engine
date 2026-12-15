"""Vercel FastAPI pilot. The MCP route stays locked until fully configured."""
from contextlib import asynccontextmanager
from functools import lru_cache
import hashlib
import os
from pathlib import Path

import chess.engine
from fastapi import FastAPI
from starlette.responses import JSONResponse

from cee.chess_mcp import BINARY_SHA
from cee.chess_mcp_oauth import OAuthConfig, app_for

BINARY = Path(__file__).resolve().parent / "_engine" / "stockfish"
KEYS = ("RESOURCE", "ISSUER", "JWKS", "CLIENT_ID", "OWNER_SUBJECT")


@lru_cache(maxsize=1)
def verify_engine():
    """Prove this host can execute the exact bundled engine once per instance."""
    with BINARY.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != BINARY_SHA:
            raise RuntimeError("engine_verification_failed")
    with chess.engine.SimpleEngine.popen_uci([str(BINARY)], timeout=4) as engine:
        if engine.id.get("name", "").split()[:2] != ["Stockfish", "19"]:
            raise RuntimeError("engine_identity_unexpected")
    return True


def make_app():
    cfg = [os.environ.get("CEE_OAUTH_" + key) for key in KEYS]
    inner = (app_for(BINARY, OAuthConfig(*cfg), cve_enabled=True)
             if all(cfg) and os.environ.get("CEE_CVE_UI") == "1"
             else app_for(BINARY, OAuthConfig(*cfg)) if all(cfg) else None)

    @asynccontextmanager
    async def lifespan(_):
        if inner is None:
            yield
        else:
            async with inner.router.lifespan_context(inner):
                yield

    application = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @application.get("/health")
    def health():
        try:
            verify_engine()
        except (OSError, RuntimeError, TimeoutError):
            return JSONResponse({"status": "engine_unavailable"}, status_code=503,
                                headers={"Cache-Control": "no-store"})
        return JSONResponse({"status": "engine_verified", "mcp_locked": inner is None},
                            headers={"Cache-Control": "no-store"})

    if inner is not None:
        application.mount("/", inner)
    else:
        @application.api_route("/mcp", methods=["GET", "POST", "DELETE"])
        async def closed():
            return JSONResponse({"status": "configuration_required"}, status_code=503,
                                headers={"Cache-Control": "no-store"})

    return application


app = make_app()
