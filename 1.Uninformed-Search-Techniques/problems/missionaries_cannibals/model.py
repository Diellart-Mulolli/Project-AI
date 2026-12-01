"""Missionaries and Cannibals as a model for the generic search (BFS, DFS, IDDFS) and the UI."""
from problems.missionaries_cannibals.missionaries_cannibals import MissionariesCannibals
from search.complexity import worst_case
from search.model import NOT_USED, Model, slider


class RiverModel(Model):
    key, title, kind = "mc", "Missionaries & Cannibals", "Path-finding problem · search tree"
    PARAMS = [slider("n", "Missionaries = cannibals", 2, 5, 3), slider("boat", "Boat capacity", 2, 3, 2)]
    STATE = "How many missionaries and cannibals are on the left bank, and on which bank the boat is."
    DATA_STRUCTURE = "tuple (M, C, B) of 3 ints: M, C on the left bank, B = 1 boat on the left / 0 on the right."
    HARD = ["On neither bank may cannibals outnumber missionaries (if missionaries are there)",
            "The boat carries 1..capacity people and needs someone to row"]
    SOFT = ["None in the puzzle. A soft version could be \"missionaries should not row alone\" — "
            "allowed, but with a penalty."]
    OBJECTIVE_TEX = [r"\min_{\pi} \; g(\pi) = |\pi|",
                     r"(M = 0 \lor M \ge C) \\ \land \; (M' = 0 \lor M' \ge C')"]
    OBJECTIVE = ("Every crossing costs 1. Every state on the path must be safe (second formula, the hard "
                 "constraint): M, C on the left bank, M' = n − M, C' = n − C on the right bank.")
    EVALUATION_TEX = [r"\mathrm{eval}(n) = g(n)"]
    EVALUATION = "g(n) = crossings already made: the cost paid so far, no estimate of what is left. " + NOT_USED
    EVAL_LABEL = "g(n) crossings so far"
    ACTIONS = "Ship (m, c) people across, 1 ≤ m + c ≤ capacity, from the bank where the boat is."
    INITIAL = "(n, n, 1): everyone and the boat on the left bank."
    GOAL = "(0, 0, 0): everyone on the right bank."
    graph_search = True
    STRATEGIES = [
        "The state space is tiny (≤ 2·(n+1)² states), so all three finish instantly.",
        "BFS and IDDFS return the minimum number of crossings (11 for n = 3, boat 2).",
        "DFS returns the first solution it runs into, which may contain detours.",
        "With n = 4 and a boat for 2 there is no solution: every strategy exhausts the space and proves it.",
    ]

    def __init__(self, n=3, boat=2):
        self.problem = MissionariesCannibals(n, boat)
        self.n, self.boat = n, boat
        self.initial = self.problem.initial

    def successors(self, state):
        return self.problem.successors(state)

    def is_goal(self, state):
        return self.problem.is_goal(state)

    @staticmethod
    def evaluate(state, depth=0):
        return depth                                           # g(n): path cost so far

    def complexity(self, d=None):
        return worst_case(len(self.problem.loads), d, None, 2 * (self.n + 1) ** 2)

    def view(self, state):
        m, c, b = state
        return {"n": self.n, "m": m, "c": c, "boat_left": bool(b), "boat": self.boat}
