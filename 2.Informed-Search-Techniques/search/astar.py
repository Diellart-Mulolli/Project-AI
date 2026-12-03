"""A* search: best-first search ordered by f(n) = g(n) + h(n).

g(n) is the cost of the path from the start to n, h(n) the heuristic estimate of the cost from
n to the nearest goal. The frontier is a binary heap (heapq) ordered by (f, h, insertion order):
on equal f the node closer to a goal (smaller h) goes first, then the older one.

It is a graph search: `best_g` keeps the cheapest known g of every reached state, a child is
pushed only when its path is cheaper than any known one, and outdated heap entries are skipped
when popped. A state that was already expanded is expanded again when a cheaper path to it
turns up (re-opening); that only happens with a heuristic that is admissible but not
consistent, or with one that is not admissible.

With h = 0 A* is uniform-cost search. With an admissible h (h <= h* everywhere) the first goal
taken out of the frontier has the lowest possible cost.
"""
import heapq
import itertools
import time


class Result:
    """What one A* run returns: the solution (if any) and the search statistics."""

    def __init__(self):
        self.found = False
        self.stopped = False            # True when the node budget ran out
        self.goal = None
        self.cost = None
        self.actions = []               # actions on the path start -> goal
        self.states = []                # states on that path, start first
        self.expanded = 0
        self.generated = 0
        self.reopened = 0
        self.max_frontier = 0
        self.seconds = 0.0

    def __repr__(self):
        what = f"cost {self.cost}" if self.found else ("stopped" if self.stopped else "no solution")
        return (f"Result({what}, expanded={self.expanded}, generated={self.generated}, "
                f"reopened={self.reopened}, max_frontier={self.max_frontier})")


def astar(start, successors, is_goal, h, budget=None, trace=None, trace_limit=5000):
    """Run A* from `start`.

    successors(state) yields (action, child, step_cost); is_goal(state) -> bool;
    h(state) -> number >= 0; budget = the most states to expand (None = no limit);
    trace = a list that receives (g, h) of every expanded state, in order (at most trace_limit).
    """
    t0 = time.perf_counter()
    res = Result()
    order = itertools.count()
    h_start = h(start)
    frontier = [(h_start, h_start, next(order), start)]
    best_g = {start: 0}
    parent = {start: (None, None)}
    expanded = set()

    while frontier:
        f, hs, _, state = heapq.heappop(frontier)
        g = best_g[state]
        if f > g + hs:                  # outdated entry: a cheaper path was pushed later
            continue
        if is_goal(state):
            res.found, res.goal, res.cost = True, state, g
            break
        if budget is not None and res.expanded >= budget:
            res.stopped = True
            break
        if state in expanded:
            res.reopened += 1
        expanded.add(state)
        res.expanded += 1
        if trace is not None and len(trace) < trace_limit:
            trace.append((g, hs))
        for action, child, step in successors(state):
            res.generated += 1
            new_g = g + step
            if new_g < best_g.get(child, float("inf")):
                best_g[child] = new_g
                parent[child] = (state, action)
                hc = h(child)
                heapq.heappush(frontier, (new_g + hc, hc, next(order), child))
        if len(frontier) > res.max_frontier:
            res.max_frontier = len(frontier)

    if res.found:
        state = res.goal
        while state is not None:
            res.states.append(state)
            prev, action = parent[state]
            if prev is not None:
                res.actions.append(action)
            state = prev
        res.states.reverse()
        res.actions.reverse()
    res.seconds = time.perf_counter() - t0
    return res


def greedy_best_first(start, successors, is_goal, h, budget=None, trace=None, trace_limit=5000):
    """Greedy best-first search: always expand the state with the smallest h, ignoring g.

    The frontier is a heap ordered by (h, insertion order); a state is pushed at most once
    (graph search). It goes straight at whatever looks closest to a goal, so it is often fast,
    but it is not optimal, and without the reached set it could even loop forever.
    `trace` receives (g, h) of every expanded state, like astar.
    """
    t0 = time.perf_counter()
    res = Result()
    order = itertools.count()
    frontier = [(h(start), next(order), start)]
    depth = {start: 0}
    parent = {start: (None, None)}
    while frontier:
        hs, _, state = heapq.heappop(frontier)
        if is_goal(state):
            res.found, res.goal, res.cost = True, state, depth[state]
            break
        if budget is not None and res.expanded >= budget:
            res.stopped = True
            break
        res.expanded += 1
        if trace is not None and len(trace) < trace_limit:
            trace.append((depth[state], hs))
        for action, child, step in successors(state):
            res.generated += 1
            if child not in depth:
                depth[child] = depth[state] + step
                parent[child] = (state, action)
                heapq.heappush(frontier, (h(child), next(order), child))
        if len(frontier) > res.max_frontier:
            res.max_frontier = len(frontier)
    if res.found:
        state = res.goal
        while state is not None:
            res.states.append(state)
            prev, action = parent[state]
            if prev is not None:
                res.actions.append(action)
            state = prev
        res.states.reverse()
        res.actions.reverse()
    res.seconds = time.perf_counter() - t0
    return res


def effective_branching_factor(generated, depth):
    """b* of AIMA: the branching factor of a uniform tree of depth d with N + 1 nodes,
    N = nodes generated: N + 1 = 1 + b* + b*^2 + ... + b*^d. A heuristic with a smaller b*
    on the same problem is the better one; a perfect heuristic gives b* close to 1."""
    if depth is None or depth <= 0:
        return None
    target = generated + 1

    def size(b):
        return depth + 1 if b == 1 else (b ** (depth + 1) - 1) / (b - 1)

    lo, hi = 1.0, max(2.0, float(generated))
    for _ in range(100):
        mid = (lo + hi) / 2
        if size(mid) < target:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 2)
