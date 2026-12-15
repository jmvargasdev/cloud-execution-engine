import importlib.util
import json
import unittest

from cee.chess_bridge import InvalidPosition, parse, analyze
FEN="7k/5Q2/6K1/8/8/8/8/8 w - - 0 1"
PGN="1. e4 e5 2. Nf3 Nc6 *"

def data(fmt,text):
    return json.dumps({"format":fmt,"position":text}).encode()

@unittest.skipUnless(importlib.util.find_spec("chess"),"optional pinned rules package")
class BridgeTests(unittest.TestCase):
    def test_pgn_reconstruction(self):
        _,board,ply=parse(data("pgn",PGN))
        self.assertEqual(ply,4)
        self.assertEqual(board.fen(),"r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3")

    def test_fen_preserves_turn_and_state(self):
        _,board,ply=parse(data("fen",FEN))
        self.assertEqual(board.fen(),FEN)
        self.assertIsNone(ply)

    def test_invalid_inputs(self):
        items=[data("fen","8/8/8/8/8/8/8/8 w - - 0 1"),data("pgn","1. e5 *"),
               data("pgn","*"),data("pgn",PGN+"\n\n"+PGN),
               b'{"format":"fen","format":"pgn","position":""}',
               b'{"format":"pgn","position":"*","nodes":100}']
        for raw in items:
            with self.subTest(raw=raw):
                with self.assertRaises(InvalidPosition):
                    parse(raw)

    def test_missing_binary(self):
        with self.assertRaises(OSError):
            analyze(data("pgn",PGN),"/cee-synthetic-not-installed")
