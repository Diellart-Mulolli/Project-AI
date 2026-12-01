"""Rotating Workforce Scheduling as a model for the generic search (BFS, DFS, IDDFS) and the UI."""
from problems.rotating_workforce.rotating_workforce import RotatingWorkforce
from search.complexity import worst_case
from search.model import NOT_USED, Model, slider


class WorkforceModel(Model):
    key, title, kind = "rws", "Rotating Workforce", "Scheduling problem · search tree"
    PARAMS = [slider("employees", "Employees (= weeks in the cycle)", 2, 5, 3),
              slider("max_work", "Longest work block (days)", 3, 7, 5)]
    STATE = "The first d days (columns) of the n-week cyclic plan; row i = what an employee does in week i."
    DATA_STRUCTURE = ("tuple of columns; each column is a tuple of n shift letters 'D', 'N', '-'. "
                      "Day d of week i is state[d][i].")
    HARD = ["Every day: exactly 1 day shift (D) and 1 night shift (N); the others are off (-)",
            "No N directly followed by D", "Work blocks of 2..max days", "Days-off blocks of 1..2 days",
            "The plan is cyclic: week n continues into week 1"]
    SOFT = ["S1: days off should come in pairs (penalty 1 for every single day off)",
            "S2: work blocks should be at least 3 days (penalty 1 for every 2-day block)",
            "S3: whole weekends off (penalty 1 for every week with only Saturday or only Sunday off)"]
    OBJECTIVE_TEX = [r"\min_{x} \; P(x) \;\; \text{s.t.} \;\; H(x) = 0",
                     r"P(x) = S_1(x) + S_2(x) + S_3(x)"]
    OBJECTIVE = ("H(x) = broken hard constraints of plan x. Soft penalty: S1 = single days off, S2 = 2-day "
                 "work blocks, S3 = weeks with only Saturday or only Sunday off.")
    EVALUATION_TEX = [r"\mathrm{eval}(x) = 1000 \cdot H(x) + P(x)"]
    EVALUATION = ("The searches only prune hard violations and stop at the first feasible plan: on the default "
                  "instance there are 885 feasible plans, the best has P = 1, but BFS, DFS and IDDFS all return "
                  "one with P = 7. " + NOT_USED)
    EVAL_LABEL = "soft penalty"
    ACTIONS = "Fill the next day with one arrangement of {D, N, -…} over the n rows (n!/(n−2)! actions)."
    INITIAL = "Empty plan (no day filled)."
    GOAL = "7 days filled and all hard constraints hold on the cyclic plan."
    STRATEGIES = [
        "The tree has exactly 7 levels (one per day), so all goals are at depth 7.",
        "BFS keeps every consistent partial plan of a level: up to 6^d plans for 3 employees.",
        "DFS fills Monday, Tuesday, … and backtracks when a constraint fails; it reaches a plan after a "
        "handful of expansions.",
        "IDDFS visits the levels again in 8 iterations; with b = 6 that costs only about 20 % more than "
        "one full pass — the reason IDDFS is affordable when the tree is wide.",
        "With 2 employees nobody is ever off, the work-block limit cannot hold, and every strategy "
        "exhausts the tree: the instance is infeasible.",
    ]

    def __init__(self, employees=3, max_work=5):
        self.problem = RotatingWorkforce(employees, work_block=(2, max_work))
        self.initial = self.problem.initial

    def successors(self, state):
        return self.problem.successors(state)

    def is_goal(self, state):
        return self.problem.is_goal(state)

    def evaluate(self, state, depth=0):
        """Soft penalty of the days filled so far (on the whole cyclic plan once it is complete)."""
        if not state:
            return 0
        rows = self.problem.rows(state)
        complete = len(state) == 7
        penalty = 0
        for seq in (["".join(rows)] if complete else rows):
            for kind, length, closed, at_start in self.problem.blocks(seq, complete):
                if closed and not at_start:
                    penalty += (kind == "off" and length == 1) + (kind == "work" and length == 2)
        if complete:
            penalty += sum((r[5] == "-") != (r[6] == "-") for r in rows)
        return penalty

    def complexity(self, d=None):
        return worst_case(len(self.problem.columns), 7, 7)

    def view(self, state):
        return {"rows": self.problem.rows(state) if state else [""] * self.problem.n, "n": self.problem.n}
