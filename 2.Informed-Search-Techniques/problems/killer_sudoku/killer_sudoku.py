"""Killer Sudoku - constraint programming, CSP (Detyra 2, task 3).

Sudoku with cages: fill the 9 x 9 grid with 1..9 so that every row, column and 3 x 3 box holds
each digit once, the digits of every cage add up to the cage's sum, and no digit repeats
inside a cage. A Killer Sudoku has no given digits; all information is in the cages.
Problem page: https://sudoku.com/killer

Assignment
  - solve Killer Sudoku with constraint programming (CSP)

CSP model
  Variables   : the 81 cells, (row, column)
  Domains     : {1, ..., 9}
  Constraints : AllDifferent on each of the 9 rows, 9 columns and 9 boxes (27 constraints);
                SumAllDifferent(cells, sum) on each cage
  Solving     : 1. single-cell cages first: such a cage fixes its digit (the sum), so these
                   cells are placed before the search, like the givens of a normal Sudoku;
                2. then the search continues from that grid with one of the methods below.
  Methods     : bt (plain backtracking), fc (forward checking), fc+mrv, mac (MRV + AC-3 after
                every assignment); the cage constraint prunes by enumerating the digit
                combinations that fit its domains (generalised arc consistency).

Two more runs for the course (section 6)
  propagation only  single cages + AC-3, no search: how far propagation alone gets. On the
                    hard puzzles it leaves cells open, which is why search is still needed.
  min-conflicts     local search: random digits, then repeatedly give a cell of a broken
                    constraint the digit with the fewest violations. It works well on loose
                    problems (N-Queens) and badly on tightly constrained ones like this.

Puzzle format (puzzles.txt): a "# name" line, then one cage per line, "sum = cells", where a
cell is a row letter A-I and a column number 1-9, e.g. "15 = A1 A2 B1". Puzzles are separated
by blank lines. A puzzle from sudoku.com can be typed in the same way.

Usage
  python3 problems/killer_sudoku/killer_sudoku.py                   # every puzzle in puzzles.txt (mac)
  python3 problems/killer_sudoku/killer_sudoku.py --puzzle hard --method fc+mrv
  python3 problems/killer_sudoku/killer_sudoku.py --compare         # bt, fc, fc+mrv and mac side by side
  python3 problems/killer_sudoku/killer_sudoku.py --generate easy --seed 4   # a new puzzle with one solution
  python3 problems/killer_sudoku/killer_sudoku.py --generate expert --seed 1 # cages up to 6, few givens, hard for AC-3
"""
import argparse
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                    # make `csp` importable

from csp.solver import CSP, AllDifferent, SumAllDifferent, ac3, min_conflicts, solve as csp_solve  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PUZZLES = os.path.join(HERE, "puzzles.txt")
CELLS = [(r, c) for r in range(9) for c in range(9)]
METHODS = ("bt", "fc", "fc+mrv", "mac")
LEVELS = {"easy": (0.25, 3), "medium": (0.10, 4), "hard": (0.0, 5), "expert": (0.0, 6)}  # single-cage share, largest cage
EXPERT_SINGLES, EXPERT_PROPAGATION = 4, 10     # expert: at most 4 single cages, AC-3 alone fixes at most 10 cells


def name(cell):
    return "ABCDEFGHI"[cell[0]] + str(cell[1] + 1)


def parse_cell(text):
    return "ABCDEFGHI".index(text[0].upper()), int(text[1:]) - 1


class KillerSudoku:
    def __init__(self, cages, title="puzzle"):
        self.cages = [(total, tuple(sorted(cells))) for total, cells in cages]
        self.title = title
        covered = [cell for _, cells in self.cages for cell in cells]
        if sorted(covered) != CELLS:
            raise ValueError(f"{title}: the cages must cover every cell exactly once")

    @property
    def singles(self):
        """Single-cell cages: their sum is the digit."""
        return {cells[0]: total for total, cells in self.cages if len(cells) == 1}

    def csp(self):
        p = CSP({cell: range(1, 10) for cell in CELLS})
        for i in range(9):
            p.add(AllDifferent([(i, c) for c in range(9)]))
            p.add(AllDifferent([(r, i) for r in range(9)]))
            br, bc = 3 * (i // 3), 3 * (i % 3)
            p.add(AllDifferent([(br + r, bc + c) for r in range(3) for c in range(3)]))
        for total, cells in self.cages:
            if len(cells) > 1:
                p.add(SumAllDifferent(cells, total))
        return p

    def solve(self, method="mac", limit=1, budget=None, value_order=None, trace=None, trace_limit=5000):
        """Step 1: place the single-cell cages. Step 2: search from that grid."""
        singles = self.singles
        order = list(singles) + [cell for cell in CELLS if cell not in singles]
        return csp_solve(self.csp(), method, order=order, limit=limit, budget=budget,
                         fixed=singles, value_order=value_order, trace=trace, trace_limit=trace_limit)

    def propagate_only(self):
        """Single-cell cages, then AC-3 until nothing changes; no search."""
        p = self.csp()
        domains = {v: set(d) for v, d in p.domains.items()}
        for cell, digit in self.singles.items():
            domains[cell] = {digit}
        ok = ac3(p, domains)
        fixed = sum(1 for d in domains.values() if len(d) == 1)
        return {"consistent": ok, "fixed": fixed, "values_left": sum(len(d) for d in domains.values()),
                "solved": ok and fixed == 81, "domains": domains}

    def min_conflicts(self, max_steps=20_000, seed=1):
        return min_conflicts(self.csp(), random.Random(seed), max_steps, fixed=self.singles, walk=0.05)

    def is_solution(self, grid):
        lines = ([[(i, c) for c in range(9)] for i in range(9)] + [[(r, i) for r in range(9)] for i in range(9)]
                 + [[(3 * (i // 3) + r, 3 * (i % 3) + c) for r in range(3) for c in range(3)] for i in range(9)])
        if any(sorted(grid[cell] for cell in line) != list(range(1, 10)) for line in lines):
            return False
        return all(sum(grid[c] for c in cells) == total and len({grid[c] for c in cells}) == len(cells)
                   for total, cells in self.cages)

    def to_text(self):
        lines = [f"# {self.title}"]
        lines += [f"{total} = " + " ".join(name(c) for c in cells) for total, cells in self.cages]
        return "\n".join(lines) + "\n"

    @staticmethod
    def read_all(text):
        puzzles, cages, title = [], [], "puzzle"
        for line in text.splitlines() + [""]:
            line = line.strip()
            if line.startswith("#"):
                title = line[1:].strip()
            elif "=" in line:
                total, cells = line.split("=")
                cages.append((int(total), [parse_cell(tok) for tok in cells.split()]))
            elif not line and cages:
                puzzles.append(KillerSudoku(cages, title))
                cages, title = [], "puzzle"
        return puzzles

    def show(self, grid=None):
        """The grid, or the cage map (cage sums written in each cage's first cell) if no grid."""
        first = {cells[0]: total for total, cells in self.cages}
        rows = []
        for r in range(9):
            if r % 3 == 0:
                rows.append("+" + "+".join(["-" * (12 if grid is None else 7)] * 3) + "+")
            cells = []
            for c in range(9):
                if grid is not None:
                    cells.append(str(grid[(r, c)]))
                else:
                    cells.append(f"{first[(r, c)]:>3}" if (r, c) in first else "  .")
                if c % 3 == 2 and c < 8:
                    cells.append("|")
            rows.append("| " + " ".join(cells) + " |")
        rows.append(rows[0])
        return "\n".join(rows)


# ---------------------------------------------------------------- generator

def random_grid(rng):
    plain = KillerSudoku([(0, [cell]) for cell in CELLS], "empty")    # sums are not used here
    p = plain.csp()
    p.constraints = [c for c in p.constraints if isinstance(c, AllDifferent)]
    p.of = {v: [c for c in cs if isinstance(c, AllDifferent)] for v, cs in p.of.items()}
    shuffled = lambda var, values: rng.sample(values, len(values))      # noqa: E731
    return csp_solve(p, "mac", value_order=shuffled).solution


def random_cages(grid, rng, single_share, largest):
    uncovered, cages = set(CELLS), []
    while uncovered:
        start = rng.choice(sorted(uncovered))
        size = 1 if rng.random() < single_share else rng.randint(2, largest)
        cage, digits = [start], {grid[start]}
        uncovered.discard(start)
        while len(cage) < size:
            options = sorted({(r + dr, c + dc) for r, c in cage for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                              if (r + dr, c + dc) in uncovered and grid[(r + dr, c + dc)] not in digits})
            if not options:
                break
            nxt = rng.choice(options)
            cage.append(nxt)
            digits.add(grid[nxt])
            uncovered.discard(nxt)
        cages.append([sum(grid[c] for c in cage), cage])
    return cages


def split_off(cages, cell, grid):
    """Make `cell` a single-cell cage; the rest of its cage splits into connected pieces."""
    out = []
    for total, cells in cages:
        if cell not in cells:
            out.append([total, list(cells)])
            continue
        rest = [c for c in cells if c != cell]
        out.append([grid[cell], [cell]])
        while rest:
            piece, stack = [], [rest.pop()]
            while stack:
                cur = stack.pop()
                piece.append(cur)
                for nb in [c for c in rest if abs(c[0] - cur[0]) + abs(c[1] - cur[1]) == 1]:
                    rest.remove(nb)
                    stack.append(nb)
            out.append([sum(grid[c] for c in piece), piece])
    return out


def split_in_two(cages, cell, grid):
    """Cut the cage of `cell` into two connected parts (a breadth-first half around `cell`);
    cages of one or two cells fall back to split_off. Adds no given digit."""
    out = []
    for total, cells in cages:
        if cell not in cells:
            out.append([total, list(cells)])
            continue
        if len(cells) <= 2:
            return split_off(cages, cell, grid)
        half, queue, rest = [], [cell], set(cells)
        rest.discard(cell)
        while queue and len(half) < len(cells) // 2:
            cur = queue.pop(0)
            half.append(cur)
            for nb in sorted(c for c in rest if abs(c[0] - cur[0]) + abs(c[1] - cur[1]) == 1):
                rest.discard(nb)
                queue.append(nb)
        rest |= set(queue)
        out.append([sum(grid[c] for c in half), half])
        pieces = split_off([[0, sorted(rest) + [cell]]], cell, grid)[1:]   # connected parts of the rest
        out += [[sum(grid[c] for c in piece), piece] for _, piece in pieces]
    return out


def generate(level="medium", seed=1):
    """A Killer Sudoku with exactly one solution: random grid, random cages; while a second
    solution exists, take a cell where the two solutions differ and split its cage, so that
    cell gets a smaller cage. Easy to hard: the cell becomes a single-cell cage. Expert: the cage
    is cut in two, which adds no given digit, and a candidate is kept only when it is hard
    enough: at most EXPERT_SINGLES single cages and AC-3 alone fixes at most EXPERT_PROPAGATION
    cells. The uniqueness check has a node budget; past it, the largest cage is cut in two."""
    rng = random.Random(seed)
    single_share, largest = LEVELS[level]
    for _ in range(200):
        grid = random_grid(rng)
        cages = random_cages(grid, rng, single_share, largest)
        while True:
            puzzle = KillerSudoku(cages, f"{level} (seed {seed})")
            r = puzzle.solve("mac", limit=2, budget=None if level != "expert" else 50_000)
            if r.stopped:
                biggest = max(cages, key=lambda tc: len(tc[1]))
                cages = split_in_two(cages, biggest[1][0], grid)
                continue
            if len(r.solutions) == 1:
                break
            other = r.solutions[0] if r.solutions[0] != grid else r.solutions[1]
            cell = next(c for c in CELLS if other[c] != grid[c])
            cages = (split_in_two if level == "expert" else split_off)(cages, cell, grid)
        if level != "expert":
            return puzzle
        if len(puzzle.singles) <= EXPERT_SINGLES and puzzle.propagate_only()["fixed"] <= EXPERT_PROPAGATION:
            return puzzle
    raise RuntimeError("no expert puzzle found")


# ---------------------------------------------------------------- command line

def compare(puzzles, budget):
    print(f"Nodes tried / rejected / seconds per method (budget {budget:,} nodes). "
          f"Single-cell cages are placed first in every method.")
    print(f"{'puzzle':<22}{'cages':>6}{'singles':>8}" + "".join(f"{m:>24}" for m in METHODS))
    for p in puzzles:
        line = f"{p.title:<22}{len(p.cages):>6}{len(p.singles):>8}"
        for m in METHODS:
            r = p.solve(m, budget=budget)
            if r.solution and p.is_solution(r.solution):
                line += f"{f'{r.nodes:,} / {r.fails:,} / {r.seconds:.2f}':>24}"
            else:
                line += f"{'budget used up' if r.stopped else 'no solution':>24}"
        print(line)
    print("\nWithout search: propagation only (single cages + AC-3), and min-conflicts local search")
    print(f"{'puzzle':<22}{'fixed by propagation':>22}{'values left':>13}{'min-conflicts':>36}")
    for p in puzzles:
        prop = p.propagate_only()
        mc = p.min_conflicts()
        verdict = (f"solved in {mc.steps:,} steps" if mc.solution
                   else f"{mc.conflicts} violations left after {mc.steps:,}")
        print(f"{p.title:<22}{f'{prop['fixed']} of 81 cells':>22}"
              f"{prop['values_left']:>13}{verdict:>36}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Killer Sudoku as a CSP")
    ap.add_argument("--file", default=PUZZLES, help="puzzle file (default: puzzles.txt)")
    ap.add_argument("--puzzle", help="solve only the puzzles whose name contains this text")
    ap.add_argument("--method", default="mac", choices=METHODS)
    ap.add_argument("--budget", type=int, default=200_000, help="most nodes per search")
    ap.add_argument("--compare", action="store_true", help="every method on every puzzle")
    ap.add_argument("--generate", choices=list(LEVELS), help="print a new puzzle with one solution")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args(argv)

    if args.generate:
        print(generate(args.generate, args.seed).to_text(), end="")
        return 0
    with open(args.file, encoding="utf-8") as fh:
        puzzles = KillerSudoku.read_all(fh.read())
    if args.puzzle:
        puzzles = [p for p in puzzles if args.puzzle in p.title]
    if args.compare:
        compare(puzzles, args.budget)
        return 0
    for p in puzzles:
        singles = p.singles
        print(f"== {p.title}: {len(p.cages)} cages")
        print(p.show())
        print(f"Step 1: {len(singles)} single-cell cages placed first: "
              + (", ".join(f"{name(c)}={v}" for c, v in sorted(singles.items())) or "none"))
        r = p.solve(args.method, budget=args.budget)
        if r.solution:
            ok = "valid" if p.is_solution(r.solution) else "INVALID"
            print(f"Step 2: {args.method} search: {r.nodes:,} nodes tried, {r.fails:,} rejected, "
                  f"{r.seconds:.2f} s, solution {ok}")
            print(p.show(r.solution))
        else:
            print(f"Step 2: {args.method} search: " + ("budget used up" if r.stopped else "no solution"))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
