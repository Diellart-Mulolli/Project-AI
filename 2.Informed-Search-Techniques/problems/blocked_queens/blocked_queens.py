"""Blocked N-Queens - A* search (Detyra 2, task 1).

Place n queens on an n x n board so that no two attack each other and no queen stands on a
blocked square. Problem page:
https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml

Assignment
  - solve the problem with A*
  - define at least three heuristics
  - propose an admissible heuristic based on the results of #2

Two versions
  positions (default)  a blocked square only forbids that square; attacks pass over it, as on
                       the problem page. Every solution has exactly one queen per row and column.
  walls (--walls)      a blocked square also stops attacks, like a wall. Two queens on the same
                       row, column or diagonal attack only when no blocked square lies between
                       them, so a row or column can hold several queens.

Both versions in one model: every row, column, diagonal and anti-diagonal is cut into
*segments*. In the positions version a segment is the whole line; in the walls version the
blocked squares cut the line, and a segment is a run of free squares between them. Two queens
attack each other exactly when they share a segment.

Model (complete-state repair formulation)
  State     : positions: rows = (r_1, ..., r_n), the queen of column c on row r_c
              walls:     the set of the n queen squares (a sorted tuple)
  Initial   : every queen on the first free square of its column, from the top (both versions)
  Action    : positions: move one queen to another free row of its column
              walls:     move one queen to any free, empty square
              step cost 1
  Goal      : no two queens share a segment
  Path cost : the number of moves; A* finds the fewest moves to a solution.
              h*(s) = n - max over solutions G of |queens(s) & G|: every queen that is not on
              a square of G must move once, and once is enough.

Heuristics (estimates of the moves still needed)
  h0  0                                               uniform-cost search, the baseline
  h1  attacking pairs                                 not admissible
  h2  queens under attack                             not admissible
  h3  segment excess: sum over all segments of (queens in it - 1)+     not admissible
  h4  max(matching, row, column, diagonal and anti-diagonal excess)   admissible
      - every attacking pair needs at least one of its two queens moved, so the number of
        moves is at least the size of any matching in the conflict graph;
      - one move takes one queen out of one segment per direction and into one other, so it
        lowers the excess of each direction by at most 1, and in a solution every excess is 0.

Searches compared (course section 4)
  A*                    f = g + h; optimal with an admissible h
  greedy best-first     f = h only; usually fewer expansions, no optimality guarantee
  effective branching factor b*: N + 1 = 1 + b* + ... + b*^d for N generated states and a
  solution at depth d; the heuristic with the smaller b* is the better one
Min-conflicts (course section 6, positions version): the same board as a CSP, one variable per
column with the free rows as its domain and a "no attack" constraint for every pair of columns,
solved by local search instead of A*.

Input format (ASP facts, as on the problem page): num(1). ... num(n). block(i,j).
Output: queen(i,j). for every queen, i = row and j = column, both counted from 1.

Usage
  python3 problems/blocked_queens/blocked_queens.py                                # the page's 4 x 4 example
  python3 problems/blocked_queens/blocked_queens.py --walls                        # same board, walls version
  python3 problems/blocked_queens/blocked_queens.py --n 8 --blocked 0.15 --seed 1 --heuristic all
  python3 problems/blocked_queens/blocked_queens.py --n 8 --greedy                 # greedy best-first instead of A*
  python3 problems/blocked_queens/blocked_queens.py --n 100 --min-conflicts         # the board as a CSP, min-conflicts
  python3 problems/blocked_queens/blocked_queens.py --experiment                   # h vs h*, A* and greedy with h0..h4
"""
import argparse
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                    # make `search` importable

from csp.solver import CSP, Constraint, min_conflicts                      # noqa: E402
from search.astar import astar, effective_branching_factor, greedy_best_first  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLE = os.path.join(HERE, "instances", "example_4.lp")
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))   # row, column, diagonal, anti-diagonal


class BlockedQueens:
    """An n x n board with blocked squares (0-based inside the code) in one of the two versions."""

    def __init__(self, n, blocked=(), walls=False):
        self.n = n
        self.walls = walls
        self.blocked = frozenset(blocked)
        self.free = [(r, c) for r in range(n) for c in range(n) if (r, c) not in self.blocked]
        self.free_rows = [tuple(r for r in range(n) if (r, c) not in self.blocked) for c in range(n)]
        if any(not rows for rows in self.free_rows):
            raise ValueError("a column has no free square")
        self.segment = self._segments()          # segment[d][square] -> id of its segment in direction d

    def _segments(self):
        n, seg = self.n, []
        for d, (dr, dc) in enumerate(DIRECTIONS):
            ids, counter = {}, 0
            starts = [(r, c) for r in range(n) for c in range(n)
                      if not (0 <= r - dr < n and 0 <= c - dc < n)]     # first square of each line
            for r, c in starts:
                counter += 1
                while 0 <= r < n and 0 <= c < n:
                    if (r, c) in self.blocked:
                        if self.walls:
                            counter += 1                              # a wall starts a new segment
                    else:
                        ids[(r, c)] = counter
                    r, c = r + dr, c + dc
            seg.append(ids)
        return seg

    # ---- reading and writing ASP facts
    @classmethod
    def parse(cls, text, walls=False):
        """Read num(k). facts (or num(a..b).) and block(i,j). facts, both 1-based."""
        nums = set()
        for a, b in re.findall(r"num\(\s*(\d+)\s*\.\.\s*(\d+)\s*\)", text):
            nums.update(range(int(a), int(b) + 1))
        nums.update(int(k) for k in re.findall(r"num\(\s*(\d+)\s*\)", text))
        blocks = [(int(i) - 1, int(j) - 1) for i, j in re.findall(r"block\(\s*(\d+)\s*,\s*(\d+)\s*\)", text)]
        if not nums:
            raise ValueError("no num(...) facts found")
        return cls(max(nums), blocks, walls)

    @classmethod
    def from_file(cls, path, walls=False):
        with open(path, encoding="utf-8") as fh:
            return cls.parse(fh.read(), walls)

    def to_facts(self):
        lines = [" ".join(f"num({k})." for k in range(1, self.n + 1))]
        lines += [f"block({r + 1},{c + 1})." for r, c in sorted(self.blocked)]
        return "\n".join(lines) + "\n"

    def answer(self, state):
        squares = sorted(self.queens(state), key=lambda rc: (rc[1], rc[0]))
        return " ".join(f"queen({r + 1},{c + 1})." for r, c in squares)

    # ---- the search problem
    def queens(self, state):
        return [(r, c) for c, r in enumerate(state)] if not self.walls else list(state)

    def initial(self):
        rows = tuple(rows[0] for rows in self.free_rows)
        return rows if not self.walls else tuple(sorted((r, c) for c, r in enumerate(rows)))

    def successors(self, state):
        if not self.walls:
            for c in range(self.n):
                current = state[c]
                for r in self.free_rows[c]:
                    if r != current:
                        yield ((current, c), (r, c)), state[:c] + (r,) + state[c + 1:], 1
        else:
            occupied = set(state)
            for i, q in enumerate(state):
                rest = state[:i] + state[i + 1:]
                for sq in self.free:
                    if sq not in occupied:
                        yield (q, sq), tuple(sorted(rest + (sq,))), 1

    def conflicts(self, state):
        """Pairs (i, j) of queens, by their index in queens(state), that share a segment."""
        qs = self.queens(state)
        pairs = []
        for ids in self.segment:
            groups = {}
            for i, q in enumerate(qs):
                groups.setdefault(ids[q], []).append(i)
            for members in groups.values():
                for a in range(len(members)):
                    for b in range(a + 1, len(members)):
                        pairs.append((members[a], members[b]))
        return pairs

    def excesses(self, state):
        """Queens minus occupied segments, for rows, columns, diagonals and anti-diagonals."""
        qs = self.queens(state)
        return tuple(len(qs) - len({ids[q] for q in qs}) for ids in self.segment)

    def is_goal(self, state):
        return not any(self.excesses(state))

    # ---- heuristics
    def h0(self, state):
        return 0

    def h1(self, state):
        """Attacking pairs."""
        return len(self.conflicts(state))

    def h2(self, state):
        """Queens under attack."""
        return len({q for pair in self.conflicts(state) for q in pair})

    def h3(self, state):
        """Sum of the segment excesses over all four directions."""
        return sum(self.excesses(state))

    def matching(self, state):
        """Size of a greedy maximal matching in the conflict graph."""
        used, size = set(), 0
        for a, b in self.conflicts(state):
            if a not in used and b not in used:
                used.update((a, b))
                size += 1
        return size

    def h4(self, state):
        """Admissible: max(matching, excess of each direction)."""
        return max(self.matching(state), *self.excesses(state))

    def heuristic(self, name):
        return getattr(self, name)

    # ---- all solutions, a random solution, random boards
    def solutions(self, limit=None):
        """Every set of n non-attacking queens on free squares (squares in row-major order)."""
        n, free, out, chosen = self.n, self.free, [], []
        used = [set() for _ in DIRECTIONS]

        def place(start):
            if limit is not None and len(out) >= limit:
                return
            if len(chosen) == n:
                out.append(tuple(chosen))
                return
            for k in range(start, len(free) - (n - len(chosen)) + 1):
                sq = free[k]
                ids = [seg[sq] for seg in self.segment]
                if any(i in u for i, u in zip(ids, used)):
                    continue
                for i, u in zip(ids, used):
                    u.add(i)
                chosen.append(sq)
                place(k + 1)
                chosen.pop()
                for i, u in zip(ids, used):
                    u.discard(i)

        place(0)
        return out

    def true_cost(self, state, solutions):
        """h*(state): queens that are not on the squares of the closest solution."""
        qs = set(self.queens(state))
        return self.n - max(len(qs & set(g)) for g in solutions)

    def random_state(self, rng):
        if not self.walls:
            return tuple(rng.choice(rows) for rows in self.free_rows)
        return tuple(sorted(rng.sample(self.free, self.n)))

    @classmethod
    def random(cls, n, density, rng, walls=False):
        """A random board with a solution in both versions: plant an ordinary n-queens solution
        (one per row and column, so it also holds with walls), then block other squares."""
        planted = _random_n_queens(n, rng)
        queens = {(r, c) for c, r in enumerate(planted)}
        blocked = [(r, c) for r in range(n) for c in range(n)
                   if (r, c) not in queens and rng.random() < density]
        return cls(n, blocked, walls)

    def with_walls(self, walls):
        return BlockedQueens(self.n, self.blocked, walls)

    def show(self, state):
        qs = set(self.queens(state))
        return "\n".join(" ".join("Q" if (r, c) in qs else ("#" if (r, c) in self.blocked else ".")
                                  for c in range(self.n)) for r in range(self.n))


def _random_n_queens(n, rng):
    rows, used_r, used_d, used_a = [], set(), set(), set()

    def place(c):
        if c == n:
            return True
        options = list(range(n))
        rng.shuffle(options)
        for r in options:
            if r in used_r or r - c in used_d or r + c in used_a:
                continue
            used_r.add(r), used_d.add(r - c), used_a.add(r + c), rows.append(r)
            if place(c + 1):
                return True
            used_r.discard(r), used_d.discard(r - c), used_a.discard(r + c), rows.pop()
        return False

    place(0)
    return tuple(rows)


HEURISTICS = ("h0", "h1", "h2", "h3", "h4")
ADMISSIBLE = {"h0", "h4"}
VERSION = {False: "positions", True: "walls"}


def solve(problem, heuristic="h4", budget=200_000, search="astar", trace=None):
    run = astar if search == "astar" else greedy_best_first
    return run(problem.initial(), problem.successors, problem.is_goal, problem.heuristic(heuristic),
               budget, trace=trace)


def branching(result):
    return effective_branching_factor(result.generated, result.cost) if result.found else None


# ---------------------------------------------------------------- the board as a CSP

class NoAttack(Constraint):
    """Columns a and b: their queens share no row and no diagonal (positions version)."""

    def consistent(self, asg):
        a, b = self.scope
        if a not in asg or b not in asg:
            return True
        return asg[a] != asg[b] and abs(asg[a] - asg[b]) != b - a

    def revise(self, domains):
        changed = set()
        for x, y in (self.scope, self.scope[::-1]):
            keep = {r for r in domains[x] if any(r != w and abs(r - w) != abs(x - y) for w in domains[y])}
            if not keep:
                return None
            if keep != domains[x]:
                domains[x] = keep
                changed.add(x)
        return changed


def to_csp(problem):
    """Variables: the columns; domains: their free rows; constraints: NoAttack for every pair."""
    if problem.walls:
        raise ValueError("the column CSP fits the positions version only")
    p = CSP({c: problem.free_rows[c] for c in range(problem.n)})
    for a in range(problem.n):
        for b in range(a + 1, problem.n):
            p.add(NoAttack((a, b)))
    return p


def solve_min_conflicts(problem, seed=1, max_steps=20_000):
    res = min_conflicts(to_csp(problem), random.Random(seed), max_steps)
    rows = tuple(res.solution[c] for c in range(problem.n)) if res.solution else None
    return rows, res


# ---------------------------------------------------------------- the experiment

def admissibility_table(problem, samples=2000, rng=None, names=("h1", "h2", "h3", "h4")):
    """Random states of the board: share each h overestimates h*, worst h - h*, mean h/h*."""
    rng = rng or random.Random(1)
    solutions = problem.solutions()
    states = {problem.random_state(rng) for _ in range(samples)} | {problem.initial()}
    exact = {s: problem.true_cost(s, solutions) for s in states}
    rows = []
    for name in names:
        h = problem.heuristic(name)
        over = worst = counted = 0
        ratio = 0.0
        for s, d in exact.items():
            v = h(s)
            if v > d:
                over += 1
                worst = max(worst, v - d)
            if d:
                ratio += v / d
                counted += 1
        rows.append((name, over / len(exact), worst, ratio / max(counted, 1)))
    return len(exact), len(solutions), rows


def experiment(seed=1, sizes=(5, 6, 7), boards=2):
    for walls in (False, True):
        rng = random.Random(seed)
        print(f"== {VERSION[walls]} version: h compared with the exact h* on random states")
        print(f"{'board':<10}{'states':>7}{'solutions':>10}  {'h':<4}{'overestimates':>14}"
              f"{'worst h - h*':>14}{'mean h/h*':>11}")
        for n in sizes:
            for k in range(boards):
                problem = BlockedQueens.random(n, 0.15, rng, walls)
                states, sols, table = admissibility_table(problem, rng=rng)
                for i, (name, share, worst, ratio) in enumerate(table):
                    first = i == 0
                    print(f"{f'n={n} #{k + 1}' if first else '':<10}{states if first else '':>7}"
                          f"{sols if first else '':>10}  {name:<4}{share:>14.1%}{worst:>14}{ratio:>11.2f}")
        print()
        compare(walls, seed=seed)
        print()
    min_conflicts_demo(seed=seed)


def compare(walls, seed=1, sizes=None, boards=2, budget=None):
    """The walls version has n x (free squares - n) moves per state instead of about n x n,
    so it gets smaller boards and a smaller budget."""
    sizes = sizes or ((5, 6, 7) if walls else (6, 8, 10))
    budget = budget or (5_000 if walls else 20_000)
    rng = random.Random(seed)
    print(f"== {VERSION[walls]} version: A* and greedy best-first from the initial board "
          f"(moves, * = optimal; expanded; b* = effective branching factor; budget {budget:,})")
    print(f"{'board':<10}{'h':<4}{'A* moves':>9}{'expanded':>10}{'b*':>7}{'greedy moves':>14}{'expanded':>10}{'b*':>7}")
    for n in sizes:
        for k in range(boards):
            problem = BlockedQueens.random(n, 0.15, rng, walls)
            astar_runs = {name: solve(problem, name, budget) for name in HEURISTICS}
            greedy_runs = {name: solve(problem, name, budget, "greedy") for name in HEURISTICS[1:]}
            best = astar_runs["h4"].cost if astar_runs["h4"].found else None
            for i, name in enumerate(HEURISTICS):
                cells = []
                for r in (astar_runs[name], greedy_runs.get(name)):
                    if r is None:
                        cells += ["", "", ""]
                    elif r.found:
                        cells += [f"{r.cost}{'*' if r.cost == best else ' '}", f"{r.expanded:,}", f"{branching(r):.2f}"]
                    else:
                        cells += ["budget", f"{r.expanded:,}", ""]
                print(f"{f'n={n} #{k + 1}' if i == 0 else '':<10}{name:<4}{cells[0]:>9}{cells[1]:>10}{cells[2]:>7}"
                      f"{cells[3]:>14}{cells[4]:>10}{cells[5]:>7}")


def min_conflicts_demo(sizes=(8, 20, 50, 100), seed=1):
    print("== positions version as a CSP, min-conflicts (random boards, 15 % blocked)")
    print(f"{'n':>5}{'steps':>9}{'conflicts left':>16}{'seconds':>9}")
    for n in sizes:
        problem = BlockedQueens.random(n, 0.15, random.Random(seed))
        rows, res = solve_min_conflicts(problem, seed)
        ok = rows is not None and problem.is_goal(rows)
        print(f"{n:>5}{res.steps:>9,}{res.conflicts:>16}{res.seconds:>9.2f}" + ("  solved" if ok else ""))


# ---------------------------------------------------------------- command line

def main(argv=None):
    ap = argparse.ArgumentParser(description="Blocked N-Queens with A*")
    ap.add_argument("file", nargs="?", help="ASP facts num(..). block(i,j).; default: the page's example")
    ap.add_argument("--walls", action="store_true", help="blocked squares also stop attacks")
    ap.add_argument("--n", type=int, help="generate a random n x n board instead")
    ap.add_argument("--blocked", type=float, default=0.15, help="share of blocked squares (random board)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--heuristic", default="h4", choices=list(HEURISTICS) + ["all"])
    ap.add_argument("--budget", type=int, default=200_000, help="most states A* may expand")
    ap.add_argument("--greedy", action="store_true", help="greedy best-first search (f = h) instead of A*")
    ap.add_argument("--min-conflicts", action="store_true", help="solve the board as a CSP with min-conflicts")
    ap.add_argument("--experiment", action="store_true", help="h vs h* tables, A* and greedy with every heuristic")
    ap.add_argument("--facts", action="store_true", help="print the instance as ASP facts and stop")
    args = ap.parse_args(argv)

    if args.experiment:
        experiment(seed=args.seed)
        return 0
    if args.n:
        problem = BlockedQueens.random(args.n, args.blocked, random.Random(args.seed), args.walls)
    else:
        problem = BlockedQueens.from_file(args.file or EXAMPLE, args.walls)
    if args.facts:
        print(problem.to_facts(), end="")
        return 0

    print(f"Board {problem.n} x {problem.n}, {len(problem.blocked)} blocked squares (#), "
          f"{VERSION[problem.walls]} version\n")
    print(problem.show(problem.initial()) + "\n  initial board\n")
    if args.min_conflicts:
        rows, res = solve_min_conflicts(problem, args.seed)
        print(f"Min-conflicts: {res.steps:,} steps, {res.conflicts} conflicts left, {res.seconds:.2f} s")
        if rows:
            if problem.n <= 30:
                print("\n" + problem.show(rows))
            print(problem.answer(rows))
        return 0
    names = list(HEURISTICS) if args.heuristic == "all" else [args.heuristic]
    search = "greedy" if args.greedy else "astar"
    last = None
    for name in names:
        r = solve(problem, name, args.budget, search)
        tag = "admissible" if name in ADMISSIBLE else "not admissible"
        head = f"{'Greedy best-first' if args.greedy else 'A*'} with {name} ({tag}): "
        if r.found:
            last = r
            print(head + f"{r.cost} moves, expanded {r.expanded:,}, generated {r.generated:,}, "
                  f"b* = {branching(r)}, max frontier {r.max_frontier:,}, {r.seconds:.3f} s")
        else:
            print(head + ("budget used up" if r.stopped else "no solution") + f" after {r.expanded:,} expansions")
    if last:
        print("\n" + problem.show(last.goal))
        print(problem.answer(last.goal))
    return 0


if __name__ == "__main__":
    sys.exit(main())
