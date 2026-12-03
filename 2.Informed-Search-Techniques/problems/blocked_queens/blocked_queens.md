# Blocked N-Queens — A* search

Detyra 2, task 1 ([Detyra2.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md)).

Place n queens on an n × n board so that no two attack each other and no queen stands on a
blocked square.

Problem page: <https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml>

**The assignment asks to:**
- solve the problem with A*;
- define at least three heuristics;
- propose an admissible heuristic based on the results of #2.

Code: [blocked_queens.py](blocked_queens.py), A* and greedy best-first in [search/astar.py](../../search/astar.py).

**Course lens** ([course README](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/README.md),
section 4, Informed techniques; full answers in [docs/theory.md](../../docs/theory.md#section-4-informed-techniques)):

| Learning outcome | Here |
|---|---|
| the term *heuristic* | h1–h4: estimates of the moves still needed |
| Best-First Search (Greedy) | `--greedy`: f = h; fewer expansions, longer solutions |
| A* and its properties | f = g + h; optimal with h0 and h4; the UI's f chart |
| use A* | both versions of the problem |
| when h is admissible | the h vs h\* table: h1–h3 overestimate, h4 never |
| build an admissible h | h4, from lower bounds that one move lowers by at most 1 |
| choose the best h | dominance and the effective branching factor b\* |
| min-conflict heuristic (section 6) | `--min-conflicts`: the board as a CSP |

## Two versions

| Version | A blocked square… | Consequence |
|---|---|---|
| **positions** (default, as on the problem page) | only forbids that square; attacks pass over it | every solution has exactly one queen per row and per column |
| **walls** (`--walls`) | also stops attacks, like a wall | two queens on one row, column or diagonal attack only when no blocked square lies between them, so a row or column can hold several queens |

Both versions use one model. Every row, column, diagonal and anti-diagonal is cut into
**segments**: in the positions version a segment is the whole line, in the walls version the
blocked squares cut the line into runs of free squares. Two queens attack each other exactly
when they share a segment.

On the 4 × 4 example from the page (blocked: (1,1), (2,2), (4,3)) both versions find the page's
answer `queen(2,1). queen(4,2). queen(1,3). queen(3,4).`. On an 8 × 8 board the walls version
finds solutions the positions version cannot have, e.g. two queens in column 7 with a blocked
square between them.

## Model and representation

A* needs a path cost, so the problem is formulated as **repairing** a full board
(complete-state formulation):

| | positions version | walls version |
|---|---|---|
| State | `rows = (r_1, …, r_n)`, the queen of column c on row r_c: a `tuple` of n ints | the set of the n queen squares: a sorted `tuple` of `(row, column)` pairs |
| Initial state | every queen on the first free square of its column, from the top | the same squares |
| Action | move one queen to another free row of its column | move one queen to any free, empty square |
| Branching factor | about n(n − 1) | n × (free squares − n) |
| Goal | no two queens share a segment | the same |
| Step cost | 1 per move | 1 per move |

A* returns the **fewest moves** that turn the initial board into a solution. The exact cost to
go is known in closed form:

h\*(s) = n − max over solutions G of |queens(s) ∩ G|

Every queen that is not on a square of G has to move, and one move is enough for it, because
the squares of G it can go to are empty. This formula gives the exact h\* used in the
experiment.

Input: ASP facts as on the problem page, `num(1). … num(n). block(i,j).` (i = row, j = column,
from 1). Output: `queen(i,j).` facts.

## Heuristics

| | Heuristic | Admissible? | Why |
|---|---|---|---|
| h0 | 0 | yes | uniform-cost search, the baseline |
| h1 | attacking pairs | **no** | one move of a queen that attacks k others removes k pairs at cost 1 |
| h2 | queens under attack | **no** | moving that queen frees it and up to k others at cost 1 |
| h3 | segment excess: Σ over all segments of (queens in it − 1)⁺ | **no** | one move can lower the excess of its row, column, diagonal and anti-diagonal at once |
| **h4** | max(matching, row excess, column excess, diagonal excess, anti-diagonal excess) | **yes** | see below |

## Admissible heuristic

The experiment below, and the reasons in the table, show that h1, h2 and h3 overestimate
because they count *conflicts*, while one move can remove many conflicts at once. An admissible
heuristic must instead count something that **one move can lower by at most 1**:

- **Matching.** In every solution, each attacking pair must have at least one of its two queens
  moved (otherwise both stay where they are and still attack). The moved queens therefore
  cover every edge of the conflict graph, so their number is at least the size of any matching
  in that graph. A greedy maximal matching is a lower bound on the moves.
- **Excess per direction.** Each direction (rows, columns, diagonals, anti-diagonals) has
  excess = queens − occupied segments. One move takes one queen out of one segment of each
  direction and into one other, so each excess falls by at most 1 per move, and in a solution
  every excess is 0.

h4 is the maximum of these lower bounds, and the maximum of admissible heuristics is admissible.
It is not always consistent, because the greedy matching can drop by more than 1 between
neighbours; [search/astar.py](../../search/astar.py) re-opens states, so the cost stays optimal.

## Landscape

- Positions version: (free rows)ⁿ states, at most nⁿ (8⁸ ≈ 16.8 million for n = 8).
- Walls version: C(free squares, n) states (C(64, 8) ≈ 4.4 billion for an empty 8 × 8 board).
- Moves are reversible and cost 1, so the landscape is an undirected graph. Solutions are
  rare: a random 6 × 6 board in the experiment has 1–3 solutions in the positions version and
  28–103 in the walls version.

## Greedy best-first and the effective branching factor

8 × 8, positions version, seed 1 (`--n 8 --heuristic all`, then `--greedy`). b\* comes from
N + 1 = 1 + b\* + … + b\*ᵈ with N generated states:

| h | A* moves | expanded | b\* | greedy moves | expanded | b\* |
|---|---|---|---|---|---|---|
| h0 | budget used up (20,000) | | | — | | |
| h1 | 7 | 17 | 2.44 | 9 | 12 | 1.88 |
| h2 | 7 | 80 | 3.10 | 10 | 27 | 1.91 |
| h3 | 7 | 97 | 3.20 | 10 | 27 | 1.91 |
| **h4** | **6 (optimal)** | 80 | 3.80 | 8 | 28 | 2.31 |

- **Greedy** ignores g. On this board it expands fewer states and returns longer solutions with
  every heuristic. That is typical but not guaranteed: in `--experiment`, on a 6 × 6 board,
  greedy with h4 expands 46 states where A* expands 30.
- **Inadmissible heuristics** (h1–h3) get a smaller b\* because they find a longer, non-optimal
  solution.
- **Comparing heuristics with b\*:** compare only admissible ones, which all reach the optimal
  depth. Among those, the dominating h4 beats h0 by far: on the 6 × 6 boards of `--experiment`,
  b\* is 3.55 against 11.45, and 5.33 against 12.89.

## Min-conflicts: the same board as a CSP

The positions version as a CSP:
- **variables:** one per column;
- **domains:** its free rows;
- **constraints:** a NoAttack constraint for every pair of columns.

Min-conflicts (local search, course section 6) solves random boards with 15 % blocked squares
directly:

| n | steps | seconds |
|---|---|---|
| 8 | 533 | 0.01 |
| 20 | 35 | 0.00 |
| 50 | 78 | 0.04 |
| 100 | 159 | 0.32 |

No search tree is built. The price is that min-conflicts says nothing about the number of moves
from the initial board, which is what A* minimises. The walls version allows several queens per
column, so this one-variable-per-column CSP does not fit it.

## Results

`python3 problems/blocked_queens/blocked_queens.py --experiment`. The first table compares
h with the exact h\* on up to 2,000 random states per board (a share of the states where
h > h\*, the largest h − h\*, and the mean h / h\*):

| board (positions) | h1 over | h2 over | h3 over | **h4 over** | h1 worst | h3 worst | h4 mean h/h\* |
|---|---|---|---|---|---|---|---|
| n = 5 | 85.9 % | 97.0 % | 78.6 % | **0 %** | +6 | +4 | 0.81 |
| n = 6 | 73.8 % | 87.0 % | 61.0 % | **0 %** | +8 | +5 | 0.67 |
| n = 7 | 91.3 % | 97.7 % | 85.3 % | **0 %** | +11 | +6 | 0.76 |
| n = 7, walls | 99.5 % | 100 % | 99.2 % | **0 %** | +15 | +7 | 0.81 |

A* from the initial board (moves found / states expanded, \* = optimal):

| board | h0 | h1 | h2 | h3 | h4 |
|---|---|---|---|---|---|
| positions n = 8 | budget used up (20,000) | 9 / 85 | 7\* / 161 | 7\* / 161 | 7\* / 500 |
| positions n = 10 | budget used up | 11 / 147 | 9 / 137 | 9 / 137 | 8\* / 5,036 |
| walls n = 7 | budget used up (5,000) | 5\* / 6 | 5\* / 5 | 5\* / 10 | 5\* / 4,978 |

The usual trade-off:
- **h1–h3 are fast**: they expand few states, but they are not admissible, and on the
  10 × 10 boards they return 9–11 moves where 8 are enough.
- **h4 is admissible**: every solution it returns is optimal, at the price of more expansions.
  Its mean h / h\* of about 0.8 shows how much of the true cost it sees.
- **h0** (uniform-cost search) runs out of budget from n = 8.
