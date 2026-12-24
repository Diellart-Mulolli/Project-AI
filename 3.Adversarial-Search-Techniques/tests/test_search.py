"""Checks for the evaluation, MiniMax and Alpha-Beta.  Run: python3 -m unittest discover tests -v"""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.board import (ASSIGNMENT_FEN, START_FEN, legal_moves, parse_fen, perft, play, successors,  # noqa: E402
                        to_fen, uci, with_side)
from game.evaluation import breakdown, evaluate, side_values  # noqa: E402
from search.minimax import MATE, best_move, mate_in, search  # noqa: E402
from search.trace import Trace, TraceFull  # noqa: E402

POS = parse_fen(ASSIGNMENT_FEN)
SIDES = {"white": POS, "black": with_side(POS, False)}
OTHERS = [parse_fen(f) for f in (
    START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "4k3/P6R/8/8/8/8/p7/4K3 b - - 0 1")]


def mirrored(pos):
    """Ranks turned around and colours swapped: the same position for the other player."""
    rows = [pos.board[8 * r:8 * r + 8] for r in range(7, -1, -1)]
    return tuple(p.swapcase() for row in rows for p in row)


class EvaluationTest(unittest.TestCase):
    def test_mirror(self):
        for pos in list(SIDES.values()) + OTHERS:
            self.assertEqual(evaluate(mirrored(pos)), -evaluate(pos.board))
        self.assertEqual(evaluate(OTHERS[0].board), 0)

    def test_elements(self):
        b = breakdown(POS.board)
        self.assertEqual(sum(b), evaluate(POS.board))
        self.assertEqual(b.material, 0)
        white, black = side_values(POS.board)
        self.assertEqual((white.material, black.material), (1100, 1100))

    def test_each_element_reacts(self):
        def get(fen):
            return breakdown(parse_fen(fen).board)
        self.assertEqual(get("4k3/8/8/8/8/8/8/Q3K3 w - - 0 1").material, 900)
        self.assertGreater(get("4k3/8/8/8/3N4/8/8/4K3 w - - 0 1").placement, get("4k3/8/8/8/8/8/8/N3K3 w - - 0 1").placement)
        # the same king without its pawn shield, with and without an enemy queen
        self.assertGreater(get("q5k1/8/8/8/8/8/5PPP/6K1 w - - 0 1").king_safety,
                           get("q5k1/8/8/8/8/5PPP/8/6K1 w - - 0 1").king_safety)
        self.assertEqual(get("6k1/8/8/8/8/5PPP/8/6K1 w - - 0 1").king_safety, 0)
        self.assertGreater(get("4k3/8/8/P7/8/8/8/4K3 w - - 0 1").positional,          # passed
                           get("4k3/1p6/8/P7/8/8/8/4K3 w - - 0 1").positional + 12)   # not passed (both isolated)


class SearchTest(unittest.TestCase):
    def test_alphabeta_returns_the_minimax_result(self):
        cases = [(pos, d) for pos in SIDES.values() for d in (1, 2, 3)]
        cases += [(pos, d) for pos in OTHERS for d in (1, 2)] + [(OTHERS[2], 3), (OTHERS[3], 3)]
        for pos, depth in cases:
            for ordered in (False, True):
                mm, ab = search(pos, depth, "minimax", ordered), search(pos, depth, "alphabeta", ordered)
                self.assertEqual((mm.score, mm.pv), (ab.score, ab.pv), (pos, depth, ordered))
                self.assertLessEqual(ab.nodes, mm.nodes)

    def test_random_positions(self):
        """The two algorithms also agree far away from the assignment's position."""
        rng = random.Random(7)
        for _ in range(12):
            pos = parse_fen(ASSIGNMENT_FEN)
            for _ in range(rng.randint(1, 12)):
                kids = successors(pos)
                if not kids:
                    break
                pos = rng.choice(kids)[1]
            mm, ab, best = (search(pos, 3, a, o) for a, o in (("minimax", False), ("alphabeta", False), ("alphabeta", True)))
            self.assertEqual((mm.score, mm.pv), (ab.score, ab.pv), to_fen(pos))
            self.assertEqual(mm.score, best.score, to_fen(pos))
            self.assertLessEqual(ab.nodes, mm.nodes)

    def test_depth_four_white(self):
        mm, ab = search(POS, 4, "minimax"), search(POS, 4, "alphabeta")
        self.assertEqual((mm.score, mm.pv, mm.nodes), (ab.score, ab.pv, 109_986))
        self.assertLess(ab.nodes, mm.nodes / 10)

    def test_minimax_visits_the_whole_tree(self):
        """Its nodes are the positions at every ply up to the depth, counted by perft."""
        for pos in SIDES.values():
            for depth in (1, 2, 3):
                self.assertEqual(search(pos, depth, "minimax").nodes, sum(perft(pos, d) for d in range(depth + 1)))

    def test_ordering_keeps_the_score(self):
        for pos in SIDES.values():
            plain, ordered = search(pos, 3), search(pos, 3, ordered=True)
            self.assertEqual(plain.score, ordered.score)
            self.assertLess(ordered.nodes, plain.nodes)

    def test_best_moves_of_the_assignment(self):
        for depth in (1, 2, 3):
            self.assertEqual(uci(best_move(search(SIDES["white"], depth))), "f3d5")
        self.assertEqual(uci(best_move(search(SIDES["black"], 1))), "d5f3")        # does not see Kxf3
        self.assertNotEqual(uci(best_move(search(SIDES["black"], 2))), "d5f3")

    def test_pv_is_legal_and_leads_to_the_score(self):
        for start in SIDES.values():
            pos, r = start, search(start, 3)
            self.assertEqual(len(r.pv), 3)
            for move in r.pv:
                self.assertIn(move, legal_moves(pos))
                pos = play(pos, move)
            self.assertEqual(evaluate(pos.board), r.score)

    def test_mate_and_stalemate(self):
        r = search(parse_fen("6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1"), 1)      # mate on the last ply is seen
        self.assertEqual((uci(best_move(r)), r.score, mate_in(r.score)), ("a1a8", MATE - 1, 1))
        r = search(parse_fen("r3k3/8/8/8/8/8/5PPP/6K1 b - - 0 1"), 3)       # the shortest mate wins
        self.assertEqual((uci(best_move(r)), r.score), ("a8a1", -(MATE - 1)))
        r = search(parse_fen("7k/5Q2/8/8/8/8/8/K7 b - - 0 1"), 2)          # stalemate at the root
        self.assertEqual((r.score, r.pv, r.nodes), (0, [], 1))

    def test_bad_arguments(self):
        for args in ((POS, 0), (POS, 2, "negamax")):
            with self.assertRaises(ValueError):
                search(*args)


class TraceTest(unittest.TestCase):
    def test_trace_repeats_the_search(self):
        for algorithm in ("minimax", "alphabeta"):
            trace = Trace(1000)
            r = search(POS, 2, algorithm, trace=trace)
            self.assertEqual(len(trace.nodes), r.nodes)
            self.assertEqual(trace.events[-1], ["leave", 0, r.score])
            cuts = [e for e in trace.events if e[0] == "cut"]
            self.assertEqual(len(cuts), r.cutoffs)
            self.assertTrue(all(alpha >= beta for _, _, _, alpha, beta in cuts))
            for node in trace.nodes[1:]:
                parent = trace.nodes[node["parent"]]
                self.assertLess(node["index"], len(parent["moves"]))
                self.assertEqual(node["ply"], parent["ply"] + 1)
            # visited + pruned = all moves of every node searched
            for e in cuts:
                visited = sum(n["parent"] == e[1] for n in trace.nodes)
                self.assertEqual(visited + e[2], len(trace.nodes[e[1]]["moves"]))

    def test_trace_stops_at_its_limit(self):
        trace = Trace(20)
        with self.assertRaises(TraceFull):
            search(POS, 3, trace=trace)
        self.assertEqual(len(trace.nodes), 20)


if __name__ == "__main__":
    unittest.main()
