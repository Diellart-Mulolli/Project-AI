"""Rotating Workforce Scheduling as a search problem (details in rotating_workforce.md).

    python3 problems/rotating_workforce/rotating_workforce.py                      # solution-path tree
    python3 problems/rotating_workforce/rotating_workforce.py --tree full --depth 2 # full tree, 2 days
    python3 problems/rotating_workforce/rotating_workforce.py --export             # diagrams/*.mmd and .dot
"""
import os
import sys
from itertools import permutations

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class RotatingWorkforce:
    """Rotating Workforce Scheduling, small instance.

    n employees share one cyclic plan of n weeks: employee i works row i in the first
    week, row i+1 in the next week, ... so the plan is one sequence of 7n days.

    Shifts       : D (day), N (night), - (day off)
    Demand       : every day needs exactly `demand[s]` employees on shift s
    Constraints  : no N directly followed by D (11 h rest)
                   work blocks of length work_block[0]..work_block[1] days
                   days-off blocks of length off_block[0]..off_block[1] days
    State        : the first d columns (days) of the n x 7 plan
    Action       : fill the next day with one arrangement of the demanded shifts
    Goal         : 7 columns filled and every constraint holds on the cyclic plan
    """
    name = "Rotating Workforce Scheduling"

    def __init__(self, employees=3, demand=None, work_block=(2, 5), off_block=(1, 2), forbidden=(("N", "D"),)):
        self.n = employees
        self.demand = demand or {"D": 1, "N": 1}
        self.work_block = work_block
        self.off_block = off_block
        self.forbidden = set(forbidden)
        day = [s for s, k in self.demand.items() for _ in range(k)]
        day += ["-"] * (self.n - len(day))
        self.columns = sorted(set(permutations(day)))       # possible arrangements of one day
        self.initial = ()

    def successors(self, state):
        if len(state) == 7:
            return
        for col in self.columns:
            child = state + (col,)
            reason = self.violation(child)
            yield "".join(col), child, reason is None, reason or ""

    # ----- constraints
    def rows(self, state):
        return ["".join(col[i] for col in state) for i in range(self.n)]

    def violation(self, state):
        """Reason why the partial plan cannot be completed, or None."""
        complete = len(state) == 7
        seqs = ["".join(self.rows(state))] if complete else self.rows(state)
        for seq in seqs:
            text = seq + seq[0] if complete else seq       # cyclic plan wraps around
            for a, b in zip(text, text[1:]):
                if (a, b) in self.forbidden:
                    return f"{a}->{b} forbidden"
            for kind, length, closed, at_start in self.blocks(seq, complete):
                lo, hi = self.work_block if kind == "work" else self.off_block
                if length > hi:
                    return f"{kind} block > {hi}"
                if closed and not at_start and length < lo:
                    return f"{kind} block < {lo}"
        return None

    @staticmethod
    def blocks(seq, cyclic):
        """(kind, length, closed, touches_row_start) for every run of work / off days."""
        if cyclic:
            if len(set(c == "-" for c in seq)) == 1:
                return [("off" if seq[0] == "-" else "work", len(seq), True, False)]
            k = 0
            while (seq[k] == "-") == (seq[k - 1] == "-"):
                k += 1                                     # rotate so a block starts at 0
            seq = seq[k:] + seq[:k]
        runs, start = [], 0
        for i in range(1, len(seq) + 1):
            if i == len(seq) or (seq[i] == "-") != (seq[start] == "-"):
                kind = "off" if seq[start] == "-" else "work"
                runs.append((kind, i - start, cyclic or i < len(seq), not cyclic and start == 0))
                start = i
        return runs

    def is_goal(self, state):
        return len(state) == 7 and self.violation(state) is None

    # ----- printing
    def label(self, state):
        if not state:
            return "empty plan"
        head = f"{DAYS[0]}..{DAYS[len(state) - 1]}" if len(state) > 1 else DAYS[0]
        return head + "\n" + "\n".join(f"W{i + 1}: {' '.join(r)}" for i, r in enumerate(self.rows(state)))

    def inline(self, state):
        if not state:
            return "[]"
        return f"{DAYS[len(state) - 1]} [" + " | ".join(self.rows(state)) + "]"


if __name__ == "__main__":                      # build and print this problem's search tree
    sys.path.insert(0, ROOT)                      # make `search` importable
    from search.draw_trees import main
    sys.exit(main(["rws"] + sys.argv[1:]))
