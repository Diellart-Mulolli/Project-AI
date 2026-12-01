# Rotating Workforce Scheduling (RWS)

A scheduling problem solved as a search: its search tree is drawn by the shared tree builder,
see [search/search.md](../../search/search.md).

```bash
python3 problems/rotating_workforce/rotating_workforce.py                       # solution-path tree
python3 problems/rotating_workforce/rotating_workforce.py --tree full --depth 2  # full tree for 2 days
python3 problems/rotating_workforce/rotating_workforce.py --export              # diagrams/*.mmd and .dot
```

## The problem

Companies that work around the clock (hospitals, factories, call centres) give their employees
a **rotating** (cyclic) schedule. All *n* employees follow the same plan of *n* weeks, each
starting in a different week: employee 1 works week 1, then week 2, …, then week *n*, then
week 1 again, while employee 2 starts in week 2, and so on. Every row of the plan is therefore
worked by exactly one employee each week, and the plan is one cyclic sequence of 7n days.

A general RWS instance (a classic benchmark, studied for example by Musliu et al.) gives:
- the number of employees *n*, i.e. the length of the cycle in weeks;
- the shift types (e.g. day, afternoon, night) and the days off;
- the **temporal requirements**: how many employees each shift needs on each day of the week;
- the allowed length of work blocks and of days-off blocks;
- the allowed length of blocks of each shift type;
- forbidden shift sequences, e.g. a night shift directly before a day shift (too little rest).

The goal is to fill the *n* × 7 plan so that every requirement and constraint holds.

## The instance used here

| | |
|---|---|
| **Employees** | n = 3, so a plan of 3 weeks × 7 days (UI slider: 2–5) |
| **Shifts** | `D` day, `N` night, `-` day off |
| **Demand** | every day exactly 1 `D` and 1 `N`, so one of the three rows is off every day |
| **Work blocks** | 2 to 5 consecutive working days (UI slider: longest block 3–7) |
| **Days-off blocks** | 1 to 2 consecutive days off |
| **Forbidden sequence** | `N` directly followed by `D` |

## Formulation

| | |
|---|---|
| **State** | the first *d* days (columns) of the 3 × 7 plan |
| **Data structure** | `tuple` of columns, each a `tuple` of 3 shift letters; day *d* of week *i* is `state[d][i]`. The empty plan is `()` |
| **Initial state** | the empty plan (no day filled) |
| **Actions** | fill the next day with one arrangement of {D, N, -} over the 3 rows: 3! = **6** actions (`-DN`, `-ND`, `D-N`, `DN-`, `N-D`, `ND-`, in lexicographic order) |
| **Transition model** | append the column to the plan |
| **Goal test** | 7 days filled, and every hard constraint holds on the cyclic plan (rows joined, week 3 continuing into week 1) |
| **Path cost** | 1 per day; every goal is at depth 7 |

**Hard constraints** (must hold; a child that breaks one is pruned):
- the daily demand of exactly 1 D and 1 N;
- no N → D;
- work blocks of 2–5 days;
- days-off blocks of 1–2 days;
- all of them on the cyclic plan.

At every level only what can already be checked is tested: forbidden sequences inside a row,
blocks that are already too long, and closed blocks that are too short. The checks that wrap
across rows run when the last day is filled.

**Soft constraints** (should hold; each break costs 1 penalty point):
- **S1** days off should come in pairs, so a single day off costs 1;
- **S2** work blocks should be at least 3 days, so a 2-day block costs 1;
- **S3** whole weekends off, so a week with only Saturday or only Sunday off costs 1.

## Objective and evaluation function

$$\min_{x} \; P(x) = S_1(x) + S_2(x) + S_3(x) \quad \text{subject to} \quad H(x) = 0$$

$$\mathrm{eval}(x) = 1000 \cdot H(x) + P(x)$$

H(x) is the number of broken hard constraints and P(x) is the soft penalty. The searches only
prune hard violations, so they return a *feasible* plan, not necessarily the one with the
lowest penalty.

## State space (landscape)

- 6⁷ = **279,936** complete plans (branching factor 6, depth 7).
- **885** of them satisfy every hard constraint.
- Their soft penalty P ranges from 1 to 16. **63 plans** reach the best value, P = 1.

| soft penalty P | 1 | 3 | 4 | 5 | 6 | 7 | 8 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| feasible plans | 63 | 84 | 66 | 66 | 219 | 165 | 135 | 87 |

The plan the searches find, P = 7 (the one shown under "Search tree"), next to a best plan, P = 1:

| | Mon | Tue | Wed | Thu | Fri | Sat | Sun | | Mon | Tue | Wed | Thu | Fri | Sat | Sun |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Week 1** | - | - | D | D | D | - | D | | - | - | D | D | D | - | - |
| **Week 2** | D | D | - | - | N | N | - | | D | D | N | - | - | D | D |
| **Week 3** | N | N | N | N | - | D | N | | N | N | - | N | N | N | N |

Uninformed search looks for *a* goal, not the *best* one. Optimising the soft constraints needs
the evaluation function (local search or branch and bound, later topics).

With **2 employees** nobody is ever off, so a 7-day work block is unavoidable and the instance
is infeasible. BFS, DFS and IDDFS all exhaust the tree and prove it.

## Search tree

The full tree has 6⁷ leaves, too many to draw. The tree below is the **solution-path tree**: at
every level all 6 children of the node on the solution path are shown, and only that node is
expanded. It has 43 nodes, and 20 of the 42 children are pruned (red, dashed) by a hard
constraint. That is backtracking at work. The solution path is green and the goal is dark green.

```mermaid
flowchart TD
    n0["empty plan"]
    n1["Mon<br/>W1: -<br/>W2: D<br/>W3: N"]
    n0 -->|"-DN"| n1
    n7["Mon..Tue<br/>W1: - -<br/>W2: D D<br/>W3: N N"]
    n1 -->|"-DN"| n7
    n13["Mon..Wed<br/>W1: - - -<br/>W2: D D D<br/>W3: N N N"]
    n7 -->|"-DN"| n13
    n14["Mon..Wed<br/>W1: - - -<br/>W2: D D N<br/>W3: N N D"]
    n7 -->|"-ND"| n14
    n15["Mon..Wed<br/>W1: - - D<br/>W2: D D -<br/>W3: N N N"]
    n7 -->|"D-N"| n15
    n19["Mon..Thu<br/>W1: - - D -<br/>W2: D D - D<br/>W3: N N N N"]
    n15 -->|"-DN"| n19
    n20["Mon..Thu<br/>W1: - - D -<br/>W2: D D - N<br/>W3: N N N D"]
    n15 -->|"-ND"| n20
    n21["Mon..Thu<br/>W1: - - D D<br/>W2: D D - -<br/>W3: N N N N"]
    n15 -->|"D-N"| n21
    n25["Mon..Fri<br/>W1: - - D D -<br/>W2: D D - - D<br/>W3: N N N N N"]
    n21 -->|"-DN"| n25
    n26["Mon..Fri<br/>W1: - - D D -<br/>W2: D D - - N<br/>W3: N N N N D"]
    n21 -->|"-ND"| n26
    n27["Mon..Fri<br/>W1: - - D D D<br/>W2: D D - - -<br/>W3: N N N N N"]
    n21 -->|"D-N"| n27
    n28["Mon..Fri<br/>W1: - - D D D<br/>W2: D D - - N<br/>W3: N N N N -"]
    n21 -->|"DN-"| n28
    n31["Mon..Sat<br/>W1: - - D D D -<br/>W2: D D - - N D<br/>W3: N N N N - N"]
    n28 -->|"-DN"| n31
    n32["Mon..Sat<br/>W1: - - D D D -<br/>W2: D D - - N N<br/>W3: N N N N - D"]
    n28 -->|"-ND"| n32
    n37["Mon..Sun<br/>W1: - - D D D - -<br/>W2: D D - - N N D<br/>W3: N N N N - D N"]
    n32 -->|"-DN"| n37
    n38["Mon..Sun<br/>W1: - - D D D - -<br/>W2: D D - - N N N<br/>W3: N N N N - D D"]
    n32 -->|"-ND"| n38
    n39["Mon..Sun<br/>W1: - - D D D - D<br/>W2: D D - - N N -<br/>W3: N N N N - D N"]
    n32 -->|"D-N"| n39
    n40["Mon..Sun<br/>W1: - - D D D - D<br/>W2: D D - - N N N<br/>W3: N N N N - D -"]
    n32 -->|"DN-"| n40
    n41["Mon..Sun<br/>W1: - - D D D - N<br/>W2: D D - - N N -<br/>W3: N N N N - D D"]
    n32 -->|"N-D"| n41
    n42["Mon..Sun<br/>W1: - - D D D - N<br/>W2: D D - - N N D<br/>W3: N N N N - D -"]
    n32 -->|"ND-"| n42
    n33["Mon..Sat<br/>W1: - - D D D D<br/>W2: D D - - N -<br/>W3: N N N N - N"]
    n28 -->|"D-N"| n33
    n34["Mon..Sat<br/>W1: - - D D D D<br/>W2: D D - - N N<br/>W3: N N N N - -"]
    n28 -->|"DN-"| n34
    n35["Mon..Sat<br/>W1: - - D D D N<br/>W2: D D - - N -<br/>W3: N N N N - D"]
    n28 -->|"N-D"| n35
    n36["Mon..Sat<br/>W1: - - D D D N<br/>W2: D D - - N D<br/>W3: N N N N - -"]
    n28 -->|"ND-"| n36
    n29["Mon..Fri<br/>W1: - - D D N<br/>W2: D D - - -<br/>W3: N N N N D"]
    n21 -->|"N-D"| n29
    n30["Mon..Fri<br/>W1: - - D D N<br/>W2: D D - - D<br/>W3: N N N N -"]
    n21 -->|"ND-"| n30
    n22["Mon..Thu<br/>W1: - - D D<br/>W2: D D - N<br/>W3: N N N -"]
    n15 -->|"DN-"| n22
    n23["Mon..Thu<br/>W1: - - D N<br/>W2: D D - -<br/>W3: N N N D"]
    n15 -->|"N-D"| n23
    n24["Mon..Thu<br/>W1: - - D N<br/>W2: D D - D<br/>W3: N N N -"]
    n15 -->|"ND-"| n24
    n16["Mon..Wed<br/>W1: - - D<br/>W2: D D N<br/>W3: N N -"]
    n7 -->|"DN-"| n16
    n17["Mon..Wed<br/>W1: - - N<br/>W2: D D -<br/>W3: N N D"]
    n7 -->|"N-D"| n17
    n18["Mon..Wed<br/>W1: - - N<br/>W2: D D D<br/>W3: N N -"]
    n7 -->|"ND-"| n18
    n8["Mon..Tue<br/>W1: - -<br/>W2: D N<br/>W3: N D"]
    n1 -->|"-ND"| n8
    n9["Mon..Tue<br/>W1: - D<br/>W2: D -<br/>W3: N N"]
    n1 -->|"D-N"| n9
    n10["Mon..Tue<br/>W1: - D<br/>W2: D N<br/>W3: N -"]
    n1 -->|"DN-"| n10
    n11["Mon..Tue<br/>W1: - N<br/>W2: D -<br/>W3: N D"]
    n1 -->|"N-D"| n11
    n12["Mon..Tue<br/>W1: - N<br/>W2: D D<br/>W3: N -"]
    n1 -->|"ND-"| n12
    n2["Mon<br/>W1: -<br/>W2: N<br/>W3: D"]
    n0 -->|"-ND"| n2
    n3["Mon<br/>W1: D<br/>W2: -<br/>W3: N"]
    n0 -->|"D-N"| n3
    n4["Mon<br/>W1: D<br/>W2: N<br/>W3: -"]
    n0 -->|"DN-"| n4
    n5["Mon<br/>W1: N<br/>W2: -<br/>W3: D"]
    n0 -->|"N-D"| n5
    n6["Mon<br/>W1: N<br/>W2: D<br/>W3: -"]
    n0 -->|"ND-"| n6
    classDef goal fill:#b7e4c7,stroke:#1b4332,stroke-width:3px,color:#000
    classDef path fill:#d8f3dc,stroke:#2d6a4f,stroke-width:3px,color:#000
    classDef invalid fill:#ffccd5,stroke:#c9184a,stroke-dasharray:4,color:#000
    classDef repeated fill:#e9ecef,stroke:#868e96,stroke-dasharray:4,color:#555
    class n39 goal
    class n0,n1,n7,n15,n21,n28,n32 path
    class n13,n14,n19,n20,n26,n27,n31,n37,n38,n40,n41,n42,n33,n35,n36,n29,n23,n17,n8,n11 invalid
```

## BFS, DFS and IDDFS

UI default instance (3 employees, longest work block 5, node budget 200,000):

| | BFS | DFS | IDDFS |
|---|---:|---:|---:|
| plan found at depth | 7 | 7 | 7 |
| nodes visited | 2,060 | **11** | 3,252 (8 iterations) |
| peak frontier (memory) | 1,290 | 16 | 16 |
| soft penalty of the plan | 7 | 7 | 7 |

Worst case with b = 6 and d = m = 7:
- **BFS and DFS** visit up to 1 + 6 + … + 6⁷ = 335,923 nodes.
- **IDDFS** visits up to 8·1 + 7·6 + … + 1·6⁷ = 403,106 nodes, only about 20 % more, because
  most nodes sit on the last level.
- **Memory:** BFS stores up to 6⁷ = 279,936 nodes; DFS and IDDFS store only 6·7 = 42.

Every goal is at depth 7 and there are many of them, so **DFS** (backtracking) is the right
uninformed strategy.
