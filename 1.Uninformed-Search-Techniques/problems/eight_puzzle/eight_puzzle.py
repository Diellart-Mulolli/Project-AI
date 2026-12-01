"""The 8-puzzle as a search problem (details in eight_puzzle.md).

    python3 problems/eight_puzzle/eight_puzzle.py                    # search tree to depth 4, as ASCII
    python3 problems/eight_puzzle/eight_puzzle.py --depth 3 --repeated none
    python3 problems/eight_puzzle/eight_puzzle.py --export           # diagrams/eight_puzzle.mmd and .dot
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class EightPuzzle:
    """3x3 board, tiles 1..8 and the blank (0).

    State   : tuple of 9 numbers, read row by row
    Actions : move the blank Up, Down, Left, Right (if it stays on the board)
    Goal    : 1 2 3 / 4 5 6 / 7 8 _
    Cost    : 1 per move
    """
    name = "8-Puzzle"
    GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 0)
    MOVES = (("Up", -3), ("Down", 3), ("Left", -1), ("Right", 1))

    def __init__(self, start=(0, 2, 3, 1, 4, 6, 7, 5, 8)):
        self.initial = tuple(start)

    def successors(self, state):
        b = state.index(0)
        r, c = divmod(b, 3)
        for action, delta in self.MOVES:
            if (action == "Up" and r == 0) or (action == "Down" and r == 2) or \
               (action == "Left" and c == 0) or (action == "Right" and c == 2):
                continue                                   # not applicable
            t = b + delta
            s = list(state)
            s[b], s[t] = s[t], s[b]
            yield action, tuple(s), True, ""

    def is_goal(self, state):
        return state == self.GOAL

    @staticmethod
    def label(state):
        return "\n".join(" ".join(str(x) if x else "_" for x in state[r:r + 3]) for r in (0, 3, 6))

    @staticmethod
    def inline(state):
        return "/".join("".join(str(x) if x else "_" for x in state[r:r + 3]) for r in (0, 3, 6))


if __name__ == "__main__":                      # build and print this problem's search tree
    sys.path.insert(0, ROOT)                      # make `search` importable
    from search.draw_trees import main
    sys.exit(main(["puzzle"] + sys.argv[1:]))
