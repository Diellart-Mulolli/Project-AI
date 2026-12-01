"""Small web UI for the uninformed-search problems (standard library only).

    python3 ui/app.py              # starts http://127.0.0.1:8000 and opens the browser
    python3 ui/app.py --port 8080 --no-browser

The server restarts itself when a .py file of the project changes, so the page never talks
to an outdated search engine.

API
    GET /api/version                           UI_VERSION, checked by the page at start-up
    GET /api/problems                          models, their sliders and their description
    GET /api/run?problem=sudoku&budget=100000&level=3&puzzle=1
                                               runs BFS, DFS and IDDFS on the instance, returns the three
                                               traces and the worst-case complexity
"""
import argparse
import gzip
import json
import os
import subprocess
import sys
import threading
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                    # run as a script: make `problems` and `search` importable
from problems.registry import MODELS, build  # noqa: E402
from search.engine import add_evaluations, search  # noqa: E402

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
FILES = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/tree.js": "tree.js",
         "/math.js": "math.js", "/compare.js": "compare.js", "/style.css": "style.css"}
UI_VERSION = 7                              # must match UI_VERSION in static/app.js
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8"}
MAX_BUDGET = 500_000
CACHE_SIZE = 48                             # answers kept (gzipped) so repeated requests are instant
_cache = OrderedDict()
_lock = threading.Lock()


def run(query):
    key = query.get("problem", "sudoku")
    if key not in MODELS:
        raise ValueError(f"unknown problem {key!r}")
    budget = max(100, min(int(query.get("budget", 100_000)), MAX_BUDGET))
    model = build(key, query)
    runs = {s: search(model, s, budget) for s in ("bfs", "dfs", "ids")}   # blind: no scores involved
    for result in runs.values():
        add_evaluations(model, result)                                       # display values, afterwards
    depth = runs["bfs"]["stats"]["solution_depth"] or runs["ids"]["stats"]["solution_depth"]
    return {
        "problem": key,
        "initial": {"view": model.view(model.initial), "repr": repr(model.initial)[:400]},
        "complexity": model.complexity(depth),
        **runs,
    }


def run_cached(query):
    """Gzipped JSON of run(query); identical queries are answered from memory."""
    key = tuple(sorted(query.items()))
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    body = gzip.compress(json.dumps(run(query)).encode(), 5)
    with _lock:
        _cache[key] = body
        if len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return body


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        query = {k: v[-1] for k, v in parse_qs(url.query).items()}
        try:
            if url.path == "/api/version":
                return self._json({"version": UI_VERSION})
            if url.path == "/api/problems":
                return self._json([cls.describe() for cls in MODELS.values()])
            if url.path == "/api/run":
                body = run_cached(query)
                if "gzip" in self.headers.get("Accept-Encoding", ""):
                    return self._send(200, body, "application/json", {"Content-Encoding": "gzip"})
                return self._send(200, gzip.decompress(body), "application/json")
            if url.path in FILES:
                name = FILES[url.path]
                with open(os.path.join(STATIC, name), "rb") as f:
                    return self._send(200, f.read(), TYPES[os.path.splitext(name)[1]])
            self._send(404, b"not found", "text/plain")
        except (ValueError, KeyError) as e:
            self._json({"error": str(e)}, 400)

    def _json(self, data, code=200):
        self._send(code, json.dumps(data).encode(), "application/json")

    def _send(self, code, body, ctype, headers=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):          # keep the terminal quiet
        pass


def source_times():
    """Modification times of the Python files the server imports (ui/, search/, problems/)."""
    times = {}
    for folder in ("ui", "search", "problems"):
        for directory, _, names in os.walk(os.path.join(ROOT, folder)):
            for name in names:
                if name.endswith(".py"):
                    path = os.path.join(directory, name)
                    times[path] = os.path.getmtime(path)
    return times


def new_code_imports():
    """Import the changed code in a separate process first, so half-saved edits never kill the server."""
    check = subprocess.run([sys.executable, "-c", "import app"], cwd=os.path.dirname(os.path.abspath(__file__)),
                           capture_output=True, text=True)
    return check.returncode == 0, check.stderr.strip().splitlines()[-1:] or [""]


def restart_on_change(server, interval=1.0):
    """Re-execute this process when the code changes (the page then gets the new engine).
    If the new code does not import yet, keep serving the old version and wait for the next change."""
    before = source_times()
    while True:
        threading.Event().wait(interval)
        now = source_times()
        if now == before:
            continue
        before = now
        ok, error = new_code_imports()
        if not ok:
            print(f"code changed but does not import yet ({error[0]}) - still serving the previous version",
                  flush=True)
            continue
        print("code changed - restarting the server", flush=True)
        server.server_close()
        os.environ["UI_RELOADED"] = "1"
        os.execv(sys.executable, [sys.executable] + sys.argv)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Uninformed search UI")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Uninformed search UI on {url}  (Ctrl+C to stop)", flush=True)
    threading.Thread(target=restart_on_change, args=(server,), daemon=True).start()
    if not args.no_browser and not os.environ.get("UI_RELOADED"):
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
