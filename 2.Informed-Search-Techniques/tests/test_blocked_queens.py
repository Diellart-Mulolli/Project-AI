"""Checks for Blocked N-Queens (both versions).  Run: python3 -m unittest discover tests -v"""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from problems.blocked_queens import blocked_queens as bq      # noqa: E402

PAGE = "num(1). num(2). num(3). num(4).\nblock(1,1). block(2,2). block(4,3).\n"


class BlockedQueensTest(unittest.TestCase):
    def test_page_example_gives_the_page_answer(self):
        problem = bq.BlockedQueens.parse(PAGE)
        self.assertEqual(problem.n, 4)
        self.assertEqual(len(problem.solutions()), 1)
        r = bq.solve(problem, "h4")
        self.assertEqual(problem.answer(r.goal), "queen(2,1). queen(4,2). queen(1,3). queen(3,4).")

    def test_range_facts_and_round_trip(self):
        problem = bq.BlockedQueens.parse("num(1..5). block(2,3).")
        self.assertEqual((problem.n, problem.blocked), (5, frozenset({(1, 2)})))
        again = bq.BlockedQueens.parse(problem.to_facts())
        self.assertEqual((again.n, again.blocked), (problem.n, problem.blocked))

    def test_walls_cut_lines_into_segments(self):
        # a blocked square in the middle of row 1, queens on both sides of it
        walls = bq.BlockedQueens(3, [(0, 1)], walls=True)
        positions = walls.with_walls(False)
        self.assertEqual(walls.conflicts(((0, 0), (0, 2), (2, 1))), [])       # the wall stops the attack
        self.assertEqual(len(positions.conflicts((0, 2, 0))), 1)              # same queens, rows per column
        self.assertEqual(len(positions.solutions()), 0)                       # 3 queens never fit without walls
        self.assertIn(((0, 0), (0, 2), (2, 1)), walls.solutions())

    def test_walls_allow_two_queens_in_a_column(self):
        problem = bq.BlockedQueens.random(8, 0.15, random.Random(1), walls=True)
        r = bq.solve(problem, "h3")
        self.assertTrue(r.found)
        self.assertTrue(problem.is_goal(r.goal))

    def test_every_solution_is_valid(self):
        for walls in (False, True):
            problem = bq.BlockedQueens.random(6, 0.2, random.Random(3), walls)
            for sol in problem.solutions():
                self.assertEqual(len(sol), 6)
                self.assertTrue(problem.is_goal(sol if walls else tuple(r for r, c in sorted(sol, key=lambda q: q[1]))))
                self.assertFalse(set(sol) & problem.blocked)

    def test_h4_never_overestimates(self):
        rng = random.Random(7)
        for walls in (False, True):
            for n in (5, 6):
                problem = bq.BlockedQueens.random(n, 0.15, rng, walls)
                _, _, table = bq.admissibility_table(problem, samples=800, rng=rng)
                share = dict((name, over) for name, over, _, _ in table)
                self.assertEqual(share["h4"], 0.0)
                self.assertGreater(share["h1"], 0.0)          # h1 does overestimate

    def test_admissible_heuristics_find_the_optimal_cost(self):
        problem = bq.BlockedQueens.random(6, 0.15, random.Random(1))
        ucs = bq.solve(problem, "h0")
        best = bq.solve(problem, "h4")
        self.assertEqual(ucs.cost, best.cost)
        self.assertLessEqual(best.expanded, ucs.expanded)
        solutions = problem.solutions()
        self.assertEqual(best.cost, problem.true_cost(problem.initial(), solutions))

    def test_greedy_and_min_conflicts(self):
        problem = bq.BlockedQueens.random(8, 0.15, random.Random(1))
        astar_run, greedy_run = bq.solve(problem, "h4"), bq.solve(problem, "h4", search="greedy")
        self.assertTrue(greedy_run.found)
        self.assertGreaterEqual(greedy_run.cost, astar_run.cost)
        self.assertLessEqual(greedy_run.expanded, astar_run.expanded)
        self.assertIsNotNone(bq.branching(astar_run))
        for n in (8, 30):
            board = bq.BlockedQueens.random(n, 0.15, random.Random(2))
            rows, res = bq.solve_min_conflicts(board, seed=2)
            self.assertIsNotNone(rows)
            self.assertTrue(board.is_goal(rows))
            self.assertEqual(res.conflicts, 0)


if __name__ == "__main__":
    unittest.main()
