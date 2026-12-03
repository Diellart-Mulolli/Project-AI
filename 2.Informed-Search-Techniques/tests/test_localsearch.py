"""Checks for hill climbing, simulated annealing and tabu search.  Run: python3 -m unittest discover tests -v"""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from localsearch.methods import METHODS         # noqa: E402

TARGET = list(range(12))


def score(perm):
    """Displacement from the sorted order: 0 only for the sorted permutation."""
    return sum(abs(v - i) for i, v in enumerate(perm))


def neighbour(perm, rng):
    i, j = rng.sample(range(len(perm)), 2)
    p = list(perm)
    p[i], p[j] = p[j], p[i]
    return (min(p[i], p[j]), max(p[i], p[j])), tuple(p)


class LocalSearchTest(unittest.TestCase):
    def test_every_method_improves_and_respects_the_budget(self):
        start = tuple(reversed(TARGET))
        for name, run in METHODS.items():
            res = run(start, neighbour, score, random.Random(1), budget=3000)
            self.assertLessEqual(res.evaluations, 3000, name)
            self.assertLess(res.best_score, score(start), name)
            self.assertEqual(res.best_score, score(res.best), name)
            self.assertEqual(res.history, sorted(res.history, reverse=True), name)   # best never worsens

    def test_hill_climbing_reaches_the_sorted_order(self):
        res = METHODS["hc"](tuple(reversed(TARGET)), neighbour, score, random.Random(2),
                            budget=20_000, patience=5_000)
        self.assertEqual(list(res.best), TARGET)

    def test_runs_are_reproducible_with_a_seed(self):
        start = tuple(reversed(TARGET))
        for name, run in METHODS.items():
            a = run(start, neighbour, score, random.Random(5), budget=500)
            b = run(start, neighbour, score, random.Random(5), budget=500)
            self.assertEqual(a.history, b.history, name)

    def test_annealing_and_tabu_accept_worse_moves(self):
        start = tuple(reversed(TARGET))
        sa = METHODS["sa"](start, neighbour, score, random.Random(3), budget=2000, t_start=5.0)
        tabu = METHODS["tabu"](start, neighbour, score, random.Random(3), budget=2000)
        self.assertGreater(sa.accepted_worse, 0)
        self.assertGreater(tabu.accepted_worse, 0)

    def test_genetic_algorithm(self):
        def crossover(a, b, rng):                     # order crossover on tuples
            i, j = sorted(rng.sample(range(len(a) + 1), 2))
            middle = a[i:j]
            rest = [v for v in b if v not in middle]
            return tuple(rest[:i]) + middle + tuple(rest[i:])
        start = tuple(reversed(TARGET))
        res = METHODS["ga"](start, neighbour, score, random.Random(1), budget=4000, crossover=crossover)
        self.assertLessEqual(res.evaluations, 4000)
        self.assertLess(res.best_score, score(start))
        self.assertEqual(sorted(res.best), TARGET)            # crossover keeps a permutation


if __name__ == "__main__":
    unittest.main()
