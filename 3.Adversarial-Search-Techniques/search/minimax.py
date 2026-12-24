"""MiniMax and Alpha-Beta Pruning for a two-player, zero-sum game (here: chess).

White is MAX and Black is MIN. Both functions return (score, principal variation), with the score
in centipawns from White's point of view.

How the two are compared:
  - a node is one call of the search function, the root included;
  - both visit the moves in the same order, and a move replaces the best one only when it is
    strictly better. So Alpha-Beta returns the same score, move and variation as MiniMax;
  - `ordered=True` looks at captures and promotions first. It does not change the score, but
    Alpha-Beta then prunes more. Among equally good moves it may choose another one.
"""
import statistics
import time
from collections import namedtuple

from game.board import EMPTY, has_legal_move, in_check, successors
from game.evaluation import VALUE, evaluate

MATE = 100_000
INFINITY = 10 * MATE
ALGORITHMS = {"minimax": "MiniMax", "alphabeta": "Alpha-Beta"}

SearchResult = namedtuple("SearchResult", "algorithm ordered depth score pv nodes leaves cutoffs seconds")


def best_move(result):
    return result.pv[0] if result.pv else None


def capture_value(pos, move):
    """Most valuable victim first, then the least valuable attacker; quiet moves last."""
    victim = pos.board[move.end]
    score = VALUE[move.promotion] if move.promotion else 0
    if victim != EMPTY:
        score += 10 * VALUE[victim.lower()] - VALUE[pos.board[move.start].lower()] + 1000
    return score


class Search:
    """One search: the counters, the move order and an optional trace of the first nodes."""

    def __init__(self, ordered=False, trace=None):
        self.ordered = ordered
        self.trace = trace
        self.nodes = self.leaves = self.cutoffs = 0

    def children(self, pos):
        kids = successors(pos)
        if self.ordered:
            kids.sort(key=lambda kid: -capture_value(pos, kid[0]))        # stable: ties keep their order
        return kids

    def leaf(self, pos, ply):
        """The value of a position where the search stops: mate, stalemate or depth 0."""
        self.leaves += 1
        if has_legal_move(pos):
            return evaluate(pos.board)
        if in_check(pos.board, pos.white):                 # mate: the sooner, the better for the winner
            return -(MATE - ply) if pos.white else MATE - ply
        return 0                                           # stalemate

    def minimax(self, pos, depth, ply=0):
        self.nodes += 1
        kids = self.children(pos) if depth else []
        node = self.trace.enter(pos, kids, depth, ply) if self.trace else None
        if not kids:
            score, line = self.leaf(pos, ply), []
        else:
            score, line = None, []
            for move, child in kids:
                value, rest = self.minimax(child, depth - 1, ply + 1)
                if score is None or (value > score if pos.white else value < score):
                    score, line = value, [move] + rest
                    if self.trace:
                        self.trace.better(node, score)
        if self.trace:
            self.trace.leave(node, score)
        return score, line

    def alphabeta(self, pos, depth, alpha=-INFINITY, beta=INFINITY, ply=0):
        """alpha: the score MAX can already force; beta: the score MIN can already force."""
        self.nodes += 1
        kids = self.children(pos) if depth else []
        node = self.trace.enter(pos, kids, depth, ply, alpha, beta) if self.trace else None
        if not kids:
            score, line = self.leaf(pos, ply), []
        else:
            score, line = None, []
            for i, (move, child) in enumerate(kids):
                value, rest = self.alphabeta(child, depth - 1, alpha, beta, ply + 1)
                if score is None or (value > score if pos.white else value < score):
                    score, line = value, [move] + rest
                    if pos.white:
                        alpha = max(alpha, score)
                    else:
                        beta = min(beta, score)
                    if self.trace:
                        self.trace.better(node, score, alpha, beta)
                if alpha >= beta:                          # the opponent will never allow this position
                    if i + 1 < len(kids):
                        self.cutoffs += 1
                        if self.trace:
                            self.trace.cut(node, len(kids) - i - 1, alpha, beta)
                    break
        if self.trace:
            self.trace.leave(node, score)
        return score, line


def search(pos, depth, algorithm="alphabeta", ordered=False, trace=None, run=None):
    """Run one algorithm to a fixed depth (in plies) and measure it. `run`: a Search of your own."""
    if algorithm not in ALGORITHMS:
        raise ValueError(f"unknown algorithm {algorithm!r}")
    if depth < 1:
        raise ValueError("the depth must be at least 1")
    run = run or Search(ordered, trace)
    started = time.perf_counter()
    score, pv = getattr(run, algorithm)(pos, depth)
    seconds = time.perf_counter() - started
    return SearchResult(algorithm, ordered, depth, score, pv, run.nodes, run.leaves, run.cutoffs, seconds)


def measure(pos, depth, algorithm="alphabeta", ordered=False, repeat=3):
    """search(), with the median time of several runs."""
    runs = [search(pos, depth, algorithm, ordered) for _ in range(max(1, repeat))]
    return runs[0]._replace(seconds=statistics.median(r.seconds for r in runs))


def mate_in(score):
    """Plies until mate when the score is a forced mate, else None."""
    return MATE - abs(score) if abs(score) > MATE - 1000 else None
