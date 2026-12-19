"""Opt-in native Chess Visual Engine widget for the existing protected MCP."""
import json
import logging
from pathlib import Path
from time import perf_counter
from typing import Annotated, Any, Literal

from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .chess_bridge import MAX_INPUT

RESOURCE = "ui://cve/board-esa-v1.0.1-rc1.html"
MIME = "text/html;profile=mcp-app"
LOG = logging.getLogger("cee.cve.esa")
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
        name="cve_evaluate", title="Actualizar evaluación del tablero",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                    idempotentHint=True, openWorldHint=False),
        meta={"ui":{"visibility":["app"]},"openai/widgetAccessible":True},
        structured_output=True,
    )
    def cve_evaluate(
        request_id: Annotated[str, StringConstraints(pattern=r"^esa-[0-9]{1,10}-[0-9]{1,10}$")],
        fen: Annotated[str, Field(min_length=1, max_length=128)],
        depth: Annotated[int, Field(ge=1,le=20)],
        multipv: Annotated[int,Field(ge=1,le=5)],
    ) -> dict[str, Any]:
        """Read-only board callback, with an explicit position-bound result."""
        began=perf_counter()
        evidence=analyze("fen",fen,depth,multipv,1)
        positions=evidence.get("positions",[])
        # Diagnostics deliberately exclude FEN, PGN, tokens and evaluation values.
        LOG.info("esa %s %s %s",request_id,evidence["status"],
                 json.dumps(dict(depth=depth,multipv=multipv,
                 n_lines=len(positions[0]["lines"]) if positions else 0,
                 duration_ms=round((perf_counter()-began)*1000))))
        return {"kind":"cve_evaluation","version":1,"request_id":request_id,
                "fen":fen,"depth":depth,"multipv":multipv,
                "status":evidence["status"],"engine_evidence":evidence}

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

    pilot_resource = "ui://cve/board-lae-v1.0.0-pilot-sce1.html"
    pilot_html = (Path(__file__).parent / "lae_widget.html").read_text(encoding="utf-8")
    if not (0 < len(pilot_html.encode()) <= 950_000):
        raise ValueError("lae_widget_invalid_size")

    @server.resource(pilot_resource, mime_type=MIME, name="CVE LAE RC3 · SCE 1.0",
                     meta={"ui":{"domain":domain,"prefersBorder":True,
                                 "csp":{"connectDomains":[],"resourceDomains":[]}},
                           "openai/widgetDomain":domain,
                           "openai/widgetDescription":"Opt-in chess widget with responsive SAN navigation, keyboard shortcuts and per-move PGN commentary."})
    def lae_ui() -> str:
        return pilot_html

    # Hosts may cache earlier tool metadata and request the old outputTemplate.
    # Resolve those URIs to the active SCE widget; Git refs/deployments remain immutable.
    for legacy_uri in ("ui://cve/board-lae-v1.0.0-pilot-rc2.html",
                       "ui://cve/board-lae-v1.0.0-pilot-rc3.html"):
        server.resource(legacy_uri, mime_type=MIME, name="CVE LAE · SCE 1.0 compatibility",
                        meta={"ui":{"domain":domain,"prefersBorder":True,
                                    "csp":{"connectDomains":[],"resourceDomains":[]}},
                              "openai/widgetDomain":domain,
                              "openai/widgetDescription":"Current SCE widget at a legacy resource URI."})(lae_ui)

    @server.tool(name="cve_board_lae_pilot", title="Abrir LAE RC3 con SCE",
                 annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                             idempotentHint=True, openWorldHint=False),
                 meta={"ui":{"resourceUri":pilot_resource,"visibility":["model","app"]},
                       "openai/outputTemplate":pilot_resource,"openai/widgetAccessible":True},
                 structured_output=True)
    def cve_board_lae_pilot(
        format: Literal["fen","pgn"],
        position: Annotated[str, Field(min_length=1,max_length=MAX_INPUT)],
        depth: Annotated[int,Field(ge=1,le=14)] = 8,
        multipv: Annotated[int,Field(ge=1,le=5)] = 3,
        mode: Literal["pure","strategic","hybrid"] = "hybrid",
        overlays: Annotated[list[Overlay] | None,Field(max_length=32)] = None,
    ) -> dict[str, Any]:
        """Opt-in LAE/SCE board; ordinary chess uses cve_board. For SCE, supply legal PGN with one {SCE v1: ...} post-move annotation per mainline ply."""
        result = cve_board(format,position,depth,multipv,mode,overlays)
        result["widget_revision"] = "sce-1.0.0-hotfix1"
        return result

