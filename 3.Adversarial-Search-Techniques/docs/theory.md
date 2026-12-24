# Theory: course section 7 in Detyra 3

The [course README](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/README.md) lists
the learning outcomes of section 7, adversarial search and games. Each one is answered here, with the
place in the project that shows it. Detyra 1 covers sections 1–3 and
[Detyra 2](../../2.Informed-Search-Techniques/docs/theory.md) sections 4–6.

| Learning outcome | Shown in |
|---|---|
| AI in games | [§ 1](#1-ai-in-games) |
| Game Tree Search | [§ 2](#2-game-tree-search), the Search replay in the UI |
| Min-Max algorithm | [§ 3](#3-minimax), [search/minimax.py](../search/minimax.py) |
| Alpha-Beta Pruning | [§ 4](#4-alpha-beta-pruning), [search/minimax.py](../search/minimax.py) |
| Evaluating positions, e.g. in chess | [§ 5](#5-evaluating-positions), [game/evaluation.py](../game/evaluation.py) |
| Games where AI succeeded | [§ 6](#6-games-where-ai-succeeded) |

## 1. AI in games

Chess is a **two-player, zero-sum game with perfect information**: what one player gains the other loses,
and both see the whole board. In the search problems of Detyra 1 and 2 one agent chooses every action. Here an
opponent chooses every second one, so a solution is not a path but a **strategy**: a good reply to
whatever the opponent does.

Games with chance (backgammon) need expected values. Games with hidden information (poker) need
reasoning about what the opponent may hold.

## 2. Game Tree Search

The root is the current position, an edge is a move, and levels alternate between MAX and MIN. Leaves
are finished games, or positions at the depth limit.

The tree of a whole chess game is far too large: with about 35 moves per position and 80 plies it has
about 35⁸⁰ ≈ 10¹²³ leaves. So the search stops at a depth d and **evaluates** the position there. In the
assignment's endgame, four plies already give 109,986 nodes (White to move) and 289,748 (Black).

## 3. MiniMax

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

## 4. Alpha-Beta Pruning

α is the best score MAX can already force, β the best MIN can already force. A node with α ≥ β is cut off.

In the example, move A gives α = 3. The first leaf of B is 2, so B is worth at most 2. MAX already has 3, so the
leaves 4 and 6 are never looked at. The answer is still A with 3.

- **Same result:** only branches that cannot change the value of the root are pruned.
  [test_search.py](../tests/test_search.py) compares score, move and variation with MiniMax.
- **Speed:** O(b^d) with the worst move order and O(b^(d/2)) with a perfect one: twice the depth in the same time.
- **Measured:** 90.7 % and 95.5 % fewer nodes at depth 4; 99.6 % and 99.4 % with captures first.

## 5. Evaluating positions

At the depth limit the utility is unknown, so an evaluation function estimates it. The usual form is a
weighted sum of features: Eval(s) = w₁f₁(s) + w₂f₂(s) + … Ours has four parts: material, piece position,
king safety and positional advantage
([details](../problems/chess_endgame/chess_endgame.md#evaluation-function)).

A good evaluation function is fast, agrees with the utility in finished games, and otherwise follows the real
chances of winning. It is weakest in the middle of an exchange: the **horizon effect** makes Black play
Qxf3+ at depth 1. Quiescence search is the usual cure: it continues until no captures are left.

## 6. Games where AI succeeded

| Game | Program | Result |
|---|---|---|
| Checkers | Chinook | won the world championship title in 1994; the game was solved in 2007 (a draw) |
| Chess | Deep Blue | beat Garry Kasparov in 1997, with a parallel Alpha-Beta search |
| Backgammon | TD-Gammon | near world-champion level in 1992, learned by playing itself |
| Go | AlphaGo | beat Lee Sedol 4–1 in 2016: neural networks with Monte Carlo tree search |
| Chess, shogi, Go | AlphaZero | learned all three from self-play in 2017 |
| Poker | Libratus, Pluribus | beat professionals with two players (2017) and with six (2019) |
