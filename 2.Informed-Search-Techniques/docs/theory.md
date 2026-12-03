# Theory: course sections 4–6 in Detyra 2

The [course README](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/README.md)
(*Inteligjenca Artificiale 2026/27*, the exercises part) lists the learning outcomes of every
section. Detyra 1 covers sections 1–3 ([intro.md](../../1.Uninformed-Search-Techniques/docs/intro.md),
[theory.md](../../1.Uninformed-Search-Techniques/docs/theory.md)). This page covers **sections 4, 5
and 6** with the problems of Detyra 2. It also applies the basic concepts of **section 2** to these
problems.

Each learning outcome is answered, with the place in the project that shows it and the measured
evidence.

| Course section | Problem(s) in Detyra 2 | Code |
|---|---|---|
| 2. Basic concepts | all four | [§ Basic concepts](#section-2-basic-concepts-applied-to-detyra-2) |
| 4. Informed techniques | Blocked N-Queens | [search/astar.py](../search/astar.py), [blocked_queens.py](../problems/blocked_queens/blocked_queens.py) |
| 5. Metaheuristics: Local Search | Torso Decompositions | [localsearch/methods.py](../localsearch/methods.py), [torso_decompositions.py](../problems/torso_decompositions/torso_decompositions.py) |
| 6. CSP (with SAT) | Killer Sudoku, Guest Seating, N-Queens as a CSP | [csp/solver.py](../csp/solver.py), [sat/](../sat/cnf.py), [killer_sudoku.py](../problems/killer_sudoku/killer_sudoku.py), [guest_seating.py](../problems/guest_seating/guest_seating.py) |
| 7. Adversarial search and games | not part of Detyra 1 or 2 | — |

---

## Section 2: basic concepts applied to Detyra 2

| | Blocked N-Queens | Guest Seating | Killer Sudoku | Torso |
|---|---|---|---|---|
| **Search space** | (free rows)ⁿ ≤ nⁿ states (8⁸ ≈ 1.7·10⁷); walls version C(F, n) | Tᴳ = 10¹⁰⁰ seatings; 2¹⁰⁰⁰ assignments of the x variables | 9⁸¹ ≈ 2·10⁷⁷ grids | n! · n vectors (1,357! · 1,357 for easy) |
| **Solution representation** | `queen(i,j)` facts: one square per queen | the table of each guest | the 81 digits | x = [p₁…pₙ, t] |
| **Problem representation** | state = rows per column (positions) or the set of queen squares (walls) | CNF over x[g,t] | CSP: cells, domains {1…9}, constraints | an order (list of vertices) with its outdegrees |
| **Hard constraints** | no two queens attack, none on a blocked square | apart, together, ≤ S per table, gender ±D | rows, columns, boxes, cages | x is a permutation, 0 ≤ t < n |
| **Soft constraints** | none | none | none | none; the objectives play their part |
| **Objective function** | fewest moves to a solution (path cost) | none: satisfiability only | none: one solution | minimise t and the width; hypervolume of ≤ 20 points |
| **Evaluation function** | f(n) = g(n) + h(n) (A*), h(n) (greedy) | number of false clauses (GSAT / WalkSAT) | violated constraints (min-conflicts) | width(t*) + (torso vertices at that width)/(n+1) |

The difference between the last two rows is the one the course asks for:
- the **objective function** says what a good solution is;
- the **evaluation function** is what the algorithm computes for any candidate, including
  partial or infeasible ones, to decide where to go next.

---

## Section 4: Informed techniques

### The term *heuristic*

A heuristic h(n) estimates the cost from node n to the nearest goal, using knowledge about the
problem. An uninformed search (Detyra 1) only knows the path so far. For Blocked N-Queens,
h1–h4 estimate how many moves are still needed:

| | Heuristic | What it counts |
|---|---|---|
| h1 | attacking pairs | pairs of queens that share a segment |
| h2 | queens under attack | queens in at least one such pair |
| h3 | segment excess | Σ over all segments of (queens in it − 1)⁺ |
| h4 | max(matching, row / column / diagonal / anti-diagonal excess) | lower bounds on the moves |

### Best-First Search (Greedy Search)

Greedy best-first search expands the node with the **smallest h**, ignoring g.
[`greedy_best_first`](../search/astar.py) keeps a heap ordered by (h, insertion order) and a
reached set.

| Property | Greedy best-first |
|---|---|
| complete | only with the reached set on a finite space (tree search can loop) |
| optimal | no: it trusts h and ignores the cost already paid |
| time and memory | O(bᵐ) in the worst case; a good h makes it much faster in practice |

Blocked N-Queens, positions version, 8 × 8, seed 1 (`--n 8 --heuristic all` and `--greedy`):

| h | A* moves | A* expanded | greedy moves | greedy expanded |
|---|---|---|---|---|
| h1 | 7 | 17 | 9 | 12 |
| h2 | 7 | 80 | 10 | 27 |
| h3 | 7 | 97 | 10 | 27 |
| h4 | **6 (optimal)** | 80 | 8 | 28 |

On this board greedy expands fewer states with every heuristic, and its solutions are 1–4
moves longer. Fewer expansions are typical, not guaranteed: on a 6 × 6 board of `--experiment`,
greedy with h4 expands 46 states where A* expands 30.

### The A* algorithm and what it is used for

A* expands the node with the smallest **f(n) = g(n) + h(n)**: the cost so far plus the estimated
cost to go. [`astar`](../search/astar.py):
- a heap ordered by (f, h, insertion order);
- the cheapest known g of every reached state;
- re-opening when a cheaper path to an expanded state appears.

A* is used wherever a cheapest path is wanted and a good estimate exists:
- route planning (h = straight-line distance);
- path finding in games and robotics;
- puzzles such as the 8-puzzle (h = Manhattan distance);
- planning and scheduling as path search;
- here, repairing a queens board in the fewest moves.

### The properties of A*

| Property | Condition | In the project |
|---|---|---|
| complete | finite branching factor, step costs ≥ ε > 0 | every board with a solution was solved within the budget |
| optimal | h admissible (tree search) or consistent (graph search); with re-opening, admissible is enough | A* with h4 and h0 always returns the fewest moves (★ in the tables) |
| optimally efficient | among algorithms using the same consistent h, none expands fewer nodes with f < C\* | — |
| time and memory | O(bᵈ) in the worst case; memory is the usual limit | h0 (uniform cost) runs out of 20,000 expansions from n = 8 |

f of the expanded nodes never falls when h is consistent. The UI's f chart shows it rising for
h0 and dipping for h4. **h4 is admissible but not consistent**: the greedy matching can drop by
more than 1 in one move. That is why [`astar`](../search/astar.py) re-opens states.

### Use A* for different problems

A* runs on both versions of Blocked N-Queens; they differ in state, move and branching factor.
The same [`astar`](../search/astar.py) function is generic: its tests also run it on a weighted
graph and on a grid with the Manhattan distance
([test_astar.py](../tests/test_astar.py)).

### When a heuristic is admissible

h is **admissible** when it never overestimates: h(n) ≤ h\*(n) for every n, where h\* is the
true cost to the nearest goal. It is **consistent** when h(n) ≤ c(n, n′) + h(n′) for every step.
Consistent implies admissible.

`--experiment` measures it directly. The exact h\* of a board is
n − max over solutions G of |queens ∩ G|, from all solutions of small boards. Share of random
states where h > h\* (positions version):

| board | h1 | h2 | h3 | h4 |
|---|---|---|---|---|
| n = 5 | 85.9 % | 97.0 % | 78.6 % | **0 %** |
| n = 6 | 73.8 % | 87.0 % | 61.0 % | **0 %** |
| n = 7 | 91.3 % | 97.7 % | 85.3 % | **0 %** |

### Build admissible heuristics

Three standard ways, all used for h4:

1. **Count what every solution must pay.** In every solution, each attacking pair has at least
   one moved queen, so the moved queens cover the conflict graph. Their number is at least the
   size of any matching in it.
2. **Count what one action can change by at most 1.** One move takes one queen out of one
   segment per direction, so each direction's excess (queens − occupied segments) falls by at
   most 1 per move, and every excess is 0 in a solution.
3. **Take the maximum of admissible heuristics.** The maximum is admissible and dominates each
   of them.

The overestimating ones (h1–h3) fail the second test: one move can remove many conflicts at once.
A *relaxed problem* gives the same kind of bound. For example, with "queens may share columns
and walls are ignored", the row excess is the exact cost of the relaxed problem.

### Choose the best heuristic

Between two **admissible** heuristics, the one that **dominates** (h₂(n) ≥ h₁(n) everywhere) is
better: A* with it never expands more nodes. h4 dominates h0, and is the best admissible
heuristic here.

The **effective branching factor** b\* measures it: N + 1 = 1 + b\* + b\*² + … + b\*ᵈ, for N
generated nodes and a solution at depth d.
[`effective_branching_factor`](../search/astar.py) reproduces AIMA's example (52 nodes at depth
5 → 1.92). The two admissible heuristics, on the 6 × 6 boards of `--experiment`, both at the
optimal depth 5:

| board | b\* with h0 | b\* with h4 |
|---|---|---|
| 6 × 6 #1 | 11.45 | **3.55** |
| 6 × 6 #2 | 12.89 | **5.33** |

From 8 × 8 on, h0 runs out of 20,000 expansions. A* with h4 has b\* = 3.8 there, at the optimal
depth 6.

An inadmissible h (h1–h3) can look better, with fewer expansions and a smaller b\*, but it pays
in solution quality: 7 moves instead of 6 on 8 × 8, 9–11 instead of 8 on 10 × 10. When the
cheapest solution is required, choose **the dominating admissible heuristic**. When any solution
quickly is enough, a strong inadmissible one, or greedy search, is a fair trade.

---

## Section 5: Metaheuristics, Local Search

### The principles: initial solution, evaluation function, neighbourhood

| | In Torso Decompositions |
|---|---|
| **initial solution** | min-degree order, plus orders with random tie-breaking (the construction phase) |
| **evaluation function** | width(t\*) + (torso vertices with that width)/(n+1): the tie-break turns a plateau into a slope |
| **neighbourhood** | move one vertex to another position (n(n − 1) neighbours); half the moves pick a torso vertex of maximum outdegree |

### Why and when local search is needed

Local search is the right tool when:
- **the search space is huge** (n! orders; 1,357! for the easy graph);
- **only the final solution counts**, not the path to it;
- **the goal is to optimise**, not to prove: no complete method can finish here.

It keeps only the current state(s), so memory stays small, and it is *anytime*: stopped at any
moment, it returns the best order found so far.

### Hill-Climbing

Hill climbing moves to a neighbour that is not worse. It allows sideways moves on plateaus, and
stops after 200 neighbours without a strict improvement. Its weaknesses are **local optima,
plateaus and ridges**. Restarts are the classic fix, which is the role of the randomised starts
here.

### Genetic Algorithms

A genetic algorithm keeps a **population**. [`genetic_algorithm`](../localsearch/methods.py):
1. **selection**: tournaments of 3;
2. **crossover**: order crossover (OX), which keeps a slice of one parent and fills the rest in
   the other parent's order, so the child is still a permutation;
3. **mutation**: one neighbour move, probability 0.3;
4. **elitism**: the 2 best survive.

The first generation is the best order for the target plus 19 randomised min-degree orders.

### Simulated annealing and tabu search (the section's slides)

- **Simulated annealing** accepts a worse neighbour with probability e^(−Δ/T), with T falling
  from 1 to 0.01.
- **Tabu search** moves to the best of 10 sampled neighbours, even a worse one. The moved vertex
  stays tabu for 7 steps, unless the move beats the best so far (aspiration).

### Use local search for a problem

All four methods run on the ESA graphs with the same number of evaluations. Hypervolume of the
20 submitted points:

| | easy.gr (300 starts, 10,000 evaluations) | medium.gr (40 starts, 4,000 evaluations) |
|---|---|---|
| min-degree | 1,814,518 | 1,597,151 |
| + randomised starts | 1,815,856 | 1,613,040 |
| then hill climbing | 1,815,878 (+22) | 1,613,284 (+244) |
| then simulated annealing | 1,815,918 (+62) | 1,613,244 (+204) |
| then tabu search | 1,815,877 (+21) | 1,613,159 (+119) |
| then genetic algorithm | **1,816,675 (+819)** | **1,616,404 (+3,364)** |

- **The restarts** of the constructive heuristic lower width(0): 20 → 19 on easy, 285 → 271 on
  medium.
- **The single-state methods** (hill climbing, annealing, tabu) only refine the staircase
  slightly. The width is a maximum over hundreds of vertices, so one move seldom changes it:
  the plateau the section warns about.
- **The genetic algorithm** gains 10–30 times more with the same number of evaluations.
  Crossover takes whole blocks of the order from one parent and the rest from another, a large,
  structured jump that single moves cannot make. It moves the staircase's steps far to the left:
  on medium, width 263 at t = 1,001 instead of 267 at t = 1,082.

---

## Section 6: Constraint Satisfaction Problems

### How a CSP is defined

A CSP is a triple (X, D, C):
- X, the variables;
- D, a domain for each variable;
- C, constraints, each a scope (some variables) and a relation (allowed value combinations).

A solution assigns every variable a value from its domain so that every constraint holds.
[`csp/solver.py`](../csp/solver.py) represents a constraint as an object with
`consistent(assignment)`, `revise(domains)` and `violations(assignment)`.

### Problems as CSPs

| | Variables | Domains | Constraints |
|---|---|---|---|
| Killer Sudoku | 81 cells | {1…9} | 27 × AllDifferent; SumAllDifferent per cage |
| Guest Seating | one per guest | the T tables | apart, together, ≤ S per table, gender ±D |
| Blocked N-Queens (positions) | one per column | its free rows | NoAttack for every pair of columns ([`to_csp`](../problems/blocked_queens/blocked_queens.py)) |

### Advantages and disadvantages of the CSP view

- **Advantages:**
  - one general solver for many problems;
  - the constraints can *prune* (propagation) instead of only *testing* full candidates;
  - general heuristics (MRV, min-conflicts) need no problem knowledge;
  - structure (a variable's scope) is visible to the solver.
- **Disadvantages:**
  - only finite domains and hard constraints fit naturally; optimisation (Torso) and path costs
    (A*) do not;
  - n-ary constraints (cages) need their own propagation;
  - the worst case stays exponential: O(dⁿ).

### The main techniques

1. **Search:** backtracking, with forward checking and dynamic variable ordering.
2. **Inference:** constraint propagation (arc consistency, AC-3).
3. **Local search:** min-conflicts.
4. **Reduction:** to SAT, then a SAT solver.

The project uses all four.

### Constraint propagation and its time complexity

Propagation removes values that cannot be part of any solution:
- `AllDifferent.revise` removes a fixed cell's value from the others;
- `SumAllDifferent.revise` keeps only digits that appear in some combination with the right
  sum: a 2-cell cage with sum 3 keeps {1, 2};
- **AC-3** keeps a queue of constraints and re-queues the constraints of every variable whose
  domain shrank.

**Complexity:**
- for binary constraints, AC-3 is O(e·d³) for e constraints and domain size d;
- a constraint is re-queued at most d times per variable, and each revision costs O(d²);
- an n-ary cage revision enumerates at most 9!/(9−k)! combinations for k cells.

### Why propagation is not always enough

`--compare` runs **propagation only**: the single-cell cages, then AC-3 to a fixpoint, with no
search.

| puzzle | cells fixed by propagation alone |
|---|---|
| easy | **81 of 81**: solved without search |
| medium | 17 of 81 |
| hard 1 / 2 / 3 | 15 / 14 / 15 of 81 |
| expert 1 / 2 / 3 | 6 / 4 / 2 of 81 |

Arc consistency is a *local* property: every value has support in each constraint separately.
It doesn't guarantee a global solution: 300+ values stay possible on the hard puzzles, 500+ on
the expert ones.
Search, with propagation inside it, has to finish the job.

### Backtracking, forward checking and why forward checking wins

- **Backtracking (`bt`)** assigns one variable at a time and undoes the last choice when a
  constraint breaks. It finds a conflict only once all of the conflict's variables are assigned.
- **Forward checking (`fc`)** removes, after each assignment, the values of the neighbours that
  conflict with it. A domain that becomes empty is a dead end found **before** the search goes
  deeper.

Nodes tried (budget 100,000), single cages placed first:

| puzzle | bt | fc | fc+mrv | mac |
|---|---|---|---|---|
| easy | 18,002 | 164 | 79 | 56 |
| medium | 54,768 | 875 | 94 | 67 |
| hard 1 | budget used up | 1,467 | 226 | 71 |
| hard 2 | budget used up | 5,057 | 5,866 | 132 |
| hard 3 | budget used up | 7,743 | 3,025 | 209 |
| expert 1 | budget used up | budget used up | budget used up | 282 |
| expert 2 | 59,578 | 1,059 | 8,085 | 95 |
| expert 3 | budget used up | 37,429 | 17,932 | 195 |

### Dynamic ordering heuristics

- **MRV** (minimum remaining values) branches on the variable with the fewest values left. It
  fails first, so bad branches are cut near the root. Ties go to the variable in the most
  constraints (the degree heuristic).
- **LCV** (least constraining value) would order the values; values are tried in increasing
  order here.

MRV usually cuts the nodes by a factor of 5–20. On hard 2 its tie-breaking leads into a bad
branch, an honest example that a heuristic is not a guarantee.

### The min-conflict heuristic

[`min_conflicts`](../csp/solver.py) starts from a complete assignment. It then repeatedly takes
a variable of a violated constraint and gives it the value with the fewest violations, plus a
small random-walk probability.

| Problem | Result |
|---|---|
| Blocked N-Queens as a CSP | solves n = 8, 20, 50, 100 in a few hundred steps (100 × 100: 159 steps, 0.3 s) |
| Killer Sudoku | stuck: 26–59 violations left after 20,000 steps, even on the easy puzzle |

Min-conflicts shines when solutions are dense and constraints loose (N-Queens). It fails on
tightly coupled puzzles, where every change breaks a cage sum somewhere else.

### Reduce a CSP to a SAT formula in CNF

The **direct encoding**:
1. one Boolean x[v,d] per variable v and value d;
2. at-least-one clause (x[v,d₁] ∨ … ∨ x[v,dₖ]) per variable;
3. at-most-one clauses (¬x[v,d] ∨ ¬x[v,d′]);
4. every forbidden combination of a constraint as a clause.

Guest seating is exactly this:

| Clauses | What they encode |
|---|---|
| (1) + (2) | each guest variable takes one table |
| (4), (5) | apart and together constraints |
| (3), (6) | cardinality constraints, encoded with sequential counters |

For 100 guests that is 1,000 + 15,780 variables and 40,010 clauses; see
[guest_seating.md](../problems/guest_seating/guest_seating.md).

### GSAT and WalkSAT

- **[GSAT](../sat/gsat.py)** starts from a random assignment and flips the variable with the
  largest *make − break* (false clauses made true minus true clauses made false). It restarts
  after `max_flips`.
- **[WalkSAT](../sat/walksat.py)** picks a false clause; with probability p it flips a random
  variable of it, otherwise the one that breaks the fewest clauses.
- Both are **incomplete**: they can find a model, never prove there is none. DPLL is complete.

Same CNF, same seed (`--local`):

| party | DPLL | GSAT | WalkSAT |
|---|---|---|---|
| 10 guests | model | model | model |
| 20 guests | model, 5 ms | none: 3 false clauses left | model after 10,866 flips |
| 30 guests | model | none: 5 false clauses left | model after 40,248 flips |
| 100 guests | model, 0.7 s | none: 1,177 false clauses left | none |

WalkSAT's random walk escapes the local minima where GSAT's pure greed stalls. Both suffer from
the counter variables: those only follow the x variables, so flipping them one at a time leads
nowhere.
