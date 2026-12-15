"""CEE-05.6: isolated Stockfish benchmark with fixed synthetic chess positions."""
import argparse
import hashlib
import json
from pathlib import Path

FIXTURES = {
    "opening": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "mate_in_one": "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",
}
INVALID = "8/8/8/8/8/8/8/8 w - - 0 1"
NODES = 5000
HASH_MB = 16

def board_from_fen(fen):
    import chess
    try:
        board = chess.Board(fen)
    except ValueError:
        raise ValueError("invalid_fen") from None
    if not board.is_valid() or board.is_game_over():
        raise ValueError("invalid_fen")
    return board

def fingerprint(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def benchmark(executable, expected_sha256):
    import chess
    import chess.engine
    if chess.__version__ != "1.11.2":
        raise RuntimeError("unexpected_rules_library")
    # Trusted operator path only; this function is not wired to orchestration or user input.
    executable = Path(executable).resolve(strict=True)
    digest = fingerprint(executable)
    if digest != expected_sha256:
        raise ValueError("binary_digest_mismatch")
    try:
        board_from_fen(INVALID)
    except ValueError as exc:
        if str(exc) != "invalid_fen":
            raise
    else:
        raise AssertionError("invalid fixture accepted")
    rows=[]
    with chess.engine.SimpleEngine.popen_uci([str(executable)],timeout=8) as engine:
        identity=dict(engine.id)
        if not identity.get("name","").split()[:2]==["Stockfish","19"]:
            raise RuntimeError("unexpected_engine")
        engine.configure({"Threads":1,"Hash":HASH_MB})
        for fixture, fen in FIXTURES.items():
            board=board_from_fen(fen)
            info=engine.analyse(board,chess.engine.Limit(nodes=NODES),game=object())
            score=info["score"].pov(board.turn)
            moves=info.get("pv",[])
            if not moves:
                raise AssertionError("missing principal variation")
            for move in moves:
                if move not in board.legal_moves:
                    raise AssertionError("illegal principal variation")
                board.push(move)
            if fixture == "mate_in_one":
                if score.mate()!=1 or len(moves)!=1 or not board.is_checkmate():
                    raise AssertionError("mate-in-one reference failed")
            elif score.score() is None:
                raise AssertionError("expected centipawn score")
            rows.append({"fixture":fixture,"fen":fen,"pv_uci":[m.uci() for m in moves],
                         "centipawns":score.score(),"mate_in":score.mate(),
                         "depth":info.get("depth"),"nodes":info.get("nodes"),"legal_pv":True})
    return {"schema_version":1,"engine_uci_id":identity,"binary_sha256":digest,
            "rules_library":chess.__version__,"threads":1,"hash_mb":HASH_MB,
            "requested_nodes_per_position":NODES,"invalid_position_rejected":True,"results":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary",required=True)
    p.add_argument("--binary-sha256",required=True)
    args=p.parse_args()
    print(json.dumps(benchmark(args.binary,args.binary_sha256),indent=2))

if __name__=="__main__":
    main()
