"""Web UI for the informed-search problems of Detyra 2 (standard library only).

    python3 ui/app.py              # starts http://127.0.0.1:8001 and opens the browser
    python3 ui/app.py --port 8080 --no-browser

API
    GET /api/problems                          the four problems: sliders, radios and model text
    GET /api/run?problem=queens&n=8&...        runs the problem with the chosen parameters and
                                               returns everything the page draws (JSON)
"""
import argparse
import gzip
import json
import math
import os
import random
import sys
import threading
import time
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                        # make `problems`, `search`, `sat`, `csp`, `localsearch` importable

from problems.blocked_queens import blocked_queens as bq                  # noqa: E402
from problems.guest_seating import guest_seating as gs                    # noqa: E402
from problems.killer_sudoku import killer_sudoku as ks                    # noqa: E402
from problems.torso_decompositions import torso_decompositions as td      # noqa: E402
from search.astar import astar                                             # noqa: E402

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
FILES = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/style.css": "style.css"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8"}
CACHE_SIZE = 40
_cache = OrderedDict()
_lock = threading.Lock()


def slider(key, label, lo, hi, value, step=1, unit=""):
    return {"key": key, "label": label, "kind": "slider", "min": lo, "max": hi, "step": step,
            "value": value, "unit": unit}


def radio(key, label, options, value):
    return {"key": key, "label": label, "kind": "radio", "options": options, "value": value}


with open(ks.PUZZLES, encoding="utf-8") as _fh:
    PUZZLES = ks.KillerSudoku.read_all(_fh.read())

PROBLEMS = {
    "queens": {
        "title": "Blocked N-Queens", "method": "A* search", "icon": "♛",
        "task": "Place n queens on an n × n board with blocked squares so that no two attack each other.",
        "params": [
            radio("version", "Blocked squares", [["positions", "only the square"], ["walls", "also stop attacks"]], "positions"),
            slider("n", "Board size n", 4, 10, 8),
            slider("density", "Blocked squares", 0, 30, 15, 5, "%"),
            slider("seed", "Random board", 1, 20, 1),
            radio("heuristic", "Replay A* with", [[h, h] for h in bq.HEURISTICS], "h4"),
        ],
        "model": [
            ["Model", """
<p><b>Complete-state (repair) formulation.</b> A* needs a path cost, so a search starts from a full
board and repairs it.</p>
<table><tr><th></th><th>positions</th><th>walls</th></tr>
<tr><td>State</td><td><code>rows = (r₁…rₙ)</code>, queen of column c on row r<sub>c</sub></td>
<td>sorted <code>tuple</code> of the n queen squares</td></tr>
<tr><td>Initial</td><td colspan="2">each queen on the first free square of its column</td></tr>
<tr><td>Action</td><td>move a queen within its column</td><td>move a queen to any free empty square</td></tr>
<tr><td>Goal</td><td colspan="2">no two queens share a <i>segment</i></td></tr>
<tr><td>Cost</td><td colspan="2">1 per move; A* returns the fewest moves</td></tr></table>
<p>A segment is a row, column or diagonal; with <b>walls</b> the blocked squares cut lines into
segments, so two queens on one line may stand on both sides of a wall.</p>
<p>Exact cost to go: <b>h*(s) = n − max over solutions G of |queens(s) ∩ G|</b>.</p>"""],
            ["Heuristics", """
<table><tr><th></th><th>estimate</th><th>admissible</th></tr>
<tr><td>h0</td><td>0 (uniform-cost search)</td><td class="ok">yes</td></tr>
<tr><td>h1</td><td>attacking pairs</td><td class="no">no</td></tr>
<tr><td>h2</td><td>queens under attack</td><td class="no">no</td></tr>
<tr><td>h3</td><td>Σ over segments of (queens − 1)⁺</td><td class="no">no</td></tr>
<tr><td>h4</td><td>max(matching, row, column, diagonal, anti-diagonal excess)</td><td class="ok">yes</td></tr></table>
<p>h1–h3 count conflicts, and one move removes many conflicts at once. h4 counts what one move
lowers by at most 1: the queens that must move (a matching of attacking pairs) and the excess of
each direction (queens − occupied segments).</p>"""],
            ["A*", """
<p><b>f(n) = g(n) + h(n)</b>: g = moves made, h = estimate of the moves left.</p>
<ul><li>frontier: binary heap ordered by (f, h, insertion order)</li>
<li>graph search: the cheapest known g of every reached state; a state is re-opened when a cheaper path turns up</li>
<li>with an admissible h the first goal taken out is optimal</li></ul>
<p>The chart on the right shows f of every expanded state: with an admissible, consistent h it never decreases.</p>"""],
            ["Big-O", """
<p>Time and memory <b>O(b<sup>d</sup>)</b> in the worst case, d = moves needed.</p>
<ul><li>positions: b ≈ n(n − 1), states (free rows)<sup>n</sup> ≤ n<sup>n</sup></li>
<li>walls: b = n(F − n) for F free squares, states C(F, n)</li></ul>
<p>A good h lowers the effective branching factor b*: N expanded ≈ b*<sup>d</sup>. Memory, not time, is
the usual limit: every generated state stays in the frontier or the closed set.</p>"""],
        ],
    },
    "seating": {
        "title": "Guest Seating", "method": "SAT", "icon": "🍽",
        "task": "Seat the guests at the tables: some pairs apart, some together, gender difference at most ±D per table.",
        "params": [
            slider("tables", "Tables", 2, 10, 10),
            slider("seats", "Chairs per table", 4, 10, 10),
            slider("difference", "Gender difference ±D", 0, 4, 3),
            slider("apart", "Pairs kept apart", 0, 400, 150, 10),
            slider("together", "Pairs kept together", 0, 80, 30, 5),
            slider("seed", "Random guest list", 1, 20, 1),
            radio("variant", "Instance", [["sat", "satisfiable"], ["unsat", "+ S+1 guests together"]], "sat"),
        ],
        "model": [
            ["Variables", """
<p><b>x[g,t]</b> = guest g sits at table t. G guests × T tables (100 × 10 = 1,000 variables).</p>
<p>A model of the formula is a seating: each guest's table is the t with x[g,t] true. It is checked
again against the instance, independently of the formula.</p>"""],
            ["Clauses", """
<table><tr><th>#</th><th>condition</th><th>clauses</th></tr>
<tr><td>1</td><td>a table for every guest</td><td>(x[g,1] ∨ … ∨ x[g,T])</td></tr>
<tr><td>2</td><td>one table only</td><td>(¬x[g,t] ∨ ¬x[g,u]), t &lt; u</td></tr>
<tr><td>3</td><td>≤ S guests per table</td><td>Σ<sub>g</sub> x[g,t] ≤ S (counter)</td></tr>
<tr><td>4</td><td>apart (a,b)</td><td>(¬x[a,t] ∨ ¬x[b,t])</td></tr>
<tr><td>5</td><td>together (a,b)</td><td>(¬x[a,t] ∨ x[b,t]) ∧ (x[a,t] ∨ ¬x[b,t])</td></tr>
<tr><td>6</td><td>gender ±D</td><td>men ≤ ⌊(S+D)/2⌋, women ≤ S − ⌈(S−D)/2⌉</td></tr></table>
<p>G = T·S, so every table is full and |men − women| = |2·men − S| ≤ D. For S = 10, D = 3: 4–6 men.</p>"""],
            ["Counter", """
<p><b>Sequential counter</b> (Sinz 2005) for Σ x<sub>i</sub> ≤ k: s[i][j] = "at least j of x₁…x<sub>i</sub> are true".</p>
<ul><li>(¬x<sub>i</sub> ∨ s[i][1]), (¬s[i−1][j] ∨ s[i][j])</li>
<li>(¬x<sub>i</sub> ∨ ¬s[i−1][j−1] ∨ s[i][j]), (¬x<sub>i</sub> ∨ ¬s[i−1][k])</li></ul>
<p>O(n·k) clauses instead of C(n, k+1), and unit propagation keeps it consistent.</p>"""],
            ["DPLL", """
<ul><li><b>unit propagation</b> with two watched literals: a clause is visited only when a watched literal becomes false</li>
<li><b>decision</b>: the next unseated guest goes to the open table with the fewest guests of the same gender</li>
<li><b>conflict</b>: undo the newest decision and try its other value; no decision left → UNSAT</li></ul>
<p>Worst case O(2<sup>n</sup>) assignments; propagation does most of the work here.</p>"""],
        ],
    },
    "killer": {
        "title": "Killer Sudoku", "method": "CSP", "icon": "🔢",
        "task": "Fill the grid: rows, columns and boxes 1–9, every cage adds up to its sum with no repeated digit.",
        "params": [
            radio("puzzle", "Puzzle", [[str(i), p.title.split(" (")[0] + (" " + p.title.split("seed ")[1].rstrip(")")
                                        if "hard" in p.title else "")] for i, p in enumerate(PUZZLES)]
                  + [["new", "generate"]], "2"),
            radio("level", "New puzzle level", [["easy", "easy"], ["medium", "medium"], ["hard", "hard"]], "hard"),
            slider("seed", "New puzzle seed", 1, 30, 4),
            radio("method", "Replay", [["bt", "bt"], ["fc", "fc"], ["fc+mrv", "fc+mrv"], ["mac", "mac"]], "fc"),
        ],
        "model": [
            ["Model", """
<table><tr><td>Variables</td><td>the 81 cells (row, column)</td></tr>
<tr><td>Domains</td><td>{1…9}, a <code>set</code> per cell</td></tr>
<tr><td>AllDifferent</td><td>9 rows, 9 columns, 9 boxes</td></tr>
<tr><td>SumAllDifferent</td><td>every cage: different digits, sum = the cage's sum</td></tr></table>
<p><b>Single-cell cages first</b>: such a cage fixes its digit, so those cells are placed before the
search, like the givens of a normal Sudoku; the search continues from that grid.</p>"""],
            ["Propagation", """
<ul><li><b>AllDifferent</b>: the value of a cell with one value left is removed from the others</li>
<li><b>Cage</b>: keep the digits that appear in some combination of different digits from the domains with the right sum (e.g. 2 cells, sum 3 → {1,2})</li>
<li><b>AC-3</b>: a queue of constraints; when a domain shrinks, its other constraints are revised again</li></ul>"""],
            ["Methods", """
<table><tr><th></th><th>next cell</th><th>after a value</th></tr>
<tr><td>bt</td><td>fixed order</td><td>check the cell's constraints</td></tr>
<tr><td>fc</td><td>fixed order</td><td>revise the cell's constraints once</td></tr>
<tr><td>fc+mrv</td><td>fewest values left</td><td>revise the cell's constraints once</td></tr>
<tr><td>mac</td><td>fewest values left</td><td>AC-3 until nothing changes</td></tr></table>"""],
            ["Big-O", """
<p>Backtracking: O(d<sup>n</sup>) = 9<sup>81</sup> assignments in the worst case.</p>
<p>AC-3 on binary constraints: O(e·d³); a cage revise enumerates at most 9!/(9−k)! combinations
for k cells. Propagation costs per node, and saves whole subtrees.</p>"""],
        ],
    },
    "torso": {
        "title": "Torso Decompositions", "method": "Local search", "icon": "🛰",
        "task": "Order the vertices and choose t: the last n − t form the torso; minimise t and the torso's width (ESA SpOC 3).",
        "params": [
            radio("graph", "Graph", [["example", "page example"], ["random", "random 300"], ["easy", "ESA easy"],
                                     ["medium", "ESA medium"]], "easy"),
            slider("budget", "Evaluations per method", 200, 5000, 2000, 100),
            slider("starts", "Randomised starts", 0, 300, 100, 10),
            slider("seed", "Seed", 1, 10, 1),
        ],
        "model": [
            ["Model", """
<table><tr><td>Vector</td><td>x = [p₁…pₙ, t]: an order of the vertices and a threshold</td></tr>
<tr><td>Fill</td><td>left to right: connect every two later neighbours of the current vertex</td></tr>
<tr><td>Torso</td><td>the last n − t vertices; width = their largest outdegree after the fill</td></tr>
<tr><td>Goal</td><td>minimise t and the width; up to 20 vectors, scored by hypervolume</td></tr></table>
<p>One order gives the width for <b>every</b> t: width(t) = max(outdegree at positions t…n−1).
So the search is over orders, and every order adds its whole curve to a Pareto archive.</p>"""],
            ["Objective", """
<p><b>HV = Σᵢ (t<sub>i+1</sub> − tᵢ)(r<sub>w</sub> − wᵢ)</b>, reference (n, n), width &gt; 500 counts as 501.</p>
<p>It is the sum over every t of (r<sub>w</sub> − best width at t): every t counts the same, so the
width over the long stretch of small t carries most of the score.</p>
<p>Score of a run for target t*: <b>width(t*) + (torso vertices with that width)/(n+1)</b>. The tie-break
turns the plateau of a maximum into a slope.</p>"""],
            ["Search", """
<ul><li><b>construction</b>: min-degree order, plus orders with random tie-breaking</li>
<li><b>targets</b>: t* = 0, n/20, …; each run starts from the best order known for t*</li>
<li><b>move</b>: one vertex to another position (half the time a torso vertex of maximum outdegree)</li>
<li><b>hill climbing</b>: accept equal or better · <b>annealing</b>: accept worse with e<sup>−Δ/T</sup> · <b>tabu</b>: best of 10 neighbours, moved vertex tabu for 7 steps</li></ul>"""],
            ["Big-O", """
<p>One evaluation: fast fill in O(n + m + fill). Min-degree: O((n + fill) log n).</p>
<p>The search space has n! orders (n = 1,357 for easy), so only metaheuristics are practical;
the methods are compared with the same number of evaluations.</p>"""],
        ],
    },
}


def num(query, key, default, lo, hi, kind=int):
    try:
        value = kind(query.get(key, default))
    except (TypeError, ValueError):
        value = default
    return max(lo, min(hi, value))


# ---------------------------------------------------------------- Blocked N-Queens

def run_queens(q):
    walls = q.get("version") == "walls"
    n = num(q, "n", 8, 4, 8 if walls else 10)
    density = num(q, "density", 15, 0, 30) / 100
    seed = num(q, "seed", 1, 1, 1000)
    problem = bq.BlockedQueens.random(n, density, random.Random(seed), walls)
    budget = 3000 if walls else 10_000
    results = {}
    for name in bq.HEURISTICS:
        trace = []
        h = problem.heuristic(name)
        r = astar(problem.initial(), problem.successors, problem.is_goal, h, budget, trace=trace, trace_limit=4000)
        path = []
        for i, s in enumerate(r.states):
            path.append({"queens": problem.queens(s), "g": i,
                         "h": {k: problem.heuristic(k)(s) for k in bq.HEURISTICS[1:]},
                         "conflicts": [[a, b] for a, b in problem.conflicts(s)]})
        results[name] = {"found": r.found, "stopped": r.stopped, "cost": r.cost, "expanded": r.expanded,
                         "generated": r.generated, "max_frontier": r.max_frontier, "reopened": r.reopened,
                         "ms": round(r.seconds * 1000, 1), "admissible": name in bq.ADMISSIBLE,
                         "moves": [[list(a), list(b)] for a, b in r.actions], "path": path,
                         "trace": trace, "answer": problem.answer(r.goal) if r.found else ""}
    optimal = next((results[k]["cost"] for k in ("h4", "h0") if results[k]["found"]), None)
    table = None
    if n <= 7:
        _, sols, rows = bq.admissibility_table(problem, samples=1200, rng=random.Random(seed))
        table = {"solutions": sols, "rows": [{"h": h, "over": round(o, 4), "worst": w, "ratio": round(r, 3)}
                                             for h, o, w, r in rows]}
    initial = problem.initial()
    return {"n": n, "walls": walls, "blocked": sorted(problem.blocked), "budget": budget,
            "initial": {"queens": problem.queens(initial), "conflicts": problem.conflicts(initial)},
            "results": results, "optimal": optimal, "admissibility": table}


# ---------------------------------------------------------------- Guest seating

def run_seating(q):
    tables, seats = num(q, "tables", 10, 2, 10), num(q, "seats", 10, 4, 10)
    guests = tables * seats
    difference = num(q, "difference", 3, 0, 4)
    if (seats - difference) % 2 and difference == 0:
        difference = 1                                  # an odd table cannot be balanced exactly
    across = guests * (guests - 1) // 2 - tables * seats * (seats - 1) // 2
    within = tables * seats * (seats - 1) // 2
    apart = min(num(q, "apart", 150, 0, 400), across // 2)
    together = min(num(q, "together", 30, 0, 80), within // 2)
    inst = gs.Instance.generate(guests, tables, seats, difference, apart, together, num(q, "seed", 1, 1, 1000))
    if q.get("variant") == "unsat":
        inst.make_unsatisfiable()
    cnf, res, seating = gs.solve(inst, max_conflicts=60_000)
    lo, hi = inst.men_range
    layout = [[g for g in range(guests) if seating[g] == t] for t in range(tables)] if seating else None
    return {"guests": guests, "tables": tables, "seats": seats, "difference": difference, "men_range": [lo, hi],
            "men": sorted(inst.men), "apart": inst.apart, "together": inst.together, "layout": layout,
            "variables": cnf.n_vars, "x_variables": guests * tables, "clauses": len(cnf.clauses),
            "families": list(cnf.families.items()),
            "dpll": {"sat": res.sat, "decisions": res.decisions, "propagations": res.propagations,
                     "conflicts": res.conflicts, "ms": round(res.seconds * 1000, 1)},
            "violations": gs.violations(inst, seating) if seating else None}


# ---------------------------------------------------------------- Killer Sudoku

def run_killer(q):
    key = q.get("puzzle", "2")
    if key == "new":
        level = q.get("level") if q.get("level") in ks.LEVELS else "hard"
        puzzle = ks.generate(level, num(q, "seed", 4, 1, 1000))
    else:
        puzzle = PUZZLES[num(q, "puzzle", 2, 0, len(PUZZLES) - 1)]
    method = q.get("method") if q.get("method") in ks.METHODS else "fc"
    compare = {}
    for m in ks.METHODS:
        r = puzzle.solve(m, budget=100_000)
        compare[m] = {"solved": bool(r.solution) and puzzle.is_solution(r.solution), "stopped": r.stopped,
                      "nodes": r.nodes, "fails": r.fails, "ms": round(r.seconds * 1000, 1)}
    trace = []
    r = puzzle.solve(method, budget=100_000, trace=trace, trace_limit=6000)
    solution = r.solution or puzzle.solve("mac").solution
    return {"title": puzzle.title, "cages": [[t, [list(c) for c in cells]] for t, cells in puzzle.cages],
            "singles": [[list(c), v] for c, v in sorted(puzzle.singles.items())],
            "solution": [[solution[(r_, c)] for c in range(9)] for r_ in range(9)],
            "method": method, "compare": compare, "nodes": r.nodes,
            "trace": [[list(v), val, ok] for v, val, ok in trace], "truncated": len(trace) >= 6000}


# ---------------------------------------------------------------- Torso decompositions

def literal_fill(graph, order):
    pos = {v: i for i, v in enumerate(order)}
    out = {v: {w for w in graph.adj[v] if pos[w] > pos[v]} for v in range(graph.n)}
    added = []
    for u in order:
        nb = sorted(out[u], key=pos.get)
        for i, v in enumerate(nb):
            for w in nb[i + 1:]:
                if w not in out[v]:
                    out[v].add(w)
                    added.append([v, w, u])
    return added


def run_torso(q):
    which = q.get("graph") if q.get("graph") in ("example", "random", "easy", "medium") else "easy"
    seed = num(q, "seed", 1, 1, 1000)
    if which == "example":
        g = td.Graph(10, td.EXAMPLE_EDGES, "example")
        orders = []
        for label, order in (("the page's order", td.EXAMPLE_ORDER), ("min-degree order", td.min_degree_order(g))):
            o = td.Order(g, order)
            front = td.front_of(o.width)
            orders.append({"label": label, "order": order, "out": o.out, "width": o.width,
                           "fill": literal_fill(g, order), "front": front,
                           "hv": td.hypervolume(front, (g.n, g.n))})
        return {"graph": "example", "n": g.n, "m": g.m, "edges": td.EXAMPLE_EDGES, "orders": orders}

    rng = random.Random(seed)
    if which == "random":
        g = td.Graph.random(300, 450, rng)
    else:
        g = td.Graph.read(os.path.join(ROOT, "problems", "torso_decompositions", "data", f"{which}.gr"))
    cap_budget, cap_starts = (800, 10) if which == "medium" else (5000, 300)
    budget = min(num(q, "budget", 2000, 200, 5000), cap_budget)
    starts = min(num(q, "starts", 100, 0, 300), cap_starts)
    ref = (g.n, g.n)
    t0 = time.perf_counter()
    orders = td.construct(g, starts, seed)
    build_ms = (time.perf_counter() - t0) * 1000
    rows = []
    for label, group in (("min-degree", orders[:1]), (f"+ {starts} randomised", orders)):
        archive = td.Archive(g.n)
        for o in group:
            archive.add(o)
        chosen = archive.select(20, ref)
        rows.append({"label": label, "evaluations": len(group), "front": archive.front(), "chosen": chosen,
                     "hv": td.hypervolume(archive.front(), ref), "hv20": td.hypervolume(chosen, ref),
                     "width0": archive.best[0][0], "ms": round(build_ms if len(group) > 1 else 0, 1)})
    for name, label in (("hc", "hill climbing"), ("sa", "simulated annealing"), ("tabu", "tabu search")):
        t1 = time.perf_counter()
        archive = td.optimise(g, name, budget, random.Random(seed), orders)
        chosen = archive.select(20, ref)
        rows.append({"label": label, "method": name, "evaluations": budget, "front": archive.front(),
                     "chosen": chosen, "hv": td.hypervolume(archive.front(), ref),
                     "hv20": td.hypervolume(chosen, ref), "width0": archive.best[0][0],
                     "ms": round((time.perf_counter() - t1) * 1000 + build_ms, 1)})
    return {"graph": which, "n": g.n, "m": g.m, "ref": ref, "budget": budget, "starts": starts, "rows": rows}


RUNNERS = {"queens": run_queens, "seating": run_seating, "killer": run_killer, "torso": run_torso}


def run_cached(query):
    key = json.dumps(sorted(query.items()))
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    problem = query.get("problem")
    if problem not in RUNNERS:
        raise ValueError(f"unknown problem {problem!r}")
    t0 = time.perf_counter()
    data = RUNNERS[problem](query)
    data["problem"] = problem
    data["server_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    body = gzip.compress(json.dumps(data, separators=(",", ":"), default=list).encode())
    with _lock:
        _cache[key] = body
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return body


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, ctype, gzipped=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if gzipped:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        try:
            if url.path in FILES:
                name = FILES[url.path]
                with open(os.path.join(STATIC, name), "rb") as fh:
                    self.send(200, fh.read(), TYPES[os.path.splitext(name)[1]])
            elif url.path == "/api/problems":
                self.send(200, json.dumps(PROBLEMS).encode(), "application/json")
            elif url.path == "/api/run":
                query = {k: v[0] for k, v in parse_qs(url.query).items()}
                self.send(200, run_cached(query), "application/json", gzipped=True)
            else:
                self.send(404, b"not found", "text/plain")
        except Exception as exc:                        # report the error to the page instead of hanging
            self.send(500, json.dumps({"error": f"{type(exc).__name__}: {exc}"}).encode(), "application/json")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Web UI for the informed-search problems")
    ap.add_argument("--port", type=int, default=8001)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Informed search UI on {url}  (Ctrl+C to stop)", flush=True)
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
