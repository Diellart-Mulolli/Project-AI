"""Checks for the CSP solver.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from csp.solver import CSP, AllDifferent, Constraint, SumAllDifferent, ac3, min_conflicts, solve  # noqa: E402

METHODS = ("bt", "fc", "fc+mrv", "mac")


class NotEqual(Constraint):
    def consistent(self, assignment):
        a, b = self.scope
        return a not in assignment or b not in assignment or assignment[a] != assignment[b]

    def revise(self, domains):
        return AllDifferent(self.scope).revise(domains)


def australia(colours=3):
    regions = ["WA", "NT", "SA", "Q", "NSW", "V", "T"]
    borders = [("WA", "NT"), ("WA", "SA"), ("NT", "SA"), ("NT", "Q"), ("SA", "Q"),
               ("SA", "NSW"), ("SA", "V"), ("Q", "NSW"), ("NSW", "V")]
    p = CSP({r: range(colours) for r in regions})
    for a, b in borders:
        p.add(NotEqual((a, b)))
    return p


def queens(n):
    p = CSP({c: range(n) for c in range(n)})
    for a in range(n):
        for b in range(a + 1, n):
            class Safe(Constraint):
                def consistent(self, asg, a=a, b=b):
                    if a not in asg or b not in asg:
                        return True
                    return asg[a] != asg[b] and abs(asg[a] - asg[b]) != b - a

                def revise(self, doms, a=a, b=b):
                    changed = set()
                    for x, y in ((a, b), (b, a)):
                        keep = {v for v in doms[x] if any(v != w and abs(v - w) != abs(x - y) for w in doms[y])}
                        if not keep:
                            return None
                        if keep != doms[x]:
                            doms[x] = keep
                            changed.add(x)
                    return changed
            p.add(Safe((a, b)))
    return p


class CspTest(unittest.TestCase):
    def test_map_colouring_solution_counts(self):
        for method in METHODS:
            self.assertEqual(len(solve(australia(3), method, limit=10_000).solutions), 18, method)
            self.assertEqual(len(solve(australia(2), method, limit=10).solutions), 0, method)

    def test_n_queens_solution_counts(self):
        for method in METHODS:
            self.assertEqual(len(solve(queens(6), method, limit=1000).solutions), 4, method)
            self.assertEqual(len(solve(queens(8), method, limit=1000).solutions), 92, method)

    def test_propagation_tries_fewer_nodes(self):
        nodes = {m: solve(queens(8), m, limit=1000).nodes for m in METHODS}
        self.assertLess(nodes["fc"], nodes["bt"])
        self.assertLess(nodes["mac"], nodes["fc"])

    def test_cage_revise_keeps_only_supported_values(self):
        doms = {"a": set(range(1, 10)), "b": set(range(1, 10))}
        SumAllDifferent(("a", "b"), 3).revise(doms)
        self.assertEqual(doms, {"a": {1, 2}, "b": {1, 2}})
        doms = {"a": {4}, "b": set(range(1, 10)), "c": set(range(1, 10))}
        SumAllDifferent(("a", "b", "c"), 7).revise(doms)              # 4 + {1, 2}
        self.assertEqual(doms["b"], {1, 2})
        self.assertIsNone(SumAllDifferent(("a", "b"), 18).revise({"a": set(range(1, 10)), "b": set(range(1, 10))}))

    def test_fixed_values_are_placed_before_the_search(self):
        p = australia(3)
        r = solve(p, "fc", fixed={"SA": 0}, limit=100)
        self.assertEqual(len(r.solutions), 6)
        self.assertTrue(all(s["SA"] == 0 for s in r.solutions))
        self.assertTrue(ac3(p, {v: set(d) for v, d in p.domains.items()}))

    def test_min_conflicts(self):
        res = min_conflicts(queens(12), max_steps=5000)
        self.assertEqual(res.conflicts, 0)
        self.assertEqual(len(res.solution), 12)
        self.assertEqual(res.history[-1], 0)
        fixed = min_conflicts(australia(3), fixed={"SA": 2})
        self.assertEqual(fixed.solution["SA"], 2)
        self.assertEqual(AllDifferent(("a", "b", "c")).violations({"a": 1, "b": 1, "c": 1}), 3)
        self.assertEqual(SumAllDifferent(("a", "b"), 5).violations({"a": 2, "b": 2}), 2)   # one pair + |5 - 4|


if __name__ == "__main__":
    unittest.main()
