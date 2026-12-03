# Torso Decompositions — Metaheuristics (local search)

Detyra 2, task 4 ([Detyra2.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md)).

ESA's Space Optimisation Competition SpOC 3 (GECCO 2024), challenge 1. The input is a graph.
Order its vertices and choose a threshold t: the last n − t vertices form the **torso**, and
the goal is a large torso with a small **width**.

Problem page: <https://optimise.esa.int/challenge/spoc-3-torso-decompositions/About>

**The assignment asks to:**
- solve the problem with metaheuristic algorithms.

Code: [torso_decompositions.py](torso_decompositions.py), the metaheuristics in
[localsearch/methods.py](../../localsearch/methods.py).

**Course lens** ([course README](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/README.md),
section 5, Metaheuristics: Local Search; full answers in [docs/theory.md](../../docs/theory.md#section-5-metaheuristics-local-search)):

| Learning outcome | Here |
|---|---|
| initial solution | min-degree order, plus orders with random tie-breaking |
| evaluation function | width(t\*) + (torso vertices at that width)/(n + 1) |
| neighbourhood | move one vertex to another position |
| why and when local search | n! orders, only the final order matters, no complete method can finish |
| Hill-Climbing | hill climbing with sideways moves and a patience limit |
| Genetic Algorithms | population 20, tournament selection, order crossover, mutation = one move |
| use local search for a problem | all methods on the ESA graphs with the same number of evaluations |

## Model and representation

| | |
|---|---|
| Decision vector | x = [p₁, …, pₙ, t]: an order of the n vertices (a permutation, a `list` of ints) and a threshold t ∈ {0, …, n − 1} |
| Orientation | an edge points from the vertex that comes first in the order to the later one |
| Fill | scan the order left to right; at vertex u, connect every two of its later neighbours that are not yet connected (the new edges count from then on) |
| Torso | the last n − t vertices; **size** = n − t, **width** = largest outdegree (after the fill) of a torso vertex |
| Graph | adjacency `set` per vertex; read from PACE `.gr` files (`p tw n m`, then `u v` per edge) |

This is the elimination game used for treewidth:
- with t = 0 the width is the width of the tree decomposition the order produces;
- the best width over all orders is the graph's treewidth, which is NP-hard to compute.

The torso relaxes that: the first t vertices are set aside, and only the rest must have a low
width. The fill those t vertices caused still counts against the torso.

## Objective functions

**ESA validator correction (3 December 2026).** The official evaluator aborts an order as
soon as any elimination degree exceeds 500, even before the selected threshold t. Such an
order has width 501 for every threshold. CPU and GPU scoring now apply this rule, and
version-2 training checkpoints rebuild older archives from their saved orders. Historical
results below predate this correction and must be revalidated before leaderboard comparison.

- **Two objectives, both minimised:** t (that is, maximise the torso size n − t) and the width.
  They conflict: a bigger torso holds more vertices whose outdegree counts.
- **There is no single best answer.** Up to 20 decision vectors are submitted, scored by the
  **hypervolume** they dominate up to a reference point (r_t, r_w):

  HV = Σᵢ (t_{i+1} − t_i)(r_w − w_i), points sorted by t, last t_{i+1} = r_t

  A width above 500 counts as 501. We use r = (n, n), as we read ESA's evaluator (`ref` in the
  code).
- **Every t counts the same.** HV is the sum over every t of (r_w − best width at t), so
  lowering the width over a long range of small t pays the most.

**One order gives the whole curve.** The fill and the outdegrees do not depend on t, so

width(t) = max(outdegree at positions t … n − 1)

a suffix maximum computed in one backward pass. The search is therefore over orders only;
t just picks points on an order's curve, and every evaluated order adds its whole curve to a
Pareto archive (the best width found for every t).

**Fast fill.** Instead of connecting all pairs of u's later neighbours N, give N − {v} to v,
the earliest vertex of N; when v is eliminated it passes them on. The outdegrees are the same
as with the literal procedure (a test compares both on 200 random graphs), in
O(n + edges + fill) time.

Example from the problem page (`--example`), order [0, 1, 2, 4, 5, 3, 6, 8, 9, 7]:

| | the page's order | min-degree order |
|---|---|---|
| outdegree by position | 2 2 2 3 2 2 2 2 1 0 | 1 1 1 1 1 1 1 1 1 0 |
| width(t), t = 0 … 9 | 3 3 3 3 2 2 2 2 1 0 | 1 1 1 1 1 1 1 1 1 0 |
| t = 6 | size 4, width **2** (as on the page) | size 4, width 1 |
| non-dominated points | (0,3) (4,2) (8,1) (9,0) | (0,1) (9,0) |
| hypervolume, r = (10, 10) | 79 | **91** |

## Landscape

- **Size:** n! orders. For the small ESA graph, n = 1,357, so exhaustive search is impossible.
- **Plateaus:** the width is a maximum, so most moves do not change it. A plain
  width-based score is flat almost everywhere, which is why the score below adds a tie-breaker.
- **Neighbourhood:** move one vertex to another position (n(n − 1) neighbours).

## Algorithms: metaheuristics

| Step | What it does |
|---|---|
| Construction | **min-degree ordering**: repeatedly eliminate the vertex with the fewest neighbours (adding its fill), the classic treewidth heuristic; plus `--starts` orders with random tie-breaking. All their curves go into the archive |
| Targets | 20 thresholds t\* = 0, n/20, 2n/20, …; one run per target, each starting from the best order known for that t\* |
| Score | width(t\*) + (torso vertices with that width) / (n + 1): the second term breaks ties, so taking one vertex off the maximum counts as progress although the width is unchanged |
| Move | take one vertex to another position; half of the moves pick a torso vertex with the maximum outdegree |
| Methods | **hill climbing** (accepts equal or better; stops after 200 neighbours without a strict improvement), **simulated annealing** (accepts a worse neighbour with probability e^(−Δ/T), T from 1 to 0.01), **tabu search** (best of 10 sampled neighbours, the moved vertex tabu for 7 steps, aspiration), **genetic algorithm** (population 20: the best order for t\* and 19 randomised starts; tournament of 3; order crossover OX keeps a slice of one parent and fills the rest in the other parent's order; mutation = one move with probability 0.3; the 2 best survive) |
| Answer | from the archive, the 20 points that together give the largest hypervolume (greedy), written as the challenge's JSON with `--submit` |

All three methods get the same number of score evaluations.

## Results

### ESA graphs

Data in [data/](data/README.md) (esa/SpOC3, GPL-3.0). Reference point (n, n). "Best 20" is the
hypervolume of the 20 points actually submitted.

**easy.gr** (`small-graph`, 1,357 vertices, 2,280 edges), 300 randomised starts, 10,000
evaluations per method:

| | Evaluations | Front points | Hypervolume | Best 20 | width(0) | Seconds |
|---|---|---|---|---|---|---|
| min-degree | 1 | 21 | 1,814,519 | 1,814,518 | 20 | 0.0 |
| + 300 randomised | 301 | 20 | 1,815,856 | 1,815,856 | 19 | 2.4 |
| then hill climbing | 10,000 | 20 | 1,815,878 | 1,815,878 | 19 | 7.9 |
| then simulated annealing | 10,000 | 20 | 1,815,918 | 1,815,918 | 19 | 16.4 |
| then tabu search | 10,000 | 20 | 1,815,877 | 1,815,877 | 19 | 16.0 |
| then genetic algorithm | 10,000 | 20 | **1,816,675** | **1,816,675** | 19 | 23.8 |

**medium.gr** (`medium-graph`, 1,399 vertices, 13,799 edges), 40 randomised starts, 4,000
evaluations per method:

| | Evaluations | Front points | Hypervolume | Best 20 | width(0) | Seconds |
|---|---|---|---|---|---|---|
| min-degree | 1 | 286 | 1,599,241 | 1,597,151 | 285 | 0.0 |
| + 40 randomised | 41 | 272 | 1,614,928 | 1,613,040 | 271 | 11.4 |
| then hill climbing | 4,000 | 272 | 1,615,232 | 1,613,284 | 271 | 34.3 |
| then simulated annealing | 4,000 | 272 | 1,615,183 | 1,613,244 | 271 | 34.1 |
| then tabu search | 4,000 | 272 | 1,615,090 | 1,613,159 | 271 | 32.4 |
| then genetic algorithm | 4,000 | 272 | **1,618,330** | **1,616,404** | 271 | 46.1 |

Commands:
`python3 problems/torso_decompositions/torso_decompositions.py --graph problems/torso_decompositions/data/easy.gr --starts 300 --budget 10000 --submit easy.json`
(medium: `--starts 40 --budget 4000`).

Both submissions were checked independently: every vector is a permutation plus a valid t, and
recomputing the 20 points gives the same hypervolume (for easy, with the literal fill
procedure).

What the numbers say:
- **width(0) carries the score.** Hypervolume is almost n × (n − width(0)): on medium, the
  first point covers t = 0 … 1,081.
- **The randomised starts do most of the work.** Breaking min-degree's ties at random lowered
  width(0) from 20 to 19 on easy and from 285 to 271 on medium. That is +1,337 and +15,889 in
  hypervolume.
- **Single moves add little.** After the starts, hill climbing, annealing and tabu search add
  +21 to +62 on easy and +119 to +244 on medium. They improve the steps of the staircase, but
  never width(0).
- **Why:** the width is a maximum over hundreds of vertices, and one move of one vertex seldom
  lowers it. The tie-breaking score turns that plateau into a slope, but a slow one.
- **The genetic algorithm is the best method on both graphs:** +819 on easy and +3,364 on
  medium, with the same number of evaluations. Order crossover recombines whole blocks of two
  good orders, a jump single moves cannot make, and moves the steps of the staircase far left
  (medium: width 263 at t = 1,001 instead of 267 at t = 1,082).
- **None of them lowers width(0)** after the starts. A better constructive heuristic, such as
  min-fill, would be the next step for that point.

### A random graph

A random connected graph with 300 vertices and 749 edges (`python3 …/torso_decompositions.py
--budget 3000`, 30 randomised starts by default), r = (300, 300):

| | Evaluations | Front points | Hypervolume | Best 20 | width(0) |
|---|---|---|---|---|---|
| min-degree | 1 | 85 | 68,370 | 68,221 | 84 |
| + 30 randomised | 31 | 82 | 69,021 | 68,881 | 81 |
| then hill climbing | 3,000 | 82 | 69,114 | 68,971 | 81 |
| then simulated annealing | 3,000 | 82 | **69,147** | **69,004** | 81 |
| then tabu search | 3,000 | 82 | 69,119 | 68,974 | 81 |
| then genetic algorithm | 3,000 | 82 | 69,058 | 68,919 | 81 |

- **Same picture as on the ESA graphs:** the width only drops near the end of the order, where
  the torso gets small, and the randomised starts give most of the gain.
- **One difference:** here the genetic algorithm does **not** win (annealing does). Its first
  generation comes from only 30 starts, and the graph is small. On the ESA graphs, with 300 and
  40 starts, crossover has more varied good orders to combine. A method's ranking depends on
  the instance and the settings, which is why the methods are compared on equal budgets.
