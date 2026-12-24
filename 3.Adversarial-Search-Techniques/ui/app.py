"""Web UI for Detyra 3: MiniMax and Alpha-Beta on a chess endgame (standard library only).

    python3 ui/app.py              # starts http://127.0.0.1:8002 and opens the browser
    python3 ui/app.py --port 8080 --no-browser

API
    GET /api/problems                          the tabs: parameters and model text
    GET /api/run?problem=white&depth=3         searches the position with every algorithm and returns
                                               the results, the best line, the start of each search
                                               and the efficiency graphs
    GET /api/run?problem=compare&side=black&depth=4      the comparison table and the efficiency graphs
"""
import argparse
import gzip
import json
import os
import sys
import threading
import time
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                        # make `game`, `search`, `problems` importable

from game.board import ASSIGNMENT_FEN, line_san, parse_fen, play, san, to_fen, with_side    # noqa: E402
from game.evaluation import ELEMENTS, evaluate, side_values                            # noqa: E402
from problems.chess_endgame.chess_endgame import VARIANTS, numbered, score_text, table_row  # noqa: E402
from search.efficiency import best_case, branching_factor, predict_minimax, profile     # noqa: E402
from search.minimax import search                                                      # noqa: E402
from search.trace import Trace, TraceFull                                              # noqa: E402

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
FILES = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/compare.js": "compare.js",
         "/style.css": "style.css"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8"}
MAX_DEPTH = 6
MINIMAX_DEPTH = 4                               # deeper, MiniMax takes minutes: its nodes are counted, its time estimated
TRACE_NODES = 600
CACHE_SIZE = 40
_cache = OrderedDict()
_lock = threading.Lock()
_measured = {}                                  # (white, depth) -> the runs of every algorithm
_clock = threading.RLock()                      # one measurement at a time: two at once would double each other's time
_running = {}                                   # one lock per search in progress

MODEL = [
    ["Model", """
<p><b>A game as a search problem</b>: two players, zero sum, perfect information.</p>
<table><tr><td>State</td><td>board, side to move, castling, en passant, clocks: an immutable <code>Position</code></td></tr>
<tr><td>Initial</td><td><code>8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8</code>, White or Black to move</td></tr>
<tr><td>Players</td><td><b>MAX</b> = White, <b>MIN</b> = Black</td></tr>
<tr><td>Actions</td><td>the legal moves</td></tr>
<tr><td>Terminal</td><td>checkmate or stalemate</td></tr>
<tr><td>Utility</td><td>mate ±(100,000 − ply), stalemate 0</td></tr>
<tr><td>Cut-off</td><td>at the depth limit, Eval(s)</td></tr></table>
<p>A <b>ply</b> is one move of one player. The sooner a mate comes, the better its score.</p>"""],
    ["Eval", """
<p><b>Eval(s) = material + placement + king safety + positional</b>, each White − Black, in centipawns
(100 = one pawn).</p>
<table><tr><td>Material</td><td>♟ 100, ♞ 320, ♝ 330, ♜ 500, ♛ 900</td></tr>
<tr><td>Placement</td><td>piece-square tables; with few pieces left the king belongs in the centre</td></tr>
<tr><td>King safety</td><td>missing pawns in front of the king, and attacked squares next to it; the penalty shrinks with the enemy's pieces</td></tr>
<tr><td>Positional</td><td>mobility, passed pawns (+), doubled and isolated pawns (−)</td></tr></table>
<p>The card at the bottom right splits the shown position into these four elements.</p>"""],
    ["MiniMax", """
<ul><li><b>MAX node</b>: the largest value of its children</li><li><b>MIN node</b>: the smallest value of its children</li>
<li><b>leaf</b>: utility or Eval(s)</li></ul>
<p>The search is depth-first and visits <b>every</b> node down to the depth limit.</p>
<p>The <b>principal variation</b> is the line both players follow when each plays its best move.</p>
<p><b>Horizon effect:</b> nothing after the depth limit is seen. Black at depth 1 plays Qxf3+ and "wins" a queen;
depth 2 sees that the king takes back.</p>"""],
    ["α-β", """
<p><b>α</b> = the score MAX can already force, <b>β</b> = the score MIN can already force.</p>
<ul><li>a MAX node raises α, a MIN node lowers β</li>
<li><b>α ≥ β → cut-off</b>: the opponent already has something better earlier in the tree, so the other moves are skipped</li></ul>
<p>The result at the root is the same as MiniMax: only branches that cannot change it are pruned.</p>
<p><b>Move ordering</b> decides how much is pruned. With "captures first", good moves come early and α, β tighten sooner.</p>"""],
    ["Big-O", """
<p>b = legal moves per position, d = depth.</p>
<table><tr><th></th><th>time</th></tr><tr><td>MiniMax</td><td>O(b<sup>d</sup>)</td></tr>
<tr><td>Alpha-Beta, worst order</td><td>O(b<sup>d</sup>)</td></tr>
<tr><td>Alpha-Beta, perfect order</td><td>O(b<sup>d/2</sup>)</td></tr></table>
<p>Memory O(b·d) for both: depth-first search keeps one path and the moves of its nodes.</p>
<p>With perfect ordering the same time reaches about twice the depth.</p>"""],
]


def slider(key, label, lo, hi, value):
    return {"key": key, "label": label, "kind": "slider", "min": lo, "max": hi, "value": value}


def radio(key, label, options, value):
    return {"key": key, "label": label, "kind": "radio", "options": options, "value": value}


def side_tab(title, icon, task):
    return {"title": title, "icon": icon, "method": "MiniMax, Alpha-Beta", "task": task, "model": MODEL, "params": [
        slider("depth", "Search depth (plies)", 1, MAX_DEPTH, 3),
        radio("algorithm", "Algorithm", [["minimax", "MiniMax"], ["alphabeta", "Alpha-Beta"]], "alphabeta"),
        radio("ordering", "Move ordering (Alpha-Beta)", [["off", "none"], ["on", "captures first"]], "off")]}


PROBLEMS = {
    "white": side_tab("White to move", "♔", "Find White's best move in the assignment's endgame. White is MAX."),
    "black": side_tab("Black to move", "♚", "The same position with Black to move. Black is MIN."),
    "compare": {"title": "Performance", "icon": "⏱", "method": "MiniMax vs Alpha-Beta", "model": MODEL,
                "task": "Both algorithms at every depth, measured now on this computer (one run each). "
                        f"Beyond depth {MINIMAX_DEPTH} MiniMax's nodes are counted and its time (≈) is estimated. Depth 6 takes up to a minute.",
                "params": [radio("side", "Side to move", [["white", "White"], ["black", "Black"]], "white"),
                           slider("depth", "Largest depth (plies)", 1, MAX_DEPTH, 5)]},
}


class BadRequest(ValueError):
    """The page asked for something that does not exist."""


def get_depth(query, default):
    try:
        value = int(query.get("depth", default))
    except ValueError:
        value = default
    return max(1, min(MAX_DEPTH, value))


def position(white):
    return with_side(parse_fen(ASSIGNMENT_FEN), white)


def frames(pos, moves):
    """The positions along a line, each with its evaluation split into the four elements."""
    out, names = [], line_san(pos, moves)
    for i in range(len(moves) + 1):
        white, black = side_values(pos.board)
        out.append({"board": "".join(pos.board), "fen": to_fen(pos), "white": pos.white, "san": names[i - 1] if i else None,
                    "move": [moves[i - 1].start, moves[i - 1].end] if i else None,
                    "eval": evaluate(pos.board), "elements": [list(white), list(black)]})
        if i < len(moves):
            pos = play(pos, moves[i])
    return out


def measured(white, depth):
    """Every algorithm once at one depth. All tabs share these runs, so their graphs and tables agree."""
    key = (white, depth)
    if key not in _measured:
        with _clock:
            if key not in _measured:
                _measured[key] = measure_all(white, depth)
    return _measured[key]


def measure_all(white, depth):
    pos, runs = position(white), {}
    for name, algorithm, ordered in VARIANTS:
        if algorithm != "minimax" or depth <= MINIMAX_DEPTH:
            runs[name] = profile(pos, depth, algorithm, ordered)
    if depth > MINIMAX_DEPTH:
        base = measured(white, MINIMAX_DEPTH)[0][2]
        runs["MiniMax"] = predict_minimax(pos, depth, *runs["Alpha-Beta"], base.seconds / base.nodes)
    return [(name, "ordered" if ordered else algorithm, *runs[name]) for name, algorithm, ordered in VARIANTS]


def efficiency(white, max_depth):
    """The data of the graphs: one row per depth for every algorithm."""
    pos, runs, best = position(white), {}, []
    for depth in range(1, max_depth + 1):
        results = measured(white, depth)
        base = results[0][2]
        best.append(round(best_case(branching_factor(base.nodes, depth), depth)))
        for name, key, r, watch in results:
            row = table_row(pos, name, r, base)
            row.update(saved=round(100 * (1 - r.nodes / base.nodes), 3), estimated=key == "minimax" and depth > MINIMAX_DEPTH,
                       leaves=r.leaves, cutoffs=r.cutoffs, b=round(branching_factor(r.nodes, depth), 2), levels=watch.levels)
            if depth == max_depth:
                moves = [move for move, _ in watch.children(pos)]
                row["progress"] = [[*step, san(pos, move, moves)] for step, move in zip(watch.progress, moves)]
            runs.setdefault(key, {"name": name, "rows": []})["rows"].append(row)
    return {"white": white, "depth": max_depth, "runs": runs, "best_case": best}


def run_side(query, white):
    pos, depth = position(white), get_depth(query, 3)
    graphs, runs = efficiency(white, depth), {}
    for (name, algorithm, ordered), (_, _, r, _) in zip(VARIANTS, measured(white, depth)):
        trace = Trace(TRACE_NODES)                      # a second run, so that recording does not count as search time
        try:
            search(pos, depth, algorithm, ordered, trace)
            complete = True
        except TraceFull:
            complete = False
        line = frames(pos, r.pv)
        runs["ordered" if ordered else algorithm] = {
            "name": name, "nodes": r.nodes, "leaves": r.leaves, "cutoffs": r.cutoffs, "ms": round(r.seconds * 1000, 2),
            "estimated": algorithm == "minimax" and depth > MINIMAX_DEPTH,
            "score": r.score, "score_text": score_text(r.score), "best": line[1]["san"] if r.pv else None,
            "pv": numbered(pos, r.pv), "line": line,
            "trace": {"nodes": trace.nodes, "events": trace.events, "complete": complete}}
    return {"white": white, "depth": depth, "elements": list(ELEMENTS), "runs": runs, "efficiency": graphs}


def run_compare(query):
    white = query.get("side") != "black"
    graphs = efficiency(white, get_depth(query, 5))
    rows = [run["rows"][k] for k in range(graphs["depth"]) for run in graphs["runs"].values()]
    return {"white": white, "rows": rows, "efficiency": graphs}


RUNNERS = {"white": lambda q: run_side(q, True), "black": lambda q: run_side(q, False), "compare": run_compare}


def run_cached(query):
    problem = query.get("problem")
    if problem not in RUNNERS:
        raise BadRequest(f"unknown problem {problem!r}")
    # only what changes the answer: the algorithm shown is chosen in the page
    key = (problem, get_depth(query, 5 if problem == "compare" else 3), query.get("side") == "black" if problem == "compare" else None)
    with _lock:
        running = _running.setdefault(key, threading.Lock())
    with running:                                   # the same request twice: the second waits for the first's answer
        try:
            with _lock:
                if key in _cache:
                    _cache.move_to_end(key)
                    return _cache[key]
            body = answer(problem, query)
            with _lock:
                _cache[key] = body
                while len(_cache) > CACHE_SIZE:
                    _cache.popitem(last=False)
            return body
        finally:
            with _lock:
                _running.pop(key, None)


def answer(problem, query):
    started = time.perf_counter()
    data = RUNNERS[problem](query)
    data["problem"] = problem
    data["server_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode())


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
        if self.command != "HEAD":
            self.wfile.write(body)

    def error(self, code, message):
        self.send(code, json.dumps({"error": message}).encode(), "application/json")

    def do_GET(self):
        try:
            self.route(urlparse(self.path))
        except ConnectionError:                         # the page moved on to a newer request
            pass

    do_HEAD = do_GET

    def route(self, url):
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
        except ConnectionError:
            raise
        except BadRequest as exc:
            self.error(400, str(exc))
        except Exception as exc:                        # we are wrong: tell the page instead of hanging
            self.error(500, f"{type(exc).__name__}: {exc}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Web UI for MiniMax and Alpha-Beta")
    ap.add_argument("--port", type=int, default=8002)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)
    if not 0 <= args.port <= 65535:
        ap.error("--port must be between 0 and 65535")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as exc:
        ap.error(f"cannot use port {args.port} ({exc.strerror}). Is the UI already running? Try --port {args.port % 65535 + 1}")
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Adversarial search UI on {url}  (Ctrl+C to stop)", flush=True)
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
