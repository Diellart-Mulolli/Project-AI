"""Checks for Killer Sudoku.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from problems.killer_sudoku import killer_sudoku as ks         # noqa: E402


def load():
    with open(ks.PUZZLES, encoding="utf-8") as fh:
        return ks.KillerSudoku.read_all(fh.read())


class KillerSudokuTest(unittest.TestCase):
    def test_every_stored_puzzle_has_exactly_one_solution(self):
        puzzles = load()
        self.assertGreaterEqual(len(puzzles), 3)
        for p in puzzles:
            r = p.solve("mac", limit=2)
            self.assertEqual(len(r.solutions), 1, p.title)
            self.assertTrue(p.is_solution(r.solution))

    def test_every_method_solves_the_easy_puzzle(self):
        easy = load()[0]
        for method in ks.METHODS:
            r = easy.solve(method, budget=200_000)
            self.assertTrue(easy.is_solution(r.solution), method)

    def test_single_cages_are_placed_first(self):
        easy = load()[0]
        singles = easy.singles
        self.assertTrue(singles)
        r = easy.solve("bt", budget=200_000)
        for cell, digit in singles.items():
            self.assertEqual(r.solution[cell], digit)
        # fixed before the search: when every cage is a single cell, the search tries no node
        all_single = ks.KillerSudoku([(r.solution[c], [c]) for c in ks.CELLS])
        self.assertEqual(all_single.solve("bt").nodes, 0)

    def test_generator_gives_a_unique_puzzle(self):
        p = ks.generate("medium", seed=7)
        self.assertEqual(len(p.solve("mac", limit=2).solutions), 1)
        self.assertEqual(ks.KillerSudoku.read_all(p.to_text())[0].cages, p.cages)

    def test_expert_puzzles_are_hard(self):
        experts = [p for p in load() if p.title.startswith("expert")]
        self.assertEqual(len(experts), 3)
        for p in experts:
            self.assertLessEqual(len(p.singles), ks.EXPERT_SINGLES)
            self.assertLessEqual(p.propagate_only()["fixed"], ks.EXPERT_PROPAGATION)
            self.assertLessEqual(max(len(c) for _, c in p.cages), 6)
            self.assertTrue(p.is_solution(p.solve("mac").solution))

    def test_split_in_two_keeps_cages_valid(self):
        p = load()[0]
        grid = p.solve("mac").solution
        big = max(p.cages, key=lambda tc: len(tc[1]))
        cages = ks.split_in_two([[t, list(c)] for t, c in p.cages], big[1][0], grid)
        again = ks.KillerSudoku(cages)                        # still covers every cell exactly once
        self.assertGreater(len(again.cages), len(p.cages))
        self.assertTrue(again.is_solution(grid))
        for _, cells in again.cages:                          # every cage is still connected
            seen, stack = {cells[0]}, [cells[0]]
            while stack:
                r, c = stack.pop()
                for nb in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                    if nb in cells and nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
            self.assertEqual(seen, set(cells))

    def test_bad_cages_are_rejected(self):
        with self.assertRaises(ValueError):
            ks.KillerSudoku([(45, [(0, c) for c in range(9)])])          # covers one row only

    def test_propagation_alone_is_not_always_enough(self):
        puzzles = load()
        easy, hard = puzzles[0], puzzles[2]
        self.assertTrue(easy.propagate_only()["solved"])          # the easy puzzle needs no search at all
        prop = hard.propagate_only()
        self.assertTrue(prop["consistent"])
        self.assertLess(prop["fixed"], 81)                        # the hard one still needs search

    def test_min_conflicts_keeps_the_single_cages(self):
        easy = load()[0]
        res = easy.min_conflicts(max_steps=300)
        for cell, digit in easy.singles.items():
            self.assertEqual(res.assignment[cell], digit)


if __name__ == "__main__":
    unittest.main()
