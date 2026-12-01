"""Generic uninformed search (BFS, DFS and IDDFS) that records its steps for the UI.

Every problem model offers the same interface:
    initial              the initial state (hashable)
    successors(state)    yields (action, child_state, ok, note) in a FIXED order given by the
                         problem definition; ok=False = a hard constraint is broken
    is_goal(state)
    view(state)          JSON data used to draw the state in the browser
    graph_search         True if the same state can be reached by different paths

Strictly uninformed: search() only uses successors() and is_goal(). It never sees an
evaluation function, a heuristic or any score of a state; the next node is always chosen by
the frontier's position rule alone. The evaluation values shown in the UI are added by
add_evaluations() after the search has finished.

Frontier data structures
    BFS   : collections.deque used as a FIFO queue  -> append() at the back, popleft() at the front
    DFS   : list used as a LIFO stack               -> append() on top,      pop() from the top
    IDDFS : list used as a LIFO stack, run again with depth limit L = 0, 1, 2, ...
Repeated states: BFS and DFS keep every reached state in a set (graph search). IDDFS only
skips a state that is already on its own path (cycle check): with a depth limit, a global set
could block a state that a later, shallower path needs, and IDDFS would lose its completeness.
"""
import time
from collections import deque
from itertools import count

PREVIEW = 8          # frontier entries sent with each recorded step
SERIES_POINTS = 300  # points of the frontier-size curve sent to the browser
REPR_CHARS = 400     # length of the raw Python repr sent for a state
SOLUTION_LIMIT = 30_000  # longest solution path sent whole, for playing it from the initial state
FRONTIER_TYPE = {"bfs": "collections.deque (FIFO queue)", "dfs": "list (LIFO stack)",
                 "ids": "list (LIFO stack) + depth limit"}


class Node:
    """A node of the search tree: the state plus how it was reached."""
    __slots__ = ("id", "state", "parent", "action", "depth")

    def __init__(self, nid, state, parent=None, action=None):
        self.id = nid
        self.state = state
        self.parent = parent
        self.action = action
        self.depth = parent.depth + 1 if parent else 0

    def path(self):
        node, actions = self, []
        while node.parent:
            actions.append(node.action)
            node = node.parent
        return actions[::-1]

    def on_path(self, state):
        node = self
        while node:
            if node.state == state:
                return True
            node = node.parent
        return False


def type_name(state):
    """Python type of a state with its length, e.g. 'str[81]' or 'tuple[9]'."""
    name = type(state).__name__
    return f"{name}[{len(state)}]" if hasattr(state, "__len__") else name


def short_repr(state):
    text = repr(state)
    return text if len(text) <= REPR_CHARS else text[:REPR_CHARS] + " ..."


class Trace:
    """Statistics plus the first `record` steps of a run (with the tree edges they create)."""

    def __init__(self, problem, record):
        self.problem, self.record = problem, record
        self.steps, self.states, self.sizes = [], [], []
        self.stats = {"expanded": 0, "generated": 1, "pruned": 0, "repeated": 0, "dead_ends": 0,
                      "max_frontier": 1, "frontier_limit_hit": False}
        self.next_id = 1
        self.start = time.perf_counter()

    def expand(self, node, visited=None, cycle_check=False):
        """Children of node, in the problem's fixed order, minus those that break a
        constraint (pruned) or repeat a state. Returns (children, pruned, repeated)."""
        children, pruned, repeated = [], 0, 0
        for action, child, ok, _ in self.problem.successors(node.state):
            if not ok:
                pruned += 1                                    # breaks a constraint
                continue
            if visited is not None:
                if child in visited:
                    repeated += 1                              # reached before
                    continue
                visited.add(child)
            elif cycle_check and node.on_path(child):
                repeated += 1                                  # already on this path
                continue
            children.append(Node(self.next_id, child, node, action))
            self.next_id += 1
        self.stats["generated"] += len(children)
        self.stats["pruned"] += pruned
        self.stats["repeated"] += repeated
        if not children:
            self.stats["dead_ends"] += 1
        return children, pruned, repeated

    def add(self, node, status, frontier, front_first, goal=False, children=(), pruned=0, repeated=0, **extra):
        self.sizes.append(len(frontier))
        self.stats["max_frontier"] = max(self.stats["max_frontier"], len(frontier))
        if len(self.steps) < self.record or goal:
            k = min(PREVIEW, len(frontier))
            upcoming = [frontier[i] for i in range(k)] if front_first else [frontier[-1 - i] for i in range(k)]
            step = {
                "id": node.id, "parent": node.parent.id if node.parent else None, "depth": node.depth,
                "action": node.action, "status": status, "frontier": len(frontier),
                "next": [{"id": n.id, "depth": n.depth, "action": n.action} for n in upcoming],
                "children": [[c.id, c.action] for c in children], "pruned": pruned, "repeated": repeated,
                "view": self.problem.view(node.state), "repr": short_repr(node.state),
                "type": type_name(node.state), **extra,
            }
            if goal:
                step["path"] = node.path()
            self.steps.append(step)
            self.states.append((node.state, node.depth))

    def series_points(self):
        """Indices of the frontier-size curve sent to the browser: evenly spaced for a linear
        x axis plus geometrically spaced (dense at the start) for a log x axis, and the last one."""
        n = len(self.sizes)
        if n == 0:
            return []
        points = set(range(0, n, max(1, n // SERIES_POINTS)))
        k = 1.0
        while k < n:
            points.add(int(k) - 1)
            k *= 1.04
        points.add(n - 1)
        return sorted(points)

    def solution(self, goal):
        """The states on the path root -> goal, so the solution can be played from the initial
        state: [(step, (state, depth))], or None without a goal or for a path over SOLUTION_LIMIT."""
        if goal is None or goal.depth > SOLUTION_LIMIT:
            return None
        nodes = []
        while goal:
            nodes.append(goal)
            goal = goal.parent
        return [({"action": n.action, "view": self.problem.view(n.state), "repr": short_repr(n.state),
                  "type": type_name(n.state)}, (n.state, n.depth)) for n in reversed(nodes)]

    def result(self, strategy, goal, exhausted, **extra):
        stats = self.stats
        stats["time_ms"] = round((time.perf_counter() - self.start) * 1000, 1)
        stats["found"] = goal is not None
        stats["exhausted"] = exhausted                         # whole space searched, no goal
        stats["solution_depth"] = goal.depth if goal else None
        stats.update(extra)
        solution = self.solution(goal)
        return {
            "strategy": strategy,
            "frontier_type": FRONTIER_TYPE[strategy],
            "stats": stats,
            "steps": self.steps,
            "series": [[i + 1, self.sizes[i]] for i in self.series_points()],
            "goal": None if goal is None else {
                "id": goal.id, "depth": goal.depth, "path": goal.path(), "view": self.problem.view(goal.state),
                "repr": short_repr(goal.state), "type": type_name(goal.state),
            },
            "solution": [step for step, _ in solution] if solution else None,
            "_states": self.states + ([(goal.state, goal.depth)] if goal else []),
            "_solution_states": [state for _, state in solution] if solution else [],
        }


def search(problem, strategy="bfs", node_budget=100_000, record=1000, frontier_limit=500_000):
    """Run BFS, DFS or IDDFS ("ids"); returns statistics, the first `record` steps and the goal.

    `expanded` counts the nodes taken from the frontier and goal-tested (visited nodes).
    The search stops after `node_budget` of them or when the frontier holds more than
    `frontier_limit` nodes (that limit is what usually stops BFS: it runs out of memory first).
    """
    if strategy == "ids":
        return _iterative_deepening(problem, node_budget, record, frontier_limit)
    bfs = strategy == "bfs"
    trace = Trace(problem, record)
    root = Node(0, problem.initial)
    frontier = deque([root]) if bfs else [root]
    visited = {problem.initial} if problem.graph_search else None
    goal = None

    while frontier:
        node = frontier.popleft() if bfs else frontier.pop()  # the only choice rule: position
        trace.stats["expanded"] += 1
        children, pruned, repeated = (), 0, 0
        if problem.is_goal(node.state):
            goal, status = node, "goal"
        else:
            children, pruned, repeated = trace.expand(node, visited)
            status = "expanded" if children else "dead end"
            # DFS pushes the children in reverse so that the first action is explored first
            frontier.extend(children if bfs else reversed(children))
        trace.add(node, status, frontier, bfs, goal=goal is not None, children=children,
                  pruned=pruned, repeated=repeated)
        if goal or trace.stats["expanded"] >= node_budget:
            break
        if len(frontier) > frontier_limit:
            trace.stats["frontier_limit_hit"] = True
            break
    return trace.result(strategy, goal, exhausted=not frontier and goal is None)


def _iterative_deepening(problem, node_budget, record, frontier_limit):
    """Iterative Deepening Depth-First Search: depth-limited DFS with limit L = 0, 1, 2, ...

    Every iteration starts again from the root, so the shallow levels are visited once per
    iteration; `per_iteration` lists the nodes visited by each one.
    """
    trace = Trace(problem, record)
    per_iteration = []
    goal, exhausted, stop = None, False, False
    for limit in count():
        root = Node(0 if limit == 0 else trace.next_id, problem.initial)
        trace.next_id += limit > 0
        stack = [root]
        cutoff = False
        visited_now = 0
        while stack:
            node = stack.pop()
            trace.stats["expanded"] += 1
            visited_now += 1
            children, pruned, repeated = (), 0, 0
            if problem.is_goal(node.state):
                goal, status = node, "goal"
            elif node.depth == limit:
                cutoff, status = True, "cutoff"                # depth limit: not expanded
            else:
                children, pruned, repeated = trace.expand(node, cycle_check=problem.graph_search)
                status = "expanded" if children else "dead end"
                stack.extend(reversed(children))
            trace.add(node, status, stack, False, goal=goal is not None, children=children,
                      pruned=pruned, repeated=repeated, limit=limit)
            if goal or trace.stats["expanded"] >= node_budget:
                stop = True
                break
            if len(stack) > frontier_limit:
                trace.stats["frontier_limit_hit"] = stop = True
                break
        per_iteration.append(visited_now)
        if stop:
            break
        if not cutoff:                                         # nothing was cut: tree fully searched
            exhausted = True
            break
    return trace.result("ids", goal, exhausted, iterations=len(per_iteration), per_iteration=per_iteration)


def add_evaluations(problem, result):
    """After the search: attach the evaluation value of every recorded state and of every state
    on the solution path (for display only)."""
    states = result.pop("_states")
    for step, (state, depth) in zip(result["steps"], states):
        step["eval"] = problem.evaluate(state, depth)
    for step, (state, depth) in zip(result["solution"] or [], result.pop("_solution_states")):
        step["eval"] = problem.evaluate(state, depth)
    if result["goal"]:
        state, depth = states[-1]
        result["goal"]["eval"] = problem.evaluate(state, depth)
    return result
