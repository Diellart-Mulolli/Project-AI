# A chess endgame with MiniMax and Alpha-Beta Pruning

Detyra 3 ([Detyra3.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra3.md)).

Find the best move for both players in the position `8/5pk1/6p1/3q4/3P4/5Q2/5PK1/8`, once with
White to move and once with Black to move. Compare MiniMax with Alpha-Beta Pruning at depths 1–4.

| White | Black |
|---|---|
| king g2, queen f3, pawns d4, f2 | king g7, queen d5, pawns f7, g6 |

| The assignment asks for | Where |
|---|---|
| the position in FEN, both sides to move | [game/board.py](../../game/board.py), `--side` |
| MiniMax, Alpha-Beta Pruning | [search/minimax.py](../../search/minimax.py) |
| evaluation function | [game/evaluation.py](../../game/evaluation.py), [below](#evaluation-function) |
| best move, nodes, time, principal variation, score | [chess_endgame.py](chess_endgame.py), [results](#results) |
| comparison at several depths, table and graph | `--experiment`, [results/](results/comparison.csv) |

```bash
cd 3.Adversarial-Search-Techniques
python3 problems/chess_endgame/chess_endgame.py                   # both sides, both algorithms, depth 3
python3 problems/chess_endgame/chess_endgame.py --side black --depth 4
python3 problems/chess_endgame/chess_endgame.py --experiment      # the tables below (about 30 s)
```

## Best moves

| Side to move | Best move (depth 4) | Principal variation | Score |
|---|:---:|---|---:|
| White (MAX) | **Qxd5** | 1. Qxd5 Kg8 2. Kf3 Kh7 | +1007 |
| Black (MIN) | **Qxd4** | 1... Qxd4 2. Kh3 Qd7+ 3. Qf5 | -77 |

Scores are centipawns from White's point of view: positive is good for White, negative for Black.

- **White wins a queen.** The queens face each other on the diagonal and nothing defends d5. White's
  queen is pinned to its king, so White has only 8 legal moves; Qxd5 is one of them.
- **Black wins a pawn.** Qxf3+ only exchanges queens, because the king takes back. The pawn on d4 is
  undefended, so Qxd4 is better.

## The game as a search problem

| | |
|---|---|
| State | board, side to move, castling rights, en passant square, move clocks |
| Players | MAX = White, MIN = Black |
| Actions | legal moves: 8 for White and 28 for Black in this position |
| Terminal states | checkmate, stalemate |
| Utility | mate ±(100,000 − ply), so a sooner mate scores better; stalemate 0 |
| Cut-off test | the depth limit; there the evaluation function replaces the utility |

One **ply** is one move of one player. The program implements every chess move (castling, en passant,
promotion). The move generator is checked against published move counts (*perft*) of four positions.
Draws by repetition, by the fifty-move rule and by insufficient material are not modelled.

## Evaluation function

Eval(s) = material + piece position + king safety + positional advantage, each White − Black.

| Element | How it is computed | In the starting position |
|---|---|---:|
| Material | pawn 100, knight 320, bishop 330, rook 500, queen 900 | 0 |
| Piece position | piece-square tables ("Simplified Evaluation Function", T. Michniewski); the king has a separate endgame table | +25 |
| King safety | −12 for each missing pawn in front of the king, −8 for each attack on a square next to it; multiplied by (enemy pieces / one queen, at most 1) | −4 |
| Positional advantage | mobility; passed pawns +5 to +100; doubled −15; isolated −12 | −7 |
| **Eval** | | **+14** |

The position is almost balanced; the side to move decides who gains.

## The algorithms

**MiniMax** searches every line down to the depth limit. A MAX node takes the largest value of its
children and a MIN node the smallest.

**Alpha-Beta** carries two bounds down the tree: α, the score MAX can already force, and β, the score
MIN can already force. When α ≥ β, the opponent has a better choice earlier in the tree and will never
allow this position, so the remaining moves are pruned.

**Alpha-Beta + ordering** is an extra, not part of the assignment: captures and promotions are tried first.

The comparison is fair because:
- a node is one call of the search function, the root included, for both algorithms;
- MiniMax and Alpha-Beta visit the moves in the same order and use the same evaluation;
- the time is the median of three runs. Times depend on the computer; node counts do not.

## Results

Python 3.12.3, one process. Raw data: [comparison.csv](results/comparison.csv).

### White to move

| Search Depth | Algorithm | Nodes Explored | Execution Time (ms) | Best Move | Score | Nodes saved | Speed-up |
|:---:|:---|---:|---:|:---:|---:|---:|---:|
| 1 | MiniMax | 9 | 0.23 | Qxd5 | +978 | – | – |
| 1 | Alpha-Beta | 9 | 0.22 | Qxd5 | +978 | 0.0 % | 1.0× |
| 1 | *Alpha-Beta + ordering* | 9 | 0.21 | Qxd5 | +978 | 0.0 % | 1.1× |
| 2 | MiniMax | 214 | 4.65 | Qxd5 | +958 | – | – |
| 2 | Alpha-Beta | 159 | 3.61 | Qxd5 | +958 | 25.7 % | 1.3× |
| 2 | *Alpha-Beta + ordering* | 25 | 0.97 | Qxd5 | +958 | 88.3 % | 4.8× |
| 3 | MiniMax | 4,547 | 107.28 | Qxd5 | +1044 | – | – |
| 3 | Alpha-Beta | 986 | 27.84 | Qxd5 | +1044 | 78.3 % | 3.9× |
| 3 | *Alpha-Beta + ordering* | 111 | 3.72 | Qxd5 | +1044 | 97.6 % | 28.9× |
| 4 | MiniMax | 109,986 | 2,397.27 | Qxd5 | +1007 | – | – |
| 4 | Alpha-Beta | 10,183 | 239.37 | Qxd5 | +1007 | 90.7 % | 10.0× |
| 4 | *Alpha-Beta + ordering* | 438 | 11.46 | Qxd5 | +1007 | 99.6 % | 209.2× |

### Black to move

| Search Depth | Algorithm | Nodes Explored | Execution Time (ms) | Best Move | Score | Nodes saved | Speed-up |
|:---:|:---|---:|---:|:---:|---:|---:|---:|
| 1 | MiniMax | 29 | 0.67 | Qxf3+ | -965 | – | – |
| 1 | Alpha-Beta | 29 | 0.62 | Qxf3+ | -965 | 0.0 % | 1.1× |
| 1 | *Alpha-Beta + ordering* | 29 | 0.66 | Qxf3+ | -965 | 0.0 % | 1.0× |
| 2 | MiniMax | 508 | 12.31 | Qxd4 | +17 | – | – |
| 2 | Alpha-Beta | 134 | 4.04 | Qxd4 | +17 | 73.6 % | 3.0× |
| 2 | *Alpha-Beta + ordering* | 85 | 3.32 | Qxd4 | +17 | 83.3 % | 3.7× |
| 3 | MiniMax | 12,720 | 274.00 | Qxd4 | -211 | – | – |
| 3 | Alpha-Beta | 3,308 | 76.68 | Qxd4 | -211 | 74.0 % | 3.6× |
| 3 | *Alpha-Beta + ordering* | 562 | 16.03 | Qxd4 | -211 | 95.6 % | 17.1× |
| 4 | MiniMax | 289,748 | 7,010.27 | Qxd4 | -77 | – | – |
| 4 | Alpha-Beta | 13,147 | 375.72 | Qxd4 | -77 | 95.5 % | 18.7× |
| 4 | *Alpha-Beta + ordering* | 1,834 | 78.15 | Qxd4 | -77 | 99.4 % | 89.7× |

![Nodes explored by depth](results/nodes.svg)

![Execution time by depth](results/ms.svg)

### Principal variation at each depth

MiniMax and Alpha-Beta return the same variation.

| Depth | White to move | Score |
|:---:|---|---:|
| 1 | 1. Qxd5 | +978 |
| 2 | 1. Qxd5 Kh7 | +958 |
| 3 | 1. Qxd5 f6 2. Kf3 | +1044 |
| 4 | 1. Qxd5 Kg8 2. Kf3 Kh7 | +1007 |

| Depth | Black to move | Score |
|:---:|---|---:|
| 1 | 1... Qxf3+ | -965 |
| 2 | 1... Qxd4 2. Qxf7+ | +17 |
| 3 | 1... Qxd4 2. Kg3 Qxf2+ | -211 |
| 4 | 1... Qxd4 2. Kh3 Qd7+ 3. Qf5 | -77 |

## Analysis

1. **Nodes.** At depth 4 Alpha-Beta visits 10,183 nodes instead of 109,986 for White (90.7 % fewer),
   and 13,147 instead of 289,748 for Black (95.5 % fewer).
2. **Time.** At depth 4 it is 10.0× faster for White and 18.7× faster for Black. Time follows the
   number of nodes.
3. **Effect of depth.** Each extra ply multiplies MiniMax's nodes by about 17–25 here: exponential growth,
   O(b^d). At depth 1 there is nothing to prune. The saving is larger at depth 4 than at depth 2 for both sides.
4. **Effect of move order.** Alpha-Beta prunes more when a good move comes first. With captures first it
   needs only 438 nodes for White and 1,834 for Black at depth 4. The best case is O(b^(d/2)).
5. **Depth changes the answer.** At depth 1 Black plays Qxf3+ and expects to be a queen ahead (-965). Depth 2
   sees Kxf3 and changes the move to Qxd4. This is the **horizon effect**: the search does not see what
   happens after its last ply. It also explains why Black's score jumps between depths: some variations end in the
   middle of an exchange, such as depth 3, which stops after Qxf2+ and before Kxf2.

## Conclusion

Alpha-Beta Pruning reduced the explored nodes by more than 90 % at depth 4 and returned the same best move,
score and principal variation as MiniMax at every depth. It is a pure gain in efficiency: the pruned
branches cannot change the result.

**Limits.** The search has a fixed depth and no quiescence search, so scores in the middle of an exchange are
unreliable. A quiescence search, iterative deepening and a transposition table are the usual next steps.
They were left out to keep the comparison between the two algorithms clear.
