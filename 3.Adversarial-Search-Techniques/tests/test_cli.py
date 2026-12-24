"""Checks for the command line of the chess endgame.  Run: python3 -m unittest discover tests -v"""
import contextlib
import csv
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from problems.chess_endgame import chess_endgame as cli  # noqa: E402


def run(*args):
    """(exit code, printed text, error text)"""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(list(args))
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue(), err.getvalue()


class CommandLineTest(unittest.TestCase):
    def test_best_moves(self):
        code, out, _ = run("--depth", "2")
        self.assertEqual(code, 0)
        self.assertEqual((out.count("Qxd5\n"), out.count("Qxd4\n")), (2, 2))

    def test_bad_arguments(self):
        for args in (("--fen", "chess"), ("--depth", "0"), ("--experiment", "--repeat", "0"),
                     ("--fen", "4k3/8/8/8/3pK3/8/8/8 b - e3 0 1")):
            code, _, err = run(*args)
            self.assertEqual(code, 2, args)
            self.assertIn("error:", err)

    def test_a_side_in_check(self):
        fen = "4k3/8/8/8/8/8/4r3/4K3 w - - 0 1"
        code, out, _ = run("--fen", fen, "--depth", "1")
        self.assertEqual(code, 0)
        self.assertIn("White is in check", out)
        self.assertIn("Kxe2", out)
        self.assertEqual(run("--fen", fen, "--side", "black")[0], 2)

    def test_finished_game(self):
        code, out, _ = run("--fen", "R5k1/5ppp/8/8/8/8/8/6K1 b - - 0 1", "--depth", "2")
        self.assertEqual(code, 0)
        self.assertIn("the game is over", out)

    def test_experiment_files(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(run("--experiment", "--depth", "2", "--repeat", "1", "--out", folder)[0], 0)
            self.assertEqual(sorted(os.listdir(folder)), ["comparison.csv", "ms.svg", "nodes.svg"])
            with open(os.path.join(folder, "comparison.csv"), encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual([r["nodes"] for r in rows if r["algorithm"] == "MiniMax"], ["9", "214", "29", "508"])

    def test_out_is_checked_before_measuring(self):
        with tempfile.NamedTemporaryFile() as file, mock.patch.object(cli, "compare") as compare:
            code, _, err = run("--experiment", "--out", file.name)
            self.assertEqual(code, 2)
            self.assertIn("cannot save", err)
            compare.assert_not_called()

    def test_an_interrupted_save_keeps_the_old_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "x.csv")
            cli.save(path, "old")
            with mock.patch.object(cli.os, "replace", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                cli.save(path, "new")
            with open(path, encoding="utf-8") as fh:
                self.assertEqual((fh.read(), os.listdir(folder)), ("old", ["x.csv"]))


if __name__ == "__main__":
    unittest.main()
