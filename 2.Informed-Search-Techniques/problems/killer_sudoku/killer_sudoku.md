# Killer Sudoku — Constraint programming (CSP)

Detyra 2, task 3 ([Detyra2.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md)).

Sudoku with cages: the digits in each cage add up to the cage's sum and do not repeat inside
the cage. Unlike a normal Sudoku there are no given digits: all the information is in the
cages.

Problem page: <https://sudoku.com/killer>

**The assignment asks to:**
- solve Killer Sudoku with constraint programming (CSP).

Code: [killer_sudoku.py](killer_sudoku.py), the solver in [csp/solver.py](../../csp/solver.py),
puzzles in [puzzles.txt](puzzles.txt).

## Model and representation

| | |
|---|---|
| Variables | the 81 cells `(row, column)` |
| Domains | {1, …, 9} for every cell; a `set` per cell (`dict` cell → set) |
| Assignment | `dict` cell → digit |
| Puzzle format | one cage per line, `sum = cells`, a cell = row letter A–I and column 1–9, e.g. `15 = A1 A2 B1` |

## Constraints

- **AllDifferent** on each of the 9 rows, 9 columns and 9 boxes (27 constraints).
- **SumAllDifferent(cells, sum)** on each cage with two or more cells: the cells take different
  digits that add up to the sum.
- A **single-cell cage** is a unary constraint: the cell's digit *is* the sum.

## Constraint propagation

Each constraint can **revise** the domains, removing every value that has no support:
- **AllDifferent:** the value of a cell whose domain has one value is removed from the other
  cells, repeated until nothing changes.
- **SumAllDifferent:** enumerate the combinations of different digits from the current domains
  that reach the sum, and keep only the digits that appear in one (generalised arc consistency).
  Example: a two-cell cage with sum 3 keeps only {1, 2}; one with sum 17 only {8, 9}.
- **AC-3**, generalised to these n-ary constraints, keeps a queue of constraints to revise. When
  a domain shrinks, every other constraint on that cell goes back into the queue.

## Algorithm

1. **The single-cell cages first.** Each one fixes its digit, so these cells are placed before
   the search starts, like the givens of a normal Sudoku. Forward checking or AC-3 then spreads
   their effect to the rest of the grid.
2. **Then the search continues from that grid** with one of the methods below.

| Method | Variable order | After each assignment |
|---|---|---|
| `bt` plain backtracking | fixed: single cages, then row by row | only checks the constraints of that cell |
| `fc` forward checking | fixed | revises the constraints of that cell once |
| `fc+mrv` | MRV: the cell with the fewest values left (ties: most constraints) | revises the constraints of that cell once |
| `mac` | MRV | AC-3 until nothing changes (maintaining arc consistency) |

## Landscape

- Without any constraint there are 9^81 ≈ 2·10^77 grids. Sudoku rules alone leave
  6.67·10^21 valid grids, and the cages leave exactly one.
- The generator guarantees that one: it fills a random valid grid, cuts it into random
  connected cages and computes their sums. While the solver still finds a second solution, it
  makes a cell where the two solutions differ into a single-cell cage.
- Levels:
  - easy: 25 % single cages, largest cage 3;
  - medium: 10 %, largest 4;
  - hard: no single cages to begin with, largest 5.

## Results

`python3 problems/killer_sudoku/killer_sudoku.py --compare`. Each cell shows nodes tried /
values rejected / seconds, with a budget of 100,000 nodes. Single-cell cages are placed first in
every method:

| Puzzle | Cages | Single cages | bt | fc | fc+mrv | mac |
|---|---|---|---|---|---|---|
| easy (seed 1) | 47 | 25 | 18,002 / 15,977 / 0.03 | 164 / 41 / 0.01 | 79 / 4 / 0.00 | **56 / 0** / 0.00 |
| medium (seed 1) | 39 | 15 | 54,768 / 48,654 / 0.09 | 875 / 246 / 0.03 | 94 / 5 / 0.00 | **67 / 1** / 0.01 |
| hard (seed 1) | 32 | 10 | budget used up | 1,467 / 387 / 0.05 | 226 / 28 / 0.01 | **71 / 0** / 0.01 |
| hard (seed 2) | 31 | 8 | budget used up | 5,057 / 1,361 / 0.15 | 5,866 / 1,176 / 0.21 | **132 / 21** / 0.02 |
| hard (seed 3) | 34 | 12 | budget used up | 7,743 / 3,178 / 0.21 | 3,025 / 874 / 0.10 | **209 / 48** / 0.02 |

- **Plain backtracking** finds conflicts only after a cell is filled, so it fails on the hard
  puzzles.
- **Forward checking** cuts the nodes by about 100×.
- **MRV** usually helps more, but not on hard #2, where its tie-breaking leads it into a bad
  branch.
- **MAC** solves every puzzle in 56–209 nodes. Propagating the cage sums to a fixpoint does
  most of the work.
