"""Missionaries and Cannibals as a search problem (details in missionaries_cannibals.md).

    python problems/missionaries_cannibals/missionaries_cannibals.py                  # complete search tree
    python problems/missionaries_cannibals/missionaries_cannibals.py --repeated path  # cycle check only
    python problems/missionaries_cannibals/missionaries_cannibals.py --export         # diagrams/*.mmd and .dot
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class MissionariesCannibals:
    """3 missionaries and 3 cannibals cross a river with a boat for at most 2 people.

    State   : (M, C, B) = missionaries and cannibals on the left bank, B = 1 if the
              boat is on the left bank
    Actions : the boat carries (m, c) people, 1 <= m + c <= boat, tried in plain
              lexicographic order (boat = 2: (0,1), (0,2), (1,0), (1,1), (2,0))
    Valid   : on neither bank the cannibals outnumber the missionaries (when M > 0)
    Goal    : (0, 0, 0)
    """
    name = "Missionaries and Cannibals"

    def __init__(self, n=3, boat=2):
        self.n = n
        self.loads = [(m, c) for m in range(boat + 1) for c in range(boat + 1) if 1 <= m + c <= boat]
        self.initial = (n, n, 1)

    def successors(self, state):
        m, c, b = state
        sign = -1 if b else 1                              # boat leaves the bank it is on
        for dm, dc in self.loads:
            nm, nc = m + sign * dm, c + sign * dc
            if not (0 <= nm <= self.n and 0 <= nc <= self.n):
                continue                                   # not enough people on that bank
            action = f"{dm}M{dc}C {'>' if b else '<'}"
            child = (nm, nc, 1 - b)
            ok = self.valid(child)
            yield action, child, ok, "" if ok else "cannibals eat"

    def valid(self, state):
        m, c, _ = state
        rm, rc = self.n - m, self.n - c
        return (m == 0 or m >= c) and (rm == 0 or rm >= rc)

    def is_goal(self, state):
        return state == (0, 0, 0)

    def label(self, state):
        m, c, b = state
        return f"{m}M {c}C {'B' if b else ' '}|~~|{' ' if b else 'B'} {self.n - m}M {self.n - c}C"

    def inline(self, state):
        m, c, b = state
        return f"({m},{c},{'L' if b else 'R'})"


if __name__ == "__main__":                      # build and print this problem's search tree
    sys.path.insert(0, ROOT)                      # make `search` importable
    from search.draw_trees import main
    sys.exit(main(["mc"] + sys.argv[1:]))
