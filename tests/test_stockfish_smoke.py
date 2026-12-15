import importlib.util
import unittest

from cee.stockfish_smoke import FIXTURES, INVALID, board_from_fen

@unittest.skipUnless(importlib.util.find_spec("chess"),"optional pinned chess rules library")
class StockfishFixtureTests(unittest.TestCase):
    def test_fixed_fixtures_legal(self):
        for name, fen in FIXTURES.items():
            with self.subTest(name=name):
                self.assertTrue(board_from_fen(fen).is_valid())

    def test_invalid_boards(self):
        for fen in (INVALID, "not a FEN"):
            with self.subTest(fen=fen):
                with self.assertRaisesRegex(ValueError,"invalid_fen"):
                    board_from_fen(fen)

    def test_mate_reference_independent_of_engine(self):
        board=board_from_fen(FIXTURES["mate_in_one"])
        mates=[]
        for move in list(board.legal_moves):
            board.push(move)
            if board.is_checkmate():
                mates.append(move.uci())
            board.pop()
        self.assertTrue(mates)
