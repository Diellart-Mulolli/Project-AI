"""Records the first nodes of a search for the replay in the UI.

Every node keeps its position and its moves; every step of the search is one event:
    ["enter", node, alpha, beta]           the search reaches the node
    ["better", node, value, alpha, beta]   a move raised (MAX) or lowered (MIN) the node's value
    ["cut", node, skipped, alpha, beta]    alpha >= beta: the last `skipped` moves are pruned
    ["leave", node, value]                 the node's value is final
alpha, beta are None for MiniMax and when they are still infinite.
"""
from game.board import san


class TraceFull(Exception):
    """The trace has its fill of nodes; the traced run stops here."""


class Trace:
    def __init__(self, limit=1000):
        self.limit = limit
        self.nodes, self.events = [], []
        self._path = []                              # [node id, index of its next child]

    @staticmethod
    def _bound(x):
        return None if x is None or abs(x) > 500_000 else x

    def enter(self, pos, kids, depth, ply, alpha=None, beta=None):
        if len(self.nodes) >= self.limit:
            raise TraceFull
        parent = index = None
        if self._path:
            parent, index = self._path[-1]
            self._path[-1][1] += 1
        node = len(self.nodes)
        moves = [move for move, _ in kids]
        self.nodes.append({"parent": parent, "index": index, "ply": ply, "white": pos.white,
                           "board": "".join(pos.board), "moves": [san(pos, m, moves) for m in moves],
                           "squares": [[m.start, m.end] for m in moves]})
        self._path.append([node, 0])
        self.events.append(["enter", node, self._bound(alpha), self._bound(beta)])
        return node

    def better(self, node, value, alpha=None, beta=None):
        self.events.append(["better", node, value, self._bound(alpha), self._bound(beta)])

    def cut(self, node, skipped, alpha, beta):
        self.events.append(["cut", node, skipped, self._bound(alpha), self._bound(beta)])

    def leave(self, node, value):
        self._path.pop()
        self.events.append(["leave", node, value])
