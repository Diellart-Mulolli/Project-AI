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

The theory of course section 7 is [at the end](#theory-course-section-7).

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

6. **Pruning lowers the effective branching factor.** b\* is the branching factor of a uniform tree with as many
   nodes: N = 1 + b\* + … + b\*^d, the measure used for A\* in Detyra 2. At depth 4:

   | Side to move | MiniMax | Alpha-Beta | Alpha-Beta + ordering |
   |---|---:|---:|---:|
   | White | 17.95 | 9.78 | 4.28 |
   | Black | 22.94 | 10.44 | 6.27 |

**Interactive graphs.** `python3 ui/app.py`, then press `C` or click the small graph next to any search: nodes, time,
b\*, nodes per level and the progress of each search, for the three algorithms together.

The graphs reach depth 6:

| Side to move | Depth | MiniMax | Alpha-Beta | Alpha-Beta + ordering |
|---|:---:|---:|---:|---:|
| White | 5 | 2,373,529 | 69,006 | 4,299 |
| White | 6 | 55,731,657 | 518,490 | 11,576 |
| Black | 5 | 6,938,728 | 158,045 | 30,107 |
| Black | 6 | 155,449,744 | 835,235 | 64,100 |

Beyond depth 4 MiniMax is not run: `full_tree()` in `search/efficiency.py` counts its nodes exactly, reusing the
counts of positions that several move orders reach. Its time (≈) is an estimate: nodes × time per node at depth 4.

## Conclusion

Alpha-Beta Pruning reduced the explored nodes by more than 90 % at depth 4 and returned the same best move,
score and principal variation as MiniMax at every depth. It is a pure gain in efficiency: the pruned
branches cannot change the result.

**Limits.** The search has a fixed depth and no quiescence search, so scores in the middle of an exchange are
unreliable. A quiescence search, iterative deepening and a transposition table are the usual next steps.
They were left out to keep the comparison between the two algorithms clear.

## Theory: course section 7

The [course README](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/README.md) lists
the learning outcomes of section 7, adversarial search and games. Each one is answered here, with the
place in the project that shows it. Detyra 1 covers sections 1–3 and
[Detyra 2](../../../2.Informed-Search-Techniques/docs/theory.md) sections 4–6.

| Learning outcome | Shown in |
|---|---|
| AI in games | [§ 1](#1-ai-in-games) |
| Game Tree Search | [§ 2](#2-game-tree-search), the Search replay in the UI |
| Min-Max algorithm | [§ 3](#3-minimax), [search/minimax.py](../../search/minimax.py) |
| Alpha-Beta Pruning | [§ 4](#4-alpha-beta-pruning), [search/minimax.py](../../search/minimax.py) |
| Evaluating positions, e.g. in chess | [§ 5](#5-evaluating-positions), [game/evaluation.py](../../game/evaluation.py) |
| Games where AI succeeded | [§ 6](#6-games-where-ai-succeeded) |

### 1. AI in games

Chess is a **two-player, zero-sum game with perfect information**: what one player gains the other loses,
and both see the whole board. In the search problems of Detyra 1 and 2 one agent chooses every action. Here an
opponent chooses every second one, so a solution is not a path but a **strategy**: a good reply to
whatever the opponent does.

Games with chance (backgammon) need expected values. Games with hidden information (poker) need
reasoning about what the opponent may hold.

### 2. Game Tree Search

The root is the current position, an edge is a move, and levels alternate between MAX and MIN. Leaves
are finished games, or positions at the depth limit.

The tree of a whole chess game is far too large: with about 35 moves per position and 80 plies it has
about 35⁸⁰ ≈ 10¹²³ leaves. So the search stops at a depth d and **evaluates** the position there. In the
assignment's endgame, four plies already give 109,986 nodes (White to move) and 289,748 (Black).

### 3. MiniMax

- value(leaf) = utility, or Eval at the depth limit
- value(MAX node) = largest value of its children
- value(MIN node) = smallest value of its children

Example, MAX to move with three moves; MIN then picks one of three leaves:

| MAX's move | Leaves | MIN's choice |
|---|---|---:|
| A | 3, 12, 8 | 3 |
| B | 2, 4, 6 | 2 |
| C | 14, 5, 2 | 2 |

MAX plays A and gets 3. MiniMax assumes a perfect opponent; against a weaker one the result can only be
better, measured by the same leaf values. Time O(b^d), memory O(b·d), because the search is depth-first.

### 4. Alpha-Beta Pruning

α is the best score MAX can already force, β the best MIN can already force. A node with α ≥ β is cut off.

In the example, move A gives α = 3. The first leaf of B is 2, so B is worth at most 2. MAX already has 3, so the
leaves 4 and 6 are never looked at. The answer is still A with 3.

- **Same result:** only branches that cannot change the value of the root are pruned.
  [test_search.py](../../tests/test_search.py) compares score, move and variation with MiniMax.
- **Speed:** O(b^d) with the worst move order and O(b^(d/2)) with a perfect one: twice the depth in the same time.
- **Measured:** 90.7 % and 95.5 % fewer nodes at depth 4; 99.6 % and 99.4 % with captures first.

### 5. Evaluating positions

At the depth limit the utility is unknown, so an evaluation function estimates it. The usual form is a
weighted sum of features: Eval(s) = w₁f₁(s) + w₂f₂(s) + … Ours has four parts: material, piece position,
king safety and positional advantage
([details](#evaluation-function)).

A good evaluation function is fast, agrees with the utility in finished games, and otherwise follows the real
chances of winning. It is weakest in the middle of an exchange: the **horizon effect** makes Black play
Qxf3+ at depth 1. Quiescence search is the usual cure: it continues until no captures are left.

### 6. Games where AI succeeded

| Game | Program | Result |
|---|---|---|
| Checkers | Chinook | won the world championship title in 1994; the game was solved in 2007 (a draw) |
| Chess | Deep Blue | beat Garry Kasparov in 1997, with a parallel Alpha-Beta search |
| Backgammon | TD-Gammon | near world-champion level in 1992, learned by playing itself |
| Go | AlphaGo | beat Lee Sedol 4–1 in 2016: neural networks with Monte Carlo tree search |
| Chess, shogi, Go | AlphaZero | learned all three from self-play in 2017 |
| Poker | Libratus, Pluribus | beat professionals with two players (2017) and with six (2019) |
