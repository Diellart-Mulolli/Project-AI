"""Sudoku as a model for the generic search (BFS, DFS, IDDFS) and the UI."""
from problems.sudoku.puzzles import PUZZLES
from problems.sudoku.sudoku import UNITS, candidates
from search.complexity import worst_case
from search.model import NOT_USED, Model, duplicates, slider


class SudokuModel(Model):
    key, title, kind = "sudoku", "Sudoku", "Constraint problem · solver: BFS + backtracking"
    PARAMS = [slider("level", "Level (1 easy · 2 medium · 3 hard)", 1, 3, 1), slider("puzzle", "Puzzle", 1, 2, 1)]
    STATE = "The 9×9 grid with some cells filled: the clues plus the digits written so far."
    DATA_STRUCTURE = ("str of 81 characters, read row by row; '0' = empty cell. Immutable and hashable; "
                      "a child is the string with one '0' replaced by a digit.")
    HARD = ["All-different in every row", "All-different in every column",
            "All-different in every 3×3 box", "The given clues never change"]
    SOFT = ["None: a Sudoku has only hard constraints — a grid is either valid or not."]
    OBJECTIVE_TEX = [r"f(G) = \sum_{u \in U} (9 - |D_u|)",
                     r"f(G) = 0 \;\Leftrightarrow\; G \text{ is solved}"]
    OBJECTIVE = "U = the 27 units (9 rows, 9 columns, 9 boxes); D_u = the set of different digits in unit u."
    EVALUATION_TEX = [r"\mathrm{eval}(G) = E(G) + \sum_{u \in U} (F_u - |D_u|)"]
    EVALUATION = ("E(G) = empty cells, F_u = filled cells of unit u: empty cells plus repeated digits, "
                  "0 only for the solution. " + NOT_USED)
    EVAL_LABEL = "empty cells + conflicts"
    ACTIONS = "Write a digit 1–9 in the first empty cell (row-major order); a digit that already appears " \
              "in the cell's row, column or box is pruned."
    INITIAL = "The puzzle (only the clues)."
    GOAL = "No '0' left; since every node is consistent, a full grid is a solution."
    STRATEGIES = [
        "All solutions are at depth e = number of empty cells, the last level of the tree.",
        "BFS stores whole levels: on the hard puzzles a level holds ~350,000 grids, but it sees every "
        "solution and so proves the puzzle has exactly one.",
        "DFS follows one branch to the bottom and backtracks on a dead end; its stack stays below 9·e grids.",
        "IDDFS repeats levels 0 … L for L = 0 … e: it has DFS memory, but because the goal is at the very "
        "bottom it pays for all the earlier iterations.",
        "All three are complete here (finite depth, no cycles); DFS is the cheapest.",
    ]

    def __init__(self, level=1, puzzle=1):
        name = ("easy", "medium", "hard")[max(1, min(level, 3)) - 1]
        puzzles = PUZZLES[name]
        self.initial = puzzles[max(1, min(puzzle, len(puzzles))) - 1]
        self.givens = self.initial

    def successors(self, grid):
        i = grid.find("0")
        if i < 0:
            return
        legal = set(candidates(grid, i))
        r, c = divmod(i, 9)
        for d in "123456789":
            ok = d in legal
            yield f"r{r + 1}c{c + 1}={d}", grid[:i] + d + grid[i + 1:], ok, "" if ok else "digit already in unit"

    @staticmethod
    def is_goal(grid):
        return "0" not in grid

    @staticmethod
    def evaluate(grid, depth=0):
        return grid.count("0") + duplicates([[grid[i] if grid[i] != "0" else None for i in u] for u in UNITS])

    def complexity(self, d=None):
        e = self.initial.count("0")
        return worst_case(9, e, e)

    def view(self, grid):
        return {"grid": grid, "givens": self.givens}
