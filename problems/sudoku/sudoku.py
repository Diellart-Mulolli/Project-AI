"""Sudoku - solver: breadth-first search (BFS) with backtracking.

Model
  Variable   : every empty cell (r, c), r, c in {0..8}
  Domain     : D(r, c) = {1..9}
  Constraints: all-different in each of the 27 units (9 rows, 9 columns, 9 boxes);
               the given clues cannot change
  State      : the 9x9 grid as an 81 character string ('0' = empty cell)
  Initial    : the puzzle
  Action     : write a digit in the next empty cell (row-major order) that does not
               already appear in its row, column or box
  Goal       : no empty cell left (every state in the tree is consistent, so a
               full grid is a solution)
  Objective  : minimise f(G) = sum over the 27 units of (9 - #different digits);
               f(G) = 0  <=>  G is solved

BFS + backtracking: the tree is expanded level by level (one level = one more
filled cell). A child is generated only if it respects the constraints, and a node
whose next empty cell has no legal digit is a dead end: that branch is abandoned
(backtracking) and BFS goes on with the rest of the frontier. Because all
solutions lie on the last level, BFS also proves whether the solution is unique.

Usage
  python problems/sudoku/sudoku.py                    # solve every built-in puzzle (easy, medium, hard)
  python problems/sudoku/sudoku.py hard               # only one level
  python problems/sudoku/sudoku.py --puzzle 0030206009...   # your own puzzle (81 chars, 0 or . = empty)
  python problems/sudoku/sudoku.py medium --levels    # also print how many nodes each BFS level has
"""
import argparse
import math
import os
import sys
import time
from collections import deque

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)                          # run as a script: make `problems` and `search` importable
from problems.sudoku.puzzles import PUZZLES  # noqa: E402

DIGITS = "123456789"
UNITS = ([[r * 9 + c for c in range(9)] for r in range(9)] +                      # rows
         [[r * 9 + c for r in range(9)] for c in range(9)] +                      # columns
         [[(br + r) * 9 + bc + c for r in range(3) for c in range(3)]             # boxes
          for br in (0, 3, 6) for bc in (0, 3, 6)])
PEERS = [tuple(sorted({j for u in UNITS if i in u for j in u} - {i})) for i in range(81)]


def parse(text):
    grid = "".join(ch for ch in text if ch in "0123456789.").replace(".", "0")
    if len(grid) != 81:
        raise ValueError(f"a puzzle needs 81 cells, got {len(grid)}")
    for i, d in enumerate(grid):
        if d != "0" and any(grid[j] == d for j in PEERS[i]):
            raise ValueError(f"the clues break the rules at cell {divmod(i, 9)}")
    return grid


def candidates(grid, i):
    used = {grid[j] for j in PEERS[i]}
    return [d for d in DIGITS if d not in used]


def objective(grid):
    """f(G) = sum over units of (9 - number of different digits)."""
    return sum(9 - len({grid[i] for i in unit} - {"0"}) for unit in UNITS)


class SudokuBFS:
    def __init__(self, puzzle, max_frontier=5_000_000):
        self.start = parse(puzzle)
        self.max_frontier = max_frontier
        self.generated = self.expanded = self.dead_ends = self.max_queue = 0
        self.level_sizes = []

    @staticmethod
    def next_cell(grid):
        """First empty cell in row-major order (fixed order, no heuristic)."""
        i = grid.find("0")
        return None if i < 0 else i

    def solve(self, all_solutions=True):
        """BFS level by level; returns the list of solutions found."""
        solutions = []
        frontier = deque([self.start])
        self.generated = 1
        self.level_sizes = [1]
        while frontier:
            nxt = deque()
            for grid in frontier:
                i = self.next_cell(grid)
                if i is None:                                 # goal test
                    solutions.append(grid)
                    if not all_solutions:
                        return solutions
                    continue
                self.expanded += 1
                children = candidates(grid, i)
                if not children:
                    self.dead_ends += 1                       # dead end -> backtrack
                    continue
                for d in children:
                    nxt.append(grid[:i] + d + grid[i + 1:])
                self.generated += len(children)
                if len(nxt) > self.max_frontier:
                    raise MemoryError(f"frontier larger than {self.max_frontier:,} states")
            frontier = nxt
            self.max_queue = max(self.max_queue, len(frontier))
            if frontier:
                self.level_sizes.append(len(frontier))
        return solutions


# -------------------------------------------------------------------- landscape
def landscape(grid):
    empty = [i for i in range(81) if grid[i] == "0"]
    naive = 9 ** len(empty)
    domains = math.prod(len(candidates(grid, i)) for i in empty)
    rows = math.prod(math.factorial(sum(grid[r * 9 + c] == "0" for c in range(9))) for r in range(9))
    return [
        ("empty cells", len(empty)),
        ("9^(empty cells)", naive),
        ("product of initial domains", domains),
        ("rows as permutations: prod(k_r!)", rows),
    ]


def show(grid):
    lines = []
    for r in range(9):
        if r and r % 3 == 0:
            lines.append("------+-------+------")
        row = grid[r * 9:(r + 1) * 9].replace("0", ".")
        lines.append(" | ".join(" ".join(row[c:c + 3]) for c in (0, 3, 6)))
    return "\n".join(lines)


def run(name, puzzle, levels):
    solver = SudokuBFS(puzzle)
    grid = solver.start
    print(f"=== {name} ({81 - grid.count('0')} clues) ===")
    print(show(grid))
    for label, value in landscape(grid):
        text = f"{value}" if value < 10 ** 6 else f"~10^{math.log10(value):.1f}"
        print(f"  {label:34s} {text}")
    t = time.time()
    try:
        solutions = solver.solve()
    except MemoryError as e:
        print(f"  stopped: {e}")
        return False
    dt = time.time() - t
    print(f"  BFS: generated={solver.generated:,} expanded={solver.expanded:,} "
          f"dead ends={solver.dead_ends:,} max frontier={solver.max_queue:,} time={dt:.2f}s")
    if levels:
        print("  nodes per level: " + " ".join(str(s) for s in solver.level_sizes))
    if not solutions:
        print("  no solution\n")
        return False
    print(f"  solutions: {len(solutions)}{' (unique)' if len(solutions) == 1 else ''},"
          f" f(solution) = {objective(solutions[0])}")
    print(show(solutions[0]) + "\n")
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="Sudoku solver with BFS + backtracking")
    ap.add_argument("level", nargs="?", choices=["easy", "medium", "hard", "all"], default="all")
    ap.add_argument("--puzzle", help="81 characters, 0 or . for an empty cell")
    ap.add_argument("--levels", action="store_true", help="print the number of nodes on every BFS level")
    args = ap.parse_args(argv)

    if args.puzzle:
        return 0 if run("custom", args.puzzle, args.levels) else 1
    ok = True
    for level in (["easy", "medium", "hard"] if args.level == "all" else [args.level]):
        for i, puzzle in enumerate(PUZZLES[level], 1):
            ok &= run(f"{level.upper()} #{i}", puzzle, args.levels)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
