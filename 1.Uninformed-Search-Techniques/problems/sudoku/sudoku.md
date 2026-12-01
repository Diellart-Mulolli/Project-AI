# Sudoku — BFS with backtracking

The program solves Sudoku puzzles at three levels, **Easy**, **Medium** and **Hard**
(two built-in puzzles per level in [puzzles.py](puzzles.py)), or any puzzle you give it.

```bash
python3 problems/sudoku/sudoku.py                    # every built-in puzzle
python3 problems/sudoku/sudoku.py hard               # one level: easy | medium | hard
python3 problems/sudoku/sudoku.py easy --levels      # also print the number of nodes on every BFS level
python3 problems/sudoku/sudoku.py --puzzle 003020600900305001001806400008102900700000008006708200002609500800203009005010300
```

## Model and representation

| | |
|---|---|
| **Variables** | every empty cell `(r, c)`, `r, c ∈ {0..8}` |
| **Domain** | `D = {1, …, 9}` |
| **Constraints** | all-different in each of the 27 units (9 rows, 9 columns, 9 boxes of 3×3); the given clues cannot change |
| **State** | the grid as an 81-character string (`0` = empty) |
| **Initial state** | the puzzle |
| **Action** | write a digit in the *first empty cell* (fixed row-major order) that is not already in its row, column or box |
| **Goal test** | no empty cell is left. Every generated state is consistent, so a full grid is a solution |
| **Path cost** | 1 per filled cell; every solution lies at depth = number of empty cells |

## Objective function

```
f(G) = Σ_{u ∈ 27 units} (9 − |distinct digits in u|)
```

`f(G) = 0` ⇔ every row, column and box holds 1..9 ⇔ `G` is solved. BFS never generates a
state with a conflict, so in practice it only has to reach depth *e* (the number of empty cells).

## Landscape

| Puzzle | clues | empty cells *e* | `9^e` | product of initial domains | rows as permutations `∏ k_r!` |
|---|---:|---:|---:|---:|---:|
| Easy #1 | 36 | 45 | 10^42.9 | 10^15.9 | 10^18.9 |
| Easy #2 | 32 | 49 | 10^46.8 | 10^23.2 | 10^21.9 |
| Medium #1 | 30 | 51 | 10^48.7 | 10^25.5 | 10^23.7 |
| Medium #2 | 26 | 55 | 10^52.5 | 10^27.6 | 10^27.1 |
| Hard #1 | 21 | 60 | 10^57.3 | 10^37.0 | 10^30.8 |
| Hard #2 | 17 | 64 | 10^61.1 | 10^42.4 | 10^34.4 |

For comparison, there are
6,670,903,752,021,072,936,960 ≈ 6.7·10^21 complete valid Sudoku grids.

## Algorithm: BFS with backtracking

```
frontier = [puzzle]
while frontier not empty:                      # one iteration = one level of the tree
    next = []
    for grid in frontier:
        if grid is full: record solution; continue
        cell = first empty cell
        digits = legal digits for cell
        if digits is empty: dead end -> drop the node (backtrack)
        for d in digits: next.append(grid with cell = d)
    frontier = next
```

BFS goes level by level, one filled cell per level. Pruning with the constraints is the
backtracking part: a node with no legal digit for its next cell is a dead end, so the branch is
abandoned and the search continues with the rest of the frontier. All solutions are on the last
level, so BFS finds **all** of them. This proves that each built-in puzzle has a unique solution.

## Results

| Puzzle | generated nodes | dead ends | max frontier | time |
|---|---:|---:|---:|---:|
| Easy #1 | 90 | 16 | 5 | 0.00 s |
| Easy #2 | 929 | 274 | 146 | 0.00 s |
| Medium #1 | 2,170 | 658 | 235 | 0.00 s |
| Medium #2 | 16,165 | 4,867 | 2,212 | 0.03 s |
| Hard #1 ("world's hardest", Inkala) | 2,068,781 | 705,261 | 356,783 | ≈ 2.5 s |
| Hard #2 (17 clues) | 4,214,307 | 1,227,401 | 339,350 | ≈ 6 s |

The levels show the typical weakness of BFS: memory. The frontier for the hard puzzles holds
about 350,000 partial grids at once, while a DFS would only keep one path of ≤ 64 nodes.
