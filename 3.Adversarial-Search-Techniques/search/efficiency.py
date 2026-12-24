"""How much work each algorithm does: the data behind the graphs of the UI.

Profile runs the same minimax() and alphabeta() as search/minimax.py and only watches them:
    levels      nodes visited at each ply
    progress    [nodes visited so far, root moves settled, best score so far] after every root move
"""
from game.board import successors
from search.minimax import Search, search


class Profile(Search):
    def __init__(self, ordered=False):
        super().__init__(ordered)
        self.levels, self.progress = [], []

    def minimax(self, pos, depth, ply=0):
        self._enter(ply)
        result = super().minimax(pos, depth, ply)
        if ply == 1:
            self._settled(pos, result[0])
        return result

    def alphabeta(self, pos, depth, alpha=-float("inf"), beta=float("inf"), ply=0):
        self._enter(ply)
        result = super().alphabeta(pos, depth, alpha, beta, ply)
        if ply == 1:
            self._settled(pos, result[0])
        return result

    def _enter(self, ply):
        if ply == len(self.levels):
            self.levels.append(0)
        self.levels[ply] += 1

    def _settled(self, pos, score):
        """A root move has its value. A pruned one has only a bound, which can never beat the best."""
        if self.progress:
            before = self.progress[-1][2]
            score = min(before, score) if pos.white else max(before, score)      # pos: the root's opponent to move
        self.progress.append([self.nodes, len(self.progress) + 1, score])


def profile(pos, depth, algorithm, ordered=False):
    """(SearchResult, Profile) of one run."""
    watch = Profile(ordered)
    return search(pos, depth, algorithm, ordered, run=watch), watch


def full_tree(pos, depth):
    """(nodes per level, leaves, nodes below each root move) of the tree MiniMax visits, without searching it.
    Positions that several move orders reach are counted once and reused, so this is far quicker than MiniMax."""
    seen = {}

    def count(pos, depth):
        if not depth:
            return (1,), 1
        key = ("".join(pos.board), pos.white, pos.castling, pos.ep, depth)       # the clocks do not change the moves
        if key not in seen:
            below = [count(child, depth - 1) for _, child in successors(pos)] if depth > 1 else [((1,), 1)] * len(successors(pos))
            seen[key] = combine(below)
        return seen[key]

    def combine(below):
        if not below:                                                            # mate or stalemate
            return (1,), 1
        levels = [1] + [0] * max(len(part) for part, _ in below)
        for part, _ in below:
            for ply, nodes in enumerate(part, 1):
                levels[ply] += nodes
        return tuple(levels), sum(leaves for _, leaves in below)

    below = [count(child, depth - 1) for _, child in successors(pos)] if depth else []
    levels, leaves = combine(below)
    return list(levels), leaves, [sum(part) for part, _ in below]


def predict_minimax(pos, depth, alphabeta, watch, seconds_per_node):
    """What profile(pos, depth, "minimax") would return, for depths where running it takes minutes.
    The nodes are counted exactly. Score, line and best score so far are those of Alpha-Beta in the same
    move order, which are always MiniMax's. Only the time is an estimate."""
    levels, leaves, below = full_tree(pos, depth)
    whole, nodes = Profile(), 1
    for i, (part, step) in enumerate(zip(below, watch.progress), 1):
        nodes += part
        whole.progress.append([nodes, i, step[2]])
    whole.levels = levels
    return alphabeta._replace(algorithm="minimax", nodes=sum(levels), leaves=leaves, cutoffs=0,
                              seconds=sum(levels) * seconds_per_node), whole


def branching_factor(nodes, depth):
    """b* of nodes = 1 + b* + b*^2 + ... + b*^depth: the uniform tree with as many nodes (AIMA).
    Detyra 2 measures A* in the same way."""
    if nodes <= depth + 1:
        return 1.0 if nodes == depth + 1 else 0.0
    low, high = 1.0, float(nodes)
    for _ in range(100):
        middle = (low + high) / 2
        if sum(middle ** k for k in range(depth + 1)) < nodes:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def best_case(b, depth):
    """Nodes that Alpha-Beta needs in a uniform tree when the best move always comes first
    (Knuth and Moore, 1975): b^ceil(k/2) + b^floor(k/2) - 1 at ply k, about 2 b^(d/2) in all."""
    return sum(b ** ((k + 1) // 2) + b ** (k // 2) - 1 for k in range(depth + 1))
