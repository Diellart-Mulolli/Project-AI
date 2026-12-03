"""Torso Decompositions - metaheuristics, local search (Detyra 2, task 4).

ESA SpOC 3 (GECCO 2024), challenge "Torso Decompositions":
https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About

Assignment
  - solve the problem with metaheuristic algorithms

Model
  Decision vector  x = [p_1, ..., p_n, t]: an order of the n vertices and a threshold t
  Orientation      an edge points from the vertex that comes first in the order to the later one
  Fill             scan the order from left to right; at vertex u, connect every two of its
                   later neighbours that are not connected yet (new edges count from then on)
  Torso            the last n - t vertices of the order; size = n - t,
                   width = the largest outdegree (after the fill) of a torso vertex
  Objectives       minimise t (a large torso) and minimise the width; up to 20 vectors are
                   submitted and scored by hypervolume (a width above 500 counts as 501)

Two facts make the search simple
  - the fill and the outdegrees do not depend on t, so ONE order gives the width for EVERY t:
    width(t) = max(outdegree at positions t..n-1), a suffix maximum. The search is over
    orders; t only picks points on an order's curve, and every evaluated order adds its whole
    curve to a Pareto archive.
  - fast fill: instead of connecting all pairs of u's later neighbours N, give N - {v} to v,
    the earliest vertex of N; when v is eliminated it passes them on. The outdegrees come out
    the same as with the literal procedure, in O(n + edges + fill).

Search
  start      min-degree ordering: repeatedly eliminate the vertex with the fewest neighbours
             (adding its fill), the classic treewidth heuristic; plus --starts orders with
             random tie-breaking (the construction phase), all in the archive
  targets    20 thresholds t* = 0, n/20, 2n/20, ...: the hypervolume is the sum over every t
             of (r_w - best width at t), so every t counts the same; one run per target, each
             starting from the best order known for that t*
  score      width(t*) + (vertices of the torso with that width) / (n + 1): the second part
             breaks ties, so a move that takes one vertex off the maximum counts as progress
             (width is a maximum, so most moves would otherwise look equal: a plateau)
  moves      move one vertex to another position in the order; half of the moves pick a vertex
             of the torso that has the maximum outdegree
  methods    hill climbing, simulated annealing, tabu search (localsearch/methods.py), each
             with the same number of evaluations; and a genetic algorithm: a population of
             20 orders, tournament selection, order crossover (OX), mutation = one move
  answer     from the archive, the 20 points that together give the largest hypervolume

Graph file: PACE .gr format ("p tw n m", then one edge "u v" per line, vertices from 1) or a
plain edge list; vertices numbered from 0 are detected. The ESA graphs (easy.gr, medium.gr,
hard.gr) are in https://github.com/esa/SpOC3 under "Challenge 1 Torso Decompositions/data".

Usage
  python3 problems/torso_decompositions/torso_decompositions.py --example      # the page's example
  python3 problems/torso_decompositions/torso_decompositions.py                # a random graph, all methods
  python3 problems/torso_decompositions/torso_decompositions.py --graph data/easy.gr --budget 4000 --submit easy.json
"""
import argparse
import heapq
import json
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                    # make `localsearch` importable

from localsearch.methods import METHODS         # noqa: E402

WIDTH_CAP = 501
EXAMPLE_EDGES = [(0, 1), (0, 2), (1, 6), (2, 8), (3, 8), (3, 9), (4, 5), (4, 6), (4, 7)]
EXAMPLE_ORDER = [0, 1, 2, 4, 5, 3, 6, 8, 9, 7]
PROBLEM_IDS = {"easy": "small-graph", "medium": "medium-graph", "hard": "large-graph"}


# ---------------------------------------------------------------- graphs

class Graph:
    def __init__(self, n, edges, name="graph"):
        self.n, self.name = n, name
        self.adj = [set() for _ in range(n)]
        for u, v in edges:
            if u != v:
                self.adj[u].add(v)
                self.adj[v].add(u)
        self.m = sum(len(a) for a in self.adj) // 2

    @classmethod
    def read(cls, path):
        n, edges = None, []
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if not parts or parts[0] in ("c", "#", "%"):
                    continue
                if parts[0] == "p":
                    n = int(parts[2])
                    continue
                edges.append((int(parts[0]), int(parts[1])))
        lowest = min(min(e) for e in edges)
        highest = max(max(e) for e in edges)
        one_based = lowest >= 1 and (n is None or highest == n)
        if one_based:
            edges = [(u - 1, v - 1) for u, v in edges]
        n = n or (max(max(e) for e in edges) + 1)
        return cls(n, edges, os.path.splitext(os.path.basename(path))[0])

    @classmethod
    def random(cls, n, extra, rng):
        """A connected random graph: a random spanning tree plus `extra` random edges."""
        order = list(range(n))
        rng.shuffle(order)
        edges = set()
        for i in range(1, n):                   # each vertex joins one vertex placed before it
            parent = order[rng.randrange(i)]
            edges.add((min(order[i], parent), max(order[i], parent)))
        while len(edges) < n - 1 + extra:
            u, v = rng.sample(range(n), 2)
            edges.add((min(u, v), max(u, v)))
        return cls(n, sorted(edges), f"random-{n}")


# ---------------------------------------------------------------- evaluation

def outdegrees(graph, order):
    """Outdegree of the vertex at each position, after the fill (fast fill)."""
    pos = [0] * graph.n
    for i, v in enumerate(order):
        pos[v] = i
    later = [{w for w in graph.adj[v] if pos[w] > pos[v]} for v in range(graph.n)]
    out = []
    for u in order:
        nb = later[u]
        out.append(len(nb))
        if len(nb) > 1:
            first = min(nb, key=pos.__getitem__)
            later[first] |= nb
            later[first].discard(first)
        later[u] = None                          # free the memory
    return out


def literal_outdegrees(graph, order):
    """The procedure exactly as the problem page states it (slow; for checking)."""
    pos = {v: i for i, v in enumerate(order)}
    out = {v: {w for w in graph.adj[v] if pos[w] > pos[v]} for v in range(graph.n)}
    for u in order:
        nb = sorted(out[u], key=pos.get)
        for i, v in enumerate(nb):
            for w in nb[i + 1:]:
                if w not in out[v]:
                    out[v].add(w)                # v comes before w
    return [len(out[v]) for v in order]


def width_curve(out):
    """ESA widths: abort at any degree above 500, including before the threshold."""
    if max(out, default=0) >= WIDTH_CAP:
        return [WIDTH_CAP] * len(out)
    width, best = [0] * len(out), 0
    for i in range(len(out) - 1, -1, -1):
        best = max(best, out[i])
        width[i] = best
    return width


def front_of(width):
    """The non-dominated (t, width) points of one curve: where the width drops."""
    points, last = [], None
    for t, w in enumerate(width):
        if last is None or w < last:
            points.append((t, w))
            last = w
    return points


def hypervolume(points, ref):
    """Area dominated by the points (both objectives minimised) up to the reference point."""
    rt, rw = ref
    pts = sorted((t, min(w, WIDTH_CAP)) for t, w in points if t < rt and min(w, WIDTH_CAP) < rw)
    area, best_w, prev_t = 0, None, None
    staircase = []
    for t, w in pts:
        if best_w is None or w < best_w:
            staircase.append((t, w))
            best_w = w
    for i, (t, w) in enumerate(staircase):
        nxt = staircase[i + 1][0] if i + 1 < len(staircase) else rt
        area += (nxt - t) * (rw - w)
    return area


class Order:
    """An order of the vertices with its outdegrees and width curve (evaluated once)."""
    __slots__ = ("order", "out", "width")

    def __init__(self, graph, order):
        self.order = order
        self.out = outdegrees(graph, order)
        self.width = width_curve(self.out)


def min_degree_order(graph, rng=None):
    """Repeatedly eliminate a vertex of minimum degree, adding its fill. Ties go to the smaller
    vertex number, or, with `rng`, to a random one: every seed gives another order."""
    adj = [set(a) for a in graph.adj]
    key = [rng.random() for _ in range(graph.n)] if rng else list(range(graph.n))
    heap = [(len(a), key[v], v) for v, a in enumerate(adj)]
    heapq.heapify(heap)
    done, order = [False] * graph.n, []
    while heap:
        d, _, v = heapq.heappop(heap)
        if done[v] or d != len(adj[v]):
            continue
        done[v] = True
        order.append(v)
        nb = adj[v]
        for a in nb:
            adj[a].discard(v)
            adj[a] |= nb - {a}
        for a in nb:
            heapq.heappush(heap, (len(adj[a]), key[a], a))
        adj[v] = set()
    return order


# ---------------------------------------------------------------- archive and search

class Archive:
    """Best width found for every t, with an order that reaches it."""

    def __init__(self, n):
        self.n = n
        self.best = [None] * n            # t -> (width, order)

    def add(self, o):
        for t, w in enumerate(o.width):
            cur = self.best[t]
            if cur is None or w < cur[0]:
                self.best[t] = (w, o.order)

    def front(self):
        points, last = [], None
        for t, entry in enumerate(self.best):
            if entry is not None and (last is None or entry[0] < last):
                points.append((t, entry[0]))
                last = entry[0]
        return points

    def select(self, k, ref):
        """Greedy choice of at most k front points with the largest hypervolume."""
        chosen, candidates = [], self.front()
        while candidates and len(chosen) < k:
            best = max(candidates, key=lambda p: hypervolume(chosen + [p], ref))
            chosen.append(best)
            candidates.remove(best)
        return sorted(chosen)

    def vectors(self, points):
        return [list(self.best[t][1]) + [t] for t, _ in points]


class TargetSearch:
    """Neighbourhood and score for one target threshold t*."""

    def __init__(self, graph, target, archive):
        self.graph, self.t, self.archive = graph, target, archive

    def score(self, o):
        self.archive.add(o)
        w = o.width[self.t]
        at_max = sum(1 for d in o.out[self.t:] if d == w)
        return w + at_max / (self.graph.n + 1)

    def neighbour(self, o, rng):
        n, order = self.graph.n, list(o.order)
        if rng.random() < 0.5:                    # a torso vertex with the maximum outdegree
            w = o.width[self.t]
            culprits = [i for i in range(self.t, n) if o.out[i] == w]
            i = rng.choice(culprits)
        else:
            i = rng.randrange(n)
        v = order.pop(i)
        j = rng.randrange(n)
        while j == i:
            j = rng.randrange(n)
        order.insert(j, v)
        return v, Order(self.graph, order)

    def crossover(self, a, b, rng):
        """Order crossover (OX): a random slice of parent a stays in place, the other positions
        get the remaining vertices in the order they have in parent b."""
        n = self.graph.n
        i, j = sorted(rng.sample(range(n + 1), 2))
        middle = a.order[i:j]
        taken = set(middle)
        rest = [v for v in b.order if v not in taken]
        return Order(self.graph, rest[:i] + list(middle) + rest[i:])


def target_thresholds(n, k):
    """k thresholds evenly spread over t = 0..n-1. The hypervolume with reference (n, r_w) is
    the sum over every t of (r_w - best width at t), so every t counts the same."""
    return sorted({i * n // k for i in range(k)})


def construct(graph, starts, seed):
    """The construction phase: the plain min-degree order and `starts` randomised ones."""
    rng = random.Random(seed)
    return [Order(graph, min_degree_order(graph))] + [Order(graph, min_degree_order(graph, rng))
                                                      for _ in range(starts)]


def optimise(graph, method, budget, rng, starts=None, targets=20):
    """Run `method` once per target threshold, sharing one archive that already holds the
    curves of the start orders; every run starts from the best order known for its target."""
    archive = Archive(graph.n)
    for o in starts or [Order(graph, min_degree_order(graph))]:
        archive.add(o)
    ts = target_thresholds(graph.n, targets)
    per_target = max(budget // len(ts), 2)
    run = METHODS[method]
    pool = list(starts or [])
    for t in ts:
        w, order = archive.best[t]
        problem = TargetSearch(graph, t, archive)
        first = Order(graph, order)
        if method == "ga":                       # first generation: the best order for t* and the starts
            others = rng.sample(pool, min(len(pool), 19)) if pool else []
            run(first, problem.neighbour, problem.score, rng, budget=per_target,
                crossover=problem.crossover, population=[first] + others)
        else:
            run(first, problem.neighbour, problem.score, rng, budget=per_target)
    return archive


# ---------------------------------------------------------------- command line

def example():
    g = Graph(10, EXAMPLE_EDGES, "example")
    for label, order in (("the page's order", EXAMPLE_ORDER), ("min-degree order", min_degree_order(g))):
        o = Order(g, order)
        print(f"{label}: {order}")
        print(f"  outdegree by position: {o.out}")
        print(f"  width(t) for t = 0..9: {o.width}")
        print(f"  t = 6 -> torso size 4, width {o.width[6]}")
        print(f"  non-dominated points (t, width): {front_of(o.width)}, "
              f"hypervolume with reference (10, 10): {hypervolume(front_of(o.width), (10, 10))}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Torso decompositions with metaheuristics")
    ap.add_argument("--example", action="store_true", help="the 10-vertex example from the problem page")
    ap.add_argument("--graph", help="graph file (.gr); default: a random graph")
    ap.add_argument("--random", type=int, default=300, help="vertices of the random graph")
    ap.add_argument("--extra", type=int, default=450, help="edges beyond the spanning tree (random graph)")
    ap.add_argument("--method", default="all", choices=list(METHODS) + ["all"])
    ap.add_argument("--budget", type=int, default=2000, help="evaluations per method")
    ap.add_argument("--starts", type=int, default=30, help="randomised min-degree orders to start from")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--submit", metavar="FILE", help="write the best 20 vectors in the challenge's JSON format")
    ap.add_argument("--problem", help="problem id for --submit (default: from the file name)")
    args = ap.parse_args(argv)

    if args.example:
        example()
        return 0
    rng = random.Random(args.seed)
    graph = Graph.read(args.graph) if args.graph else Graph.random(args.random, args.extra, rng)
    ref = (graph.n, graph.n)
    print(f"Graph {graph.name}: {graph.n} vertices, {graph.m} edges; hypervolume reference {ref}")
    t0 = time.perf_counter()
    starts = construct(graph, args.starts, args.seed)
    build = time.perf_counter() - t0
    print(f"{'method':<22}{'evaluations':>12}{'front points':>14}{'hypervolume':>14}{'best 20':>14}"
          f"{'width(0)':>10}{'seconds':>9}")
    for label, orders, secs in (("min-degree", starts[:1], 0.0),
                                (f"+ {args.starts} randomised", starts, build)):
        archive = Archive(graph.n)
        for o in orders:
            archive.add(o)
        front = archive.front()
        print(f"{label:<22}{len(orders):>12,}{len(front):>14}{hypervolume(front, ref):>14,}"
              f"{hypervolume(archive.select(20, ref), ref):>14,}{archive.best[0][0]:>10}{secs:>9.1f}")
    methods = list(METHODS) if args.method == "all" else [args.method]
    best = None
    for name in methods:
        t0 = time.perf_counter()
        archive = optimise(graph, name, args.budget, random.Random(args.seed), starts)
        secs = time.perf_counter() - t0 + build
        front = archive.front()
        chosen = archive.select(20, ref)
        hv, hv20 = hypervolume(front, ref), hypervolume(chosen, ref)
        print(f"{'  then ' + name:<22}{args.budget:>12,}{len(front):>14}{hv:>14,}{hv20:>14,}"
              f"{archive.best[0][0]:>10}{secs:>9.1f}")
        if best is None or hv20 > best[0]:
            best = (hv20, name, archive, chosen)
    hv20, name, archive, chosen = best
    print(f"\nBest: {name}. Its 20 points (t, width): {chosen}")
    if args.submit:
        problem = args.problem or PROBLEM_IDS.get(graph.name, graph.name)
        with open(args.submit, "w", encoding="utf-8") as fh:
            json.dump([{"decisionVector": archive.vectors(chosen), "problem": problem,
                        "challenge": "spoc-3-torso-decompositions"}], fh)
        print(f"Submission written to {args.submit} (problem {problem})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
