"""The Latin square as a model for the generic search (BFS, DFS, IDDFS) and the UI."""
from search.complexity import worst_case
from search.model import NOT_USED, Model, duplicates, slider


class LatinModel(Model):
    key, title, kind = "latin", "Latin Square", "Constraint problem · solver: IDDFS + backtracking"
    PARAMS = [slider("n", "Size n", 2, 8, 5)]
    STATE = "An n×n grid partly filled, cells filled in row-major order."
    DATA_STRUCTURE = ("tuple of n·n ints, read row by row; 0 = empty. Cell (r, c) is index r·n + c. "
                      "Row 1 and column 1 start as 1..n (reduced form, symmetry breaking).")
    HARD = ["Every value 1..n at most once in each row", "Every value 1..n at most once in each column"]
    SOFT = ["None: any Latin square is a correct answer.",
            "Example of a soft constraint: \"prefer the cyclic square (each row shifted by one)\" or \"no value "
            "on the main diagonal twice\" — wishes that could be traded off against each other."]
    OBJECTIVE_TEX = [r"f(X) = \sum_{r=1}^{n} (n - |R_r|) \\ + \sum_{c=1}^{n} (n - |C_c|)",
                     r"f(X) = 0 \;\Leftrightarrow\; X \text{ is a Latin square}"]
    OBJECTIVE = ("R_r = the set of values in row r, C_c = the set of values in column c; each term counts "
                 "the values missing from a row or a column.")
    EVALUATION_TEX = [r"\mathrm{eval}(X) = E(X) + \mathrm{conflicts}(X)"]
    EVALUATION = ("E(X) = empty cells, conflicts(X) = repeated values in rows and columns: 0 only for a "
                  "Latin square. " + NOT_USED)
    EVAL_LABEL = "empty cells + conflicts"
    ACTIONS = ("Write a value 1..n in the first empty cell; values that break a constraint are pruned. "
               "Forward check: the empty cells left in the row must still have a legal value.")
    INITIAL = "Reduced form: first row = 1..n, first column = 1..n."
    GOAL = "No 0 left → every row and column holds 1..n exactly once."
    STRATEGIES = [
        "Like Sudoku, every goal is at the maximal depth (n−1)².",
        "BFS explores all partial squares level by level, so its queue grows with the number of partial "
        "Latin rectangles.",
        "DFS (backtracking) reaches the bottom immediately and needs only a few backtracks.",
        "IDDFS — the method of its solver — has DFS memory and BFS completeness, but it repeats every "
        "shallow level once per iteration: for n = 5 it needs 17 iterations.",
    ]

    def __init__(self, n=5):
        self.n = n
        grid = [0] * (n * n)
        for c in range(n):
            grid[c] = c + 1
        for r in range(n):
            grid[r * n] = r + 1
        self.initial = tuple(grid)

    def successors(self, grid):
        n = self.n
        if 0 not in grid:
            return
        i = grid.index(0)
        r, c = divmod(i, n)
        row = set(grid[r * n:(r + 1) * n])
        col = {grid[k * n + c] for k in range(n)}
        for v in range(1, n + 1):
            if v in row or v in col:
                yield f"({r + 1},{c + 1})={v}", None, False, "value already in row/column"
                continue
            child = grid[:i] + (v,) + grid[i + 1:]
            ok = self._row_ok(child, r, c)
            yield f"({r + 1},{c + 1})={v}", child, ok, "" if ok else "row can no longer be completed"

    def _row_ok(self, grid, r, c):
        n = self.n
        missing = set(range(1, n + 1)) - set(grid[r * n:(r + 1) * n])
        fits = set()
        for cc in range(c + 1, n):
            col = {grid[k * n + cc] for k in range(n)}
            free = missing - col
            if not free:
                return False
            fits |= free
        return fits == missing

    @staticmethod
    def is_goal(grid):
        return 0 not in grid

    def evaluate(self, grid, depth=0):
        n = self.n
        rows = [grid[r * n:(r + 1) * n] for r in range(n)]
        cols = [grid[c::n] for c in range(n)]
        return grid.count(0) + duplicates(rows + cols)

    def complexity(self, d=None):
        depth = (self.n - 1) ** 2
        return worst_case(self.n, depth, depth)

    def view(self, grid):
        return {"n": self.n, "grid": list(grid)}
