# 8-Puzzle

A path problem: its search tree is drawn by the shared tree builder, see
[search/search.md](../../search/search.md).

```bash
python3 problems/eight_puzzle/eight_puzzle.py                       # search tree down to depth 4, as ASCII
python3 problems/eight_puzzle/eight_puzzle.py --depth 3 --repeated none
python3 problems/eight_puzzle/eight_puzzle.py --export              # diagrams/eight_puzzle.mmd and .dot
```

## The problem

A 3×3 frame holds eight numbered tiles and one empty square, the *blank*. A tile next to the
blank can slide into it. Starting from a scrambled board, find a sequence of moves that reaches
the goal board, using as few moves as possible:

```
start          goal
_ 2 3          1 2 3
1 4 6    →     4 5 6
7 5 8          7 8 _
```

## Formulation

| | |
|---|---|
| **State** | the arrangement of the eight tiles and the blank on the board |
| **Data structure** | `tuple` of 9 ints read row by row, `0` = blank, e.g. the start is `(0, 2, 3, 1, 4, 6, 7, 5, 8)`; immutable and hashable, so it can go in the visited set |
| **Initial state** | `_ 2 3 / 1 4 6 / 7 5 8` (in the UI: the goal scrambled by *k* random moves) |
| **Actions** | move the blank **Up, Down, Left, Right**, only if it stays on the board; always tried in this order |
| **Transition model** | swap the blank with the neighbouring tile in that direction |
| **Goal test** | the board equals `1 2 3 / 4 5 6 / 7 8 _` |
| **Path cost** | 1 per move |

**Hard constraints:** the blank stays on the board, and a tile only moves into the blank square.
**Soft constraints:** none. Using few moves is the objective, not a constraint.

## Objective and evaluation function

$$\min_{\pi} \; g(\pi) = |\pi|, \qquad \pi = (a_1, \ldots, a_k) \text{ leads from the start to the goal}$$

$$\mathrm{eval}(n) = g(n) = \mathrm{depth}(n)$$

The evaluation is the number of moves already made: the cost paid so far, not an estimate of
the cost still to go. A heuristic such as "number of misplaced tiles" belongs to informed search
(A*) and is never computed in this project.

## State space (landscape)

- 9! = **362,880** boards. They split into two halves by permutation parity, and from any board
  exactly 9!/2 = **181,440** boards are reachable.
- Branching factor: 2 (blank in a corner), 3 (edge) or 4 (centre). The average over all
  reachable boards is **2.67**, or 1.67 without the move that undoes the previous one.
- The hardest boards need **31** moves, and there are only 2 of them. This is the number of
  boards at each shortest-solution length, found by a BFS from the goal over all 181,440 boards:

| moves | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| boards | 1 | 2 | 4 | 8 | 16 | 20 | 39 | 62 | 116 | 152 | 286 | 396 | 748 | 1,024 | 1,893 | 2,512 |

| moves | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 | 30 | 31 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| boards | 4,485 | 5,638 | 9,529 | 10,878 | 16,993 | 17,110 | 23,952 | 20,224 | 24,047 | 15,578 | 14,560 | 6,274 | 3,910 | 760 | 221 | 2 |

Most boards need 20–26 moves. The start board above needs 4.

## Search tree

BFS from the start reaches the goal at depth 4: **Down, Right, Down, Right**. The tree below is
the full tree down to depth 4, built breadth first with graph search: a board that is already in
the tree is drawn (grey, dashed) but not expanded again. It has 45 nodes: 15 expanded, 14
repeated, 15 cut at depth 4, and the goal. Without the repeated-state check (`--repeated none`)
the same tree has 73 nodes. The solution path is green and the goal is dark green.

```mermaid
flowchart TD
    n0["_ 2 3<br/>1 4 6<br/>7 5 8"]
    n1["1 2 3<br/>_ 4 6<br/>7 5 8"]
    n0 -->|"Down"| n1
    n3["_ 2 3<br/>1 4 6<br/>7 5 8"]
    n1 -->|"Up"| n3
    n4["1 2 3<br/>7 4 6<br/>_ 5 8"]
    n1 -->|"Down"| n4
    n9["1 2 3<br/>_ 4 6<br/>7 5 8"]
    n4 -->|"Up"| n9
    n10["1 2 3<br/>7 4 6<br/>5 _ 8"]
    n4 -->|"Right"| n10
    n21["1 2 3<br/>7 _ 6<br/>5 4 8"]
    n10 -->|"Up"| n21
    n22["1 2 3<br/>7 4 6<br/>_ 5 8"]
    n10 -->|"Left"| n22
    n23["1 2 3<br/>7 4 6<br/>5 8 _"]
    n10 -->|"Right"| n23
    n5["1 2 3<br/>4 _ 6<br/>7 5 8"]
    n1 -->|"Right"| n5
    n11["1 _ 3<br/>4 2 6<br/>7 5 8"]
    n5 -->|"Up"| n11
    n24["1 2 3<br/>4 _ 6<br/>7 5 8"]
    n11 -->|"Down"| n24
    n25["_ 1 3<br/>4 2 6<br/>7 5 8"]
    n11 -->|"Left"| n25
    n26["1 3 _<br/>4 2 6<br/>7 5 8"]
    n11 -->|"Right"| n26
    n12["1 2 3<br/>4 5 6<br/>7 _ 8"]
    n5 -->|"Down"| n12
    n27["1 2 3<br/>4 _ 6<br/>7 5 8"]
    n12 -->|"Up"| n27
    n28["1 2 3<br/>4 5 6<br/>_ 7 8"]
    n12 -->|"Left"| n28
    n29["1 2 3<br/>4 5 6<br/>7 8 _"]
    n12 -->|"Right"| n29
    n13["1 2 3<br/>_ 4 6<br/>7 5 8"]
    n5 -->|"Left"| n13
    n14["1 2 3<br/>4 6 _<br/>7 5 8"]
    n5 -->|"Right"| n14
    n30["1 2 _<br/>4 6 3<br/>7 5 8"]
    n14 -->|"Up"| n30
    n31["1 2 3<br/>4 6 8<br/>7 5 _"]
    n14 -->|"Down"| n31
    n32["1 2 3<br/>4 _ 6<br/>7 5 8"]
    n14 -->|"Left"| n32
    n2["2 _ 3<br/>1 4 6<br/>7 5 8"]
    n0 -->|"Right"| n2
    n6["2 4 3<br/>1 _ 6<br/>7 5 8"]
    n2 -->|"Down"| n6
    n15["2 _ 3<br/>1 4 6<br/>7 5 8"]
    n6 -->|"Up"| n15
    n16["2 4 3<br/>1 5 6<br/>7 _ 8"]
    n6 -->|"Down"| n16
    n33["2 4 3<br/>1 _ 6<br/>7 5 8"]
    n16 -->|"Up"| n33
    n34["2 4 3<br/>1 5 6<br/>_ 7 8"]
    n16 -->|"Left"| n34
    n35["2 4 3<br/>1 5 6<br/>7 8 _"]
    n16 -->|"Right"| n35
    n17["2 4 3<br/>_ 1 6<br/>7 5 8"]
    n6 -->|"Left"| n17
    n36["_ 4 3<br/>2 1 6<br/>7 5 8"]
    n17 -->|"Up"| n36
    n37["2 4 3<br/>7 1 6<br/>_ 5 8"]
    n17 -->|"Down"| n37
    n38["2 4 3<br/>1 _ 6<br/>7 5 8"]
    n17 -->|"Right"| n38
    n18["2 4 3<br/>1 6 _<br/>7 5 8"]
    n6 -->|"Right"| n18
    n39["2 4 _<br/>1 6 3<br/>7 5 8"]
    n18 -->|"Up"| n39
    n40["2 4 3<br/>1 6 8<br/>7 5 _"]
    n18 -->|"Down"| n40
    n41["2 4 3<br/>1 _ 6<br/>7 5 8"]
    n18 -->|"Left"| n41
    n7["_ 2 3<br/>1 4 6<br/>7 5 8"]
    n2 -->|"Left"| n7
    n8["2 3 _<br/>1 4 6<br/>7 5 8"]
    n2 -->|"Right"| n8
    n19["2 3 6<br/>1 4 _<br/>7 5 8"]
    n8 -->|"Down"| n19
    n42["2 3 _<br/>1 4 6<br/>7 5 8"]
    n19 -->|"Up"| n42
    n43["2 3 6<br/>1 4 8<br/>7 5 _"]
    n19 -->|"Down"| n43
    n44["2 3 6<br/>1 _ 4<br/>7 5 8"]
    n19 -->|"Left"| n44
    n20["2 _ 3<br/>1 4 6<br/>7 5 8"]
    n8 -->|"Left"| n20
    classDef goal fill:#b7e4c7,stroke:#1b4332,stroke-width:3px,color:#000
    classDef path fill:#d8f3dc,stroke:#2d6a4f,stroke-width:3px,color:#000
    classDef invalid fill:#ffccd5,stroke:#c9184a,stroke-dasharray:4,color:#000
    classDef repeated fill:#e9ecef,stroke:#868e96,stroke-dasharray:4,color:#555
    class n29 goal
    class n0,n1,n5,n12 path
    class n3,n9,n22,n24,n27,n13,n32,n15,n33,n38,n41,n7,n42,n20 repeated
```

## BFS, DFS and IDDFS

UI default instance (the goal scrambled by 8 random moves, seed 1, node budget 200,000):

| | BFS | DFS | IDDFS |
|---|---:|---:|---:|
| solution length | **8** (optimal) | 22,122 moves | **8** (optimal) |
| nodes visited | 261 | 163,272 | 634 (9 iterations) |
| peak frontier (memory) | 146 | 42,913 | **8** |

Worst case with b = 4 and d = 8:
- **BFS** visits up to 1 + 4 + … + 4⁸ = 87,381 nodes and stores 4⁸ = 65,536.
- **IDDFS** visits up to 116,505 nodes but stores only b·d = 32.
- **DFS** is unbounded in a tree, because moves can undo each other. With a visited set it is
  bounded by the 181,440 reachable boards.

Goals are shallow and the shortest solution is wanted, so **IDDFS** (or BFS) is the right
uninformed strategy. DFS finds a valid but absurdly long solution.
