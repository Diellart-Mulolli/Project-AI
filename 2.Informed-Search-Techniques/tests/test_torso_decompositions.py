"""Checks for Torso Decompositions.  Run: python3 -m unittest discover tests -v"""
import contextlib
import io
import json
import os
import random
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from problems.torso_decompositions import torso_decompositions as td      # noqa: E402


class TorsoTest(unittest.TestCase):
    def setUp(self):
        self.example = td.Graph(10, td.EXAMPLE_EDGES, "example")

    def test_page_example_size_4_width_2(self):
        o = td.Order(self.example, td.EXAMPLE_ORDER)
        self.assertEqual(o.out, [2, 2, 2, 3, 2, 2, 2, 2, 1, 0])
        self.assertEqual(o.width[6], 2)                       # t = 6: torso of size 4, width 2
        self.assertEqual(td.front_of(o.width), [(0, 3), (4, 2), (8, 1), (9, 0)])

    def test_fast_fill_equals_the_literal_procedure(self):
        rng = random.Random(1)
        for _ in range(200):
            n = rng.randint(2, 25)
            g = td.Graph(n, [(a, b) for a in range(n) for b in range(a + 1, n) if rng.random() < 0.25])
            order = list(range(n))
            rng.shuffle(order)
            self.assertEqual(td.outdegrees(g, order), td.literal_outdegrees(g, order))

    def test_hypervolume(self):
        self.assertEqual(td.hypervolume([(0, 3), (4, 2), (8, 1), (9, 0)], (10, 10)), 79)
        self.assertEqual(td.hypervolume([(0, 1), (9, 0)], (10, 10)), 91)
        self.assertEqual(td.hypervolume([(0, 1), (9, 0), (5, 5)], (10, 10)), 91)    # dominated point
        self.assertEqual(td.hypervolume([(0, 900)], (10, 1000)), 10 * (1000 - 501))  # width cap

    def test_esa_early_abort_includes_vertices_before_threshold(self):
        self.assertEqual(td.width_curve([501, 2, 1, 0]), [501] * 4)
        self.assertEqual(td.width_curve([2, 501, 1, 0]), [501] * 4)
        self.assertEqual(td.width_curve([500, 2, 1, 0]), [500, 2, 1, 0])

    def test_min_degree_on_a_tree_has_width_1(self):
        o = td.Order(self.example, td.min_degree_order(self.example))
        self.assertEqual(o.width[0], 1)
        rng = random.Random(4)
        for _ in range(5):                                    # random tie-breaking: still a tree order
            order = td.min_degree_order(self.example, rng)
            self.assertEqual(sorted(order), list(range(10)))
            self.assertEqual(td.Order(self.example, order).width[0], 1)

    def test_search_never_loses_the_start_and_selects_20(self):
        rng = random.Random(2)
        g = td.Graph.random(120, 180, rng)
        start = td.Order(g, td.min_degree_order(g))
        ref = (g.n, g.n)
        base = td.hypervolume(td.front_of(start.width), ref)
        for method in td.METHODS:
            archive = td.optimise(g, method, 400, random.Random(3), [start])
            self.assertGreaterEqual(td.hypervolume(archive.front(), ref), base, method)
            chosen = archive.select(20, ref)
            self.assertLessEqual(len(chosen), 20)
            for vector, (t, w) in zip(archive.vectors(chosen), chosen):
                order, threshold = vector[:-1], vector[-1]
                self.assertEqual(sorted(order), list(range(g.n)))
                self.assertEqual(threshold, t)
                self.assertEqual(td.Order(g, order).width[t], w)

    def test_esa_graphs(self):
        data = os.path.join(ROOT, "problems", "torso_decompositions", "data")
        easy = td.Graph.read(os.path.join(data, "easy.gr"))
        medium = td.Graph.read(os.path.join(data, "medium.gr"))
        self.assertEqual((easy.n, easy.m), (1357, 2280))
        self.assertEqual((medium.n, medium.m), (1399, 13799))
        self.assertEqual(td.Order(easy, td.min_degree_order(easy)).width[0], 20)

    def test_graph_reader_and_submission(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "easy.gr")
            with open(path, "w") as fh:
                fh.write("c the page's example, vertices from 1\np tw 10 9\n")
                fh.writelines(f"{u + 1} {v + 1}\n" for u, v in td.EXAMPLE_EDGES)
            g = td.Graph.read(path)
            self.assertEqual((g.n, g.m), (10, 9))
            self.assertEqual(g.adj, self.example.adj)
            out = os.path.join(tmp, "easy.json")
            with contextlib.redirect_stdout(io.StringIO()):
                td.main(["--graph", path, "--budget", "40", "--method", "hc", "--submit", out])
            with open(out) as fh:
                sub = json.load(fh)
            self.assertEqual(sub[0]["problem"], "small-graph")
            self.assertEqual(sub[0]["challenge"], "spoc-3-torso-decompositions")
            self.assertLessEqual(len(sub[0]["decisionVector"]), 20)
            self.assertTrue(all(len(x) == 11 for x in sub[0]["decisionVector"]))


if __name__ == "__main__":
    unittest.main()
