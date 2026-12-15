"""CEE-06 chess interoperability, cloud-only CLI, no external data transmission."""
import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

BINARY_SHA = "0f83d24cc46d2c66c60f16001af5444873bc112b7d028594513426894c12da19"
MAX_INPUT = 32768
NODES = 10000

class InvalidPosition(ValueError):
    pass

def unique(pairs):
    d={}
    for key,val in pairs:
        if key in d:
            raise InvalidPosition("invalid_request")
        d[key]=val
    return d

def parse(raw):
    import chess
    import chess.pgn
    if type(raw) is not bytes or not 1<=len(raw)<=MAX_INPUT:
        raise InvalidPosition("invalid_request")
    try:
        data=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    except (ValueError,RecursionError):
        raise InvalidPosition("invalid_request") from None
    if type(data) is not dict or set(data)!={"format","position"} or type(data["position"]) is not str:
        raise InvalidPosition("invalid_request")
    text=data["position"]
    if data["format"]=="fen":
        try:
            board=chess.Board(text)
        except ValueError:
            raise InvalidPosition("invalid_fen") from None
        ply=None
    elif data["format"]=="pgn":
        class QuietGame(chess.pgn.GameBuilder):
            def handle_error(self,error):
                self.game.errors.append(error)
        source=io.StringIO(text)
        game=chess.pgn.read_game(source,Visitor=QuietGame)
        if game is None or game.errors or chess.pgn.read_game(source,Visitor=QuietGame) is not None:
            raise InvalidPosition("invalid_pgn")
        board=game.board()
        if type(board) is not chess.Board or board.chess960 or not board.is_valid():
            raise InvalidPosition("unsupported_position")
        ply=0
        for m in game.mainline_moves():
            ply+=1
            if ply>200 or m not in board.legal_moves:
                raise InvalidPosition("invalid_pgn")
            board.push(m)
        if ply==0:
            raise InvalidPosition("empty_pgn")
    else:
        raise InvalidPosition("invalid_format")
    if not board.is_valid():
        raise InvalidPosition("invalid_position")
    return data["format"],board,ply

def analyze(raw,binary):
    import chess
    import chess.engine
    if chess.__version__!="1.11.2":
        raise RuntimeError("rules_version")
    fmt,board,ply=parse(raw)
    result={"schema_version":1,"input_format":fmt,"analyzed_fen":board.fen(),
            "plies_read":ply,"score_perspective":"white","lines":[]}
    if board.is_game_over():
        result.update(status="terminal",outcome=board.result())
        return result
    path=Path(binary).resolve(strict=True)
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=BINARY_SHA:
            raise RuntimeError("engine_digest")
    with chess.engine.SimpleEngine.popen_uci([str(path)],timeout=8) as e:
        if e.id.get("name","").split()[:2]!=["Stockfish","19"]:
            raise RuntimeError("engine_identity")
        e.configure({"Threads":1,"Hash":16})
        items=e.analyse(board,chess.engine.Limit(nodes=NODES),multipv=min(3,board.legal_moves.count()))
        roots=set()
        for rank,info in enumerate(items,1):
            temp=board.copy(stack=False)
            cp=info["score"].white()
            pv=info.get("pv")
            if not pv or pv[0] in roots:
                raise RuntimeError("invalid_variation")
            roots.add(pv[0])
            san=[]
            for move in pv:
                if move not in temp.legal_moves:
                    raise RuntimeError("illegal_variation")
                san.append(temp.san(move))
                temp.push(move)
            result["lines"].append({"rank":rank,"depth":info["depth"],"cp_white":cp.score(),
                                    "mate_white":cp.mate(),"pv_uci":[m.uci() for m in pv],"pv_san":san})
        if not result["lines"]:
            raise RuntimeError("empty_result")
        result.update(status="verified_engine",engine=e.id["name"],binary_sha256=BINARY_SHA,
                      nodes_limit=NODES,rules_version=chess.__version__)
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--binary",required=True)
    args=ap.parse_args()
    raw=sys.stdin.buffer.read(MAX_INPUT+1)
    try:
        result=analyze(raw,args.binary)
    except InvalidPosition as exc:
        print(json.dumps({"schema_version":1,"status":"invalid_input","reason":str(exc),"lines":[]}))
        return 2
    except (OSError,RuntimeError,ValueError,ImportError,TimeoutError,AttributeError,IndexError,KeyError):
        print('{"schema_version":1,"status":"engine_unavailable","lines":[]}')
        return 3
    print(json.dumps(result,ensure_ascii=False))
    return 0

if __name__=="__main__":
    sys.exit(main())
