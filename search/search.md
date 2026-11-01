# Search — the shared uninformed-search code

Every problem in [problems/](../problems) is solved and drawn with the same small library:

| File | What it does |
|---|---|
| [engine.py](engine.py) | `search(problem, "bfs" \| "dfs" \| "ids")`: one generic loop for BFS, DFS and IDDFS that records every step (used by the UI). `add_evaluations()` adds the display-only evaluation values after the search |
| [model.py](model.py) | `Model`, the base class of the problem models (`problems/<name>/model.py`): what a state is, its data structure, hard and soft constraints, objective and evaluation function, actions, initial and goal state, as text and formulas |
| [tree.py](tree.py) | builds search trees (`build_tree`, `build_path_tree`), finds the BFS solution (`bfs_solution`) and draws a tree as ASCII, Mermaid or Graphviz DOT |
| [draw_trees.py](draw_trees.py) | command line that draws the trees of the path problems (8-puzzle, Missionaries and Cannibals, Rotating Workforce) |
| [complexity.py](complexity.py) | worst-case visited nodes and memory of BFS, DFS and IDDFS (exact big-integer counts); prints the table for every problem |

```bash
python3 search/draw_trees.py                       # the three trees, as ASCII
python3 search/draw_trees.py puzzle --depth 3      # 8-puzzle tree down to depth 3
python3 search/draw_trees.py mc --repeated path    # cycle check on the path instead of graph search
python3 search/draw_trees.py puzzle --repeated none # plain tree search (repeated states expanded)
python3 search/draw_trees.py rws --tree full --depth 2
python3 search/draw_trees.py all --export          # problems/<name>/diagrams/<name>.mmd and .dot
python3 search/complexity.py                       # worst-case table for the default instance of every problem
```

## The problem interface

A problem only has to provide:
- `initial`: the initial state, which must be immutable and hashable;
- `successors(state)`: yields `(action, child, ok, note)` in a **fixed order** given by the
  problem definition, where `ok = False` means the child breaks a hard constraint;
- `is_goal(state)`.

The models add `view(state)` (data for drawing the state in the browser), `evaluate(state, depth)`
(display only) and `complexity(d)` (b, d, m and the worst-case numbers).

## BFS, DFS and IDDFS in one loop

The three strategies differ only in the frontier:

```python
frontier = deque([root]) if bfs else [root]          # FIFO queue  vs  LIFO stack
node = frontier.popleft() if bfs else frontier.pop()  # oldest node vs newest node
# IDDFS: the DFS stack, but nodes at depth == L are not expanded; L = 0, 1, 2, ... until a goal
```

- **Pruning:** children that break a hard constraint are never added. That is the
  backtracking part. A node with no valid child is a *dead end*, and a node IDDFS does not expand
  because of its depth limit is a *cutoff*.
- **Repeated states:** when the same state can be reached by different paths (8-puzzle,
  Missionaries and Cannibals), BFS and DFS keep a `set` of reached states (graph search). IDDFS
  only skips states already on its own path, which keeps it complete.

**Strictly uninformed.** `search()` calls nothing but `successors()` and `is_goal()`. The next
node is chosen only by its position in the frontier. No heuristic, score or evaluation of a
state is ever consulted, and the test `UninformedTest` in `tests/test_search.py` proves it.

## How a search tree is built

A **node** holds a state, its parent, the action that led to it and its depth. The **root** holds
the initial state. **Expanding** a node applies every action, in the problem's fixed order, and
creates one child per resulting state. The **complete search tree** contains every path that
starts at the initial state. Its size grows like b^d (branching factor b, depth d), and it is
infinite as soon as actions can undo each other (8-puzzle, Missionaries and Cannibals). The
drawings keep it finite in three ways:

- **Pruning:** a child that breaks a hard constraint is drawn (red, dashed) but never expanded.
- **Repeated states:**
  - `--repeated graph` (the default): a state already in the tree is drawn (grey, dashed) but
    not expanded again.
  - `--repeated path`: only a state that repeats one of its own ancestors is skipped (a cycle
    check).
  - `--repeated none`: plain tree search; every state is expanded.
- **Which nodes are expanded:**
  - **full tree:** every node is expanded breadth first down to a depth limit (`--depth`).
  - **path tree:** only the nodes on the solution path are expanded, with *all* their children.
    This shows the branching factor and the pruned branches at every level, and is used when
    the full tree is too large to draw (Rotating Workforce: 6⁷ leaves).

| Problem | Default tree | Size | Solution |
|---|---|---|---|
| [8-Puzzle](../problems/eight_puzzle/eight_puzzle.md) | full tree to depth 4, graph search | 45 nodes | 4 moves |
| [Missionaries and Cannibals](../problems/missionaries_cannibals/missionaries_cannibals.md) | complete tree, graph search | 49 nodes | 11 crossings |
| [Rotating Workforce Scheduling](../problems/rotating_workforce/rotating_workforce.md) | solution-path tree | 43 nodes | 7 days |

**Colours** (Mermaid / DOT): the solution path is green, the goal dark green, pruned children red
and dashed, repeated states grey and dashed.

**ASCII markers:**
- `*` = on the solution path
- `[X pruned]` = breaks a constraint
- `[repeated]` = repeated state
- `...` = depth limit reached

The browser UI (`python3 ui/app.py`) draws the same trees live, step by step, for every problem
and all three strategies.
