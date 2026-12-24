"""Checks for the data behind the efficiency graphs.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.board import ASSIGNMENT_FEN, parse_fen, perft, with_side           # noqa: E402
from search.efficiency import best_case, branching_factor, profile           # noqa: E402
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
