"""The 8-puzzle as a model for the generic search (BFS, DFS, IDDFS) and the UI."""
import random
from math import factorial

from problems.eight_puzzle.eight_puzzle import EightPuzzle
from search.complexity import worst_case
from search.model import NOT_USED, Model, slider


class PuzzleModel(Model):
    key, title, kind = "puzzle", "8-Puzzle", "Path-finding problem · search tree"
    PARAMS = [slider("scramble", "Scramble moves from the goal", 1, 30, 8), slider("seed", "Random seed", 1, 20, 1)]
    STATE = "The arrangement of the 8 tiles and the blank on the 3×3 board."
    DATA_STRUCTURE = "tuple of 9 ints, read row by row; 0 = blank. Hashable, so it can go in the visited set."
    HARD = ["The blank only moves inside the board", "A tile only moves into the blank square"]
    SOFT = ["None: every legal board sequence that reaches the goal is a solution; using few moves is "
            "the objective, not a constraint."]
    OBJECTIVE_TEX = [r"\min_{\pi} \; g(\pi) = |\pi|",
                     r"\pi = (a_1, \ldots, a_k), \; \text{start} \to \text{goal}"]
    OBJECTIVE = "Every move costs 1, so the cost of a solution path π is its number of moves."
    EVALUATION_TEX = [r"\mathrm{eval}(n) = g(n) = \mathrm{depth}(n)"]
    EVALUATION = ("g(n) = moves already made: the cost paid so far, not an estimate of what is left (that "
                  "would be a heuristic h(n), which this project never computes). " + NOT_USED)
    EVAL_LABEL = "g(n) moves so far"
    ACTIONS = "Move the blank Up, Down, Left or Right (2–4 actions, cost 1 each)."
    INITIAL = "The goal board scrambled by random moves (slider)."
    GOAL = "1 2 3 / 4 5 6 / 7 8 _"
    graph_search = True
    STRATEGIES = [
        "Goals can be at any depth and every move costs 1.",
        "BFS expands boards in order of distance from the start, so its first goal is a shortest "
        "solution; its queue grows roughly like 3^depth.",
        "DFS goes as deep as it can; with the visited set it is complete (181,440 boards) but its "
        "solution is usually thousands of moves long — not optimal.",
        "IDDFS finds the same shortest solution as BFS with a stack of only b·d nodes, re-visiting the "
        "upper levels a few times — the best uninformed choice for the 8-puzzle.",
    ]

    def __init__(self, scramble=8, seed=1):
        rnd = random.Random(seed)
        state, prev = EightPuzzle.GOAL, None
        base = EightPuzzle(EightPuzzle.GOAL)
        for _ in range(scramble):
            options = [s for _, s, _, _ in base.successors(state) if s != prev]
            prev, state = state, rnd.choice(options)
        self.problem = EightPuzzle(state)
        self.initial = self.problem.initial

    def successors(self, state):
        return self.problem.successors(state)

    def is_goal(self, state):
        return self.problem.is_goal(state)

    @staticmethod
    def evaluate(state, depth=0):
        return depth                                           # g(n): path cost so far

    def complexity(self, d=None):
        return worst_case(4, d, None, factorial(9) // 2)

    @staticmethod
    def view(state):
        return {"tiles": list(state)}
