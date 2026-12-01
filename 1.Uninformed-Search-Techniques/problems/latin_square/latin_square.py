"""Latin square - solvers: iterative deepening DFS (IDDFS) and backtracking.

Given n, print an n x n matrix filled with 1..n so that every number appears
exactly once in every row and in every column.

Model
  Variable   : every cell x[r][c], r, c in {0..n-1}
  Domain     : D = {1..n}
  Constraints: all-different in every row and in every column
  State      : the grid; cells are filled in row-major order, depth = filled cells
  Initial    : first row = 1..n and first column = 1..n (reduced Latin square:
               any Latin square can be brought to this form by permuting columns
               and rows, so no solvable case is lost - symmetry breaking)
  Action     : put in the next empty cell a value not used in its row and column
  Goal       : all n*n cells filled (every state in the tree is consistent)
  Objective  : minimise f(X) = sum_rows (n - #distinct) + sum_cols (n - #distinct);
               f(X) = 0  <=>  X is a Latin square

IDDFS runs a depth-limited DFS with limit L = 0, 1, 2, ... until a solution is found.
Backtracking is DFS without a depth limit: on a dead end (no legal value) it undoes
the last assignment and tries the next value. Both check the constraints after every
assignment (the empty cells left in the row must still have a legal value), so dead
branches are cut as early as possible.

Usage
  python3 problems/latin_square/latin_square.py 5                     # IDDFS and backtracking for n = 5
  python3 problems/latin_square/latin_square.py 6 --method iddfs      # only IDDFS
  python3 problems/latin_square/latin_square.py 20 --method backtracking
  python3 problems/latin_square/latin_square.py 5 --landscape
"""
import argparse
import math
import sys
import time

# number of reduced Latin squares R(n) (OEIS A000315); L(n) = n! (n-1)! R(n)
REDUCED = {1: 1, 2: 1, 3: 1, 4: 4, 5: 56, 6: 9408, 7: 16942080, 8: 535281401856,
           9: 377597570964258816, 10: 7580721483160132811489280,
           11: 5363937773277371298119673540771840}


class LatinSquare:
    def __init__(self, n, reduced=True):
        self.n = n
        self.grid = [[0] * n for _ in range(n)]
        self.all_values = ((1 << (n + 1)) - 1) & ~1  # bits 1..n
        self.row_used = [0] * n                 # bitmask of values used in each row
        self.col_used = [0] * n                 # bitmask of values used in each column
        if reduced:
            for c in range(n):
                self._set(0, c, c + 1)
            for r in range(1, n):
                self._set(r, 0, r + 1)
        self.cells = [(r, c) for r in range(n) for c in range(n) if self.grid[r][c] == 0]
        self.depth_needed = len(self.cells)     # depth of every goal node
        self.nodes = 0
        self.backtracks = 0

    def _set(self, r, c, v):
        self.grid[r][c] = v
        self.row_used[r] |= 1 << v
        self.col_used[c] |= 1 << v

    def _unset(self, r, c, v):
        self.grid[r][c] = 0
        self.row_used[r] &= ~(1 << v)
        self.col_used[c] &= ~(1 << v)

    def _values(self, r, c):
        busy = self.row_used[r] | self.col_used[c]
        return [v for v in range(1, self.n + 1) if not busy >> v & 1]

    def _row_ok(self, r, c):
        """Forward check after filling (r, c): every empty cell left in row r still has
        a legal value and every value missing in row r still fits in some empty cell."""
        missing = self.all_values & ~self.row_used[r]
        fits = 0
        for cc in range(c + 1, self.n):
            free = missing & ~self.col_used[cc]
            if not free:
                return False
            fits |= free
        return fits == missing

    # ------------------------------------------------------------ algorithms
    def depth_limited(self, depth, limit):
        """DFS that does not go below `limit`. Returns True, False or 'cutoff'."""
        self.nodes += 1
        if depth == self.depth_needed:
            return True                                       # goal
        if depth == limit:
            return "cutoff"
        r, c = self.cells[depth]
        cutoff = False
        for v in self._values(r, c):
            self._set(r, c, v)
            if self._row_ok(r, c):
                result = self.depth_limited(depth + 1, limit)
                if result is True:
                    return True
                cutoff |= result == "cutoff"
            self._unset(r, c, v)
            self.backtracks += 1
        return "cutoff" if cutoff else False

    def iddfs(self, node_limit=None):
        """Returns (solved, per-iteration node counts)."""
        per_iter = []
        for limit in range(self.depth_needed + 1):
            before = self.nodes
            result = self.depth_limited(0, limit)
            per_iter.append(self.nodes - before)
            if result is True:
                return True, per_iter
            if result is False:                               # whole tree seen: no solution
                return False, per_iter
            if node_limit and self.nodes > node_limit:
                return None, per_iter
        return False, per_iter

    def backtracking(self, depth=0):
        """Plain recursive backtracking (DFS without a depth limit)."""
        self.nodes += 1
        if depth == self.depth_needed:
            return True
        r, c = self.cells[depth]
        for v in self._values(r, c):
            self._set(r, c, v)
            if self._row_ok(r, c) and self.backtracking(depth + 1):
                return True
            self._unset(r, c, v)
            self.backtracks += 1
        return False


def objective(grid):
    n = len(grid)
    rows = sum(n - len(set(row)) for row in grid)
    cols = sum(n - len({grid[r][c] for r in range(n)}) for c in range(n))
    return rows + cols


def is_latin(grid):
    n = len(grid)
    want = set(range(1, n + 1))
    return all(set(row) == want for row in grid) and \
        all({grid[r][c] for r in range(n)} == want for c in range(n))


def landscape(n):
    print(f"Landscape for n = {n}:")
    print(f"  cells n^2 = {n * n}, free cells after fixing row 1 and column 1 = {(n - 1) ** 2}")
    rows = [
        ("every cell any value: n^(n^2)", n ** (n * n)),
        ("every row a permutation: (n!)^n", math.factorial(n) ** n),
        ("reduced form, free cells: n^((n-1)^2)", n ** ((n - 1) ** 2)),
    ]
    if n in REDUCED:
        rows += [("Latin squares L(n) = n!(n-1)!R(n)", math.factorial(n) * math.factorial(n - 1) * REDUCED[n]),
                 ("reduced Latin squares R(n)", REDUCED[n])]
    for label, value in rows:
        text = f"{value:,}" if value < 10 ** 12 else f"~10^{math.log10(value):.1f}"
        print(f"  {label:40s} {text}")


def show(grid):
    width = len(str(len(grid)))
    return "\n".join(" ".join(f"{v:>{width}}" for v in row) for row in grid)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Latin square with IDDFS and backtracking")
    ap.add_argument("n", type=int)
    ap.add_argument("--method", choices=["iddfs", "backtracking", "both"], default="both")
    ap.add_argument("--node-limit", type=int, default=20_000_000, help="stop IDDFS after this many nodes")
    ap.add_argument("--landscape", action="store_true")
    args = ap.parse_args(argv)
    n = args.n
    if n < 1:
        ap.error("n must be at least 1")
    sys.setrecursionlimit(max(1000, n * n + 100))

    if args.landscape:
        landscape(n)
        return 0

    methods = ["iddfs", "backtracking"] if args.method == "both" else [args.method]
    for method in methods:
        ls = LatinSquare(n)
        t = time.time()
        if method == "iddfs":
            solved, per_iter = ls.iddfs(args.node_limit)
            print(f"IDDFS (n = {n}): solution depth {ls.depth_needed}, {len(per_iter)} iterations, "
                  f"nodes={ls.nodes:,}, backtracks={ls.backtracks:,}, time={time.time() - t:.3f}s")
            print("  nodes per iteration: " + " ".join(str(k) for k in per_iter))
            if solved is None:
                print(f"  stopped after {args.node_limit:,} nodes (use --method backtracking for large n)\n")
                continue
        else:
            solved = ls.backtracking()
            print(f"Backtracking (n = {n}): nodes={ls.nodes:,}, backtracks={ls.backtracks:,}, "
                  f"time={time.time() - t:.3f}s")
        if solved:
            print(show(ls.grid))
            print(f"  f(X) = {objective(ls.grid)}\n")
        else:
            print("  no solution\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
