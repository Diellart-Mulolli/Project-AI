"""GSAT: greedy local search over complete truth assignments (Selman, Levesque, Mitchell 1992).

    for try in 1..max_tries:
        start from a random assignment
        for flip in 1..max_flips:
            if every clause is true: return the model
            flip the variable with the largest score = make - break
                make  = false clauses that would become true
                break = true clauses that would become false
            (ties at random; sideways moves with score 0 are allowed)
    return failure

GSAT only climbs, so it can stall on plateaus and in local minima: then the next try restarts
from a new random assignment. WalkSAT adds random-walk steps on a false clause instead. Both
are incomplete: they can find a model, never prove there is none.

make and break are kept up to date incrementally: flipping v only changes the clauses that
contain v, so only their variables' counts are recomputed.
"""
import random
import time


class Result:
    def __init__(self):
        self.sat = None
        self.model = None
        self.flips = 0
        self.tries = 0
        self.best_unsat = None              # fewest false clauses seen
        self.seconds = 0.0

    def __repr__(self):
        return f"Result({'SAT' if self.sat else 'unknown'}, flips={self.flips}, tries={self.tries}, {self.seconds:.2f} s)"


def gsat(cnf, max_flips=10_000, max_tries=10, seed=1):
    t0 = time.perf_counter()
    rng = random.Random(seed)
    res = Result()
    n, clauses = cnf.n_vars, cnf.clauses
    occurs = [[] for _ in range(n + 1)]
    for i, c in enumerate(clauses):
        for lit in c:
            occurs[abs(lit)].append(i)

    for _ in range(max_tries):
        res.tries += 1
        value = [False] + [rng.random() < 0.5 for _ in range(n)]
        true_count = [sum(1 for lit in c if value[abs(lit)] == (lit > 0)) for c in clauses]
        make, brk = [0] * (n + 1), [0] * (n + 1)

        def account(i, sign):
            c = clauses[i]
            if true_count[i] == 0:
                for lit in c:
                    make[abs(lit)] += sign
            elif true_count[i] == 1:
                for lit in c:
                    if value[abs(lit)] == (lit > 0):
                        brk[abs(lit)] += sign
                        break

        for i in range(len(clauses)):
            account(i, 1)
        unsat = sum(1 for k in true_count if k == 0)
        for _ in range(max_flips):
            if res.best_unsat is None or unsat < res.best_unsat:
                res.best_unsat = unsat
            if unsat == 0:
                res.sat, res.model = True, value[:]
                res.seconds = time.perf_counter() - t0
                return res
            best, top = [], None
            for v in range(1, n + 1):
                score = make[v] - brk[v]
                if top is None or score > top:
                    best, top = [v], score
                elif score == top:
                    best.append(v)
            v = rng.choice(best)
            for i in occurs[v]:
                account(i, -1)
            value[v] = not value[v]
            for i in occurs[v]:
                before = true_count[i]
                for lit in clauses[i]:
                    if abs(lit) == v:
                        true_count[i] += 1 if value[v] == (lit > 0) else -1
                unsat += (true_count[i] == 0) - (before == 0)
                account(i, 1)
            res.flips += 1
    res.seconds = time.perf_counter() - t0
    return res
