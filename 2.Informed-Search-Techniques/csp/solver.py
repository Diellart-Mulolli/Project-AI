"""Constraint satisfaction: backtracking with forward checking, MRV and AC-3.

A CSP is a set of variables, each with a finite domain, and constraints on subsets of them.
Every constraint offers two operations:
  consistent(assignment)  does the partial assignment break the constraint? (plain backtracking)
  revise(domains)         remove the values that have no support; returns the variables whose
                          domain shrank, or None when a domain becomes empty

Methods
  bt      plain backtracking: fixed variable order, a value is kept if no constraint on the
          variable is broken by the assignment so far
  fc      forward checking: after each assignment revise the constraints of that variable once
  fc+mrv  forward checking + MRV: branch on the variable with the fewest values left
          (minimum remaining values; ties: the one in most constraints)
  mac     MRV + maintaining arc consistency: after each assignment run AC-3 (generalised to
          n-ary constraints) until no domain changes

min_conflicts() is the local-search alternative: start from a complete assignment, then
repeatedly take a variable of a violated constraint and give it the value with the fewest
violations (the min-conflict heuristic).
"""
import random
import time
from collections import deque


class Constraint:
    def __init__(self, scope):
        self.scope = tuple(scope)

    def consistent(self, assignment):
        raise NotImplementedError

    def revise(self, domains):
        raise NotImplementedError

    def violations(self, assignment):
        """How badly a complete assignment breaks the constraint (0 = satisfied)."""
        return 0 if self.consistent(assignment) else 1


class AllDifferent(Constraint):
    """No two variables of the scope take the same value."""

    def violations(self, assignment):
        count = {}
        for v in self.scope:
            if v in assignment:
                count[assignment[v]] = count.get(assignment[v], 0) + 1
        return sum(k * (k - 1) // 2 for k in count.values())       # pairs with the same value

    def consistent(self, assignment):
        seen = set()
        for v in self.scope:
            if v in assignment:
                if assignment[v] in seen:
                    return False
                seen.add(assignment[v])
        return True

    def revise(self, domains):
        changed, done = set(), set()
        while True:
            fixed = [v for v in self.scope if len(domains[v]) == 1 and v not in done]
            if not fixed:
                return changed
            for v in fixed:
                done.add(v)
                value = next(iter(domains[v]))
                for w in self.scope:
                    if w != v and value in domains[w]:
                        domains[w] = domains[w] - {value}
                        if not domains[w]:
                            return None
                        changed.add(w)


class SumAllDifferent(Constraint):
    """The scope takes different values that add up to `total` (a Killer Sudoku cage)."""

    def __init__(self, scope, total):
        super().__init__(scope)
        self.total = total

    def violations(self, assignment):
        values = [assignment[v] for v in self.scope if v in assignment]
        same = sum(k * (k - 1) // 2 for k in (values.count(x) for x in set(values)))
        off = abs(self.total - sum(values)) if len(values) == len(self.scope) else 0
        return same + off                                         # repeated digits + distance to the sum

    def consistent(self, assignment):
        values = [assignment[v] for v in self.scope if v in assignment]
        if len(set(values)) < len(values):
            return False
        free = len(self.scope) - len(values)
        rest = self.total - sum(values)
        unused = sorted(set(range(1, 10)) - set(values))
        if free == 0:
            return rest == 0
        if len(unused) < free:
            return False
        return sum(unused[:free]) <= rest <= sum(unused[-free:])

    def revise(self, domains):
        """Generalised arc consistency by enumeration: keep the values that appear in at least
        one combination of different values, taken from the domains, with the right sum."""
        order = sorted(self.scope, key=lambda v: len(domains[v]))
        lists = [sorted(domains[v]) for v in order]
        support = [set() for _ in order]
        chosen = []

        def extend(i, rest):
            if i == len(order):
                if rest == 0:
                    for k, val in enumerate(chosen):
                        support[k].add(val)
                return
            remaining = len(order) - i - 1
            for val in lists[i]:
                if val in chosen or val > rest:
                    continue
                if rest - val < remaining:             # the others need at least 1 each
                    break
                chosen.append(val)
                extend(i + 1, rest - val)
                chosen.pop()

        extend(0, self.total)
        changed = set()
        for v, sup in zip(order, support):
            if not sup:
                return None
            if sup != domains[v]:
                domains[v] = domains[v] & sup
                changed.add(v)
        return changed


class CSP:
    def __init__(self, domains):
        self.domains = {v: set(d) for v, d in domains.items()}
        self.variables = list(domains)
        self.constraints = []
        self.of = {v: [] for v in domains}       # variable -> its constraints

    def add(self, constraint):
        self.constraints.append(constraint)
        for v in constraint.scope:
            self.of[v].append(constraint)


class Result:
    def __init__(self):
        self.solutions = []
        self.nodes = 0                  # values tried
        self.fails = 0                  # values rejected (by a check or by propagation)
        self.stopped = False
        self.seconds = 0.0

    @property
    def solution(self):
        return self.solutions[0] if self.solutions else None


def ac3(csp, domains, queue=None):
    """Revise constraints until nothing changes. False when a domain becomes empty."""
    queue = deque(csp.constraints if queue is None else queue)
    waiting = set(id(c) for c in queue)
    while queue:
        c = queue.popleft()
        waiting.discard(id(c))
        changed = c.revise(domains)
        if changed is None:
            return False
        for v in changed:
            for other in csp.of[v]:
                if other is not c and id(other) not in waiting:
                    queue.append(other)
                    waiting.add(id(other))
    return True


def forward_check(csp, domains, var):
    for c in csp.of[var]:
        if c.revise(domains) is None:
            return False
    return True


def solve(csp, method="mac", order=None, value_order=None, limit=1, budget=None, fixed=None,
          trace=None, trace_limit=5000):
    """Search for up to `limit` solutions.

    order = static variable order for bt / fc; value_order(var, values) -> list = the order in
    which values are tried; fixed = {var: value} placed before the search starts (they are not
    search nodes): plain backtracking only checks them, fc / fc+mrv forward-check from each of
    them, mac runs AC-3 on the whole CSP. trace = a list that receives the search events in
    order (at most trace_limit): (var, value, True) value kept, (var, value, False) value
    rejected, (var, None, None) the variable is unassigned again when the search backs up."""
    t0 = time.perf_counter()
    res = Result()
    order = list(order or csp.variables)
    use_mrv = method in ("fc+mrv", "mac")
    domains = {v: set(d) for v, d in csp.domains.items()}
    assignment = dict(fixed or {})
    for v, val in assignment.items():
        domains[v] = {val}
    ok = True
    if method == "bt":
        ok = all(c.consistent(assignment) for v in assignment for c in csp.of[v])
    elif method == "mac":
        ok = ac3(csp, domains)
    else:
        ok = all(forward_check(csp, domains, v) for v in assignment)
    if not ok:
        res.seconds = time.perf_counter() - t0
        return res

    def pick(doms):
        if use_mrv:
            free = [v for v in order if v not in assignment]
            return min(free, key=lambda v: (len(doms[v]), -len(csp.of[v])))
        return next(v for v in order if v not in assignment)

    order += [v for v in assignment if v not in order]

    def search(doms):
        if len(assignment) == len(order):
            res.solutions.append(dict(assignment))
            return len(res.solutions) >= limit
        var = pick(doms)
        values = sorted(doms[var])
        if value_order:
            values = value_order(var, values)
        for val in values:
            if budget is not None and res.nodes >= budget:
                res.stopped = True
                return True
            res.nodes += 1
            assignment[var] = val
            if method == "bt":
                ok = all(c.consistent(assignment) for c in csp.of[var])
                new = doms
            else:
                new = {v: d.copy() for v, d in doms.items()}
                new[var] = {val}
                ok = ac3(csp, new, csp.of[var]) if method == "mac" else forward_check(csp, new, var)
            note(var, val, ok)
            if ok:
                if search(new):
                    return True
            else:
                res.fails += 1
            del assignment[var]
            if ok:
                note(var, None, None)
        return False

    def note(var, val, ok):
        if trace is not None and len(trace) < trace_limit:
            trace.append((var, val, ok))

    search(domains)
    res.seconds = time.perf_counter() - t0
    return res


class MinConflictsResult:
    def __init__(self):
        self.solution = None
        self.assignment = None
        self.steps = 0
        self.conflicts = None               # total violations at the end (0 = solved)
        self.history = []                   # total violations after each step
        self.seconds = 0.0


def min_conflicts(csp, rng=None, max_steps=10_000, fixed=None, walk=0.02):
    """Min-conflicts local search. `fixed` variables keep their value; with probability `walk`
    a random value is chosen instead of the best one, to leave plateaus."""
    t0 = time.perf_counter()
    rng = rng or random.Random(1)
    res = MinConflictsResult()
    fixed = dict(fixed or {})
    assignment = {v: fixed.get(v, rng.choice(sorted(csp.domains[v]))) for v in csp.variables}
    free = [v for v in csp.variables if v not in fixed]
    viol = {id(c): c.violations(assignment) for c in csp.constraints}
    weight = {v: sum(viol[id(c)] for c in csp.of[v]) for v in csp.variables}
    total = sum(viol.values())
    res.history.append(total)
    while total > 0 and res.steps < max_steps:
        conflicted = [v for v in free if weight[v] > 0]
        if not conflicted:
            break
        var = rng.choice(conflicted)
        values = sorted(csp.domains[var])
        if rng.random() < walk:
            best = rng.choice(values)
        else:
            scores = []
            for val in values:
                assignment[var] = val
                scores.append(sum(c.violations(assignment) for c in csp.of[var]))
            low = min(scores)
            best = rng.choice([val for val, sc in zip(values, scores) if sc == low])
        assignment[var] = best
        touched = set()
        for c in csp.of[var]:
            new = c.violations(assignment)
            total += new - viol[id(c)]
            viol[id(c)] = new
            touched.update(c.scope)
        for w in touched:
            weight[w] = sum(viol[id(c)] for c in csp.of[w])
        res.steps += 1
        res.history.append(total)
    res.assignment = assignment
    res.conflicts = total
    if total == 0:
        res.solution = dict(assignment)
    res.seconds = time.perf_counter() - t0
    return res
