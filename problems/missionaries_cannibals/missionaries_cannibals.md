# Missionaries and Cannibals

A path problem: its search tree is drawn by the shared tree builder, see
[search/search.md](../../search/search.md).

```bash
python problems/missionaries_cannibals/missionaries_cannibals.py                  # complete search tree
python problems/missionaries_cannibals/missionaries_cannibals.py --repeated path  # cycle check only
python problems/missionaries_cannibals/missionaries_cannibals.py --export         # diagrams/*.mmd and .dot
```

## The problem

Three missionaries and three cannibals must cross a river with a boat that holds at most two
people. Someone has to row, so the boat never crosses empty. If the cannibals ever outnumber
the missionaries on either bank, they eat them. A bank with no missionaries is safe. How can
everyone cross?

## Formulation

| | |
|---|---|
| **State** | how many missionaries and cannibals are on the left bank, and on which bank the boat is |
| **Data structure** | `tuple (M, C, B)` of 3 ints: M, C ∈ {0, …, n} on the left bank, B = 1 boat on the left, 0 on the right |
| **Initial state** | `(3, 3, 1)`: everyone and the boat on the left bank |
| **Actions** | carry *(m, c)* people across, 1 ≤ m + c ≤ capacity, from the bank where the boat is. Tried in plain lexicographic order: 1C, 2C, 1M, 1M1C, 2M (a fixed order, no preference) |
| **Transition model** | the boat leaves the left bank (M, C decrease) or comes back (M, C increase); B flips |
| **Goal test** | `(0, 0, 0)`: everyone on the right bank |
| **Path cost** | 1 per crossing |

**Hard constraints:**
- Safety on both banks, with M' = n − M and C' = n − C on the right bank:

$$(M = 0 \lor M \ge C) \;\land\; (M' = 0 \lor M' \ge C')$$

- The boat carries 1 to *capacity* people.
- It cannot take more people than are on its bank.

**Soft constraints:** none in the puzzle. "Missionaries should not row alone" could be one: allowed, but with a penalty.

## Objective and evaluation function

$$\min_{\pi} \; g(\pi) = |\pi| \quad \text{(number of crossings)}, \qquad \mathrm{eval}(n) = g(n)$$

The evaluation is the number of crossings already made: the cost paid so far, not an estimate
of what is left.

## State space (landscape)

- (n + 1)² · 2 = **32** states for n = 3. **20** of them are safe, and only **16** can be reached
  from the start.
- Branching factor: up to **5** boat loads with a 2-seat boat, or 9 with 3 seats.
- Without a repeated-state check, a tree of depth 11 with b = 5 could have up to
  1 + 5 + … + 5¹¹ = 61,035,156 nodes. Graph search makes the problem tiny.

Which variants can be solved (minimum number of crossings, found by BFS):

| missionaries = cannibals | boat for 2 | boat for 3 |
|---:|---:|---:|
| 2 | 5 | 3 |
| 3 | **11** | 5 |
| 4 | no solution | 9 |
| 5 | no solution | 11 |

"No solution" is proved by exhaustion: BFS, DFS and IDDFS all search the whole reachable space
and find no goal.

## Search tree

The complete search tree (breadth first, graph search) has 49 nodes:
- 14 expanded;
- 18 pruned because the cannibals would eat (red, dashed);
- 16 repeated states (grey, dashed);
- the goal.

With only a cycle check on the path (`--repeated path`) it grows to 91 nodes and reaches 4 goal
leaves.

The BFS solution has **11 crossings**: `2C> 1C< 2C> 1C< 2M> 1M1C< 2M> 1C< 2C> 1C< 2C>`

| crossing | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| boat carries | — | 2C → | ← 1C | 2C → | ← 1C | 2M → | ← 1M1C | 2M → | ← 1C | 2C → | ← 1C | 2C → |
| left bank (M, C) | 3, 3 | 3, 1 | 3, 2 | 3, 0 | 3, 1 | 1, 1 | 2, 2 | 0, 2 | 0, 3 | 0, 1 | 0, 2 | 0, 0 |

```mermaid
flowchart TD
    n0["3M 3C B|~~|  0M 0C"]
    n1["3M 2C  |~~|B 0M 1C"]
    n0 -->|"0M1C #gt;"| n1
    n6["3M 3C B|~~|  0M 0C"]
    n1 -->|"0M1C #lt;"| n6
    n2["3M 1C  |~~|B 0M 2C"]
    n0 -->|"0M2C #gt;"| n2
    n7["3M 2C B|~~|  0M 1C"]
    n2 -->|"0M1C #lt;"| n7
    n12["3M 1C  |~~|B 0M 2C"]
    n7 -->|"0M1C #gt;"| n12
    n13["3M 0C  |~~|B 0M 3C"]
    n7 -->|"0M2C #gt;"| n13
    n17["3M 1C B|~~|  0M 2C"]
    n13 -->|"0M1C #lt;"| n17
    n19["3M 0C  |~~|B 0M 3C"]
    n17 -->|"0M1C #gt;"| n19
    n20["2M 1C  |~~|B 1M 2C"]
    n17 -->|"1M0C #gt;"| n20
    n21["2M 0C  |~~|B 1M 3C"]
    n17 -->|"1M1C #gt;"| n21
    n22["1M 1C  |~~|B 2M 2C"]
    n17 -->|"2M0C #gt;"| n22
    n23["1M 2C B|~~|  2M 1C"]
    n22 -->|"0M1C #lt;"| n23
    n24["1M 3C B|~~|  2M 0C"]
    n22 -->|"0M2C #lt;"| n24
    n25["2M 1C B|~~|  1M 2C"]
    n22 -->|"1M0C #lt;"| n25
    n26["2M 2C B|~~|  1M 1C"]
    n22 -->|"1M1C #lt;"| n26
    n28["2M 1C  |~~|B 1M 2C"]
    n26 -->|"0M1C #gt;"| n28
    n29["2M 0C  |~~|B 1M 3C"]
    n26 -->|"0M2C #gt;"| n29
    n30["1M 2C  |~~|B 2M 1C"]
    n26 -->|"1M0C #gt;"| n30
    n31["1M 1C  |~~|B 2M 2C"]
    n26 -->|"1M1C #gt;"| n31
    n32["0M 2C  |~~|B 3M 1C"]
    n26 -->|"2M0C #gt;"| n32
    n33["0M 3C B|~~|  3M 0C"]
    n32 -->|"0M1C #lt;"| n33
    n37["0M 2C  |~~|B 3M 1C"]
    n33 -->|"0M1C #gt;"| n37
    n38["0M 1C  |~~|B 3M 2C"]
    n33 -->|"0M2C #gt;"| n38
    n39["0M 2C B|~~|  3M 1C"]
    n38 -->|"0M1C #lt;"| n39
    n44["0M 1C  |~~|B 3M 2C"]
    n39 -->|"0M1C #gt;"| n44
    n45["0M 0C  |~~|B 3M 3C"]
    n39 -->|"0M2C #gt;"| n45
    n40["0M 3C B|~~|  3M 0C"]
    n38 -->|"0M2C #lt;"| n40
    n41["1M 1C B|~~|  2M 2C"]
    n38 -->|"1M0C #lt;"| n41
    n46["1M 0C  |~~|B 2M 3C"]
    n41 -->|"0M1C #gt;"| n46
    n47["0M 1C  |~~|B 3M 2C"]
    n41 -->|"1M0C #gt;"| n47
    n48["0M 0C  |~~|B 3M 3C"]
    n41 -->|"1M1C #gt;"| n48
    n42["1M 2C B|~~|  2M 1C"]
    n38 -->|"1M1C #lt;"| n42
    n43["2M 1C B|~~|  1M 2C"]
    n38 -->|"2M0C #lt;"| n43
    n34["1M 2C B|~~|  2M 1C"]
    n32 -->|"1M0C #lt;"| n34
    n35["1M 3C B|~~|  2M 0C"]
    n32 -->|"1M1C #lt;"| n35
    n36["2M 2C B|~~|  1M 1C"]
    n32 -->|"2M0C #lt;"| n36
    n27["3M 1C B|~~|  0M 2C"]
    n22 -->|"2M0C #lt;"| n27
    n18["3M 2C B|~~|  0M 1C"]
    n13 -->|"0M2C #lt;"| n18
    n14["2M 2C  |~~|B 1M 1C"]
    n7 -->|"1M0C #gt;"| n14
    n15["2M 1C  |~~|B 1M 2C"]
    n7 -->|"1M1C #gt;"| n15
    n16["1M 2C  |~~|B 2M 1C"]
    n7 -->|"2M0C #gt;"| n16
    n8["3M 3C B|~~|  0M 0C"]
    n2 -->|"0M2C #lt;"| n8
    n3["2M 3C  |~~|B 1M 0C"]
    n0 -->|"1M0C #gt;"| n3
    n4["2M 2C  |~~|B 1M 1C"]
    n0 -->|"1M1C #gt;"| n4
    n9["2M 3C B|~~|  1M 0C"]
    n4 -->|"0M1C #lt;"| n9
    n10["3M 2C B|~~|  0M 1C"]
    n4 -->|"1M0C #lt;"| n10
    n11["3M 3C B|~~|  0M 0C"]
    n4 -->|"1M1C #lt;"| n11
    n5["1M 3C  |~~|B 2M 0C"]
    n0 -->|"2M0C #gt;"| n5
    classDef goal fill:#b7e4c7,stroke:#1b4332,stroke-width:3px,color:#000
    classDef path fill:#d8f3dc,stroke:#2d6a4f,stroke-width:3px,color:#000
    classDef invalid fill:#ffccd5,stroke:#c9184a,stroke-dasharray:4,color:#000
    classDef repeated fill:#e9ecef,stroke:#868e96,stroke-dasharray:4,color:#555
    class n45 goal
    class n0,n2,n7,n13,n17,n22,n26,n32,n33,n38,n39 path
    class n20,n21,n23,n24,n25,n28,n29,n30,n46,n42,n43,n34,n35,n15,n16,n3,n9,n5 invalid
    class n6,n12,n19,n31,n37,n44,n40,n47,n48,n36,n27,n18,n14,n8,n10,n11 repeated
```

## BFS, DFS and IDDFS

UI default instance (n = 3, boat for 2, node budget 200,000):

| | BFS | DFS | IDDFS |
|---|---:|---:|---:|
| solution length | **11** (optimal) | 11 | **11** (optimal) |
| nodes visited | 15 | 13 | 162 (12 iterations) |
| peak frontier (memory) | 3 | 3 | 4 |

The space is so small that all three finish at once. BFS and IDDFS *guarantee* the fewest
crossings. DFS happens to find an 11-crossing solution too, but nothing guarantees that. IDDFS
visits the most nodes, because it can only check for cycles along its own path, not across
the whole tree.
