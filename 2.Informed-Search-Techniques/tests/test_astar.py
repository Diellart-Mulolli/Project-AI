"""Checks for the generic A* search.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from search.astar import astar, effective_branching_factor, greedy_best_first    # noqa: E402

# a small weighted graph: the cheapest path S -> G is S-B-C-G with cost 6
GRAPH = {"S": [("A", 1), ("B", 2)], "A": [("G", 9)], "B": [("C", 2)], "C": [("G", 2)], "G": []}


def successors(s):
    for t, w in GRAPH[s]:
        yield f"{s}->{t}", t, w


class AStarTest(unittest.TestCase):
    def test_uniform_cost_finds_the_cheapest_path(self):
        r = astar("S", successors, lambda s: s == "G", lambda s: 0)
        self.assertTrue(r.found)
        self.assertEqual(r.cost, 6)
        self.assertEqual(r.states, ["S", "B", "C", "G"])
        self.assertEqual(r.actions, ["S->B", "B->C", "C->G"])

    def test_admissible_heuristic_keeps_the_optimal_cost(self):
        exact = {"S": 6, "A": 9, "B": 4, "C": 2, "G": 0}
        r = astar("S", successors, lambda s: s == "G", lambda s: exact[s])
        self.assertEqual(r.cost, 6)
        self.assertLessEqual(r.expanded, 3)           # a perfect h expands only the optimal path

    def test_overestimating_heuristic_can_lose_optimality(self):
        bad = {"S": 0, "A": 0, "B": 50, "C": 0, "G": 0}
        r = astar("S", successors, lambda s: s == "G", lambda s: bad[s])
        self.assertEqual(r.cost, 10)                  # S-A-G, because h(B) overestimates

    def test_grid_with_manhattan_distance(self):
        n, walls = 6, {(1, 1), (1, 2), (1, 3), (3, 2), (3, 3), (3, 4)}

        def grid(s):
            r, c = s
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                t = (r + dr, c + dc)
                if 0 <= t[0] < n and 0 <= t[1] < n and t not in walls:
                    yield (dr, dc), t, 1

        goal = (5, 5)
        manhattan = lambda s: abs(s[0] - goal[0]) + abs(s[1] - goal[1])    # noqa: E731
        ucs = astar((0, 0), grid, lambda s: s == goal, lambda s: 0)
        informed = astar((0, 0), grid, lambda s: s == goal, manhattan)
        self.assertEqual(ucs.cost, 10)
        self.assertEqual(informed.cost, 10)
        self.assertLess(informed.expanded, ucs.expanded)

    def test_budget_stops_the_search(self):
        r = astar(0, lambda s: [(1, s + 1, 1)], lambda s: False, lambda s: 0, budget=50)
        self.assertFalse(r.found)
        self.assertTrue(r.stopped)
        self.assertEqual(r.expanded, 50)

    def test_greedy_best_first_is_not_optimal(self):
        bad = {"S": 3, "A": 1, "B": 2, "C": 1, "G": 0}       # h prefers A, whose edge to G costs 9
        r = greedy_best_first("S", successors, lambda s: s == "G", lambda s: bad[s])
        self.assertTrue(r.found)
        self.assertEqual(r.states, ["S", "A", "G"])
        self.assertEqual(r.cost, 10)                         # path cost 10, the optimum is 6

    def test_effective_branching_factor(self):
        self.assertAlmostEqual(effective_branching_factor(52, 5), 1.92, places=2)   # AIMA's example
        self.assertEqual(effective_branching_factor(6, 6), 1.0)
        self.assertIsNone(effective_branching_factor(10, 0))


if __name__ == "__main__":
    unittest.main()
