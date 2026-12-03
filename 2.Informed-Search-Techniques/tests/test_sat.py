"""Checks for the CNF toolkit, DPLL and WalkSAT.  Run: python3 -m unittest discover tests -v"""
import itertools
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from sat.cnf import CNF                         # noqa: E402
from sat.dpll import dpll                       # noqa: E402
from sat.gsat import gsat                       # noqa: E402
from sat.walksat import walksat                 # noqa: E402


def brute_force(cnf):
    return any(cnf.satisfied_by([None] + list(bits))
               for bits in itertools.product([False, True], repeat=cnf.n_vars))


def random_cnf(rng, n):
    cnf = CNF()
    for _ in range(n):
        cnf.var()
    for _ in range(rng.randint(1, int(4.3 * n))):
        vs = rng.sample(range(1, n + 1), min(rng.randint(1, 3), n))
        cnf.add([v if rng.random() < 0.5 else -v for v in vs])
    return cnf


class SatTest(unittest.TestCase):
    def test_dpll_agrees_with_brute_force(self):
        rng = random.Random(1)
        for _ in range(200):
            cnf = random_cnf(rng, rng.randint(3, 9))
            r = dpll(cnf)
            self.assertEqual(r.sat, brute_force(cnf))
            if r.sat:
                self.assertTrue(cnf.satisfied_by(r.model))

    def test_walksat_models_are_real(self):
        rng = random.Random(2)
        found = 0
        for trial in range(100):
            cnf = random_cnf(rng, 8)
            r = walksat(cnf, max_flips=5000, seed=trial)
            if r.sat:
                found += 1
                self.assertTrue(cnf.satisfied_by(r.model))
            else:
                self.assertIsNone(r.model)
        self.assertGreater(found, 0)

    def test_cardinality_encodings(self):
        for n in range(1, 6):
            for k in range(0, n + 1):
                for kind in ("most", "least"):
                    cnf = CNF()
                    xs = [cnf.var() for _ in range(n)]
                    (cnf.at_most_k if kind == "most" else cnf.at_least_k)(xs, k)
                    for bits in itertools.product([False, True], repeat=n):
                        fixed = CNF()
                        fixed.n_vars = cnf.n_vars
                        fixed.clauses = cnf.clauses + [[x if b else -x] for x, b in zip(xs, bits)]
                        want = sum(bits) <= k if kind == "most" else sum(bits) >= k
                        self.assertEqual(dpll(fixed).sat, want, (kind, n, k, bits))

    def test_exactly_one_and_dimacs_round_trip(self):
        cnf = CNF()
        xs = [cnf.var() for _ in range(4)]
        cnf.exactly_one(xs)
        again = CNF.from_dimacs(cnf.to_dimacs(["exactly one of four"]))
        self.assertEqual(again.clauses, cnf.clauses)
        self.assertEqual(again.n_vars, 4)
        models = [bits for bits in itertools.product([False, True], repeat=4)
                  if cnf.satisfied_by([None] + list(bits))]
        self.assertEqual(len(models), 4)

    def test_pigeonhole_is_unsat(self):
        # 4 pigeons, 3 holes
        cnf = CNF()
        p = [[cnf.var() for _ in range(3)] for _ in range(4)]
        for row in p:
            cnf.at_least_one(row)
        for h in range(3):
            cnf.at_most_one([p[i][h] for i in range(4)])
        self.assertFalse(dpll(cnf).sat)

    def test_gsat_models_are_real(self):
        rng = random.Random(4)
        found = 0
        for trial in range(80):
            cnf = random_cnf(rng, 8)
            r = gsat(cnf, max_flips=2000, max_tries=3, seed=trial)
            if r.sat:
                found += 1
                self.assertTrue(cnf.satisfied_by(r.model))
            else:
                self.assertFalse(dpll(cnf).sat and r.best_unsat == 0)
        self.assertGreater(found, 0)


if __name__ == "__main__":
    unittest.main()
