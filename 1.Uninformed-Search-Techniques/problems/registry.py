"""Every problem model by key: used by the UI (ui/app.py) and by search/complexity.py."""
from problems.eight_puzzle.model import PuzzleModel
from problems.latin_square.model import LatinModel
from problems.missionaries_cannibals.model import RiverModel
from problems.rotating_workforce.model import WorkforceModel
from problems.social_golfers.model import GolfersModel
from problems.sudoku.model import SudokuModel

MODELS = {m.key: m for m in (GolfersModel, SudokuModel, LatinModel, PuzzleModel, RiverModel, WorkforceModel)}


def build(key, params):
    """An instance of the model `key`, with the parameters given (strings are fine) or their defaults."""
    cls = MODELS[key]
    kwargs = {p["name"]: int(params.get(p["name"], p["value"])) for p in cls.PARAMS}
    return cls(**kwargs)
