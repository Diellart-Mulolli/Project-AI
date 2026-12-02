# Project-AI

Course project for Artificial Intelligence 2026
([course repository](https://github.com/adrianymeri/Artificial-Intelligence-2026)). Each
assignment has its own folder:

| Assignment | Folder | Topic | Status |
|---|---|---|---|
| [Detyra 1](#detyra-1--uninformed-search-techniques) | `1.Uninformed-Search-Techniques/` | uninformed search (BFS, DFS, IDDFS, backtracking) on six classic problems | complete |
| [Detyra 2](#detyra-2--informed-search-techniques-csp-and-sat) | `2.Informed-Search-Techniques/` | A*, SAT, constraint programming and metaheuristics | implemented, due 3 December 2026 |

## Requirements

Python 3.8 or newer. Only the standard library is used, so [requirements.txt](requirements.txt)
lists no packages and `pip install -r requirements.txt` installs nothing. The UI runs in any
current browser; its icons come from the Font Awesome CDN, and everything else works offline.

## Project structure

```
Project-AI/
├── README.md                        this file: both assignments
├── requirements.txt                 standard library only
├── 1.Uninformed-Search-Techniques/  Detyra 1
│   ├── problems/                    one self-contained package per problem
│   │   ├── social_golfers/          social_golfers.py (DFS solver), model.py, social_golfers.md
│   │   ├── sudoku/                  sudoku.py (BFS solver), puzzles.py, model.py, sudoku.md
│   │   ├── latin_square/            latin_square.py (IDDFS + backtracking), model.py, latin_square.md
│   │   ├── eight_puzzle/            eight_puzzle.py (problem + tree), model.py, eight_puzzle.md, diagrams/
│   │   ├── missionaries_cannibals/  missionaries_cannibals.py, model.py, missionaries_cannibals.md, diagrams/
│   │   ├── rotating_workforce/      rotating_workforce.py, model.py, rotating_workforce.md, diagrams/
│   │   └── registry.py              every problem model by key
│   ├── search/                      shared uninformed search: engine, model base, trees, complexity, search_space
│   │   └── search.md
│   ├── ui/                          the browser UI (see below)
│   ├── docs/
│   │   ├── intro.md                 definitions of AI, Turing test, history, agents
│   │   └── theory.md                uninformed strategies, complexity, constraints, evaluation
│   └── tests/                       test_problems.py (solvers, trees), test_search.py (engine, models, UI server)
└── 2.Informed-Search-Techniques/    Detyra 2
    ├── problems/                    one package per problem
    │   ├── blocked_queens/          blocked_queens.py (A*, two versions), instances/, blocked_queens.md
    │   ├── guest_seating/           guest_seating.py (SAT formula, DPLL), guest_seating.md
    │   ├── killer_sudoku/           killer_sudoku.py (CSP), puzzles.txt, killer_sudoku.md
    │   └── torso_decompositions/    torso_decompositions.py (metaheuristics), data/ (ESA graphs), torso_decompositions.md
    ├── search/astar.py              A*: heap ordered by (f, h, insertion), closed set, re-opening
    ├── sat/                         cnf.py (cardinality encodings, DIMACS), dpll.py, walksat.py
    ├── csp/solver.py                backtracking, forward checking, MRV, AC-3
    ├── localsearch/methods.py       hill climbing, simulated annealing, tabu search
    ├── ui/                          the browser UI: app.py (server), static/ (page)
    └── tests/                       one test file per package
```

In each Detyra 1 problem folder, `<name>.py` is the problem itself: a fast dedicated solver for the
constraint problems, or the problem definition plus its search tree for the path problems.
`model.py` describes the same problem for the generic engine in `search/`, which runs BFS, DFS
and IDDFS on any of them.

---

## Detyra 1 — Uninformed Search Techniques

Six classic AI problems solved with **uninformed search** (BFS, DFS, IDDFS and backtracking),
each modelled as a search problem, documented, tested, and replayable step by step in a
browser UI.

| Problem | Kind | Solved with | Document |
|---|---|---|---|
| Social Golfers (32 golfers, 8 groups of 4) | constraint problem | DFS + backtracking (with restarts from 7 weeks) | [social_golfers.md](1.Uninformed-Search-Techniques/problems/social_golfers/social_golfers.md) |
| Sudoku (easy / medium / hard) | constraint problem | BFS + backtracking | [sudoku.md](1.Uninformed-Search-Techniques/problems/sudoku/sudoku.md) |
| Latin Square n × n | constraint problem | IDDFS and backtracking | [latin_square.md](1.Uninformed-Search-Techniques/problems/latin_square/latin_square.md) |
| 8-Puzzle | path finding | search tree, BFS / DFS / IDDFS | [eight_puzzle.md](1.Uninformed-Search-Techniques/problems/eight_puzzle/eight_puzzle.md) |
| Missionaries and Cannibals | path finding | search tree, BFS / DFS / IDDFS | [missionaries_cannibals.md](1.Uninformed-Search-Techniques/problems/missionaries_cannibals/missionaries_cannibals.md) |
| Rotating Workforce Scheduling | scheduling | search tree, BFS / DFS / IDDFS | [rotating_workforce.md](1.Uninformed-Search-Techniques/problems/rotating_workforce/rotating_workforce.md) |

Every problem document covers:
- the problem and its formulation: state and its Python data structure, variables and
  domains, actions, initial and goal state, path cost;
- hard and soft constraints;
- the objective and evaluation functions, as formulas;
- the state space (landscape) and its size;
- the search (a search-tree drawing for the path problems) and results, including how BFS,
  DFS and IDDFS compare on it.

Shared material:
- [search/search.md](1.Uninformed-Search-Techniques/search/search.md): the shared search engine and how the search trees are
  built.
- [docs/intro.md](1.Uninformed-Search-Techniques/docs/intro.md): course section 1, the definitions of AI, the Turing test,
  the history of AI and the agent view of the six problems.
- [docs/theory.md](1.Uninformed-Search-Techniques/docs/theory.md): all uninformed strategies, Big-O and exact worst-case node
  counts, hard vs soft constraints, objective vs evaluation function, why search problems are
  hard and the search-space size of SAT, TSP, Graph Coloring, Sudoku and N-Queens.
- [UI](#ui): every problem in the browser.

IDDFS (Iterative Deepening Depth-First Search) is what the course calls "ID". Every strategy in
this project is strictly uninformed: no heuristic and no evaluation of a state is used to choose
what to expand, and a test proves it ([docs/theory.md](1.Uninformed-Search-Techniques/docs/theory.md), section 5).

**Course assignment** ([Detyra1.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra1.md),
*Teknikat e Painformuara të Kërkimit*):

| Assignment item | Where |
|---|---|
| Social Golfers: model, representation, objective function, landscape, DFS + backtracking | [problems/social_golfers](1.Uninformed-Search-Techniques/problems/social_golfers/social_golfers.md) |
| Sudoku (easy, medium, hard): model, representation, objective function, landscape, BFS + backtracking | [problems/sudoku](1.Uninformed-Search-Techniques/problems/sudoku/sudoku.md) |
| Latin Square: model, representation, objective function, landscape, IDDFS + backtracking | [problems/latin_square](1.Uninformed-Search-Techniques/problems/latin_square/latin_square.md) |
| Search trees for 8-Puzzle, Missionaries and Cannibals, Rotating Workforce Scheduling | [problems/eight_puzzle](1.Uninformed-Search-Techniques/problems/eight_puzzle/eight_puzzle.md), [problems/missionaries_cannibals](1.Uninformed-Search-Techniques/problems/missionaries_cannibals/missionaries_cannibals.md), [problems/rotating_workforce](1.Uninformed-Search-Techniques/problems/rotating_workforce/rotating_workforce.md), built by [search/](1.Uninformed-Search-Techniques/search/search.md) |

### Running

Run the commands from the Detyra 1 folder (`python3 -m problems.sudoku.sudoku` works too). On Linux
and macOS the command is `python3`; on Windows type `python` (or `py`) instead.

```bash
cd 1.Uninformed-Search-Techniques                                  # the Detyra 1 folder
python3 problems/social_golfers/social_golfers.py                  # how many weeks? (DFS, then DFS with restarts)
python3 problems/social_golfers/social_golfers.py --weeks 7 --restarts
python3 problems/social_golfers/social_golfers.py --landscape
python3 problems/sudoku/sudoku.py                                  # easy, medium and hard puzzles (BFS)
python3 problems/sudoku/sudoku.py hard
python3 problems/latin_square/latin_square.py 5                    # IDDFS and backtracking
python3 problems/eight_puzzle/eight_puzzle.py                      # 8-puzzle search tree
python3 problems/missionaries_cannibals/missionaries_cannibals.py  # missionaries and cannibals tree
python3 problems/rotating_workforce/rotating_workforce.py          # rotating workforce tree
python3 search/draw_trees.py all --export                          # the three trees as Mermaid / DOT files
python3 search/complexity.py                                       # worst-case node counts of BFS, DFS and IDDFS
python3 search/search_space.py                                     # search space of SAT, TSP, Graph Coloring, Sudoku, N-Queens
python3 ui/app.py                                                  # the UI (http://127.0.0.1:8000)
python3 -m unittest discover tests -v                              # all tests
```

### UI

From the Detyra 1 folder, `python3 ui/app.py` opens a page with one tab per problem: Social Golfers, Sudoku, Latin Square,
8-Puzzle, Missionaries & Cannibals and Rotating Workforce. Each tab runs BFS, DFS and IDDFS on
the chosen instance and replays any of them step by step.

```bash
python3 ui/app.py                        # opens http://127.0.0.1:8000
python3 ui/app.py --port 8080 --no-browser
```

**The page.**
- **Header:** the title, a logo made of the six problems' icons in their colours, one tab per
  problem, a light / dark switch (remembered in the browser) and a keyboard button that lists
  the shortcuts.
- **One screen per problem:** everything fits the window and nothing scrolls. On screens
  narrower than 1000 px or lower than 560 px it falls back to a normal scrolling page.
- **Animation:** tiles slide in the 8-puzzle, the boat crosses the river past grass with
  wind-blown leaves, newly filled cells pop, and the bars and chart lines grow when a new
  search arrives.

**Controls.**
- `Space` play / pause · `←` `→` one step · `Home` `End` first / last step
- `B` / `D` / `I` switch BFS / DFS / IDDFS · `S` plays the solution from the initial state (and back to the search) · `T` opens the large search tree · `C` opens the full comparison · `Esc` closes a pop-up
- The speed slider goes from 1 to 500 steps per second; at high speed only the newest step is drawn.

**Server behaviour.** The server restarts itself whenever a `.py` file of the project changes.
At start-up the page checks the server's version, and a red banner warns if an old server
process is still running. Answers are cached, and every tab's default instance is fetched in the
background, so switching tabs is instant.

#### What the page shows

| Panel | Content |
|---|---|
| **Instance** | sliders for the numeric parameters (groups / golfers / weeks, Latin square size `n`, scramble moves, employees, node budget), one per row with a notch for every value, and radio buttons for settings with only 2–3 values (Sudoku level and puzzle, boat capacity). Changing one runs BFS, DFS **and** IDDFS again |
| **Model** (5 tabs, text sized to fill the card without clipping) | *State* (what a state is, its Python data structure, initial and goal state) · *Rules* (**hard** and **soft** constraints, actions) · *f(x)* (**objective** and **evaluation** function, drawn as formulas) · *Search* (how BFS, DFS and IDDFS behave on this problem, repeated states) · *Big-O* (the worst-case formulas, every variable explained — b branching factor, d goal depth, m maximum depth, i tree level, N nodes visited, M memory — and a table of worst case vs this run) |
| **Current state** | the state at the selected step, drawn as a grid, table, board or river, with its status (expanded / dead end / cutoff / goal). The **Step** slider and the ⏮ ◀ ▶ ▶ ⏭ buttons replay the search one node at a time. The line below shows the depth, the action, the IDDFS iteration `L` and the evaluation value (computed after the search, for display only) |
| **Search tree** | the tree explored so far, drawn as a graph that grows while you play. Filled circles are visited nodes and the ringed one is the current node; hollow numbered circles are the frontier (1 = expanded next, so you can see the queue order of BFS and the stack order of DFS / IDDFS); green with ✓ = goal, red = dead end, amber = cut off by the IDDFS depth limit; `✕n` = children pruned by a hard constraint; the path to the current node is highlighted, and turns green when the current node is the goal: that root → goal path is the solution, also written out next to the **✓ solution** badge. A legend under the tree (and under the large tree) shows every symbol, with a longer explanation on hover. **◎ follow** keeps the current node in view; drag to pan, scroll to zoom, **⤢ fit** shows everything. Big trees are trimmed around the current node (`+N` = hidden children, `⋮` = levels above). For IDDFS it shows the current iteration |
| **Frontier** | the next nodes waiting, in the order they will be taken out: front of the BFS queue, top of the DFS / IDDFS stack |
| **Search / Solution** (switch above the state, **▶ play solution** in the goal card, or `S`) | *Search* replays the search node by node. *Solution* plays only the solution the strategy found: from the initial state, one move per step, with the same controls (its own, slower speed), the path growing in the tree and the moves still to come in the strip below. Available when the strategy found a goal |
| **Python value** | type and `repr()` of the real Python object, e.g. `str[81]` for Sudoku; click it to see it whole |
| **⛶ large tree** (or `T`) | full-window tree with a **Graph** / **Text** switch. The text tree lists every recorded step (the first 1,000) with its depth in a left column; a child that continues the path keeps its parent's column (`↓`) and side children that end there are stubs (`├╴`), so even a DFS path ~1,000 levels deep stays one readable column |
| **Goal state** | the goal the selected strategy reached (named in the title), with one row of blocks for depth, nodes visited, evaluation and (IDDFS) iterations — or why it stopped (budget, memory, no solution) |
| **BFS vs DFS vs IDDFS** | result of each strategy, then bars (log scale) for nodes visited, maximum frontier (memory), solution depth and time, and a chart of the frontier size during the three searches with a cursor on the replayed step |
| **Full comparison** (click the chart, **⤢ details** or `C`) | a modal with one card per strategy — result, solution depth, nodes visited, peak frontier, generated, pruned, repeated, dead ends, time, IDDFS iterations, ★ on the best value — and a large chart of the frontier size (memory) against the nodes visited, with axes, log / linear scales for each axis, end markers (✓ goal, ∅ no solution, ✗ stopped) and a hover read-out of all three strategies |

#### How the UI code is organised

```
ui/
├── app.py         http.server: GET /api/version, /api/problems, /api/run?problem=...&budget=...;
│                  runs search/engine.py on the models of problems/registry.py, and restarts
│                  itself when a .py file changes (only once the new code imports)
└── static/        index.html, style.css, app.js (states, sliders, chart), tree.js (search tree graph),
                   math.js (TeX → MathML: formulas drawn by the browser, no library, works offline)
```

The search itself is in [search/engine.py](1.Uninformed-Search-Techniques/search/engine.py) and each problem's model in
`problems/<name>/model.py`: STATE, DATA_STRUCTURE, HARD, SOFT, OBJECTIVE, EVALUATION, ACTIONS,
INITIAL, GOAL, STRATEGIES, plus `initial`, `successors()`, `is_goal()`, `evaluate()`,
`complexity()` and `view()`.

The three strategies differ only in how the frontier is used:

```python
frontier = deque([root]) if bfs else [root]          # FIFO queue  vs  LIFO stack
node = frontier.popleft() if bfs else frontier.pop()  # oldest node vs newest node
# IDDFS: the DFS stack, but nodes at depth == L are not expanded; L = 0, 1, 2, ... until a goal
```

Children that break a hard constraint are *pruned*: they are never added, which is the
backtracking part. A node with no valid child is a *dead end*, and a node IDDFS does not expand
because of its depth limit is a *cutoff*. In the 8-puzzle and Missionaries & Cannibals the same
state can be reached by different paths:
- BFS and DFS keep a `set` of reached states (graph search).
- IDDFS only checks the current path for cycles, which keeps it complete.

#### State and data structure of each problem

| Problem | State | Python data structure |
|---|---|---|
| Social Golfers | partial schedule + who met whom | `(slots, met)`: `slots` = tuple of golfer ids in seat order, `met` = tuple of `n` int bitmasks |
| Sudoku | partly filled 9×9 grid | `str` of 81 chars, `'0'` = empty |
| Latin Square | partly filled n×n grid | `tuple` of n·n ints, `0` = empty |
| 8-Puzzle | positions of tiles and blank | `tuple` of 9 ints, `0` = blank |
| Missionaries & Cannibals | people on the left bank + boat side | `tuple (M, C, B)` |
| Rotating Workforce | first d days of the n-week cyclic plan | `tuple` of columns, each a `tuple` of `'D' / 'N' / '-'` |

All states are immutable and hashable. BFS keeps many states alive at the same time, so a child
must be a new object, not a modified copy of its parent. Hashable states can also go into the
visited `set`.

#### BFS vs DFS vs IDDFS in these problems

Default instance of each tab, node budget 200,000 (visited nodes, peak frontier):

| Problem | BFS | DFS | IDDFS | Better uninformed choice |
|---|---|---|---|---|
| Social Golfers (12 golfers, 4×3, 3 weeks) | budget used up, queue 154,080 | **50**, stack 43 | budget used up after 20 of 28 iterations, stack 33 | **DFS**: every goal is at the bottom of a deep tree |
| Sudoku easy #1 | 90, queue 5 | **71**, stack 6 | 2,374 in 46 iterations, stack 6 | both BFS and DFS; the puzzle is almost forced |
| Sudoku hard #1 | needs ≈ 2 million (queue ≈ 350,000) | **49,559**, stack 32 | budget used up after 16 of 61 iterations | **DFS** (BFS only to prove the solution is unique) |
| Latin Square n = 5 | 584, queue 58 | **17**, stack 7 | 3,507 in 17 iterations, stack 7 | **DFS / backtracking**: goals only at depth (n−1)² |
| 8-Puzzle (8 scramble moves) | **8 moves** (optimal), 261, queue 146 | a 22,122-move solution, 163,272 | **8 moves** (optimal), 634, stack **8** | **IDDFS** (or BFS): shallow goals, shortest path wanted |
| Missionaries & Cannibals (3, boat 2) | **11 crossings**, 15 | 11 crossings, 13 | **11 crossings**, 162 | any; BFS / IDDFS guarantee the fewest crossings |
| Rotating Workforce (3 employees) | 2,060, queue 1,290 | **11**, stack 16 | 3,252 in 8 iterations, stack 16 | **DFS**: fixed depth 7, many valid plans |

In short:
- **BFS** is complete and finds the shallowest goal, but its memory grows with the width of each
  level (`O(b^d)`).
- **DFS** keeps one path and its siblings (`O(b·m)` memory). It is the right choice when every
  solution lies at the same, known depth, as in Social Golfers, Sudoku, Latin Square and
  Rotating Workforce. With the constraint checks it becomes **backtracking**. It is not optimal,
  as the 22,122-move 8-puzzle solution shows.
- **IDDFS** has DFS memory (`O(b·d)`) and BFS completeness and optimality. It pays by re-visiting
  the upper levels once per iteration, which is cheap in wide trees (about +20 % for b = 6). It
  is expensive when the only goals sit at the bottom of a deep tree.

#### No heuristic

The next node is chosen only by its position in the frontier, and children come in the fixed
order of the problem definition. `search.engine.search()` calls nothing but `successors()` and
`is_goal()`. The test `UninformedTest` replaces `evaluate()` with a function that raises an error,
runs every strategy on every problem, and passes. The evaluation shown for the 8-puzzle and
Missionaries & Cannibals is g(n), the cost already paid, not an estimate of the cost to go.

### Theory

[docs/intro.md](1.Uninformed-Search-Techniques/docs/intro.md) covers section 1 of the course: the four kinds of AI definition,
the Turing test and its total version, the history of AI by period, and the environment
properties (fully observable, deterministic, static, …) that make offline search enough here.

[docs/theory.md](1.Uninformed-Search-Techniques/docs/theory.md) covers the learning outcomes of the uninformed-search part of the course:
- all uninformed strategies (BFS, uniform-cost, DFS, backtracking, depth-limited, iterative
  deepening, bidirectional) and their completeness and optimality;
- time and memory in O-notation, with the exact worst-case number of visited nodes for each problem;
- the strengths and weaknesses of DF, BF and ID (IDDFS);
- hard vs soft constraints, and the objective function vs the evaluation function;
- an audit of everything the searches use, showing that none of it is a heuristic;
- why AI search problems are hard, and the search-space size of SAT, TSP, Graph Coloring,
  Sudoku and N-Queens under different representations.

### Results in short

- **Social Golfers.** At most ⌊31/3⌋ = 10 weeks are possible. DFS with backtracking finds a
  valid 6-week schedule in under a second. For 7 weeks the fixed order thrashes; DFS with
  restarts (random order, a new run every 20,000 nodes) finds 7 weeks in under half a second.
  8 weeks were not found in 12 runs of 9 minutes, which is the limit of uninformed search here.
- **Sudoku.** BFS solves all six built-in puzzles and proves each solution is unique: easy in
  under 1,000 nodes, hard ones ("world's hardest" and a 17-clue puzzle) in 2–4 million nodes
  and a few seconds.
- **Latin Square.** IDDFS solves n ≤ 6 in under a second. Every goal sits at depth (n−1)², so
  the repeated shallower iterations dominate the cost. Backtracking reaches n = 20 in under a
  second.
- **Search trees.** 8-puzzle solution at depth 4 (tree of 45 nodes). Missionaries and Cannibals
  needs 11 crossings (49 nodes, 18 pruned). The RWS 3-week plan is found at depth 7 (20 of 42
  children pruned).

---

## Detyra 2 — Informed Search Techniques, CSP and SAT

**Course assignment** ([Detyra2.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md),
*Teknikat e Informuara të Kërkimit*), due 3 December 2026.

**Status:** all four problems are implemented, documented and tested. Torso runs on the ESA graphs easy.gr and medium.gr (in `problems/torso_decompositions/data/`, GPL-3.0).

| # | Problem | Method | What the assignment asks | Document |
|---|---|---|---|---|
| 1 | [Blocked N-Queens](https://dtai.cs.kuleuven.be/events/ASP-competition/Benchmarks/BlockedQueens.shtml) | A* | Solve the problem with A*. Define at least three heuristics. Propose an admissible heuristic based on the results of #2 | [blocked_queens.md](2.Informed-Search-Techniques/problems/blocked_queens/blocked_queens.md) |
| 2 | Guest seating | SAT | 100 guests sit at 10 tables of 10 chairs. Given a list of pairs who may not sit at the same table and a list of guests who must sit at the same table, and with the gender difference at most ±3, define the SAT formula that seats everyone | [guest_seating.md](2.Informed-Search-Techniques/problems/guest_seating/guest_seating.md) |
| 3 | [Killer Sudoku](https://sudoku.com/killer) | Constraint programming (CSP) | Solve Killer Sudoku with constraint programming | [killer_sudoku.md](2.Informed-Search-Techniques/problems/killer_sudoku/killer_sudoku.md) |
| 4 | [Torso Decompositions](https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About) (ESA SpOC 3) | Metaheuristics, local search | Solve the problem with metaheuristic algorithms | [torso_decompositions.md](2.Informed-Search-Techniques/problems/torso_decompositions/torso_decompositions.md) |

Run the commands from the Detyra 2 folder:

```bash
cd 2.Informed-Search-Techniques
python3 problems/blocked_queens/blocked_queens.py                  # the page's 4 x 4 example with A* (h4)
python3 problems/blocked_queens/blocked_queens.py --walls           # blocked squares also stop attacks
python3 problems/blocked_queens/blocked_queens.py --n 8 --heuristic all
python3 problems/blocked_queens/blocked_queens.py --experiment      # h vs h*, A* with h0..h4, both versions
python3 problems/guest_seating/guest_seating.py                     # 100 guests: SAT formula and DPLL
python3 problems/guest_seating/guest_seating.py --unsat             # 11 guests who must sit together: UNSAT
python3 problems/guest_seating/guest_seating.py --dimacs seating.cnf
python3 problems/killer_sudoku/killer_sudoku.py                     # single-cell cages first, then MAC
python3 problems/killer_sudoku/killer_sudoku.py --compare           # bt, fc, fc+mrv, mac
python3 problems/torso_decompositions/torso_decompositions.py --example
python3 problems/torso_decompositions/torso_decompositions.py       # random graph: hill climbing, annealing, tabu
python3 problems/torso_decompositions/torso_decompositions.py --graph problems/torso_decompositions/data/easy.gr --starts 300 --budget 10000 --submit easy.json
python3 ui/app.py                                                   # the UI (http://127.0.0.1:8001)
python3 -m unittest discover tests -v                               # all Detyra 2 tests
```

### Detyra 2 UI

`python3 ui/app.py` (from `2.Informed-Search-Techniques/`) opens a page with one tab per problem,
in the same style as the Detyra 1 UI:
- **left:** the instance (sliders and choices) and the model (formulation, heuristics or
  formula, method, Big-O);
- **centre:** the problem drawn, with a step player;
- **right:** the comparison and a chart.

| Tab | Centre | Right |
|---|---|---|
| Blocked N-Queens | the board in either version; replays A*'s solution move by move, with the attacking pairs, g and h1–h4 of each board | every heuristic: moves, expanded states, frontier, ms; h compared with the exact h\* (n ≤ 7); f = g + h of every expanded state |
| Guest Seating | the tables with every guest; hover a guest to see who must sit with them (green) or apart (red) | variables, clauses per condition, DPLL decisions / propagations / conflicts; men and women per table |
| Killer Sudoku | the cages; the single-cell cages are placed first, then the search is replayed: values kept, rejected and cleared | nodes and rejections of bt, fc, fc+mrv and mac; filled cells during the search (every drop is backtracking) |
| Torso | the Pareto fronts (t, width) of min-degree, the randomised starts and each metaheuristic; for the page's example, the order with its fill edges and a slider for t | hypervolume of the front and of the 20 submitted points; gain over min-degree; the 20 points |

Keyboard: `1`–`4` problem, `Space` play, `←` `→` step, `Home` `End`.

| Problem | Main result |
|---|---|
| Blocked N-Queens | h1–h3 overestimate h\* on 36–100 % of random states; the proposed h4 never does, and A* with h4 always returns the fewest moves |
| Guest seating | 100 guests: 1,000 variables x[g,t] + 15,780 counter variables, 40,010 clauses; DPLL seats everyone in 0.65 s and proves the 11-guest chain UNSAT in 0.03 s |
| Killer Sudoku | hard puzzles: plain backtracking runs out of 100,000 nodes, forward checking needs 1,500–7,700, MAC 71–209 |
| Torso | ESA medium.gr: randomised min-degree starts lower width(0) from 285 to 271 (hypervolume 1,599,241 → 1,614,928); hill climbing then reaches 1,615,232. The local search adds little: the width is a maximum, so moves sit on plateaus |

The Albanian title says *informed* search, while the English words in brackets say "Uninformed
Search Techniques". A* with heuristics is informed search, so the folder name follows the
Albanian title.
