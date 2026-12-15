"""Opt-in native Chess Visual Engine widget for the existing protected MCP."""
from pathlib import Path
from typing import Annotated, Any, Literal

from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .chess_bridge import MAX_INPUT

RESOURCE = "ui://cve/board-v0.2.html"
MIME = "text/html;profile=mcp-app"
Square = Annotated[str, StringConstraints(pattern=r"^[a-h][1-8]$")]

class Overlay(BaseModel):
    """Strategic interpretation only; motor arrows are derived from verified PVs."""
    model_config = ConfigDict(extra="forbid", strict=True)
    ply: Annotated[int, Field(ge=0, le=200)]
    source: Literal["mcep", "csr"]
    origin: Square | None = None
    target: Square
    label: Annotated[str, Field(min_length=1, max_length=160)]

def register_cve(server, analyze, domain: str):
    html = (Path(__file__).parent / "cve_widget.html").read_text(encoding="utf-8")
    if not (0 < len(html.encode()) <= 720_000):
        raise ValueError("cve_widget_invalid_size")

    @server.resource(RESOURCE, mime_type=MIME, name="Chess Visual Engine",
                     meta={"ui":{"domain":domain,"prefersBorder":True,
                                 "csp":{"connectDomains":[],"resourceDomains":[]}},
                           "openai/widgetDomain":domain,
                           "openai/widgetDescription":"Interactive local Cburnett board for the user's selected chess evidence."})
    def board_ui() -> str:
        return html

    @server.tool(
        name="cve_board",
        title="Mostrar tablero interactivo Cburnett",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False),
        meta={"ui":{"resourceUri":RESOURCE,"visibility":["model","app"]},
              "openai/outputTemplate":RESOURCE,
              "openai/widgetAccessible":True,
              "openai/toolInvocation/invoking":"Verificando la posición con Stockfish",
              "openai/toolInvocation/invoked":"Tablero y variantes listos"},
        structured_output=True,
    )
    def cve_board(
        format: Literal["fen","pgn"],
        position: Annotated[str, Field(min_length=1,max_length=MAX_INPUT)],
        depth: Annotated[int,Field(ge=1,le=20)] = 10,
        multipv: Annotated[int,Field(ge=1,le=5)] = 3,
        mode: Literal["pure","strategic","hybrid"] = "hybrid",
        overlays: Annotated[list[Overlay] | None,Field(max_length=32)] = None,
    ) -> dict[str, Any]:
        """Open an interactive board for FEN or full PGN navigation. Initial Stockfish evidence is a bounded sample, not a score for every move."""
        data = analyze(format,position,depth,multipv,4)
        if data["status"] in {"invalid_input","engine_unavailable","busy"}:
            return {"kind":"cve_board","status":data["status"],
                    "engine_evidence":data, "mode":mode}
        return {"kind":"cve_board","status":"ready","format":format,"position":position,
                "depth":depth,"multipv":multipv,"mode":mode,"engine_evidence":data,
                "overlays":[] if mode=="pure" else [item.model_dump() for item in (overlays or [])]}
