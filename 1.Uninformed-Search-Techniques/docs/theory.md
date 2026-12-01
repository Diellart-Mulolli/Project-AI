# Theory: uninformed search, complexity, constraints and evaluation

This page covers the learning outcomes of *Zgjidhja e problemeve: Konceptet themelore* and
*Teknikat e painformuara* ([course README](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/README.md)),
applied to the six problems of this project. All numbers come from the code:
`python3 search/complexity.py` prints the worst-case table, `python3 search/search_space.py` the
search-space sizes of SAT, TSP, Graph Coloring, Sudoku and N-Queens (section 6), and the UI (`python3 ui/app.py`) shows the
same data live in its **Big-O**, **Rules** and **f(x)** panels. Section 1 of the course
(definitions of AI, the Turing test, history) is in [intro.md](intro.md).

---

> **ID = IDDFS = Iterative Deepening Depth-First Search.** The course writes "ID"; this
> project and its UI write "IDDFS". It runs a depth-limited DFS
> with limit 0, then 1, then 2, … until the goal appears. You get DFS's small memory and BFS's
> guarantee of the shallowest solution. In this project it solves the Latin square ([latin_square.py](../problems/latin_square/latin_square.py)) and
> is the third strategy in the UI, next to BFS and DFS.

## 1. Uninformed search techniques

An *uninformed* (blind) strategy uses only the problem definition: initial state, actions,
goal test and step costs. It has no estimate of how far a state is from the goal. The
strategies differ only in **which node of the frontier they expand next**.

| Strategy | Frontier | Complete? | Optimal? | Time | Memory | In this project |
|---|---|---|---|---|---|---|
| **Breadth-first (BFS)** | FIFO queue (`collections.deque`) | yes¹ | yes² | O(b^d) | O(b^d) | Sudoku solver, search trees, UI |
| **Uniform-cost (UCS)** | priority queue on path cost g(n) | yes¹³ | yes | O(b^(1+⌊C*/ε⌋)) | O(b^(1+⌊C*/ε⌋)) | equals BFS here: every step costs 1 |
| **Depth-first (DFS)** | LIFO stack (`list`) | no⁴ | no | O(b^m) | **O(b·m)** | Social Golfers solver, UI |
| **Backtracking** | DFS that generates one child at a time and undoes it | no⁴ | no | O(b^m) | **O(m)** | the Social Golfers, Sudoku and Latin square solvers |
| **DFS with restarts** | backtracking with a random child order, started again from the root every *c* nodes | no⁶ | no | O(b^m) | **O(m)** | Social Golfers, 7 weeks |
| **Depth-limited (DLS)** | LIFO stack, nodes below depth ℓ are cut | no (if ℓ < d) | no | O(b^ℓ) | O(b·ℓ) | one iteration of ID |
| **Iterative deepening (ID / IDDFS)** | DLS with ℓ = 0, 1, 2, … | yes¹ | yes² | O(b^d) | **O(b·d)** | Latin square solver, UI |
| **Bidirectional** | two BFS frontiers, from the start and back from the goal | yes¹ | yes² | O(b^(d/2)) | O(b^(d/2)) | not implemented⁵ |

¹ if b is finite · ² if every step has the same cost · ³ if every step costs at least ε > 0 ·
⁴ complete only on a finite tree, or on a finite graph with a visited set ·
⁵ it needs one explicit goal *state* to search backwards from. That works for the 8-puzzle and
Missionaries & Cannibals, but not for Sudoku, Golfers, Latin squares or RWS, where the goal is
a *test* ("all cells filled and consistent").
⁶ a cut-off run proves nothing; a run that ends before the cut-off has searched the whole tree,
so it still proves that there is no solution.

b = branching factor, d = depth of the shallowest goal, m = maximum depth of the tree,
C* = cost of the optimal solution.

**Repeated states.** In the 8-puzzle and Missionaries & Cannibals, different paths reach the
same state.
- BFS and DFS keep a `set` of reached states (graph search), so the 8-puzzle shrinks to
  181,440 boards and Missionaries & Cannibals to 32 states.
- ID only checks the current path for cycles. A global visited set would break ID's
  completeness: a state first reached deep in one iteration may be needed at a shallower
  depth later.
- In the constraint problems (Sudoku, Latin square, Golfers, RWS), every path builds a
  different partial assignment, so no state repeats.

### Advantages and weaknesses

| | Strengths | Weaknesses | Best for (in this project) |
|---|---|---|---|
| **BFS** | complete; finds the *shallowest* (here: shortest) solution; with all goals on the last level it finds *all* solutions (uniqueness proof for Sudoku) | memory grows like b^d: it keeps a whole level | 8-puzzle, Missionaries & Cannibals (shortest path wanted) |
| **DFS** | memory O(b·m); reaches deep goals immediately | not optimal (8-puzzle: a 22,122-move solution); can loop without a visited set; can get lost in a deep wrong branch (Golfers, 7 weeks: 400 million nodes; with restarts ≈ 50,000) | Golfers, Sudoku, Latin square, RWS: every goal at the same, known depth |
| **ID** | DFS memory **and** BFS completeness and optimality; no need to know d | re-visits the upper levels once per iteration; wasteful when the only goals are at the very bottom (Golfers: goal at depth 27 → 28 iterations) | 8-puzzle (optimal with a 32-node stack); the Latin square as required by the assignment |

---

## 2. Time and memory: the exact worst case

Take a uniform tree in which every node has b children. Counting the root, depth k holds b^k
nodes. In the worst case the goal is the last node of its level, so:

```
BFS  visits  1 + b + b² + … + b^d            = (b^(d+1) − 1) / (b − 1)      memory: the last level, b^d
DFS  visits  1 + b + b² + … + b^m            = (b^(m+1) − 1) / (b − 1)      memory: one path + siblings, b·m
ID   visits  (d+1)·1 + d·b + (d−1)·b² + … + 1·b^d                            memory: b·d
```

In ID, level i is visited again by iterations i, i+1, …, d, which is d + 1 − i times. The
overhead of ID over BFS tends to **b / (b − 1)**:
- b = 2: ×2
- b = 4: ×1.33
- b = 6: ×1.2
- b = 9: ×1.125

The wider the tree, the cheaper the repetition, because most nodes sit on the last level.

**Worked example: Rotating Workforce, 3 employees.** One action fills one day with an
arrangement of {D, N, −}, so b = 3! = 6. There are 7 days, so d = m = 7.

```
BFS = DFS worst = 1 + 6 + 36 + 216 + 1,296 + 7,776 + 46,656 + 279,936 = 335,923 nodes
ID  worst       = 8·1 + 7·6 + 6·36 + 5·216 + 4·1,296 + 3·7,776 + 2·46,656 + 1·279,936 = 403,106 nodes  (+20 %)
memory          BFS 6^7 = 279,936 nodes     DFS / ID 6·7 = 42 nodes
```

### All problems (default instance in the UI, node budget 200,000)

"This run" is the number of nodes BFS / DFS / ID actually visited. It is far below the worst
case, because the constraint checks prune most branches (backtracking) and the goal is found
early. A `+` means the budget ran out first.

| Problem | b | d | m | BFS worst | DFS worst | ID worst | Memory BFS / DFS / ID | This run BFS / DFS / ID |
|---|---:|---:|---:|---:|---:|---:|---|---|
| Social Golfers (12 golfers, 4×3, 3 weeks) | 9 | 27 | 27 | ≈ 6.54·10^25 | ≈ 6.54·10^25 | ≈ 7.36·10^25 | ≈ 5.8·10^25 / 243 / 243 | 200,000+ / **50** / 200,000+ |
| Sudoku (easy #1, 45 empty cells) | 9 | 45 | 45 | ≈ 9.82·10^42 | ≈ 9.82·10^42 | ≈ 1.10·10^43 | ≈ 8.7·10^42 / 405 / 405 | 90 / **71** / 2,374 |
| Latin square n = 5 | 5 | 16 | 16 | 190,734,863,281 | 190,734,863,281 | 238,418,579,097 | 152,587,890,625 / 80 / 80 | 584 / **17** / 3,507 |
| 8-Puzzle (8 scramble moves) | 4 | 8 | ∞ | 87,381 | ∞ in a tree; ≤ 181,440 with the visited set | 116,505 | 65,536 / — / 32 | **261** / 163,272 / 634 |
| Missionaries & Cannibals (3, boat 2) | 5 | 11 | ∞ | 61,035,156 | ∞ in a tree; ≤ 32 with the visited set | 76,293,942 | 48,828,125 / — / 55 | 15 / **13** / 162 |
| Rotating Workforce (3 employees) | 6 | 7 | 7 | 335,923 | 335,923 | 403,106 | 279,936 / 42 / 42 | 2,060 / **11** / 3,252 |

How the parameters are read from each model:
- **Golfers:** b = n − p golfers that can take a seat; d = m = (n − p)·w free seats.
- **Sudoku:** b = 9 digits; d = m = number of empty cells.
- **Latin square:** b = n values; d = m = (n − 1)².
- **8-puzzle:** b = 4 moves of the blank; d = BFS solution depth.
- **Missionaries & Cannibals:** b = number of boat loads; d = BFS solution depth.
- **RWS:** b = number of day arrangements; d = m = 7.

The search space itself (the "landscape") is in each problem's own document (e.g. [social_golfers.md](../problems/social_golfers/social_golfers.md)): 10^197.7 schedules
for 32 golfers over 10 weeks.

---

## 3. Hard and soft constraints

- A **hard constraint** must hold. A state that breaks one is not a solution, so the search
  prunes it.
- A **soft constraint** should hold. A solution may break it but pays a penalty, and the
  best solution has the smallest total penalty.

| Problem | Hard constraints | Soft constraints |
|---|---|---|
| Social Golfers | C1: each golfer plays once a week; C2: two golfers meet at most once | none in the classic problem (e.g. "golfers 0 and 1 would like to play together once" would be soft) |
| Sudoku | all-different in rows, columns and boxes; clues fixed | none: a grid is valid or not |
| Latin square | all-different in rows and columns | none (e.g. "prefer the cyclic square" would be soft) |
| 8-Puzzle | the blank stays on the board; a tile moves only into the blank | none: few moves is the *objective*, not a constraint |
| Missionaries & Cannibals | cannibals never outnumber missionaries on a bank; 1..capacity people in the boat | none (e.g. "missionaries should not row alone") |
| Rotating Workforce | daily demand of D and N; no N → D; work blocks 2..max; days off 1..2; cyclic plan | **S1** days off in pairs · **S2** work blocks ≥ 3 days · **S3** whole weekends off (1 penalty point each) |

Rotating Workforce shows why the difference matters. The default instance has **885** plans
that satisfy every hard constraint. Their soft penalty ranges from **1** (best) upward. BFS,
DFS and ID only enforce the hard constraints, so all three return the first feasible plan
they meet, which has penalty **7**. Uninformed search finds *a* goal, not the *best* one.
Optimising the soft constraints needs the evaluation function, for example with local search
or branch and bound (later topics).

---

## 4. Objective function vs evaluation function

- The **objective function** defines the *quality of a solution*: what the problem wants
  optimised.
- The **evaluation function** is what an algorithm *computes on a state* (complete or
  partial) to judge it. It usually combines the objective with penalties for violated
  constraints, e.g. `1000·(hard violations) + soft penalty`. Local search and informed search
  are driven by it: the heuristic h(n) of A* is one.

**BFS, DFS and ID never look at the evaluation function.** They only apply the goal test, in a
fixed order. That is exactly what makes them uninformed. The UI still shows `eval` for every
state, so you can watch it fall to 0 while the blind search goes on.

| Problem | Objective function | Evaluation function used in the UI |
|---|---|---|
| Social Golfers | maximise w; for fixed w, f(S) = Σ_{i<j} max(0, meet(i,j) − 1) = 0 | free seats + 1000·f(S) |
| Sudoku | f(G) = Σ_units (9 − distinct digits) = 0 | empty cells + repeated digits |
| Latin square | f(X) = Σ_rows (n − distinct) + Σ_cols (n − distinct) = 0 | empty cells + repeated values |
| 8-Puzzle | minimise the number of moves g | g(n) = moves already made (cost paid, not an estimate) |
| Missionaries & Cannibals | minimise the number of crossings | g(n) = crossings already made |
| Rotating Workforce | satisfy the hard constraints, minimise S1 + S2 + S3 | 1000·(hard violations) + soft penalty |

A heuristic h(n), such as "number of misplaced tiles" for the 8-puzzle, would *estimate the
cost still to go*. That is the next course topic (informed search: greedy best-first, A*).
This project does not compute one anywhere.

---

## 5. Strictly uninformed: what the searches use and what they do not

| Used by the searches | Why it is not a heuristic |
|---|---|
| **Frontier position**: front of the deque (BFS), top of the stack (DFS, IDDFS) | the *only* rule that picks the next node; it never looks at the state |
| **Fixed child order** from the problem definition: Sudoku digits 1→9 in row-major cells, Latin values 1→n, 8-puzzle moves Up/Down/Left/Right, golfer ids ascending, boat loads in lexicographic order, RWS day arrangements in lexicographic order | the same order for every state; nothing is sorted by quality |
| **Goal test** | yes / no only, no "how close" |
| **Hard-constraint checks** (a child that breaks a rule is pruned = backtracking) | they use only the problem's own rules |
| **Forward checking** (Golfers, Latin square: a group or row that can no longer be completed is pruned) | still only the constraints; it removes dead branches, it does not rank the living ones |
| **Symmetry breaking** (Golfers: golfer 0's groups fixed, seats increasing; Latin: reduced form) | it removes duplicate copies of the same solution; every solution stays reachable |
| **Random child order** (Golfers with `--restarts`) | the order comes from a random number generator with a fixed seed, not from the state; nothing is scored |
| **Visited set / cycle check** | it avoids repeating a state; it does not prefer any state |

What the searches **never** use: a heuristic h(n), an evaluation or score of a state, a
"most constrained variable first" rule (MRV), or any re-ordering of the frontier or of the
children by how good a state looks.

The code enforces this. `search/engine.py` calls only `successors()` and `is_goal()`. The
evaluation values shown in the UI are added by `add_evaluations()` *after* the search has
finished. `tests/test_search.py::UninformedTest` checks it by replacing `evaluate()` with a
function that raises an error and running BFS, DFS and IDDFS on all six problems; all of them
complete without calling it.


---

## 6. Why AI search problems are hard: the size of the search space

The **search space** is the set of all candidates a representation can express. A problem is
hard to search for these reasons (Michalewicz & Fogel, *How to Solve It*, ch. 1):
- **The space is huge.** Trying every candidate is impossible even for small instances (table
  below).
- **The model is a simplification.** The search solves the model, and the model's best answer
  may not be the real one.
- **The evaluation can be noisy or change over time** (e.g. travel times in a real TSP).
- **The constraints make good candidates rare.** A random grid is almost never a Sudoku, so
  even *finding* a feasible candidate is hard, before any optimisation.

The **representation decides how big the space is.** A representation that already satisfies
some constraints leaves fewer candidates. N-Queens with one queen per row and column is
n! instead of C(n², n).

Output of `python3 search/search_space.py` (candidates, and how long checking them takes at
10⁹ per second; `--n 30 --k 4` gives any other size):

| Problem | Representation | Size | Time to try them all |
|---|---|---:|---|
| SAT, 100 variables | a true/false value per variable: 2ⁿ | 1.27·10^30 | 2,911 × age of the universe |
| TSP, 10 cities | every order of the cities: n! | 3,628,800 | < 1 s |
| | fixed start, either direction: (n−1)!/2 | 181,440 | < 1 s |
| TSP, 50 cities | (n−1)!/2 | 3.04·10^62 | 6.98·10^35 × age of the universe |
| Graph Coloring, 50 vertices, 3 colors | a color per vertex: kⁿ | 7.18·10^23 | 2.27·10^7 years |
| | color names in order of first use: S(n,1)+…+S(n,k) | 1.20·10^23 | 3.79·10^6 years |
| Sudoku | a digit per cell: 9^81 | 1.97·10^77 | 4.52·10^50 × age of the universe |
| | a digit per empty cell (hard #2, 64 empty): 9^64 | 1.18·10^61 | 2.71·10^34 × age of the universe |
| N-Queens, n = 8 | 8 queens on any 8 of 64 squares: C(n², n) | 4.43·10^9 | 4 s |
| | one queen per column: nⁿ | 16,777,216 | < 1 s |
| | one queen per row and column: n! | 40,320 | < 1 s |
| N-Queens, n = 20 | C(n², n) | 2.79·10^33 | 6.40·10^6 × age of the universe |
| | n! | 2.43·10^18 | 77 years |

S(n, j) is the Stirling number of the second kind: the ways to split n vertices into j
non-empty classes. Renaming the colors does not change a coloring, so counting classes
instead of named colors removes copies of the same solution. This is the same symmetry breaking
the Golfers and Latin square solvers use.

The six problems of this project have their landscape in their own documents:
- Social Golfers: 10^197.7 schedules for 10 weeks, one partition per week;
- Sudoku: 9^e;
- Latin square: n^(n²), or (n!)^n with one permutation per row;
- 8-puzzle: 9!/2 = 181,440 reachable boards;
- Missionaries & Cannibals: 32 states;
- Rotating Workforce: 6^7 = 279,936 plans.
