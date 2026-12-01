"""Base class of the problem models used by the generic search (search/engine.py) and the UI.

Each problem has a model (problems/<name>/model.py) that says, in code and in words:
  STATE             what one state is
  DATA_STRUCTURE    which Python data structure holds it
  HARD / SOFT       hard constraints (must hold) and soft constraints (should hold, else penalty)
  OBJECTIVE         what makes a solution good (the quantity to optimise)
  EVALUATION        the evaluation function of a state (evaluate(); shown after the search, never
                    used by it: there is no heuristic anywhere in this project)
  ACTIONS           how one state becomes the next (successor function)
  INITIAL / GOAL    the initial state and the goal test
  STRATEGIES        how BFS, DFS and IDDFS behave on this problem
and implements initial, successors(), is_goal(), view(), evaluate(), complexity().
"""

NOT_USED = "Display only: BFS, DFS and IDDFS never use it (they are uninformed)."


def slider(name, label, lo, hi, value, step=1):
    """A numeric parameter of the instance (drawn as a slider, or as radio buttons for 2-3 values)."""
    return {"name": name, "label": label, "min": lo, "max": hi, "value": value, "step": step}


def duplicates(values_per_unit):
    """Number of repeated entries over all units (0 = no conflict)."""
    total = 0
    for unit in values_per_unit:
        filled = [v for v in unit if v]
        total += len(filled) - len(set(filled))
    return total


class Model:
    key = title = kind = ""
    PARAMS = []
    STATE = DATA_STRUCTURE = ACTIONS = INITIAL = GOAL = OBJECTIVE = EVALUATION = EVAL_LABEL = ""
    OBJECTIVE_TEX = []                     # formulas in TeX, drawn as MathML by ui/static/math.js
    EVALUATION_TEX = []
    HARD = []
    SOFT = []
    STRATEGIES = []
    graph_search = False

    @classmethod
    def describe(cls):
        return {"key": cls.key, "title": cls.title, "kind": cls.kind, "params": cls.PARAMS,
                "state": cls.STATE, "data_structure": cls.DATA_STRUCTURE, "hard": cls.HARD, "soft": cls.SOFT,
                "objective": cls.OBJECTIVE, "evaluation": cls.EVALUATION, "eval_label": cls.EVAL_LABEL,
                "objective_tex": cls.OBJECTIVE_TEX, "evaluation_tex": cls.EVALUATION_TEX,
                "actions": cls.ACTIONS, "initial": cls.INITIAL, "goal": cls.GOAL,
                "strategies": cls.STRATEGIES, "graph_search": cls.graph_search}
