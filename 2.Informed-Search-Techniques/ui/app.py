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
from search.astar import astar, effective_branching_factor, greedy_best_first  # noqa: E402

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
            radio("search", "Search", [["astar", "A*"], ["greedy", "greedy best-first"]], "astar"),
            radio("heuristic", "Heuristic", [[h, h] for h in bq.HEURISTICS], "h4"),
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
<p>Clauses (3) and (6) say "at most k of these x are true" (k = 10 guests per table, k = 6 men).
Listing every forbidden group of k + 1 would need C(n, k+1) clauses: C(100, 11) ≈ 1.4·10<sup>14</sup> for one table.
The <b>sequential counter</b> (Sinz 2005) adds helper variables instead:</p>
<p><b>s[i][j]</b> = "at least j of x<sub>1</sub>…x<sub>i</sub> are true", for i &lt; n and j ≤ k.</p>
<table>
<tr><th>clause</th><th>meaning</th></tr>
<tr><td>(¬x<sub>i</sub> ∨ s[i][1])</td><td>x<sub>i</sub> true → at least 1 so far</td></tr>
<tr><td>(¬s[i−1][j] ∨ s[i][j])</td><td>a count never falls</td></tr>
<tr><td>(¬x<sub>i</sub> ∨ ¬s[i−1][j−1] ∨ s[i][j])</td><td>x<sub>i</sub> adds one: j − 1 → j</td></tr>
<tr><td>(¬s[1][j]), j &gt; 1</td><td>one variable cannot count to 2</td></tr>
<tr><td>(¬x<sub>i</sub> ∨ ¬s[i−1][k])</td><td>x<sub>i</sub> would make it k + 1: forbidden</td></tr></table>
<p>Unit propagation runs it like a circuit: setting x<sub>i</sub> true pushes truth into the counters,
and the last clause becomes false exactly when more than k are true. O(n·k) clauses: 2,069 for a table.</p>"""],
            ["DPLL", """
<ul><li><b>unit propagation</b> with two watched literals: a clause is visited only when a watched literal becomes false</li>
<li><b>decision</b>: the next unseated guest goes to the open table with the fewest guests of the same gender</li>
<li><b>conflict</b>: undo the newest decision and try its other value; no decision left → UNSAT</li></ul>
<p>Worst case O(2<sup>n</sup>) assignments; propagation does most of the work here.</p>"""],
        ],
    },
    "killer": {
        "title": "Killer Sudoku", "method": "CSP", "icon": "🔢",
        "stored": {lv: sum(1 for p in PUZZLES if p.title.startswith(lv + " ")) for lv in ks.LEVELS},
        "task": "Fill the grid: rows, columns and boxes 1–9, every cage adds up to its sum with no repeated digit.",
        "params": [
            radio("level", "Level", [[lv, lv] for lv in ks.LEVELS], "hard"),
            radio("pick", "Puzzle", [["1", "1"], ["2", "2"], ["3", "3"], ["new", "new"]], "1"),
            slider("seed", "Seed of the new puzzle", 1, 30, 4),
            radio("method", "Method", [["bt", "bt"], ["fc", "fc"], ["fc+mrv", "fc+mrv"], ["mac", "mac"]], "fc"),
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
<li><b>hill climbing</b>: accept equal or better · <b>annealing</b>: accept worse with e<sup>−Δ/T</sup> · <b>tabu</b>: best of 10 neighbours, moved vertex tabu for 7 steps</li>
<li><b>genetic algorithm</b>: population 20, tournament of 3, order crossover (a slice of one parent, the rest in the other's order), mutation = one move</li></ul>"""],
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
    runs = {"astar": {}, "greedy": {}}
    for search, run in (("astar", astar), ("greedy", greedy_best_first)):
        for name in bq.HEURISTICS:
            if search == "greedy" and name == "h0":
                continue                                  # greedy with h = 0 is just insertion order
            trace, boards = [], []

            def successors(state, boards=boards):            # called once per expanded state
                if len(boards) < 400:
                    boards.append(problem.queens(state))
                return problem.successors(state)

            h = problem.heuristic(name)
            r = run(problem.initial(), successors, problem.is_goal, h, budget, trace=trace, trace_limit=4000)
            path = []
            for i, s in enumerate(r.states):
                path.append({"queens": problem.queens(s), "g": i,
                             "h": {k: problem.heuristic(k)(s) for k in bq.HEURISTICS[1:]},
                             "conflicts": [[a, b] for a, b in problem.conflicts(s)]})
            runs[search][name] = {"found": r.found, "stopped": r.stopped, "cost": r.cost, "expanded": r.expanded,
                                  "generated": r.generated, "max_frontier": r.max_frontier, "reopened": r.reopened,
                                  "ms": round(r.seconds * 1000, 1), "admissible": name in bq.ADMISSIBLE,
                                  "b": effective_branching_factor(r.generated, r.cost) if r.found else None,
                                  "moves": [[list(a), list(b)] for a, b in r.actions], "path": path,
                                  "trace": trace, "boards": boards,
                                  "answer": problem.answer(r.goal) if r.found else ""}
    results = runs["astar"]
    optimal = next((results[k]["cost"] for k in ("h4", "h0") if results[k]["found"]), None)
    mc = None
    if not walls:
        rows, m = bq.solve_min_conflicts(problem, seed, max_steps=5000)
        mc = {"solved": rows is not None, "steps": m.steps, "conflicts": m.conflicts, "ms": round(m.seconds * 1000, 1),
              "queens": problem.queens(rows) if rows else None}
    table = None
    if n <= 7:
        _, sols, rows = bq.admissibility_table(problem, samples=1200, rng=random.Random(seed))
        table = {"solutions": sols, "rows": [{"h": h, "over": round(o, 4), "worst": w, "ratio": round(r, 3)}
                                             for h, o, w, r in rows]}
    initial = problem.initial()
    return {"n": n, "walls": walls, "blocked": sorted(problem.blocked), "budget": budget,
            "initial": {"queens": problem.queens(initial), "conflicts": problem.conflicts(initial)},
            "results": results, "greedy": runs["greedy"], "optimal": optimal, "admissibility": table,
            "min_conflicts": mc}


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
    frames = []
    cnf, res, seating = gs.solve(inst, max_conflicts=60_000, frames=frames, frame_limit=800)
    lo, hi = inst.men_range
    layout = [[g for g in range(guests) if seating[g] == t] for t in range(tables)] if seating else None
    local = None
    if guests <= 30:
        local = {}
        for name, (r, seat) in gs.local_search(inst, flips=8000, seed=num(q, "seed", 1, 1, 1000)).items():
            local[name] = {"sat": bool(r.sat), "flips": r.flips, "ms": round(r.seconds * 1000, 1),
                           "valid": seat is not None and not gs.violations(inst, seat),
                           "best_unsat": getattr(r, "best_unsat", None)}
    return {"guests": guests, "tables": tables, "seats": seats, "difference": difference, "men_range": [lo, hi],
            "men": sorted(inst.men), "apart": inst.apart, "together": inst.together, "layout": layout,
            "variables": cnf.n_vars, "x_variables": guests * tables, "clauses": len(cnf.clauses),
            "families": list(cnf.families.items()),
            "dpll": {"sat": res.sat, "decisions": res.decisions, "propagations": res.propagations,
                     "conflicts": res.conflicts, "ms": round(res.seconds * 1000, 1)},
            "violations": gs.violations(inst, seating) if seating else None, "local": local,
            "frames": frames, "frames_truncated": len(frames) >= 800,
            "why_unsat": gs.why_unsat(inst) if res.sat is False else None}


# ---------------------------------------------------------------- Killer Sudoku

def depth_curve(start, trace, points=400):
    """Filled cells after each search event, thinned to about `points` points."""
    depth, out = start, [[0, start]]
    step = max(1, len(trace) // points)
    for k, (_, val, ok) in enumerate(trace, 1):
        depth += -1 if val is None else (1 if ok else 0)
        if k % step == 0 or k == len(trace):
            out.append([k, depth])
    return out


def run_killer(q):
    level = q.get("level") if q.get("level") in ks.LEVELS else "hard"
    pick = q.get("pick", "1")
    if pick == "new":
        puzzle = ks.generate(level, num(q, "seed", 4, 1, 1000))
    else:
        stored = [p for p in PUZZLES if p.title.startswith(level + " ")] or PUZZLES
        puzzle = stored[num(q, "pick", 1, 1, len(stored)) - 1]
    method = q.get("method") if q.get("method") in ks.METHODS else "fc"
    compare, curves, replay = {}, {}, None
    for m in ks.METHODS:
        tr = []
        r = puzzle.solve(m, budget=100_000, trace=tr, trace_limit=6000)
        compare[m] = {"solved": bool(r.solution) and puzzle.is_solution(r.solution), "stopped": r.stopped,
                      "nodes": r.nodes, "fails": r.fails, "ms": round(r.seconds * 1000, 1)}
        curves[m] = depth_curve(len(puzzle.singles), tr)
        if m == method:
            replay = (r, tr)
    prop = puzzle.propagate_only()
    mc = puzzle.min_conflicts(max_steps=8000)
    without = {"fixed": prop["fixed"], "values_left": prop["values_left"], "solved": prop["solved"],
               "domains": [[sorted(prop["domains"][(r_, c)]) for c in range(9)] for r_ in range(9)],
               "mc_solved": mc.solution is not None, "mc_steps": mc.steps, "mc_conflicts": mc.conflicts,
               "mc_ms": round(mc.seconds * 1000, 1), "mc_history": mc.history[::max(1, len(mc.history) // 300)]}
    r, trace = replay
    solution = r.solution or puzzle.solve("mac").solution
    return {"title": puzzle.title, "cages": [[t, [list(c) for c in cells]] for t, cells in puzzle.cages],
            "singles": [[list(c), v] for c, v in sorted(puzzle.singles.items())],
            "solution": [[solution[(r_, c)] for c in range(9)] for r_ in range(9)],
            "method": method, "compare": compare, "nodes": r.nodes,
            "trace": [[list(v), val, ok] for v, val, ok in trace], "truncated": len(trace) >= 6000,
            "without_search": without, "curves": curves}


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


def elimination_tree(graph, order):
    """parent[v] = the earliest later neighbour of v after the fill (-1 for a root). Fast fill
    hands v's later neighbours to exactly this vertex, so the parents form the elimination tree:
    a vertex can be assembled once its whole subtree is, and different branches are independent,
    so they can be assembled at the same time."""
    pos = [0] * graph.n
    for i, v in enumerate(order):
        pos[v] = i
    later = [{w for w in graph.adj[v] if pos[w] > pos[v]} for v in range(graph.n)]
    parent = [-1] * graph.n
    for u in order:
        nb = later[u]
        if nb:
            first = min(nb, key=pos.__getitem__)
            parent[u] = first
            later[first] |= nb
            later[first].discard(first)
        later[u] = None
    return parent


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
                           "hv": td.hypervolume(front, (g.n, g.n)), "parent": elimination_tree(g, order)})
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
                     "width0": archive.best[0][0], "ms": round(build_ms if len(group) > 1 else 0, 1),
                     "_vectors": archive.vectors(chosen)})
    for name, label in (("hc", "hill climbing"), ("sa", "simulated annealing"), ("tabu", "tabu search"),
                        ("ga", "genetic algorithm")):
        t1 = time.perf_counter()
        archive = td.optimise(g, name, budget, random.Random(seed), orders)
        chosen = archive.select(20, ref)
        rows.append({"label": label, "method": name, "evaluations": budget, "front": archive.front(),
                     "chosen": chosen, "hv": td.hypervolume(archive.front(), ref),
                     "hv20": td.hypervolume(chosen, ref), "width0": archive.best[0][0],
                     "ms": round((time.perf_counter() - t1) * 1000 + build_ms, 1), "_vectors": archive.vectors(chosen)})
    best = max(rows, key=lambda row: row["hv20"])
    vectors = best["_vectors"]
    for row in rows:
        row.pop("_vectors")
    return {"graph": which, "n": g.n, "m": g.m, "ref": ref, "budget": budget, "starts": starts, "rows": rows,
            "best": best["label"], "vectors": vectors, "trees": [elimination_tree(g, v[:-1]) for v in vectors]}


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
