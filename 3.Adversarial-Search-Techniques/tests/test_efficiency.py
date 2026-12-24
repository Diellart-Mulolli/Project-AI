"""Checks for the data behind the efficiency graphs.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.board import ASSIGNMENT_FEN, parse_fen, perft, with_side           # noqa: E402
from search.efficiency import best_case, branching_factor, full_tree, predict_minimax, profile    # noqa: E402
from search.minimax import search                                            # noqa: E402

SIDES = [with_side(parse_fen(ASSIGNMENT_FEN), white) for white in (True, False)]
VARIANTS = (("minimax", False), ("alphabeta", False), ("alphabeta", True))


class EfficiencyTest(unittest.TestCase):
    def test_watching_changes_nothing(self):
        for pos in SIDES:
            for algorithm, ordered in VARIANTS:
                plain, (seen, watch) = search(pos, 3, algorithm, ordered), profile(pos, 3, algorithm, ordered)
                self.assertEqual(plain[:-1], seen[:-1])                       # all but the time
                self.assertEqual(sum(watch.levels), plain.nodes)

    def test_minimax_levels_are_the_whole_tree(self):
        for pos in SIDES:
            self.assertEqual(profile(pos, 3, "minimax")[1].levels, [perft(pos, k) for k in range(4)])

    def test_progress(self):
        for pos in SIDES:
            for algorithm, ordered in VARIANTS:
                result, watch = profile(pos, 3, algorithm, ordered)
                nodes, settled, scores = zip(*watch.progress)
                self.assertEqual((nodes[-1], scores[-1]), (result.nodes, result.score))
                self.assertEqual(list(settled), list(range(1, perft(pos, 1) + 1)))
                self.assertEqual(list(nodes), sorted(nodes))
                self.assertEqual(list(scores), sorted(scores, reverse=not pos.white))     # MAX only improves upwards

    def test_predicted_minimax_is_the_real_one(self):
        castling = parse_fen("r3k2r/8/8/3pP3/8/8/8/R3K2R w KQkq d6 0 1")
        mates = parse_fen("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
        for pos, depth in ((SIDES[0], 3), (SIDES[1], 3), (castling, 2), (mates, 3)):
            real, seen = profile(pos, depth, "minimax")
            guess, watch = predict_minimax(pos, depth, *profile(pos, depth, "alphabeta"), 1e-5)
            self.assertEqual(guess[:-1], real[:-1])                           # all but the time
            self.assertEqual((watch.levels, watch.progress), (seen.levels, seen.progress))

    def test_full_tree_of_a_finished_game(self):
        self.assertEqual(full_tree(parse_fen("R5k1/5ppp/8/8/8/8/8/6K1 b - - 0 1"), 3), ([1], 1, []))

    def test_finished_game(self):
        _, watch = profile(parse_fen("R5k1/5ppp/8/8/8/8/8/6K1 b - - 0 1"), 3, "alphabeta")
        self.assertEqual((watch.levels, watch.progress), ([1], []))

    def test_branching_factor(self):
        self.assertAlmostEqual(branching_factor(53, 5), 1.92, places=2)       # AIMA's example: 52 nodes and the root
        self.assertAlmostEqual(branching_factor(1 + 8 + 64 + 512, 3), 8)
        self.assertEqual((branching_factor(4, 3), branching_factor(1, 3)), (1.0, 0.0))

    def test_best_case(self):
        self.assertEqual([best_case(3, d) for d in (0, 1, 2)], [1, 4, 9])     # plies of 1, 3 and 3 + 3 - 1 nodes


if __name__ == "__main__":
    unittest.main()
