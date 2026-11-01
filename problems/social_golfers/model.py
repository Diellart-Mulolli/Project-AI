"""Social Golfers as a model for the generic search (BFS, DFS, IDDFS) and the UI."""
from search.complexity import worst_case
from search.model import NOT_USED, Model, slider


class GolfersModel(Model):
    key, title, kind = "golfers", "Social Golfers", "Constraint problem · solver: DFS + backtracking"
    PARAMS = [slider("groups", "Groups g", 2, 8, 4), slider("size", "Golfers per group p", 2, 4, 3),
              slider("weeks", "Weeks w", 1, 10, 3)]
    STATE = ("A partial schedule: the golfers already seated, week by week, group by group, "
             "seat by seat, plus who has already met whom.")
    DATA_STRUCTURE = ("tuple (slots, met). slots = tuple of golfer ids in seat order "
                      "(slot i -> week i // n, group (i % n) // p, seat i % p). met = tuple of n ints used "
                      "as bitmasks: bit j of met[i] is 1 when golfers i and j already played together.")
    HARD = ["C1: every golfer plays exactly once per week (a week is a partition into g groups of p)",
            "C2: two golfers share a group at most once over all weeks (the met bit must be 0)"]
    SOFT = ["None: every schedule that respects C1 and C2 is equally good (a soft one would be e.g. "
            "\"golfers 0 and 1 would like to play together once\")."]
    OBJECTIVE_TEX = [r"\max\; w \;\; \text{s.t.} \;\; f(S) = 0",
                     r"f(S) = \sum_{i<j} \max(0,\, m_{ij} - 1)"]
    OBJECTIVE = ("m_ij = weeks in which golfers i and j share a group; f(S) counts repeated meetings. "
                 "w ≤ ⌊(n−1)/(p−1)⌋: each week a golfer meets p − 1 new golfers.")
    EVALUATION_TEX = [r"\mathrm{eval}(S) = \mathrm{free}(S) + 1000 \cdot f(S)"]
    EVALUATION = "free(S) = seats still empty; 1000 punishes a broken hard constraint. " + NOT_USED
    EVAL_LABEL = "free seats + 1000·repeats"
    ACTIONS = ("Seat a golfer in the next free seat (one level per seat). Golfer 0's groups are fixed and "
               "seats increase (symmetry); a closing group must leave every unplaced golfer a possible group.")
    INITIAL = "Only golfer 0's group of week 1 is seated."
    GOAL = "All n·w seats are filled (every node already respects C1 and C2)."
    STRATEGIES = [
        "Every goal lies at the same, maximal depth (one level per seat).",
        "DFS dives straight down and keeps one path plus its siblings: it finds schedules with a tiny stack.",
        "BFS must finish every level before going deeper; the levels grow exponentially, so its queue "
        "explodes long before the last level.",
        "IDDFS needs as many iterations as there are seats, and each one re-visits all the shallow levels: "
        "it runs into the same wall as BFS, only with DFS memory.",
        "Conclusion: DFS with backtracking is the right uninformed strategy here.",
    ]

    def __init__(self, groups=4, size=3, weeks=3):
        self.g, self.p = groups, size
        self.n = n = groups * size
        self.w = max(1, min(weeks, (n - 1) // (size - 1)))   # cannot exceed the upper bound
        self.full = (1 << n) - 1
        self.group0 = [(0,) + tuple((size - 1) * wk + i for i in range(1, size)) for wk in range(self.w)]
        met = [0] * n
        for grp in self.group0:
            for a in grp:
                for b in grp:
                    if a != b:
                        met[a] |= 1 << b
        self.initial = (self.group0[0], tuple(met))

    def successors(self, state):
        slots, met = state
        n, p, g = self.n, self.p, self.g
        pos = len(slots)
        if pos == n * self.w:
            return
        w, rem = divmod(pos, n)
        k, s = divmod(rem, p)
        used = 0
        for x in slots[w * n:]:
            used |= 1 << x
        group = slots[pos - s:pos]
        free = self.full & ~used
        if s == 0:
            cand = free & -free                                # lowest unplaced golfer
        else:
            cand = free & ~((1 << (group[-1] + 1)) - 1)        # increasing seats
            for m in group:
                cand &= ~met[m]                                # C2
        while cand:
            low = cand & -cand
            cand ^= low
            q = low.bit_length() - 1
            new_met = list(met)
            for m in group:
                new_met[m] |= low
                new_met[q] |= 1 << m
            new_slots = slots + (q,)
            ok, note = True, ""
            if s + 1 == p:                                     # forward check when a group closes
                rest = free & ~low
                r = rest
                while r:
                    lb = r & -r
                    r ^= lb
                    if bin(rest & ~new_met[lb.bit_length() - 1] & ~lb).count("1") < p - 1:
                        ok, note = False, "an unplaced golfer can no longer form a group"
                        break
                if ok and k == g - 1 and w + 1 < self.w:       # week done: seat next week's group 0
                    new_slots += self.group0[w + 1]
            yield f"W{w + 1} G{k + 1} seat {s + 1} = {q}", (new_slots, tuple(new_met)), ok, note

    def is_goal(self, state):
        return len(state[0]) == self.n * self.w

    def evaluate(self, state, depth=0):
        return self.n * self.w - len(state[0])                 # no node ever repeats a pair

    def complexity(self, d=None):
        depth = (self.n - self.p) * self.w                     # seats outside golfer 0's groups
        return worst_case(self.n - self.p, depth, depth)

    def view(self, state):
        slots = state[0]
        n, p = self.n, self.p
        weeks = []
        for w in range(self.w):
            part = slots[w * n:(w + 1) * n]
            weeks.append([list(part[k * p:(k + 1) * p]) for k in range(self.g)])
        return {"g": self.g, "p": p, "n": n, "w": self.w, "weeks": weeks, "filled": len(slots)}
