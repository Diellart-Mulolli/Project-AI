"""Checks for the Detyra 3 UI server.  Run: python3 -m unittest discover tests -v"""
import contextlib
import gzip
import io
import json
import os
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.board import parse_fen          # noqa: E402
from ui import app                        # noqa: E402


def run(**query):
    return json.loads(gzip.decompress(app.run_cached({k: str(v) for k, v in query.items()})))


class UiTest(unittest.TestCase):
    def test_tabs(self):
        self.assertEqual(list(app.PROBLEMS), ["white", "black", "compare"])
        for p in app.PROBLEMS.values():
            self.assertTrue(p["params"] and p["model"])

    def test_both_sides(self):
        for side, best in (("white", "Qxd5"), ("black", "Qxd4")):
            d = run(problem=side, depth=2)
            self.assertEqual(set(d["runs"]), {"minimax", "alphabeta", "ordered"})
            for r in d["runs"].values():
                self.assertEqual((r["best"], r["score"]), (best, d["runs"]["minimax"]["score"]))
                self.assertEqual(len(r["line"]), 3)
                self.assertEqual(r["line"][-1]["eval"], r["score"])
                for frame in r["line"]:
                    white, black = frame["elements"]
                    self.assertEqual(sum(white) - sum(black), frame["eval"])
                    self.assertEqual("".join(parse_fen(frame["fen"]).board), frame["board"])

    def test_trace_complete_or_cut(self):
        d = run(problem="white", depth=2)["runs"]["minimax"]
        self.assertTrue(d["trace"]["complete"])
        self.assertEqual(len(d["trace"]["nodes"]), d["nodes"])
        d = run(problem="white", depth=3)["runs"]["minimax"]
        self.assertFalse(d["trace"]["complete"])
        self.assertEqual(len(d["trace"]["nodes"]), app.TRACE_NODES)

    def test_compare(self):
        d = run(problem="compare", side="black", depth=2)
        self.assertEqual([(r["depth"], r["algorithm"]) for r in d["rows"]],
                         [(k, name) for k in (1, 2) for name, _, _ in app.VARIANTS])
        self.assertEqual(d["rows"][3]["nodes"], 508)

    def test_every_search_has_the_same_graphs(self):
        side, table = run(problem="black", depth=2), run(problem="compare", side="black", depth=2)
        self.assertEqual(side["efficiency"], table["efficiency"])
        for key, r in side["runs"].items():
            rows = side["efficiency"]["runs"][key]["rows"]
            self.assertEqual([x["depth"] for x in rows], [1, 2])
            self.assertEqual((rows[-1]["nodes"], rows[-1]["ms"], rows[-1]["best_move"]), (r["nodes"], r["ms"], r["best"]))
            self.assertEqual(len(rows[-1]["progress"]), 28)

    def test_deep_minimax_is_marked_as_estimated(self):
        with mock.patch.object(app, "MINIMAX_DEPTH", 1):
            app._measured.clear()
            app._cache.clear()
            try:
                d = run(problem="white", depth=2)
            finally:
                app._measured.clear()
                app._cache.clear()
        self.assertEqual({k: r["estimated"] for k, r in d["runs"].items()}, {"minimax": True, "alphabeta": False, "ordered": False})
        self.assertEqual([r["estimated"] for r in d["efficiency"]["runs"]["minimax"]["rows"]], [False, True])
        self.assertEqual(d["runs"]["minimax"]["nodes"], run(problem="white", depth=2)["runs"]["minimax"]["nodes"])

    def test_depth_is_limited(self):
        self.assertEqual([app.get_depth({"depth": x}, 3) for x in ("99", "-1", "x")], [app.MAX_DEPTH, 1, 3])

    def test_the_same_request_is_computed_once(self):
        calls, real = [], app.RUNNERS["white"]

        def slow(query):
            calls.append(query)
            time.sleep(0.2)
            return real(query)
        app._cache.clear()
        with mock.patch.dict(app.RUNNERS, white=slow):
            with ThreadPoolExecutor(5) as pool:
                bodies = list(pool.map(app.run_cached, [{"problem": "white", "depth": "1"}] * 5))
        self.assertEqual((len(calls), len(set(bodies)), app._running), (1, 1, {}))

    def test_a_failed_search_can_be_repeated(self):
        app._cache.clear()
        with mock.patch.dict(app.RUNNERS, white=mock.Mock(side_effect=RuntimeError("no"))):
            with self.assertRaises(RuntimeError):
                run(problem="white", depth=1)
        self.assertEqual(run(problem="white", depth=1)["runs"]["minimax"]["nodes"], 9)

    def test_busy_port(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as server:
            with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as stop:
                app.main(["--no-browser", "--port", str(server.server_address[1])])
        self.assertEqual(stop.exception.code, 2)
        self.assertIn("already running", err.getvalue())

    def test_http_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            for path, text in (("/", b"MiniMax and Alpha-Beta"), ("/app.js", b"boardSvg"), ("/compare.js", b"GraphView"), ("/style.css", b".t-node"),
                               ("/api/problems", b"White to move")):
                with urllib.request.urlopen(base + path) as r:
                    self.assertIn(text, r.read())
            with urllib.request.urlopen(base + "/api/run?problem=white&depth=1") as r:
                self.assertEqual(json.loads(gzip.decompress(r.read()))["runs"]["minimax"]["nodes"], 9)
            for path, code in (("/../app.py", 404), ("/api/run?problem=chess", 400), ("/api/run", 400)):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(base + path)
                self.assertEqual(caught.exception.code, code)
                caught.exception.close()
            with urllib.request.urlopen(urllib.request.Request(base + "/", method="HEAD")) as r:
                self.assertEqual((r.status, r.read()), (200, b""))
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
