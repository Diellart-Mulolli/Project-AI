"""Draw the search trees of the path problems: the 8-puzzle, Missionaries and Cannibals and
Rotating Workforce Scheduling (problems/<name>/). The trees are built by search/tree.py.

Two kinds of tree are built:
  full : every node expanded breadth first down to --depth (repeated states are
         drawn but not expanded again)
  path : only the nodes on the solution path are expanded, with all their children
         (shows the branching and the pruned branches at every level)

Usage (each problem file also draws its own tree, e.g. python3 problems/eight_puzzle/eight_puzzle.py)
  python3 search/draw_trees.py                     # all three problems, ASCII trees
  python3 search/draw_trees.py puzzle --depth 3
  python3 search/draw_trees.py mc --repeated path  # cycle check only, instead of graph search
  python3 search/draw_trees.py rws --tree full --depth 2
  python3 search/draw_trees.py all --export        # problems/<name>/diagrams/<name>.mmd and .dot
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                          # run as a script: make `problems` and `search` importable

from problems.eight_puzzle.eight_puzzle import EightPuzzle                          # noqa: E402
from problems.missionaries_cannibals.missionaries_cannibals import MissionariesCannibals  # noqa: E402
from problems.rotating_workforce.rotating_workforce import RotatingWorkforce        # noqa: E402
from search.tree import (bfs_solution, build_path_tree, build_tree, mark_solution, stats,  # noqa: E402
                         to_ascii, to_dot, to_mermaid)

# key: (problem class, default tree, default depth, problem folder = name of the exported drawings)
PROBLEMS = {
    "puzzle": (EightPuzzle, "full", 4, "eight_puzzle"),
    "mc": (MissionariesCannibals, "full", 11, "missionaries_cannibals"),
    "rws": (RotatingWorkforce, "path", 7, "rotating_workforce"),
}


def build(key, tree=None, depth=None, repeated="graph"):
    cls, default_tree, default_depth, _ = PROBLEMS[key]
    problem = cls()
    solution = bfs_solution(problem)
    tree = tree or default_tree
    if tree == "path":
        root = build_path_tree(problem, solution)
    else:
        root = build_tree(problem, depth if depth is not None else default_depth, repeated)
        if solution:
            mark_solution(root, problem, solution)
    return problem, solution, root


def main(argv=None):
    ap = argparse.ArgumentParser(description="Construct search trees")
    ap.add_argument("problem", nargs="?", choices=["puzzle", "mc", "rws", "all"], default="all")
    ap.add_argument("--tree", choices=["full", "path"], help="full tree or solution-path tree")
    ap.add_argument("--depth", type=int, help="depth of the full tree")
    ap.add_argument("--repeated", choices=["graph", "path", "none"], default="graph",
                    help="repeated states: graph search, cycle check on the path, or none")
    ap.add_argument("--export", action="store_true", help="write Mermaid and DOT files to problems/<name>/diagrams/")
    args = ap.parse_args(argv)

    for key in (["puzzle", "mc", "rws"] if args.problem == "all" else [args.problem]):
        problem, solution, root = build(key, args.tree, args.depth, args.repeated)
        info = stats(root)
        print(f"===== {problem.name} =====")
        print(f"start: {problem.inline(problem.initial)}")
        if solution:
            print(f"BFS solution ({len(solution) - 1} steps): "
                  + " ".join(str(a) for a, _ in solution[1:]))
        print("tree: " + ", ".join(f"{k}={v}" for k, v in info.items()))
        print("(* = on the solution path)\n")
        print(to_ascii(root, problem) + "\n")
        if args.export:
            out_dir = os.path.join(ROOT, "problems", PROBLEMS[key][3], "diagrams")
            os.makedirs(out_dir, exist_ok=True)
            for ext, render in (("mmd", to_mermaid), ("dot", to_dot)):
                path = os.path.join(out_dir, f"{PROBLEMS[key][3]}.{ext}")
                with open(path, "w") as f:
                    f.write(render(root, problem) + "\n")
                print(f"wrote {path}")
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
