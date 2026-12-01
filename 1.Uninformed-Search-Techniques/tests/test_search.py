"""Checks for the search engine, the problem models and the UI server.  Run: python3 -m unittest discover tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                       # the project root: `problems`, `search` and `ui` are packages

from problems.eight_puzzle.eight_puzzle import EightPuzzle   # noqa: E402
from problems.latin_square import latin_square as ls         # noqa: E402
from problems.registry import MODELS, build                  # noqa: E402
from problems.social_golfers import social_golfers as sg     # noqa: E402
from problems.sudoku import sudoku as sd                     # noqa: E402
from search.engine import add_evaluations, search            # noqa: E402
from search.tree import bfs_solution                         # noqa: E402
from ui import app                                           # noqa: E402


def goal_state(model, strategy, budget=200_000):
    """Run the engine and return the goal state, found by following the actions from the root."""
    result = search(model, strategy, budget, record=0)
    if not result["goal"]:
        return None
    state = model.initial
    for action in result["goal"]["path"]:
        state = next(c for a, c, ok, _ in model.successors(state) if ok and a == action)
    return state


class UninformedTest(unittest.TestCase):
    """The searches must be blind: no heuristic, no evaluation, no score of a state."""

    def test_search_never_evaluates_a_state(self):
        for key, cls in MODELS.items():
            model = build(key, {})
            original = cls.evaluate

            def forbidden(*args, **kwargs):
                raise AssertionError("the search consulted an evaluation function")

            cls.evaluate = forbidden
            try:
                for strategy in ("bfs", "dfs", "ids"):
                    with self.subTest(problem=key, strategy=strategy):
                        search(model, strategy, 3000, record=50)
            finally:
                cls.evaluate = original

    def test_successor_order_is_fixed(self):
        """Children come in the order of the problem definition, never re-ordered by a score."""
        for key in MODELS:
            model = build(key, {})
            first = [a for a, _, _, _ in model.successors(model.initial)]
            again = [a for a, _, _, _ in model.successors(model.initial)]
            self.assertEqual(first, again)
        self.assertEqual([a for a, _, _, _ in build("sudoku", {}).successors(build("sudoku", {}).initial)],
                         [f"r1c3={d}" for d in "123456789"])
        self.assertEqual(build("mc", {}).problem.loads, [(0, 1), (0, 2), (1, 0), (1, 1), (2, 0)])

    def test_tree_data_is_consistent(self):
        """Every recorded node was announced as a child of an earlier recorded node."""
        for strategy in ("bfs", "dfs", "ids"):
            steps = search(build("rws", {}), strategy, 5000, record=400)["steps"][:400]   # without an extra goal
            announced = {}
            for st in steps:
                if st["parent"] is not None:
                    self.assertEqual(announced.get(st["id"]), st["parent"])
                for cid, _ in st["children"]:
                    announced[cid] = st["id"]


class EngineTest(unittest.TestCase):
    def test_iterative_deepening(self):
        for key in ("sudoku", "latin", "puzzle", "mc", "rws"):
            with self.subTest(problem=key):
                model = build(key, {})
                ids = search(model, "ids", 200_000, record=0)["stats"]
                bfs = search(model, "bfs", 200_000, record=0)["stats"]
                self.assertTrue(ids["found"])
                self.assertEqual(ids["solution_depth"], bfs["solution_depth"])     # ID is optimal like BFS
                self.assertEqual(sum(ids["per_iteration"]), ids["expanded"])
                self.assertEqual(ids["iterations"], ids["solution_depth"] + 1)
        latin = search(build("latin", {"n": 5}), "ids", 200_000, record=0)["stats"]
        self.assertEqual(latin["expanded"], 3507)                                 # same as the CLI IDDFS
        self.assertLessEqual(search(build("puzzle", {}), "ids", 200_000, record=0)["stats"]["max_frontier"],
                             4 * 8)                                               # memory O(b·d)

    def test_dfs_solves_every_default_instance(self):
        for key in MODELS:
            with self.subTest(problem=key):
                model = build(key, {})
                state = goal_state(model, "dfs")
                self.assertIsNotNone(state)
                self.assertTrue(model.is_goal(state))

    def test_goals_are_valid_solutions(self):
        golfers = build("golfers", {})
        slots = goal_state(golfers, "dfs")[0]
        n, p = golfers.n, golfers.p
        weeks = [[list(slots[w * n + k * p:w * n + (k + 1) * p]) for k in range(golfers.g)] for w in range(golfers.w)]
        self.assertTrue(sg.is_valid(weeks, golfers.g, p))

        sudoku = build("sudoku", {"level": 2, "puzzle": 2})
        self.assertEqual(sd.objective(goal_state(sudoku, "bfs")), 0)

        latin = build("latin", {"n": 6})
        grid = goal_state(latin, "dfs")
        self.assertTrue(ls.is_latin([list(grid[r * 6:(r + 1) * 6]) for r in range(6)]))

    def test_bfs_is_optimal_on_the_8_puzzle(self):
        model = build("puzzle", {"scramble": 12, "seed": 3})
        bfs = search(model, "bfs", 200_000, record=0)
        dfs = search(model, "dfs", 200_000, record=0)
        shortest = len(bfs_solution(EightPuzzle(model.initial))) - 1
        self.assertEqual(bfs["stats"]["solution_depth"], shortest)
        self.assertGreaterEqual(dfs["stats"]["solution_depth"], shortest)

    def test_infeasible_instances_are_exhausted(self):
        for key, params in (("mc", {"n": 4, "boat": 2}), ("rws", {"employees": 2})):
            for strategy in ("bfs", "dfs", "ids"):
                with self.subTest(problem=key, strategy=strategy):
                    stats = search(build(key, params), strategy, 10_000, record=0)["stats"]
                    self.assertFalse(stats["found"])
                    self.assertTrue(stats["exhausted"])

    def test_dfs_frontier_stays_small(self):
        stats = {s: search(build("rws", {}), s, 200_000, record=0)["stats"] for s in ("bfs", "dfs")}
        self.assertLess(stats["dfs"]["max_frontier"], stats["bfs"]["max_frontier"])

    def test_budget_and_recording(self):
        result = search(build("golfers", {"groups": 8, "size": 4, "weeks": 4}), "bfs", 500, record=20)
        self.assertEqual(result["stats"]["expanded"], 500)
        self.assertEqual(len(result["steps"]), 20)
        self.assertFalse(result["stats"]["found"])
        self.assertIsNone(result["solution"])                                     # nothing to play back

    def test_solution_path_plays_from_the_initial_state(self):
        """The solution sent for playing back runs from the initial state to the goal, one move a step."""
        for key in MODELS:
            model = build(key, {})
            for strategy in ("bfs", "dfs", "ids"):
                result = add_evaluations(model, search(model, strategy, 50_000, record=50))
                if not result["goal"]:
                    continue
                with self.subTest(problem=key, strategy=strategy):
                    solution = result["solution"]
                    self.assertEqual(len(solution), result["goal"]["depth"] + 1)
                    self.assertEqual(solution[0]["view"], model.view(model.initial))
                    self.assertIsNone(solution[0]["action"])
                    self.assertEqual([s["action"] for s in solution[1:]], result["goal"]["path"])
                    self.assertEqual(solution[-1]["view"], result["goal"]["view"])
                    self.assertTrue(all("eval" in s for s in solution))
                    self.assertNotIn("_solution_states", result)


class TheoryTest(unittest.TestCase):
    def test_worst_case_formulas(self):
        from search.complexity import iterative, levels, worst_case
        self.assertEqual(levels(6, 7), 335_923)                                   # (6^8 - 1) / 5
        self.assertEqual(iterative(6, 7), 403_106)
        self.assertEqual(levels(3, 4), 1 + 3 + 9 + 27 + 81)
        self.assertEqual(iterative(2, 2), 3 * 1 + 2 * 2 + 1 * 4)
        rows = worst_case(5, 11, None, 32)["rows"]
        self.assertEqual(rows[0]["time"], "61,035,156")
        self.assertIn("32", rows[1]["time"])

    def test_search_space_sizes(self):
        from search import search_space as ss
        self.assertEqual(dict(ss.sat(100))["every true/false assignment: 2^n"], 2 ** 100)
        self.assertEqual([v for _, v in ss.tsp(10)], [3_628_800, 181_440])
        self.assertEqual([v for _, v in ss.queens(8)], [4_426_165_368, 16_777_216, 40_320])
        self.assertEqual([v for _, v in ss.coloring(4, 2)], [16, 1 + 7])                # S(4,1) + S(4,2)
        self.assertEqual([v for _, v in ss.sudoku(64)], [9 ** 81, 9 ** 64])
        self.assertEqual(ss.duration(10 ** 9 * 30), "30 s")

    def test_evaluation_is_zero_at_the_goal(self):
        for key in ("sudoku", "latin", "golfers"):
            with self.subTest(problem=key):
                model = build(key, {})
                self.assertEqual(model.evaluate(goal_state(model, "dfs")), 0)
                self.assertGreater(model.evaluate(model.initial), 0)

    def test_path_problems_show_cost_so_far(self):
        for key in ("puzzle", "mc"):
            result = add_evaluations(build(key, {}), search(build(key, {}), "bfs", 200_000, record=30))
            self.assertTrue(all(st["eval"] == st["depth"] for st in result["steps"]))          # g(n), no h(n)
            self.assertEqual(result["goal"]["eval"], result["goal"]["depth"])

    def test_soft_constraints_are_not_optimised(self):
        model = build("rws", {})
        goal = goal_state(model, "dfs")
        self.assertTrue(model.is_goal(goal))
        self.assertEqual(model.evaluate(goal), 7)                                 # feasible, not the best (1)


class ApiTest(unittest.TestCase):
    def test_run_returns_both_strategies(self):
        answer = app.run({"problem": "mc", "budget": "1000"})
        self.assertEqual(answer["bfs"]["goal"]["depth"], 11)
        self.assertEqual(answer["ids"]["goal"]["depth"], 11)
        self.assertEqual(answer["complexity"]["d"], 11)
        self.assertTrue(answer["dfs"]["stats"]["found"])
        self.assertEqual(answer["bfs"]["steps"][0]["view"], {"n": 3, "m": 3, "c": 3, "boat_left": True, "boat": 2})

    def test_every_model_describes_itself(self):
        for cls in MODELS.values():
            d = cls.describe()
            for field in ("state", "data_structure", "hard", "soft", "objective", "evaluation", "actions",
                          "initial", "goal", "strategies"):
                self.assertTrue(d[field], f"{cls.key} misses {field}")

    def test_answers_are_cached_and_gzipped(self):
        import gzip
        import json
        query = {"problem": "rws", "budget": "1000"}
        first = app.run_cached(query)
        self.assertIs(app.run_cached(dict(query)), first)                    # second call from memory
        answer = json.loads(gzip.decompress(first))
        self.assertEqual(answer["dfs"]["steps"][0]["type"], "tuple[0]")

    def test_unknown_problem(self):
        with self.assertRaises(ValueError):
            app.run({"problem": "chess"})


if __name__ == "__main__":
    unittest.main()
