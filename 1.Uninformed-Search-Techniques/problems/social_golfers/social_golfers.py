"""Social Golfers Problem - solver: depth-first search (DFS) with backtracking.

n = g * p golfers play once a week in g groups of p players. Schedule w weeks so
that no two golfers play in the same group more than once.
Assignment instance: n = 32 golfers, g = 8 groups, p = 4 players per group.

Model
  Variable   : x[w][k][s]  golfer placed in week w, group k, seat s
  Domain     : D = {0, ..., n-1}
  Constraints: C1  every golfer plays exactly once per week (a week is a partition)
               C2  two golfers share a group at most once over all weeks
  State      : partial schedule (weeks x groups x seats) + met[i] bitmask of the
               golfers i has already played with
  Initial    : only the fixed groups of golfer 0 (see symmetry breaking)
  Action     : put a golfer in the next free seat (week by week, group by group,
               seat by seat)
  Goal       : all W weeks filled and C1, C2 hold
  Objective  : maximise W; for a fixed W minimise
               f(S) = sum_{i<j} max(0, meet_S(i, j) - 1)      (goal: f(S) = 0)

Symmetry breaking (removes symmetric copies only, it is not a heuristic):
  * golfer 0 meets 3 new golfers every week, so after relabelling the golfers
    his group in week w is {0, 3w+1, 3w+2, 3w+3} -> group 0 of every week is fixed
  * seats inside a group are increasing (seats are interchangeable)
  * group k starts with the lowest golfer not yet placed in that week
Pruning (forward checking): when a group is closed, every golfer still unplaced in
that week must have at least p-1 unplaced golfers he has not met; otherwise backtrack.

Restarts (--restarts): the same DFS with backtracking, but at every node the candidate
golfers are tried in a random order, and a run that uses up --cutoff nodes is abandoned and
started again from the root with new random numbers. The order is random, not chosen by
looking at the state, so the search stays uninformed. Plain DFS with its fixed order
can stay stuck in one huge dead subtree (7 weeks: 400 million nodes); restarts leave it
after a few thousand nodes. A run that ends before the cutoff has searched the whole tree, so
"no solution" is still a proof; a run that is cut off proves nothing.

Usage
  python3 problems/social_golfers/social_golfers.py                 # how many weeks for 32 = 8 x 4 ?
  python3 problems/social_golfers/social_golfers.py --weeks 6       # schedule exactly 6 weeks
  python3 problems/social_golfers/social_golfers.py --weeks 7 --restarts   # 7 weeks: DFS with restarts
  python3 problems/social_golfers/social_golfers.py -g 4 -p 4       # another instance (16 golfers, 4 groups of 4)
  python3 problems/social_golfers/social_golfers.py --landscape     # size of the search space
"""
import argparse
import math
import random
import sys
import time
from itertools import combinations


class SearchLimit(Exception):
    """Raised when the node or time budget of the search is used up."""


class SocialGolfers:
    def __init__(self, groups=8, size=4, weeks=10):
        self.g, self.p, self.w = groups, size, weeks
        self.n = groups * size
        self.w_max = (self.n - 1) // (size - 1)
        self.nodes = 0
        self.backtracks = 0
        self.restarts = 0
        self.best = []                  # deepest prefix of complete weeks seen so far
        self.rng = None                 # None: fixed order (lowest golfer first); else random order

    # ---------------------------------------------------------------- search
    def solve(self, node_limit=None, time_limit=None):
        """DFS with backtracking. Returns a list of weeks, or None if none exists."""
        self.rng = None
        self.restarts = 0
        return self._run(node_limit, time.time() + time_limit if time_limit else math.inf)

    def solve_restarts(self, cutoff=20_000, time_limit=None, seed=1):
        """DFS with backtracking and restarts: random candidate order, at most `cutoff` nodes a run."""
        deadline = time.time() + time_limit if time_limit else math.inf
        nodes = backtracks = 0
        best = []
        self.restarts = 0
        while True:
            self.rng = random.Random(seed * 1_000_003 + self.restarts)
            try:
                return self._run(cutoff, deadline)
            except SearchLimit:
                if time.time() > deadline:
                    raise
                self.restarts += 1
            finally:
                nodes, backtracks = nodes + self.nodes, backtracks + self.backtracks
                best = max(best, self.best, key=len)
                self.nodes, self.backtracks, self.best = nodes, backtracks, best

    def _run(self, node_limit, deadline):
        """One DFS from the root; raises SearchLimit when the node or time budget is used up."""
        g, p, n, W = self.g, self.p, self.n, self.w
        self.nodes = self.backtracks = 0
        self.best = []
        if W == 0:
            return []
        if W > self.w_max:              # golfer 0 would need more than n-1 partners
            return None
        self._node_limit = node_limit or math.inf
        self._deadline = deadline
        self.full = (1 << n) - 1
        self.met = [0] * n                                    # met[i]: bitmask of partners
        self.used = [0] * W                                   # used[w]: golfers placed in week w
        self.sched = []                                       # sched[w][k]: list of golfers
        for wk in range(W):                                   # fixed group 0 of every week
            group = [0] + [(p - 1) * wk + i for i in range(1, p)]
            for a, b in combinations(group, 2):
                self.met[a] |= 1 << b
                self.met[b] |= 1 << a
            for x in group:
                self.used[wk] |= 1 << x
            self.sched.append([group])
        if g == 1:
            return self.sched
        self.sched[0].append([])
        return self.sched if self._dfs(0, 1, 0) else None

    def _dfs(self, wk, k, s):
        """Fill seat s of group k in week wk; returns True when a full schedule is found."""
        self.nodes += 1
        if self.nodes > self._node_limit or (self.nodes & 0xFFF == 0 and time.time() > self._deadline):
            raise SearchLimit
        g, p = self.g, self.p
        group = self.sched[wk][k]

        if s == p:                                            # group full -> next group
            k += 1
            if k == g:                                        # week full -> next week
                if wk + 1 > len(self.best):
                    self.best = [[grp[:] for grp in week] for week in self.sched[:wk + 1]]
                wk, k = wk + 1, 1
                if wk == self.w:
                    return True
            self.sched[wk].append([])
            if self._dfs(wk, k, 0):
                return True
            self.sched[wk].pop()
            return False

        used = self.used[wk]
        free = self.full & ~used
        if s == 0:
            cand = free & -free                               # lowest unplaced golfer
        else:
            cand = free & ~((1 << (group[-1] + 1)) - 1)       # increasing seats
            for m in group:
                cand &= ~self.met[m]                          # C2: never met before

        for low in self._order(cand):
            q = low.bit_length() - 1
            for m in group:                                   # place q
                self.met[m] |= low
                self.met[q] |= 1 << m
            group.append(q)
            self.used[wk] = used | low
            if (s + 1 < p or self._forward_check(wk)) and self._dfs(wk, k, s + 1):
                return True
            group.pop()                                       # backtrack: undo q
            for m in group:
                self.met[m] &= ~low
                self.met[q] &= ~(1 << m)
            self.used[wk] = used
            self.backtracks += 1
        return False

    def _order(self, cand):
        """The candidate golfers (one bit each): lowest first, or shuffled in a restart run."""
        bits = []
        while cand:
            low = cand & -cand
            cand ^= low
            bits.append(low)
        if self.rng:
            self.rng.shuffle(bits)
        return bits

    def _forward_check(self, wk):
        """Every golfer not yet placed in week wk needs p-1 compatible unplaced golfers."""
        rest = self.full & ~self.used[wk]
        r = rest
        while r:
            low = r & -r
            r ^= low
            if bin(rest & ~self.met[low.bit_length() - 1] & ~low).count("1") < self.p - 1:
                return False
        return True


# -------------------------------------------------------------------- objective
def objective(schedule, n):
    """f(S) = sum over pairs of the repeated meetings; 0 means no pair meets twice."""
    meet = {}
    for week in schedule:
        for group in week:
            for a, b in combinations(sorted(group), 2):
                meet[a, b] = meet.get((a, b), 0) + 1
    return sum(c - 1 for c in meet.values() if c > 1)


def is_valid(schedule, groups, size):
    n = groups * size
    for week in schedule:
        if len(week) != groups or any(len(grp) != size for grp in week):
            return False
        if sorted(x for grp in week for x in grp) != list(range(n)):   # C1
            return False
    return objective(schedule, n) == 0                                  # C2


# -------------------------------------------------------------------- landscape
def landscape(groups, size, weeks):
    n = groups * size
    pairs = n * (n - 1) // 2
    pairs_per_week = groups * size * (size - 1) // 2
    w_max = (n - 1) // (size - 1)
    partitions = math.factorial(n) // (math.factorial(size) ** groups * math.factorial(groups))
    # with golfer 0's group fixed, a week is a partition of the other n-p golfers
    rest = math.factorial(n - size) // (math.factorial(size) ** (groups - 1) * math.factorial(groups - 1))
    rows = [
        ("raw variables: n^(n*w)", n ** (n * weeks)),
        ("one permutation per week: (n!)^w", math.factorial(n) ** weeks),
        ("one partition per week: P^w", partitions ** weeks),
        ("golfer 0's groups fixed: P'^w", rest ** weeks),
    ]
    print(f"Instance: n = {n} golfers, g = {groups} groups, p = {size} per group, w = {weeks} weeks")
    print(f"  partitions of one week   P = n!/((p!)^g g!)                = {partitions:,}")
    print(f"  with golfer 0's group    P' = (n-p)!/((p!)^(g-1) (g-1)!)    = {rest:,}")
    print(f"  pairs of golfers C(n,2) = {pairs}, pairs used per week = {pairs_per_week}")
    print(f"  upper bound on weeks: floor((n-1)/(p-1)) = {w_max}  "
          f"({w_max} weeks use {w_max * pairs_per_week} of {pairs} pairs, "
          f"{w_max + 1} weeks would need {(w_max + 1) * pairs_per_week})")
    print("  search-space size:")
    for name, value in rows:
        print(f"    {name:36s} ~ 10^{math.log10(value):.1f}")


# -------------------------------------------------------------------- printing
def print_schedule(schedule):
    for i, week in enumerate(schedule, 1):
        print(f"  Week {i:2d}: " + " | ".join(",".join(f"{x}" for x in grp) for grp in week))


def run(groups, size, weeks, node_limit, time_limit, restarts=False, cutoff=20_000, seed=1):
    solver = SocialGolfers(groups, size, weeks)
    start = time.time()
    try:
        if restarts:
            result = solver.solve_restarts(cutoff, time_limit, seed)
        else:
            result = solver.solve(node_limit, time_limit)
        status = "SOLVED" if result is not None else "NO SOLUTION"
    except SearchLimit:
        result, status = None, "LIMIT REACHED"
    return solver, result, status, time.time() - start


def main(argv=None):
    ap = argparse.ArgumentParser(description="Social Golfers Problem with DFS + backtracking")
    ap.add_argument("-g", "--groups", type=int, default=8)
    ap.add_argument("-p", "--size", type=int, default=4)
    ap.add_argument("-w", "--weeks", type=int, help="schedule exactly this many weeks")
    ap.add_argument("--node-limit", type=int, default=None)
    ap.add_argument("--time-limit", type=float, default=20.0, help="seconds per run (default 20)")
    ap.add_argument("--landscape", action="store_true", help="only print the landscape")
    ap.add_argument("--restarts", action="store_true",
                    help="DFS with restarts: random candidate order, a new run every --cutoff nodes")
    ap.add_argument("--cutoff", type=int, default=20_000, help="nodes per restart run (default 20000)")
    ap.add_argument("--seed", type=int, default=1, help="random seed of the restarts (default 1)")
    args = ap.parse_args(argv)
    g, p = args.groups, args.size
    n = g * p
    w_max = (n - 1) // (p - 1)

    if args.landscape:
        landscape(g, p, args.weeks or w_max)
        return 0

    if args.weeks is not None:
        solver, result, status, dt = run(g, p, args.weeks, args.node_limit, args.time_limit,
                                         args.restarts, args.cutoff, args.seed)
        method = f"DFS with restarts (cutoff {args.cutoff:,}, seed {args.seed})" if args.restarts else "DFS"
        print(f"{n} golfers, {g} groups of {p}, {args.weeks} weeks, {method}: {status}  "
              f"nodes={solver.nodes:,} backtracks={solver.backtracks:,}"
              + (f" restarts={solver.restarts:,}" if args.restarts else "") + f" time={dt:.2f}s")
        shown = result or solver.best
        if shown:
            if not result:
                print(f"Deepest partial schedule reached ({len(shown)} complete weeks):")
            print_schedule(shown)
            print(f"  f(S) = {objective(shown, n)}  (repeated pairs)")
        return 0 if result else 1

    # no --weeks: how many weeks can the DFS schedule? (w = 1, 2, ... up to the bound)
    # Plain DFS first; from the first w it cannot finish on, DFS with restarts takes over.
    print(f"{n} golfers, {g} groups of {p}; upper bound floor((n-1)/(p-1)) = {w_max} weeks")
    best, method, restarts = None, "DFS", args.restarts
    for w in range(1, w_max + 1):
        while True:
            method = "DFS + restarts" if restarts else "DFS"
            solver, result, status, dt = run(g, p, w, args.node_limit, args.time_limit,
                                             restarts, args.cutoff, args.seed)
            print(f"  w = {w:2d}: {status:13s} {method:14s} nodes={solver.nodes:>12,} "
                  f"backtracks={solver.backtracks:>12,} time={dt:7.2f}s", flush=True)
            if result or status == "NO SOLUTION" or restarts:
                break
            restarts = True
        if not result:
            break
        best = result
    if best:
        print(f"\nLongest schedule found: {len(best)} weeks, f(S) = {objective(best, n)}")
        print_schedule(best)
    return 0


if __name__ == "__main__":
    sys.exit(main())
