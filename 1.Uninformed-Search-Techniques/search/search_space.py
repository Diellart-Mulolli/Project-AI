"""Search-space size of classic AI problems: SAT, TSP, Graph Coloring, Sudoku, N-Queens.

A search space is the set of all candidate solutions of a representation. The same
problem has a smaller space under a better representation, because the representation
already satisfies some of the constraints:

    SAT, n variables           every assignment of true/false        2^n
    TSP, n cities              every order of the cities             n!
                               fixed start city, either direction    (n-1)!/2
    Graph Coloring, n, k       every color for every vertex          k^n
    Sudoku                     every digit in every cell             9^81
                               only the empty cells                  9^e
    N-Queens                   n queens on any n of the n^2 squares  C(n^2, n)
                               one queen per column                  n^n
                               one queen per row and per column      n!

    python3 search/search_space.py                 # the table for the usual sizes
    python3 search/search_space.py --n 30 --k 4    # one size for every problem
"""
import argparse
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                          # run as a script: make `problems` importable
from problems.sudoku.puzzles import PUZZLES  # noqa: E402

NODES_PER_SECOND = 10 ** 9                       # a fast computer checking one candidate per ns
SECONDS_PER_YEAR = 365.25 * 24 * 3600
AGE_OF_UNIVERSE = 1.38e10                        # years


def sat(n):
    return [("every true/false assignment: 2^n", 2 ** n)]


def tsp(n):
    return [("every order of the cities: n!", math.factorial(n)),
            ("fixed start, either direction: (n-1)!/2", math.factorial(n - 1) // 2)]


def coloring(n, k):
    return [("a color for every vertex: k^n", k ** n),
            ("colors renamed in order of use: S(n,1)+...+S(n,k)", sum(stirling2(n, j) for j in range(1, k + 1)))]


def sudoku(empty):
    return [("a digit in every cell: 9^81", 9 ** 81),
            (f"a digit in every empty cell: 9^e (e = {empty})", 9 ** empty)]


def queens(n):
    return [("n queens on any n squares: C(n^2, n)", math.comb(n * n, n)),
            ("one queen per column: n^n", n ** n),
            ("one queen per row and column: n!", math.factorial(n))]


def stirling2(n, k):
    """Ways to split n vertices into exactly k non-empty, unnamed color classes."""
    return sum((-1) ** i * math.comb(k, i) * (k - i) ** n for i in range(k + 1)) // math.factorial(k)


def sci(x):
    if x < 10 ** 6:
        return f"{x:,}"
    e = math.floor(math.log10(x))
    return f"{x / 10 ** e:.2f}·10^{e}"


def duration(x):
    """How long checking x candidates takes at NODES_PER_SECOND."""
    seconds = x / NODES_PER_SECOND
    if seconds < 1:
        return "< 1 s"
    if seconds < 3600:
        return f"{seconds:,.0f} s"
    years = seconds / SECONDS_PER_YEAR
    if years < 1:
        return f"{seconds / 86400:,.1f} days"
    if years < 1e6:
        return f"{years:,.0f} years"
    if years < AGE_OF_UNIVERSE:
        return f"{sci(round(years))} years"
    return f"{sci(round(years / AGE_OF_UNIVERSE))} × age of the universe"


def table(rows):
    for problem, size, entries in rows:
        print(f"\n{problem} ({size})")
        for name, value in entries:
            print(f"  {name:52s} {sci(value):>16s}   {duration(value)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Search-space size of SAT, TSP, Graph Coloring, Sudoku, N-Queens")
    ap.add_argument("--n", type=int, help="one size n for every problem (variables, cities, vertices, queens)")
    ap.add_argument("--k", type=int, default=3, help="colors for Graph Coloring (default 3)")
    args = ap.parse_args(argv)
    empty = PUZZLES["hard"][1].count("0")
    print(f"Time column: {NODES_PER_SECOND:,} candidates checked per second")
    if args.n:
        n = args.n
        table([("SAT", f"n = {n} variables", sat(n)),
               ("TSP", f"n = {n} cities", tsp(n)),
               ("Graph Coloring", f"n = {n} vertices, k = {args.k} colors", coloring(n, args.k)),
               ("N-Queens", f"n = {n}", queens(n))])
        return 0
    table([("SAT", "n = 100 variables", sat(100)),
           ("TSP", "n = 10 cities", tsp(10)),
           ("TSP", "n = 50 cities", tsp(50)),
           ("Graph Coloring", "n = 50 vertices, k = 3 colors", coloring(50, 3)),
           ("Sudoku", "hard #2, 17 clues", sudoku(empty)),
           ("N-Queens", "n = 8", queens(8)),
           ("N-Queens", "n = 20", queens(20))])
    return 0


if __name__ == "__main__":
    sys.exit(main())
