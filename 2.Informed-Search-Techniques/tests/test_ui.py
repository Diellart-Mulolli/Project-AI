"""Checks for the Detyra 2 UI server.  Run: python3 -m unittest discover tests -v"""
import gzip
import json
import os
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ui import app                             # noqa: E402


def run(**query):
    return json.loads(gzip.decompress(app.run_cached({k: str(v) for k, v in query.items()})))


class UiTest(unittest.TestCase):
    def test_problem_descriptions(self):
        self.assertEqual(list(app.PROBLEMS), ["queens", "seating", "killer", "torso"])
        json.dumps(app.PROBLEMS)
        for p in app.PROBLEMS.values():
            self.assertTrue(p["params"] and p["model"])

    def test_queens_both_versions(self):
        for version in ("positions", "walls"):
            d = run(problem="queens", version=version, n=6, seed=1)
            self.assertEqual(set(d["results"]), {"h0", "h1", "h2", "h3", "h4"})
            h4 = d["results"]["h4"]
            self.assertTrue(h4["found"])
            self.assertEqual(len(h4["path"]), h4["cost"] + 1)
            self.assertEqual(h4["path"][-1]["conflicts"], [])
            self.assertEqual(d["admissibility"]["rows"][-1]["over"], 0)

    def test_seating_sat_and_unsat(self):
        d = run(problem="seating", tables=3, seats=4, apart=6, together=2)
        self.assertTrue(d["dpll"]["sat"])
        self.assertEqual(d["violations"], [])
        self.assertEqual(sum(len(t) for t in d["layout"]), 12)
        self.assertFalse(run(problem="seating", tables=3, seats=4, variant="unsat")["dpll"]["sat"])

    def test_killer_trace_rebuilds_the_solution(self):
        d = run(problem="killer", level="easy", pick=1, method="fc")
        grid = {tuple(c): v for c, v in d["singles"]}
        for cell, val, ok in d["trace"]:
            if val is None:
                grid.pop(tuple(cell))
            elif ok:
                grid[tuple(cell)] = val
        self.assertEqual(grid, {(r, c): d["solution"][r][c] for r in range(9) for c in range(9)})
        self.assertTrue(all(x["solved"] for k, x in d["compare"].items() if k != "bt"))

    def test_replays_for_the_search_and_solution_modes(self):
        q = run(problem="queens", n=6, seed=1)
        h4 = q["results"]["h4"]
        self.assertEqual(len(h4["boards"]), min(h4["expanded"], 400))       # boards A* expanded, in order
        self.assertEqual(h4["boards"][0], q["initial"]["queens"])
        s = run(problem="seating", tables=3, seats=4, apart=6, together=2)
        self.assertTrue(s["frames"])
        self.assertEqual(s["frames"][-1]["seats"], [next(t for t, g in enumerate(s["layout"]) if x in g) for x in range(12)])
        k = run(problem="killer", level="expert", pick=1)
        self.assertEqual(set(k["curves"]), {"bt", "fc", "fc+mrv", "mac"})
        self.assertEqual(k["title"], "expert (seed 1)")
        t = run(problem="torso", graph="random", budget=200, starts=0)
        self.assertEqual(len(t["vectors"]), len(next(r for r in t["rows"] if r["label"] == t["best"])["chosen"]))

    def test_torso_example_and_random(self):
        ex = run(problem="torso", graph="example")
        self.assertEqual(ex["orders"][0]["width"][6], 2)
        self.assertEqual([o["hv"] for o in ex["orders"]], [79, 91])
        d = run(problem="torso", graph="random", budget=200, starts=0)
        self.assertEqual([r["label"] for r in d["rows"]][2:], ["hill climbing", "simulated annealing", "tabu search", "genetic algorithm"])
        self.assertTrue(all(len(r["chosen"]) <= 20 for r in d["rows"]))

    def test_elimination_tree_for_the_build(self):
        from problems.torso_decompositions import torso_decompositions as td
        g = td.Graph(10, td.EXAMPLE_EDGES)
        parent = app.elimination_tree(g, td.EXAMPLE_ORDER)
        self.assertEqual({v: parent[v] for v in td.EXAMPLE_ORDER},
                         {0: 1, 1: 2, 2: 6, 4: 5, 5: 6, 3: 8, 6: 8, 8: 9, 9: 7, 7: -1})
        pos = {v: i for i, v in enumerate(td.EXAMPLE_ORDER)}
        self.assertTrue(all(p < 0 or pos[p] > pos[v] for v, p in enumerate(parent)))   # a parent comes later
        ex = run(problem="torso", graph="example")
        self.assertEqual(ex["orders"][0]["parent"], parent)
        t = run(problem="torso", graph="random", budget=200, starts=0)
        self.assertEqual(len(t["trees"]), len(t["vectors"]))
        self.assertEqual(sum(1 for p in t["trees"][0] if p < 0), 1)                  # connected: one root

    def test_http_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with urllib.request.urlopen(base + "/") as r:
                self.assertIn(b"Informed Search Techniques", r.read())
            with urllib.request.urlopen(base + "/api/problems") as r:
                self.assertIn("queens", json.loads(r.read()))
            with urllib.request.urlopen(base + "/api/run?problem=torso&graph=example") as r:
                self.assertEqual(json.loads(gzip.decompress(r.read()))["n"], 10)
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
