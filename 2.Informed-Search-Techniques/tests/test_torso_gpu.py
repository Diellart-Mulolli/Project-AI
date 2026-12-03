"""The CUDA evaluation of Torso Decompositions (gpu.py) against the CPU fill.

Skipped unless CuPy and an NVIDIA GPU are available. Run with the project venv:
    ../.venv/bin/python -m unittest tests.test_torso_gpu -v
"""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from problems.torso_decompositions import torso_decompositions as td      # noqa: E402

try:
    import numpy as np
    import cupy as cp
    GPU = cp.cuda.runtime.getDeviceCount() > 0
except Exception:                                    # no CuPy, no driver or no device
    GPU = False


@unittest.skipUnless(GPU, "needs CuPy and an NVIDIA GPU")
class GpuTest(unittest.TestCase):
    def setUp(self):
        from problems.torso_decompositions import gpu
        self.gpu = gpu

    def test_page_example(self):
        g = td.Graph(10, td.EXAMPLE_EDGES, "example")
        out = self.gpu.GpuEvaluator(g).outdegrees(np.array([td.EXAMPLE_ORDER]))
        self.assertEqual(out[0].tolist(), [2, 2, 2, 3, 2, 2, 2, 2, 1, 0])

    def test_random_graphs_equal_the_cpu_fill(self):
        rng = random.Random(4)
        for _ in range(20):
            n = rng.randint(2, 90)                   # also more than 64 vertices: several words per row
            edges = {(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.15}
            g = td.Graph(n, sorted(edges), "random")
            orders = [rng.sample(range(n), n) for _ in range(30)]
            out = self.gpu.GpuEvaluator(g).outdegrees(np.array(orders))
            for o, row in zip(orders, out):
                self.assertEqual(row.tolist(), td.outdegrees(g, o))

    def test_widths_are_suffix_maxima(self):
        out = np.array([[2, 2, 2, 3, 2, 2, 2, 2, 1, 0]])
        self.assertEqual(self.gpu.widths(out)[0].tolist(), td.width_curve(out[0].tolist()))

    def test_widths_apply_esa_early_abort_before_threshold(self):
        out = np.array([[501, 2, 1, 0], [2, 501, 1, 0], [500, 2, 1, 0]])
        self.assertEqual(self.gpu.widths(out).tolist(),
                         [[501] * 4, [501] * 4, [500, 2, 1, 0]])

    def test_search_uses_only_sa_hc_and_tabu_and_improves_the_archive(self):
        g = td.Graph(10, td.EXAMPLE_EDGES, "example")
        archive = td.Archive(g.n)
        archive.add(td.Order(g, list(range(g.n))))
        search = self.gpu.GpuSearch(g, archive, seed=1, sa=4, hc=2, sample=4, log=lambda s: None)
        for _ in range(30):
            search.generation([0, 5])
        kinds = {w.kind for ws in search.walkers.values() for w in ws}
        self.assertEqual(kinds, {"sa", "hc", "tabu"})
        self.assertEqual(archive.best[0][0], 1)       # the example is a tree (10 vertices, 9 edges): width 1
        for t, (w, order) in enumerate(archive.best):
            self.assertEqual(sorted(order), list(range(g.n)))
            self.assertEqual(td.width_curve(td.outdegrees(g, list(order)))[t], w)


if __name__ == "__main__":
    unittest.main()
