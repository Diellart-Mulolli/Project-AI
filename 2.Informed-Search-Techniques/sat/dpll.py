"""DPLL: backtracking search over truth assignments with unit propagation.

Each step either propagates (a clause with all literals false but one forces that literal) or
decides (assigns a free variable, the decision opens a new level). On a conflict (a clause with
all literals false) DPLL undoes the newest decision level and tries the other value of that
decision; when both values of every decision have failed, the formula is unsatisfiable.

Unit propagation uses two watched literals per clause: a clause is looked at only when one of
its two watched literals becomes false, and then it either finds another literal to watch,
becomes unit, or is in conflict. Backtracking needs no work on the watches.

`on_step(kind, literal, value, clause)` is called after every decision ("decide") and every
flipped decision ("flip") once propagation is done, and at every conflict ("conflict"), with the
current value array and, for a conflict, the index of the clause that became false; a UI uses
it to replay and explain the search.

`decide(value)` may choose the next decision literal (problem-specific value ordering, e.g. "put
the next guest at the emptiest table"); it gets the current value array (None = unassigned)
and returns a literal or None. Otherwise the first free variable in `order` gets `polarity`.
"""
import time


class Result:
    def __init__(self):
        self.sat = None                 # True, False, or None when the budget ran out
        self.model = None               # list indexed by variable (index 0 unused)
        self.decisions = 0
        self.propagations = 0
        self.conflicts = 0
        self.seconds = 0.0

    def __repr__(self):
        what = {True: "SAT", False: "UNSAT", None: "unknown"}[self.sat]
        return (f"Result({what}, decisions={self.decisions}, propagations={self.propagations}, "
                f"conflicts={self.conflicts}, {self.seconds:.2f} s)")


def dpll(cnf, order=None, polarity=False, decide=None, max_conflicts=None, on_step=None):
    t0 = time.perf_counter()
    res = Result()
    n = cnf.n_vars
    value = [None] * (n + 1)
    clauses = [list(c) for c in cnf.clauses]
    watches = {}                        # literal -> indices of clauses watching it
    trail, levels = [], []              # assigned literals; trail length at each decision
    tried_both = []                     # per level: was the other value already tried?
    pending = []                        # literals to assign before searching
    failed = [None]                     # index of the clause of the last conflict

    def is_true(lit):
        v = value[abs(lit)]
        return None if v is None else (v == (lit > 0))

    for i, c in enumerate(clauses):
        c[:] = list(dict.fromkeys(c))   # drop repeated literals
        if len(c) == 1:
            pending.append(c[0])
        else:
            watches.setdefault(c[0], []).append(i)
            watches.setdefault(c[1], []).append(i)

    def assign(lit):
        value[abs(lit)] = lit > 0
        trail.append(lit)

    def propagate(start):
        """Unit propagation over the trail from position `start`; False on a conflict."""
        head = start
        while head < len(trail):
            false_lit = -trail[head]
            head += 1
            watching = watches.get(false_lit, [])
            keep = []
            conflict = False
            for k, ci in enumerate(watching):
                if conflict:
                    keep.append(ci)
                    continue
                c = clauses[ci]
                if c[0] == false_lit:
                    c[0], c[1] = c[1], c[0]
                other = c[0]
                if is_true(other):
                    keep.append(ci)
                    continue
                for j in range(2, len(c)):
                    if is_true(c[j]) is not False:
                        c[1], c[j] = c[j], c[1]
                        watches.setdefault(c[1], []).append(ci)
                        break
                else:
                    keep.append(ci)
                    state = is_true(other)
                    if state is None:
                        assign(other)
                        res.propagations += 1
                    elif state is False:
                        conflict = True
                        failed[0] = ci
            watches[false_lit] = keep
            if conflict:
                return False
        return True

    def undo_to(level):
        cut = levels[level]
        while len(trail) > cut:
            value[abs(trail.pop())] = None
        del levels[level:]
        del tried_both[level:]

    order = list(order) if order is not None else list(range(1, n + 1))
    seen = set(order)
    order += [v for v in range(1, n + 1) if v not in seen]
    cursor = 0

    # level 0: unit clauses and their consequences
    ok = True
    for lit in pending:
        state = is_true(lit)
        if state is False:
            ok = False
            break
        if state is None:
            assign(lit)
    if ok:
        ok = propagate(0)
    if not ok:
        res.sat = False
        res.seconds = time.perf_counter() - t0
        return res

    while True:
        # choose a decision
        lit = decide(value) if decide else None
        if lit is None:
            while cursor < len(order) and value[order[cursor]] is not None:
                cursor += 1
            if cursor == len(order):
                res.sat = True
                res.model = [bool(v) if v is not None else False for v in value]
                break
            lit = order[cursor] if polarity else -order[cursor]
        res.decisions += 1
        levels.append(len(trail))
        tried_both.append(False)
        assign(lit)
        start = len(trail) - 1
        while not propagate(start):
            if on_step:
                on_step("conflict", trail[levels[-1]] if levels else lit, value, failed[0])
            res.conflicts += 1
            if max_conflicts is not None and res.conflicts > max_conflicts:
                res.seconds = time.perf_counter() - t0
                return res
            # undo up to the newest decision whose other value is still untried
            while levels and tried_both[-1]:
                undo_to(len(levels) - 1)
            if not levels:
                res.sat = False
                res.seconds = time.perf_counter() - t0
                return res
            level = len(levels) - 1
            flipped = -trail[levels[level]]
            undo_to(level)
            levels.append(len(trail))
            tried_both.append(True)
            assign(flipped)
            start = len(trail) - 1
            lit = flipped
        if on_step:
            on_step("flip" if tried_both[-1] else "decide", lit, value, None)
        cursor = 0 if decide else cursor
    res.seconds = time.perf_counter() - t0
    return res
