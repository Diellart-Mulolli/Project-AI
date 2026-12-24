"""The rules of chess: positions, FEN, legal moves, check, mate and stalemate.

A position is an immutable tuple, so a search never has to undo a move: play() returns a new
position. Squares are numbered 0..63 from a1 (0), b1 (1), ... to h8 (63). A board is a tuple of
64 characters: upper case for White, lower case for Black, '.' for an empty square.

All moves are supported (castling, en passant, promotion). Draws by the fifty-move rule, by
repetition and by insufficient material are not modelled.
"""
from collections import namedtuple

EMPTY = "."
ASSIGNMENT_FEN = "8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8 w - - 0 1"
START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

Position = namedtuple("Position", "board white castling ep halfmove fullmove")
# promotion: "" or one of "qrbn"
Move = namedtuple("Move", "start end promotion")


# ---------------------------------------------------------------- squares and move tables

def square_name(square):
    return "abcdefgh"[square % 8] + str(square // 8 + 1)


def square_index(name):
    if len(name) != 2 or name[0] not in "abcdefgh" or name[1] not in "12345678":
        raise ValueError(f"bad square {name!r}")
    return "abcdefgh".index(name[0]) + 8 * (int(name[1]) - 1)


def _steps(square, offsets):
    r, c = divmod(square, 8)
    return tuple((r + dr) * 8 + c + dc for dr, dc in offsets if 0 <= r + dr < 8 and 0 <= c + dc < 8)


def _ray(square, dr, dc):
    out = []
    r, c = square // 8 + dr, square % 8 + dc
    while 0 <= r < 8 and 0 <= c < 8:
        out.append(r * 8 + c)
        r, c = r + dr, c + dc
    return tuple(out)


STRAIGHT = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAGONAL = ((1, 1), (1, -1), (-1, 1), (-1, -1))
KNIGHT = [_steps(s, ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))) for s in range(64)]
KING = [_steps(s, STRAIGHT + DIAGONAL) for s in range(64)]
ROOK_RAYS = [tuple(r for r in (_ray(s, *d) for d in STRAIGHT) if r) for s in range(64)]
BISHOP_RAYS = [tuple(r for r in (_ray(s, *d) for d in DIAGONAL) if r) for s in range(64)]
QUEEN_RAYS = [ROOK_RAYS[s] + BISHOP_RAYS[s] for s in range(64)]
RAYS = {"r": ROOK_RAYS, "b": BISHOP_RAYS, "q": QUEEN_RAYS}
# PAWN_ATTACKS[white][s] = the squares a pawn of that colour on s attacks
PAWN_ATTACKS = {True: [_steps(s, ((1, -1), (1, 1))) for s in range(64)],
                False: [_steps(s, ((-1, -1), (-1, 1))) for s in range(64)]}
# castling: right -> (king from, king to, rook from, rook to, squares that must be empty)
CASTLING = {"K": (4, 6, 7, 5, (5, 6)), "Q": (4, 2, 0, 3, (1, 2, 3)),
            "k": (60, 62, 63, 61, (61, 62)), "q": (60, 58, 56, 59, (57, 58, 59))}
# a move from or to one of these squares ends the castling rights listed
RIGHTS_LOST = {4: "KQ", 7: "K", 0: "Q", 60: "kq", 63: "k", 56: "q"}


# ---------------------------------------------------------------- FEN

def parse_fen(fen):
    """The position of a FEN string; raises ValueError when it is not a legal description."""
    fields = fen.split()
    if len(fields) not in (4, 6):
        raise ValueError("a FEN has 4 or 6 fields: board, side, castling, en passant, (clocks)")
    ranks = fields[0].split("/")
    if len(ranks) != 8:
        raise ValueError("a FEN board has 8 ranks")
    rows = []
    for rank in ranks:
        row = "".join(EMPTY * int(ch) if ch in "12345678" else ch for ch in rank)
        if len(row) != 8 or any(ch not in "PNBRQKpnbrqk12345678" for ch in rank):
            raise ValueError(f"bad rank {rank!r}")
        rows.append(row)
    board = tuple("".join(reversed(rows)))
    if board.count("K") != 1 or board.count("k") != 1:
        raise ValueError("each side needs exactly one king")
    for own, pawn in ((str.isupper, "P"), (str.islower, "p")):
        if sum(map(own, board)) > 16 or board.count(pawn) > 8:
            raise ValueError("a side has at most 16 pieces, 8 of them pawns")
    if any(p in "Pp" for p in board[:8] + board[56:]):
        raise ValueError("a pawn cannot stand on the first or last rank")
    if fields[1] not in ("w", "b"):
        raise ValueError("the side to move is w or b")
    castling = "" if fields[2] == "-" else fields[2]
    if any(ch not in "KQkq" for ch in castling):
        raise ValueError(f"bad castling rights {castling!r}")
    # keep only the rights whose king and rook still stand on their squares
    castling = "".join(ch for ch in "KQkq" if ch in castling
                       and board[CASTLING[ch][0]] == ("K" if ch in "KQ" else "k")
                       and board[CASTLING[ch][2]] == ("R" if ch in "KQ" else "r"))
    ep = None if fields[3] == "-" else square_index(fields[3])
    if ep is not None:                                # the other side's pawn has just jumped over this square
        rank, back, pawn = (5, -8, "p") if fields[1] == "w" else (2, 8, "P")
        if ep // 8 != rank or board[ep] != EMPTY or board[ep + back] != pawn or board[ep - back] != EMPTY:
            raise ValueError(f"no pawn can be taken en passant on {fields[3]}")
    if not all(x.isascii() and x.isdigit() for x in fields[4:]):
        raise ValueError("the clocks are whole numbers, 0 or more")
    clocks = [int(x) for x in fields[4:]] or [0, 1]
    pos = Position(board, fields[1] == "w", castling, ep, *clocks)
    if in_check(pos.board, not pos.white):
        raise ValueError("the side that is not to move is in check")
    return pos


def to_fen(pos):
    ranks = []
    for r in range(7, -1, -1):
        text, gap = "", 0
        for piece in pos.board[8 * r:8 * r + 8]:
            if piece == EMPTY:
                gap += 1
            else:
                text += (str(gap) if gap else "") + piece
                gap = 0
        ranks.append(text + (str(gap) if gap else ""))
    return (f"{'/'.join(ranks)} {'w' if pos.white else 'b'} {pos.castling or '-'} "
            f"{'-' if pos.ep is None else square_name(pos.ep)} {pos.halfmove} {pos.fullmove}")


def with_side(pos, white):
    """The same board with the given side to move (the assignment's two scenarios)."""
    if pos.white == white:
        return pos
    if in_check(pos.board, pos.white):
        raise ValueError("the side to move is in check, so the other side cannot be given the move")
    return pos._replace(white=white, ep=None)


# ---------------------------------------------------------------- attacks and moves

def attacked(board, square, by_white):
    """Is the square attacked by that colour?"""
    pawn, knight, king, rook, bishop, queen = "PNKRBQ" if by_white else "pnkrbq"
    for ray in ROOK_RAYS[square]:
        for s in ray:
            piece = board[s]
            if piece != EMPTY:
                if piece == rook or piece == queen:
                    return True
                break
    for ray in BISHOP_RAYS[square]:
        for s in ray:
            piece = board[s]
            if piece != EMPTY:
                if piece == bishop or piece == queen:
                    return True
                break
    for s in KNIGHT[square]:
        if board[s] == knight:
            return True
    for s in KING[square]:
        if board[s] == king:
            return True
    for s in PAWN_ATTACKS[not by_white][square]:      # a pawn attacks us from where we would attack it
        if board[s] == pawn:
            return True
    return False


def in_check(board, white):
    return attacked(board, board.index("K" if white else "k"), not white)


def pseudo_moves(pos):
    """Generates the moves that follow the way the pieces move; the king may still be left in check."""
    board, white = pos.board, pos.white
    own = str.isupper if white else str.islower
    for start, piece in enumerate(board):
        if piece == EMPTY or not own(piece):
            continue
        kind = piece.lower()
        if kind == "p":
            step, home = (8, 1) if white else (-8, 6)
            ends = []
            if board[start + step] == EMPTY:
                ends.append(start + step)
                if start // 8 == home and board[start + 2 * step] == EMPTY:
                    ends.append(start + 2 * step)
            for end in PAWN_ATTACKS[white][start]:
                target = board[end]
                if end == pos.ep or (target != EMPTY and not own(target)):
                    ends.append(end)
            for end in ends:
                if end // 8 in (0, 7):
                    for promotion in "qrbn":
                        yield Move(start, end, promotion)
                else:
                    yield Move(start, end, "")
        elif kind in RAYS:
            for ray in RAYS[kind][start]:
                for end in ray:
                    target = board[end]
                    if target == EMPTY:
                        yield Move(start, end, "")
                        continue
                    if not own(target):
                        yield Move(start, end, "")
                    break
        else:
            for end in (KNIGHT if kind == "n" else KING)[start]:
                target = board[end]
                if target == EMPTY or not own(target):
                    yield Move(start, end, "")
    for right in pos.castling:
        if right.isupper() != white:
            continue
        king, king_to, _, rook_to, between = CASTLING[right]
        # the king may not castle out of, through or into check (into: checked like any other move)
        if all(board[s] == EMPTY for s in between) and not attacked(board, king, not white) \
                and not attacked(board, rook_to, not white):
            yield Move(king, king_to, "")


def play(pos, move):
    """The position after the move."""
    start, end, promotion = move
    board = list(pos.board)
    piece = board[start]
    capture = board[end] != EMPTY
    board[start] = EMPTY
    board[end] = (promotion.upper() if pos.white else promotion) if promotion else piece
    ep = None
    if piece in "Pp":
        if end == pos.ep:
            board[end - 8 if pos.white else end + 8] = EMPTY
        elif abs(end - start) == 16:
            ep = (start + end) // 2
    elif piece in "Kk" and abs(end - start) == 2:
        for king, king_to, rook, rook_to, _ in CASTLING.values():
            if (king, king_to) == (start, end):
                board[rook_to], board[rook] = board[rook], EMPTY
    castling = pos.castling
    if castling:
        for right in RIGHTS_LOST.get(start, "") + RIGHTS_LOST.get(end, ""):
            castling = castling.replace(right, "")
    return Position(tuple(board), not pos.white, castling, ep,
                    0 if capture or piece in "Pp" else pos.halfmove + 1, pos.fullmove + (not pos.white))


def successors(pos):
    """[(legal move, position after it), ...] in a fixed order."""
    out = []
    for move in pseudo_moves(pos):
        child = play(pos, move)
        if not in_check(child.board, pos.white):
            out.append((move, child))
    return out


def has_legal_move(pos):
    """Like bool(legal_moves(pos)), but it stops at the first one."""
    return any(not in_check(play(pos, move).board, pos.white) for move in pseudo_moves(pos))


def legal_moves(pos):
    return [move for move, _ in successors(pos)]


def perft(pos, depth):
    """Number of move sequences of exactly `depth` plies: the standard test of a move generator."""
    if depth == 0:
        return 1
    return sum(perft(child, depth - 1) for _, child in successors(pos))


# ---------------------------------------------------------------- notation

def uci(move):
    return square_name(move.start) + square_name(move.end) + move.promotion


def san(pos, move, legal=None):
    """The move in standard algebraic notation, e.g. Qxd5, O-O, e8=Q+ or Qh7#."""
    piece = pos.board[move.start]
    kind = piece.upper()
    child = play(pos, move)
    if kind == "K" and abs(move.end - move.start) == 2:
        text = "O-O" if move.end > move.start else "O-O-O"
    else:
        capture = pos.board[move.end] != EMPTY or (kind == "P" and move.end == pos.ep)
        end = square_name(move.end)
        if kind == "P":
            text = (square_name(move.start)[0] + "x" if capture else "") + end
            if move.promotion:
                text += "=" + move.promotion.upper()
        else:
            rivals = [m.start for m in (legal or legal_moves(pos))
                      if m.end == move.end and m.start != move.start and pos.board[m.start] == piece]
            which = ""
            if rivals:
                name = square_name(move.start)
                if all(s % 8 != move.start % 8 for s in rivals):
                    which = name[0]
                elif all(s // 8 != move.start // 8 for s in rivals):
                    which = name[1]
                else:
                    which = name
            text = kind + which + ("x" if capture else "") + end
    if in_check(child.board, child.white):
        text += "+" if legal_moves(child) else "#"
    return text


def line_san(pos, moves):
    """A sequence of moves in algebraic notation."""
    out = []
    for move in moves:
        out.append(san(pos, move))
        pos = play(pos, move)
    return out


def show(pos):
    """The board as text, drawn like in the assignment."""
    bar = "  +" + "---+" * 8
    lines = ["    " + "   ".join("abcdefgh"), bar]
    for r in range(7, -1, -1):
        cells = "".join(f" {p if p != EMPTY else ' '} |" for p in pos.board[8 * r:8 * r + 8])
        lines += [f"{r + 1} |{cells} {r + 1}", bar]
    return "\n".join(lines + [lines[0]])
