# Latin Square — IDDFS and Backtracking

Given `n`, print an `n × n` matrix of the numbers `1..n` in which every number appears exactly
once in every row and every column.

```bash
python3 problems/latin_square/latin_square.py 5                      # IDDFS and backtracking
python3 problems/latin_square/latin_square.py 6 --method iddfs
python3 problems/latin_square/latin_square.py 20 --method backtracking
python3 problems/latin_square/latin_square.py 5 --landscape
```

```
input: 5        output (IDDFS and backtracking give the same square):
                1 2 3 4 5
                2 1 4 5 3
                3 4 5 1 2
                4 5 2 3 1
                5 3 1 2 4
```

The cyclic square (`1 2 3 4 5 / 5 1 2 3 4 / 4 5 1 2 3 / …`) is a different, equally valid Latin square.

## Model and representation

| | |
|---|---|
| **Variables** | every cell `x[r][c]`, `r, c ∈ {0..n−1}` → `n²` variables |
| **Domain** | `D = {1, …, n}` |
| **Constraints** | all-different in each row and in each column |
| **State** | the grid, filled in row-major order; depth = number of filled cells |
| **Initial state** | row 1 = `1..n`, column 1 = `1..n` (a *reduced* Latin square). Any Latin square can be brought to this form by permuting columns and rows, so this is symmetry breaking and loses nothing |
| **Action** | write in the next empty cell a value not yet used in its row and column |
| **Goal test** | all cells filled; every goal is at depth `(n−1)²` |

## Objective function

```
f(X) = Σ_rows (n − |distinct values|) + Σ_cols (n − |distinct values|)
```

`f(X) = 0` ⇔ `X` is a Latin square.

## Landscape

| | n = 5 | n = 6 |
|---|---:|---:|
| every cell any value `n^(n²)` | 10^17.5 | 10^28.0 |
| every row a permutation `(n!)^n` | 24,883,200,000 | 10^17.1 |
| free cells of the reduced form `n^((n−1)²)` | 152,587,890,625 | 10^19.5 |
| Latin squares `L(n) = n!(n−1)!R(n)` | 161,280 | 812,851,200 |
| reduced Latin squares `R(n)` | 56 | 9,408 |

The solutions are an extremely small part of the space: for n = 5, 161,280 of ≈ 3·10^17 grids.

## Algorithms

**IDDFS:** run a depth-limited DFS with limit `L = 0, 1, 2, …` until a solution is found.

```
for L in 0 .. (n-1)^2:
    result = DLS(root, L)          # DFS that does not go below depth L
    if result == solution: return it
    if result == failure (no node was cut off): return no solution
```

**Backtracking:** DFS without a depth limit. When a cell has no legal value, the last
assignment is undone and the next value is tried.

Both check the constraints after every assignment: the empty cells left in the row must
still have a legal value, and every missing value must still fit somewhere. This cuts dead
branches early.

## Results

| n | goal depth | IDDFS iterations | IDDFS nodes | IDDFS time | Backtracking nodes | Backtracking time |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 4 | 5 | 15 | 0.00 s | 5 | 0.00 s |
| 4 | 9 | 10 | 137 | 0.00 s | 10 | 0.00 s |
| 5 | 16 | 17 | 3,507 | 0.00 s | 17 | 0.00 s |
| 6 | 25 | 26 | 790,546 | 0.8 s | 28 | 0.00 s |
| 7 | 36 | 20 of 37, then stopped | > 20,000,000 (node limit) | ≈ 20 s | 43 | 0.00 s |
| 10 | 81 | | not tried | | 116 | 0.00 s |
| 20 | 361 | | not tried | | 201,614 | 0.7 s |

IDDFS is complete and finds the shallowest goal. But in this problem *every* goal is at the
maximum depth `(n−1)²`, so each iteration `L < (n−1)²` has to explore the whole tree down to
`L` before the next one starts. With `--method iddfs` the program prints the nodes of every
iteration (n = 5: `1 5 14 25 36 61 101 147 193 249 303 359 415 471 527 583 17`). Plain
backtracking goes straight down and is far cheaper here. IDDFS pays off only when the
solution depth is unknown and solutions can be shallow (e.g. the 8-puzzle).
