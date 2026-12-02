"""WalkSAT: local search over complete truth assignments.

Start from a random assignment. While some clause is false: pick a false clause at random;
with probability p flip a random variable of it (random walk), otherwise flip the variable of
that clause whose flip breaks the fewest clauses that are true now (greedy step). Stop at a
model or after `max_flips`. WalkSAT is incomplete: it can find a model but never prove that
there is none.
"""
import random
import time


class Result:
    def __init__(self):
        self.sat = None                 # True, or None if no model was found
        self.model = None
        self.flips = 0
        self.seconds = 0.0

    def __repr__(self):
        return f"Result({'SAT' if self.sat else 'unknown'}, flips={self.flips}, {self.seconds:.2f} s)"


def walksat(cnf, p=0.5, max_flips=100_000, seed=1):
    t0 = time.perf_counter()
    rng = random.Random(seed)
    res = Result()
    n = cnf.n_vars
    clauses = cnf.clauses
    value = [False] + [rng.random() < 0.5 for _ in range(n)]
    occurs = [[] for _ in range(n + 1)]
    for i, c in enumerate(clauses):
        for lit in c:
            occurs[abs(lit)].append(i)
    true_count = [sum(1 for lit in c if value[abs(lit)] == (lit > 0)) for c in clauses]
    unsat = {i for i, k in enumerate(true_count) if k == 0}

    def breaks(v):
        """Clauses that are true now and would become false if v flipped."""
        count = 0
        for i in occurs[v]:
            if true_count[i] == 1:
                for lit in clauses[i]:
                    if abs(lit) == v and value[v] == (lit > 0):
                        count += 1
                        break
        return count

    def flip(v):
        value[v] = not value[v]
        for i in occurs[v]:
            for lit in clauses[i]:
                if abs(lit) == v:
                    true_count[i] += 1 if value[v] == (lit > 0) else -1
            if true_count[i] == 0:
                unsat.add(i)
            else:
                unsat.discard(i)

    while res.flips < max_flips:
        if not unsat:
            res.sat, res.model = True, value[:]
            break
        clause = clauses[rng.choice(tuple(unsat))]
        if rng.random() < p:
            v = abs(rng.choice(clause))
        else:
            v = min((abs(lit) for lit in clause), key=lambda x: (breaks(x), rng.random()))
        flip(v)
        res.flips += 1
    else:
        if not unsat:
            res.sat, res.model = True, value[:]
    res.seconds = time.perf_counter() - t0
    return res
