"""Start the PR #9 adapter with a build-staged binary; loopback only."""
import argparse
import logging
from pathlib import Path

from starlette.requests import Request
from starlette.responses import JSONResponse

from cee.chess_mcp import build


def app_for(binary: Path):
    app = build(binary)

    @app.custom_route("/health", methods=["GET"])
    async def health(_: Request):
        return JSONResponse({"status": "ready", "service": "cee-stockfish"})

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="Pinned binary staged at build time")
    args = parser.parse_args()
    logging.getLogger("chess").setLevel(logging.CRITICAL)
    app_for(args.binary).run(transport="streamable-http")


if __name__ == "__main__":
    main()
