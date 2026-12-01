"""Worst-case time (visited nodes) and memory of BFS, DFS and IDDFS on a uniform search tree.

b = branching factor (most children a node can have), d = depth of the shallowest goal,
m = maximum depth of the tree. Counting the root, depth k holds b^k nodes, so in the worst
case (the goal is the last node of its level):

    BFS  visits 1 + b + b^2 + ... + b^d             = (b^(d+1) - 1) / (b - 1)   memory O(b^d)
    DFS  visits 1 + b + b^2 + ... + b^m             = (b^(m+1) - 1) / (b - 1)   memory O(b*m)
    IDDFS visits (d+1)*1 + d*b + (d-1)*b^2 + ... + 1*b^d                        memory O(b*d)

    python3 search/complexity.py     # table for the default instance of every problem
"""
import math
import os
import sys


def levels(b, d):
    """1 + b + ... + b^d"""
    return sum(b ** i for i in range(d + 1))


def iterative(b, d):
    """(d+1)*1 + d*b + ... + 1*b^d: level i is visited by the iterations i, i+1, ..., d."""
    return sum((d + 1 - i) * b ** i for i in range(d + 1))


SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def big(x):
    """Exact below 10^9, otherwise a·10^k with a superscript exponent (short enough for the UI)."""
    if x is None:
        return "—"
    if x < 10 ** 9:
        return f"{x:,}"
    e = int(math.log10(x))
    mantissa = f"{x / 10 ** e:.1f}·" if e < 300 else ""
    return f"≈ {mantissa}10{str(e).translate(SUPERSCRIPT)}"


def worst_case(b, d, m, states=None):
    """Rows for BFS, DFS and IDDFS. d = None: no goal known; m = None: unbounded tree."""
    rows = []
    rows.append({
        "strategy": "BFS",
        "time_formula": "1 + b + … + b^d", "time": big(levels(b, d)) if d is not None else "—",
        "space_formula": "b^d", "space": big(b ** d) if d is not None else "—",
    })
    if m is not None:
        dfs_time, dfs_space = big(levels(b, m)), big(b * m)
        dfs_time_f, dfs_space_f = "1 + b + … + b^m", "b·m"
    else:
        dfs_time = f"∞ · ≤ {states:,}" if states else "∞"         # infinite tree; finite with a visited set
        dfs_time_f, dfs_space_f, dfs_space = "unbounded, m = ∞", "b·m", "—"
    rows.append({"strategy": "DFS", "time_formula": dfs_time_f, "time": dfs_time,
                 "space_formula": dfs_space_f, "space": dfs_space})
    rows.append({
        "strategy": "IDDFS",
        "time_formula": "(d+1) + d·b + … + 1·b^d", "time": big(iterative(b, d)) if d is not None else "—",
        "space_formula": "b·d", "space": big(b * d) if d is not None else "—",
    })
    return {"b": b, "d": d, "m": m, "states": states, "rows": rows}


def main():
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # project root
    from problems.registry import MODELS
    from search.engine import search

    for key, cls in MODELS.items():
        model = cls()
        bfs = search(model, "bfs", 200_000, record=0)["stats"]
        dfs = search(model, "dfs", 200_000, record=0)["stats"]
        ids = search(model, "ids", 200_000, record=0)["stats"]
        d = bfs["solution_depth"] or ids["solution_depth"]
        info = model.complexity(d)
        print(f"== {cls.title} (default instance): b = {info['b']}, d = {info['d']}, "
              f"m = {info['m'] if info['m'] is not None else '∞'}"
              + (f", states = {info['states']:,}" if info["states"] else ""))
        for row, run in zip(info["rows"], (bfs, dfs, ids)):
            seen = f"{run['expanded']:,}" + ("" if run["found"] or run["exhausted"] else " (budget)")
            print(f"   {row['strategy']:5s} worst visited {row['time_formula']:26s} = {row['time']:>22s}"
                  f"   memory {row['space_formula']:4s} = {row['space']:>14s}   this run: {seen}")
        print()


if __name__ == "__main__":
    main()
