"""The evaluation function: a number for a position in which the game is not over.

    Eval(s) = material + piece position + king safety + positional advantage

Each element is (White's value - Black's value) in centipawns (100 = one pawn): positive is good
for White (MAX), negative for Black (MIN). Mate and stalemate are scored by the search, not here.

    material     pawn 100, knight 320, bishop 330, rook 500, queen 900
    placement    piece-square tables: a bonus for the square each piece stands on
    king_safety  pawns missing in front of the king, and squares next to the king the enemy attacks;
                 the penalty shrinks with the enemy's pieces, so without them the king is safe
    positional   mobility, passed pawns, doubled and isolated pawns
"""
from collections import namedtuple

from game.board import BISHOP_RAYS, EMPTY, KING, KNIGHT, PAWN_ATTACKS, QUEEN_RAYS, ROOK_RAYS

ELEMENTS = ("material", "placement", "king_safety", "positional")
Evaluation = namedtuple("Evaluation", ELEMENTS)

VALUE = {"p": 100, "n": 320, "b": 330, "r": 500, "q": 900, "k": 0}
MOBILITY = {"n": 4, "b": 4, "r": 2, "q": 1}             # per square the piece can move to
PASSED = (0, 5, 10, 20, 35, 60, 100, 0)                 # by the pawn's rank, seen from its own side
DOUBLED, ISOLATED = 15, 12
SHIELD, RING_ATTACK = 12, 8
ENDGAME = 1300                                          # both sides have at most this much besides pawns

# Piece-square tables after T. Michniewski's "Simplified Evaluation Function" (Chess Programming
# Wiki), drawn as White sees the board: the first row is rank 8, the last is rank 1.
_TABLES = {
    "p": """  0   0   0   0   0   0   0   0
             50  50  50  50  50  50  50  50
             10  10  20  30  30  20  10  10
              5   5  10  25  25  10   5   5
              0   0   0  20  20   0   0   0
              5  -5 -10   0   0 -10  -5   5
              5  10  10 -20 -20  10  10   5
              0   0   0   0   0   0   0   0""",
    "n": """-50 -40 -30 -30 -30 -30 -40 -50
            -40 -20   0   0   0   0 -20 -40
            -30   0  10  15  15  10   0 -30
            -30   5  15  20  20  15   5 -30
            -30   0  15  20  20  15   0 -30
            -30   5  10  15  15  10   5 -30
            -40 -20   0   5   5   0 -20 -40
            -50 -40 -30 -30 -30 -30 -40 -50""",
    "b": """-20 -10 -10 -10 -10 -10 -10 -20
            -10   0   0   0   0   0   0 -10
            -10   0   5  10  10   5   0 -10
            -10   5   5  10  10   5   5 -10
            -10   0  10  10  10  10   0 -10
            -10  10  10  10  10  10  10 -10
            -10   5   0   0   0   0   5 -10
            -20 -10 -10 -10 -10 -10 -10 -20""",
    "r": """  0   0   0   0   0   0   0   0
              5  10  10  10  10  10  10   5
             -5   0   0   0   0   0   0  -5
             -5   0   0   0   0   0   0  -5
             -5   0   0   0   0   0   0  -5
             -5   0   0   0   0   0   0  -5
             -5   0   0   0   0   0   0  -5
              0   0   0   5   5   0   0   0""",
    "q": """-20 -10 -10  -5  -5 -10 -10 -20
            -10   0   0   0   0   0   0 -10
            -10   0   5   5   5   5   0 -10
             -5   0   5   5   5   5   0  -5
             -5   0   5   5   5   5   0  -5
            -10   0   5   5   5   5   0 -10
            -10   0   0   0   0   0   0 -10
            -20 -10 -10  -5  -5 -10 -10 -20""",
    "k": """-30 -40 -40 -50 -50 -40 -40 -30
            -30 -40 -40 -50 -50 -40 -40 -30
            -30 -40 -40 -50 -50 -40 -40 -30
            -30 -40 -40 -50 -50 -40 -40 -30
            -20 -30 -30 -40 -40 -30 -30 -20
            -10 -20 -20 -20 -20 -20 -20 -10
             20  20   0   0   0   0  20  20
             20  30  10   0   0  10  30  20""",
    "k_end": """-50 -40 -30 -20 -20 -30 -40 -50
                -30 -20 -10   0   0 -10 -20 -30
                -30 -10  20  30  30  20 -10 -30
                -30 -10  30  40  40  30 -10 -30
                -30 -10  30  40  40  30 -10 -30
                -30 -10  20  30  30  20 -10 -30
                -30 -30   0   0   0   0 -30 -30
                -50 -30 -30 -30 -30 -30 -30 -50""",
}


def _by_square(text):
    rows = [[int(x) for x in line.split()] for line in text.splitlines()]
    return tuple(rows[7 - s // 8][s % 8] for s in range(64))


# TABLE[kind][white][square]; Black uses the same table with the ranks turned around (s ^ 56)
TABLE = {kind: {True: _by_square(text), False: tuple(_by_square(text)[s ^ 56] for s in range(64))}
         for kind, text in _TABLES.items()}
RAYS = {"r": ROOK_RAYS, "b": BISHOP_RAYS, "q": QUEEN_RAYS}
KING_RING = [frozenset(KING[s]) for s in range(64)]


def _pawns(own, enemy, white):
    """Passed, doubled and isolated pawns of one side; pawns as squares."""
    score = 0
    files = [s % 8 for s in own]
    for s in own:
        file, rank = s % 8, s // 8 if white else 7 - s // 8
        if not any(abs(e % 8 - file) <= 1 and (e // 8 if white else 7 - e // 8) > rank for e in enemy):
            score += PASSED[rank]
        if file - 1 not in files and file + 1 not in files:
            score -= ISOLATED
    return score - DOUBLED * (len(files) - len(set(files)))


def _shield(king, pawns, white):
    """How many of the (up to three) squares in front of the king have no own pawn on them."""
    front = PAWN_ATTACKS[white][king]                     # the two diagonal squares ahead
    ahead = king + (8 if white else -8)
    if 0 <= ahead < 64:
        front = front + (ahead,)
    return sum(1 for s in front if s not in pawns)


def side_values(board):
    """({element: value} of White, the same of Black); king safety is a penalty, so it is <= 0."""
    pieces = {True: [], False: []}
    pawns = {True: [], False: []}
    kings = {True: board.index("K"), False: board.index("k")}
    heavy = {True: 0, False: 0}                            # material besides pawns
    for s, piece in enumerate(board):
        if piece == EMPTY or piece in "Kk":
            continue
        white, kind = piece.isupper(), piece.lower()
        if kind == "p":
            pawns[white].append(s)
        else:
            pieces[white].append((s, kind))
            heavy[white] += VALUE[kind]
    king_table = TABLE["k_end" if max(heavy.values()) <= ENDGAME else "k"]

    material, placement, mobility, ring_hits = {}, {}, {}, {}
    for white in (True, False):
        own = str.isupper if white else str.islower
        ring = KING_RING[kings[not white]]
        place = king_table[white][kings[white]]
        moves = hits = 0
        table = TABLE["p"][white]
        for s in pawns[white]:
            place += table[s]
            for t in PAWN_ATTACKS[white][s]:
                hits += t in ring
        for s, kind in pieces[white]:
            place += TABLE[kind][white][s]
            free = 0
            for ray in (KNIGHT[s],) if kind == "n" else RAYS[kind][s]:
                for t in ray:
                    hits += t in ring
                    target = board[t]
                    if target == EMPTY:
                        free += 1
                        continue
                    if not own(target):
                        free += 1
                    if kind != "n":
                        break
            moves += MOBILITY[kind] * free
        material[white] = heavy[white] + VALUE["p"] * len(pawns[white])
        placement[white], mobility[white], ring_hits[white] = place, moves, hits

    out = []
    for white in (True, False):
        danger = SHIELD * _shield(kings[white], pawns[white], white) + RING_ATTACK * ring_hits[not white]
        out.append(Evaluation(material[white], placement[white],
                              -(danger * min(heavy[not white], 900) // 900),
                              mobility[white] + _pawns(pawns[white], pawns[not white], white)))
    return tuple(out)


def breakdown(board):
    """Evaluation(material, placement, king_safety, positional), each White - Black."""
    white, black = side_values(board)
    return Evaluation(*(w - b for w, b in zip(white, black)))


def evaluate(board):
    """The value of the position in centipawns, from White's point of view."""
    return sum(breakdown(board))
