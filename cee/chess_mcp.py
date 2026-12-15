"""Local Streamable HTTP prototype for chess evidence, not a deployed ChatGPT app."""
import hashlib
import io
import json
import logging
import tempfile
import threading
from pathlib import Path
from typing import Annotated, Literal

import chess
import chess.engine
import chess.pgn
from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .chess_bridge import BINARY_SHA, InvalidPosition, MAX_INPUT, parse
from .stockfish_provision import provision

MAX_PROBES=8
MAX_PLIES=200
CALL_LOCK=threading.Lock()
Depth=Annotated[int,Field(ge=1,le=20)]
Multi=Annotated[int,Field(ge=1,le=5)]
Count=Annotated[int,Field(ge=1,le=4)]

def require_int(value, low, high):
    if type(value) is not int or not low<=value<=high:
        raise InvalidPosition("invalid_bounds")

class QuietPGN(chess.pgn.GameBuilder):
    def handle_error(self,error):
        self.game.errors.append(error)

def pgn_frames(text):
    # Validate exactly one standard game through the previously tested bridge.
    parse(json.dumps({"format":"pgn","position":text}).encode())
    game=chess.pgn.read_game(io.StringIO(text),Visitor=QuietPGN)
    board=game.board()
    frames=[]
    for n,m in enumerate(game.mainline_moves(),1):
        if n>MAX_PLIES:
            raise InvalidPosition("invalid_pgn")
        frames.append((n,board.copy(stack=True),m))
        board.push(m)
    return frames

def score_white(score):
    s=score.white()
    return {"cp_white":s.score(),"mate_white":s.mate()}

def verified_line(board,info):
    pv=info.get("pv") or []
    if not pv:
        raise RuntimeError("empty_variation")
    temp=board.copy(stack=False)
    san=[]
    for m in pv:
        if m not in temp.legal_moves:
            raise RuntimeError("illegal_variation")
        san.append(temp.san(m))
        temp.push(m)
    return {"depth_reached":info.get("depth"),"pv_san":san,"pv_uci":[m.uci() for m in pv],
            **score_white(info["score"])}

def lines(engine,board,depth,multipv):
    info=engine.analyse(board,chess.engine.Limit(depth=depth,nodes=30000,time=.65),
                        multipv=min(multipv,board.legal_moves.count()))
    if not info:
        raise RuntimeError("empty_analysis")
    return [verified_line(board,i) for i in info]

def critical(engine,frames,count,depth,multipv):
    n=len(frames)
    indices=sorted({i*(n-1)//max(1,min(MAX_PROBES,n)-1) for i in range(min(MAX_PROBES,n))})
    rated=[]
    for index in indices:
        ply,board,played=frames[index]
        limit=chess.engine.Limit(depth=min(depth,10),nodes=4000,time=.20)
        best=engine.analyse(board,limit)
        chosen=engine.analyse(board,limit,root_moves=[played])
        a=best["score"].pov(board.turn).score(mate_score=10000)
        b=chosen["score"].pov(board.turn).score(mate_score=10000)
        # A screening heuristic; mate score is a ranking sentinel, not centipawns.
        rated.append((max(0,a-b),ply,board,played,best["score"],chosen["score"]))
    chosen=sorted(sorted(rated,key=lambda r:(-r[0],r[1]))[:count],key=lambda r:r[1])
    return {"sampled_positions":len(indices),"total_positions":n,
            "selection":"bounded sample; ranked by estimated difference between top and played move",
            "positions":[{"ply_before_move":ply-1,"fen":b.fen(),"played_san":b.san(m),
                          "probe_best":score_white(s),"probe_played":score_white(t),
                          "lines":lines(engine,b,depth,multipv)}
                         for _,ply,b,m,s,t in chosen]}

def build(binary: Path, *, server: FastMCP | None = None, cve_domain: str | None = None):
    with binary.open("rb") as s:
        binary_hash=hashlib.file_digest(s,"sha256").hexdigest()
    if binary_hash!=BINARY_SHA or chess.__version__!="1.11.2":
        raise RuntimeError("runtime_verification_failed")
    # The default remains loopback-only; alternate transport is explicit.
    app=server if server is not None else FastMCP("CEE Stockfish",host="127.0.0.1",port=8765,
                stateless_http=True,json_response=True)

    @app.tool(meta={"ui":{"visibility":["model","app"]},"openai/widgetAccessible":True} if cve_domain else None)
    def stockfish_analysis(format: Literal["fen","pgn"],position: str,depth: Depth=12,
                           multipv: Multi=3,critical_positions: Count=3) -> dict:
        """Compute verified candidates for one FEN or report bounded critical moments of one PGN."""
        try:
            require_int(depth,1,20)
            require_int(multipv,1,5)
            require_int(critical_positions,1,4)
            if not isinstance(position,str) or len(position)>MAX_INPUT:
                raise InvalidPosition("invalid_request")
            parsed=json.dumps({"format":format,"position":position}).encode()
            _,board,plies=parse(parsed)
            frames=pgn_frames(position) if format=="pgn" else None
        except (InvalidPosition,ValueError,RecursionError,UnicodeError):
            return {"schema_version":2,"status":"invalid_input","positions":[]}
        if format=="fen" and board.is_game_over():
            return {"schema_version":2,"status":"terminal","outcome":board.result(),"positions":[]}
        if not CALL_LOCK.acquire(blocking=False):
            return {"schema_version":2,"status":"busy","positions":[]}
        try:
            with chess.engine.SimpleEngine.popen_uci([str(binary)],timeout=4) as e:
                if e.id.get("name","").split()[:2]!=["Stockfish","19"]:
                    raise RuntimeError("engine_identity")
                e.configure({"Threads":1,"Hash":16})
                result={"positions":[{"fen":board.fen(),"lines":lines(e,board,depth,multipv)}]} if frames is None else critical(e,frames,critical_positions,depth,multipv)
            return {"schema_version":2,"status":"verified_engine","engine":"Stockfish 19",
                    "perspective":"white","binary_sha256":BINARY_SHA,"depth_requested_cap":depth,
                    "multipv_requested_cap":multipv,"plies_read":plies,**result}
        except (OSError,RuntimeError,ValueError,KeyError,TimeoutError):
            return {"schema_version":2,"status":"engine_unavailable","positions":[]}
        finally:
            CALL_LOCK.release()
    if cve_domain:
        from .cve_mcp import register_cve
        register_cve(app, stockfish_analysis, cve_domain)
    return app

def main():
    # Request data is never logged, sent upstream or needed for provisioning.
    logging.getLogger("chess").setLevel(logging.CRITICAL)
    with tempfile.TemporaryDirectory(prefix="cee-stockfish-") as d:
        binary=provision(Path(d))
        print("CEE Stockfish runtime verified",flush=True)
        build(binary).run(transport="streamable-http")

if __name__=="__main__":
    main()
