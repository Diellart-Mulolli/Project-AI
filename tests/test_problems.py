"""Checks for the problem solvers and the search trees.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                       # the project root: `problems` and `search` are packages

from problems.eight_puzzle.eight_puzzle import EightPuzzle                          # noqa: E402
from problems.latin_square import latin_square as ls                                # noqa: E402
from problems.missionaries_cannibals.missionaries_cannibals import MissionariesCannibals  # noqa: E402
from problems.rotating_workforce.rotating_workforce import RotatingWorkforce        # noqa: E402
from problems.social_golfers import social_golfers as sg                            # noqa: E402
from problems.sudoku import sudoku as sd                                            # noqa: E402
from problems.sudoku.puzzles import PUZZLES                                         # noqa: E402
from search.tree import bfs_solution, build_path_tree, build_tree, stats            # noqa: E402


class SocialGolfersTest(unittest.TestCase):
    def test_32_golfers_six_weeks(self):
        schedule = sg.SocialGolfers(8, 4, 6).solve(time_limit=30)
        self.assertEqual(len(schedule), 6)
        self.assertTrue(sg.is_valid(schedule, 8, 4))

    def test_16_golfers_five_weeks(self):
        schedule = sg.SocialGolfers(4, 4, 5).solve(time_limit=30)
        self.assertTrue(sg.is_valid(schedule, 4, 4))

    def test_above_upper_bound(self):
        self.assertIsNone(sg.SocialGolfers(4, 4, 6).solve())      # (16-1)/(4-1) = 5

    def test_objective_counts_repeats(self):
        weeks = [[[0, 1], [2, 3]], [[0, 1], [2, 3]]]
        self.assertEqual(sg.objective(weeks, 4), 2)


class SudokuTest(unittest.TestCase):
    def test_all_levels(self):
        for level, puzzles in PUZZLES.items():
            for puzzle in puzzles:
                with self.subTest(level=level, puzzle=puzzle[:12]):
                    solver = sd.SudokuBFS(puzzle)
                    solutions = solver.solve()
                    self.assertEqual(len(solutions), 1)
                    grid = solutions[0]
                    self.assertEqual(sd.objective(grid), 0)
                    self.assertTrue(all(p in ("0", g) for p, g in zip(puzzle, grid)))

    def test_contradictory_clues(self):
        with self.assertRaises(ValueError):
            sd.parse("11" + "0" * 79)


class LatinSquareTest(unittest.TestCase):
    def test_iddfs(self):
        for n in range(1, 6):
            square = ls.LatinSquare(n)
            solved, _ = square.iddfs()
            self.assertTrue(solved)
            self.assertTrue(ls.is_latin(square.grid))
            self.assertEqual(ls.objective(square.grid), 0)

    def test_backtracking(self):
        for n in range(1, 13):
            square = ls.LatinSquare(n)
            self.assertTrue(square.backtracking())
            self.assertTrue(ls.is_latin(square.grid))

    def test_objective(self):
        self.assertEqual(ls.objective([[1, 1], [1, 1]]), 4)


class SearchTreeTest(unittest.TestCase):
    def test_eight_puzzle(self):
        problem = EightPuzzle()
        self.assertEqual(len(bfs_solution(problem)) - 1, 4)
        self.assertEqual(stats(build_tree(problem, 1))["total"], 3)          # blank in a corner

    def test_missionaries_cannibals(self):
        problem = MissionariesCannibals()
        solution = bfs_solution(problem)
        self.assertEqual(len(solution) - 1, 11)
        self.assertTrue(all(problem.valid(s) for _, s in solution))

    def test_rotating_workforce(self):
        problem = RotatingWorkforce()
        solution = bfs_solution(problem)
        plan = solution[-1][1]
        self.assertTrue(problem.is_goal(plan))
        for col in plan:                                                     # daily demand
            self.assertEqual(sorted(col), ["-", "D", "N"])
        root = build_path_tree(problem, solution)
        self.assertEqual(stats(root)["goal"], 1)


if __name__ == "__main__":
    unittest.main()
