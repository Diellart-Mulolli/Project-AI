"""Checks for the chess rules.  Run: python3 -m unittest discover tests -v"""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.board import (ASSIGNMENT_FEN, START_FEN, has_legal_move, in_check, legal_moves, line_san,  # noqa: E402
                        parse_fen, perft, play, san, square_index, successors, to_fen, uci, with_side)

KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
ENDGAME = "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1"
PROMOTIONS = "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1"


def by_uci(pos, text):
    return next(m for m in legal_moves(pos) if uci(m) == text)


class BoardTest(unittest.TestCase):
    def test_perft_matches_the_published_counts(self):
        """chessprogramming.org/Perft_Results: castling, en passant, pins, checks, promotions."""
        for fen, counts in ((START_FEN, (20, 400, 8902)), (KIWIPETE, (48, 2039, 97862)),
                            (ENDGAME, (14, 191, 2812, 43238)), (PROMOTIONS, (6, 264, 9467))):
            for depth, count in enumerate(counts, 1):
                self.assertEqual(perft(parse_fen(fen), depth), count, (fen, depth))

    def test_assignment_position(self):
        pos = parse_fen(ASSIGNMENT_FEN)
        for square, piece in {"g2": "K", "f3": "Q", "d4": "P", "f2": "P", "g7": "k", "d5": "q", "f7": "p", "g6": "p"}.items():
            self.assertEqual(pos.board[square_index(square)], piece)
        self.assertEqual(sum(p != "." for p in pos.board), 8)
        self.assertEqual(len(legal_moves(pos)), 8)                      # the queen is pinned
        self.assertEqual(len(legal_moves(with_side(pos, False))), 28)

    def test_fen_round_trip(self):
        for fen in (START_FEN, KIWIPETE, ENDGAME, PROMOTIONS, ASSIGNMENT_FEN,
                    "rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR w KQkq c6 0 2"):
            self.assertEqual(to_fen(parse_fen(fen)), fen)

    def test_bad_fens(self):
        for fen in ("", "8/8/8/8/8/8/8/8 w - - 0 1", "9/8/8/8/8/8/8/Kk6 w - - 0 1", "8/8/8/8/8/8/8/K1k5 x - - 0 1",
                    "P7/8/8/8/8/8/8/K1k5 w - - 0 1", "K7/8/8/8/8/8/8/r1k5 b - - 0 1", "8/8/8/8/8/8/8/K1k5 w - z9 0 1",
                    "4k3/8/8/8/3pK3/8/8/8 b - e3 0 1",                  # en passant would take the king
                    "4k3/8/8/8/3P4/8/8/4K3 w - e3 0 1", "4k3/8/8/3P4/8/8/8/4K3 w - e6 0 1",      # no pawn has jumped
                    "4k3/8/8/8/8/8/8/4K3 w - - -5 0", "4k3/8/8/8/8/8/8/4K3 w - - a b",
                    "4k3/......../8/8/8/8/8/4K3 w - - 0 1", "4k3/pppppppp/p7/8/8/8/8/4K3 w - - 0 1",
                    "4k3/8/8/8/QQQQQQQQ/QQQQQQQQ/8/K7 w - - 0 1"):
            with self.assertRaises(ValueError, msg=fen):
                parse_fen(fen)

    def test_en_passant_castling_and_promotion(self):
        pos = parse_fen("4k3/8/8/3pP3/8/8/8/R3K2R w KQ d6 0 1")
        after = play(pos, by_uci(pos, "e5d6"))
        self.assertEqual(to_fen(after), "4k3/8/3P4/8/8/8/8/R3K2R b KQ - 0 1")
        self.assertEqual(to_fen(play(pos, by_uci(pos, "e1g1"))), "4k3/8/8/3pP3/8/8/8/R4RK1 b - - 1 1")
        self.assertEqual(san(pos, by_uci(pos, "e1c1")), "O-O-O")
        pos = parse_fen("7k/P7/8/8/8/8/8/K7 w - - 0 1")
        self.assertEqual(san(pos, by_uci(pos, "a7a8q")), "a8=Q+")

    def test_random_games(self):
        """Every position of 40 random games is legal, and its FEN describes it completely."""
        rng = random.Random(3)
        for game in range(40):
            pos = parse_fen((START_FEN, KIWIPETE, ENDGAME, PROMOTIONS)[game % 4])
            for _ in range(60):
                kids = successors(pos)
                if not kids:
                    break
                move, pos = rng.choice(kids)
                self.assertEqual((pos.board.count("K"), pos.board.count("k")), (1, 1))
                self.assertEqual(parse_fen(to_fen(pos)), pos)

    def test_notation(self):
        pos = parse_fen("6k1/5ppp/8/8/8/8/8/R3K2R w - - 0 1")
        self.assertEqual(san(pos, by_uci(pos, "a1a8")), "Ra8#")
        self.assertEqual(san(pos, by_uci(pos, "a1d1")), "Rd1")
        pos = parse_fen("7k/8/8/R7/8/8/8/R3K3 w - - 0 1")
        self.assertEqual(san(pos, by_uci(pos, "a1a3")), "R1a3")
        pos = with_side(parse_fen(ASSIGNMENT_FEN), False)
        self.assertEqual(line_san(pos, [by_uci(pos, "d5f3")]), ["Qxf3+"])

    def test_has_legal_move(self):
        stalemate = parse_fen("7k/5Q2/8/8/8/8/8/K7 b - - 0 1")
        mate = parse_fen("R5k1/5ppp/8/8/8/8/8/4K3 b - - 0 1")
        self.assertFalse(has_legal_move(stalemate) or in_check(stalemate.board, False))
        self.assertTrue(not has_legal_move(mate) and in_check(mate.board, False))
        for _, child in successors(parse_fen(KIWIPETE)):
            self.assertEqual(has_legal_move(child), bool(legal_moves(child)))


if __name__ == "__main__":
    unittest.main()
