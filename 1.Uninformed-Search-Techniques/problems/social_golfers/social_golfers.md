# Social Golfers Problem — DFS with backtracking

32 golfers play golf once a week, always in groups of 4. For how many weeks can they
play so that no two golfers play in the same group more than once?
General form: schedule `n = g × p` golfers in `g` groups of `p` for `w` weeks.

```bash
python3 problems/social_golfers/social_golfers.py                # how many weeks can DFS schedule? (32 = 8 x 4)
python3 problems/social_golfers/social_golfers.py --weeks 6      # exactly 6 weeks
python3 problems/social_golfers/social_golfers.py --weeks 7 --restarts             # 7 weeks: DFS with restarts
python3 problems/social_golfers/social_golfers.py --weeks 7 --restarts --seed 4    # other random numbers
python3 problems/social_golfers/social_golfers.py -g 4 -p 4      # 16 golfers, 4 groups of 4
python3 problems/social_golfers/social_golfers.py --landscape    # search-space size
```

## Model and representation

| | |
|---|---|
| **Variables** | `x[w][k][s]`: the golfer in week `w`, group `k`, seat `s` (`w < W`, `k < 8`, `s < 4`) → `32·W` variables |
| **Domain** | `D = {0, 1, …, 31}` |
| **C1** | every golfer plays exactly once per week (each week is a partition of the 32 golfers) |
| **C2** | two golfers share a group at most once over all weeks |
| **State** | the partial schedule, plus `met[i]`: a bitmask of the golfers `i` has already played with |
| **Initial state** | empty schedule (only golfer 0's groups are fixed, see below) |
| **Action** | put a golfer in the next free seat: week by week, group by group, seat by seat |
| **Goal test** | all `W` weeks are full and C1 and C2 hold |

**Symmetry breaking.** Every solution has a huge number of copies:
`32! · W! · (8!)^W · (4!)^(8W)`. These come from renaming golfers, reordering weeks,
reordering groups and reordering seats. The search fixes these choices once, so it never
explores the same schedule twice. This only removes duplicates; it is not a heuristic:
- Golfer 0 meets 3 new golfers every week, so after renaming, golfer 0's group in week `w` is
  `{0, 3w+1, 3w+2, 3w+3}`. Group 0 of every week is therefore fixed.
- The seats in a group are in increasing order.
- Each group starts with the lowest golfer not yet placed that week.

## Objective function

For a fixed number of weeks `W`, a schedule `S` is scored by the number of repeated meetings:

```
f(S) = Σ_{i<j} max(0, meet_S(i, j) − 1)        meet_S(i, j) = weeks in which i and j share a group
```

`f(S) = 0` means the schedule is valid. The full problem is to **maximise `W`** subject to `f(S) = 0`.

## Landscape

Output of `python3 problems/social_golfers/social_golfers.py --landscape`:

| Representation | Size of the search space (W = 10) |
|---|---|
| raw variables `32^(32·W)` | ≈ 10^481.6 |
| one permutation per week `(32!)^W` | ≈ 10^354.2 |
| one partition per week `P^W`, `P = 32!/((4!)^8·8!) = 59,287,247,761,257,140,625` | ≈ 10^197.7 |
| golfer 0's group fixed `P'^W`, `P' = 28!/((4!)^7·7!)` | ≈ 10^161.2 |

**Upper bound on the number of weeks.** Each week, a golfer meets `p − 1 = 3` new golfers, and
there are only 31 others. So `w ≤ ⌊31/3⌋ = 10`. Counting pairs gives the same bound: one week
uses `8·C(4,2) = 48` pairs, there are `C(32,2) = 496` pairs, and 10 weeks use 480 of them,
while 11 weeks would need 528 > 496.

## Algorithm: DFS with backtracking

```
dfs(week, group, seat):
    if the schedule is full: return SUCCESS
    for each golfer q allowed in this seat (not placed this week, has not met the group, > previous seat):
        place q, update met[]
        if the group is full and some unplaced golfer can no longer complete a group: undo (prune)
        elif dfs(next seat) succeeds: return SUCCESS
        undo q                          # backtrack
    return FAIL
```

`met[]` and the "used this week" sets are bitmasks, so checking a golfer takes a few bit operations.

### DFS with restarts (`--restarts`)

With the fixed order (lowest golfer first), DFS cannot finish 7 weeks: after 400 million nodes
it is still trying the last groups of week 6. It is stuck in one huge subtree with no solution
in it. Chronological backtracking only changes the newest seats, so it never goes back far
enough to undo the early choice that caused the dead end ("thrashing").

DFS with restarts keeps the same tree, the same constraint checks and the same backtracking,
and changes two things:
- At every node the allowed golfers are tried in a **random order** instead of lowest first.
- A run that uses up `--cutoff` nodes (default 20,000) is **abandoned**, and a new DFS starts
  from the root with new random numbers.

```
for r = 0, 1, 2, …:
    order ← random order with seed (seed, r)
    result ← dfs(root) with at most cutoff nodes      # the DFS above
    if result is a schedule: return it
    if the run ended before the cutoff: return FAIL   # the whole tree was searched
```

It is still **uninformed**. The order comes from a random number generator with a fixed seed;
no state is scored or compared, and no golfer is preferred because it looks better. A
different seed gives different runs, and the same seed always gives the same run.

The price is completeness. A run that is cut off proves nothing, so if no solution exists,
restarts only end when a run finishes below the cutoff or the time limit runs out. Plain DFS
proves infeasibility on its own. Restarts work because a few thousand nodes are enough to see
that a run is stuck, and a fresh random run often lands in a subtree that does hold a solution.

## Results (32 golfers, 8 groups of 4)

| weeks | method | result | nodes | time |
|---:|---|---|---:|---:|
| 1–3 | DFS | solved | ≤ 105 | 0.00 s |
| 4 | DFS | solved | 155,796 | 0.3 s |
| 5 | DFS | solved | 256,210 | 0.5 s |
| 6 | DFS | solved | 374,166 | 0.9 s |
| 7 | DFS | not found | 400,000,000 | ≈ 10 min (budget used up) |
| 7 | DFS + restarts, seed 1 | **solved** | 49,398 (2 restarts) | 0.2 s |
| 7 | DFS + restarts, seeds 1–5 | solved by every seed | 26,801 – 177,367 | ≤ 0.4 s |
| 8 | DFS + restarts, 12 runs | not found | ≈ 1.8 billion (cutoffs 2,000 – 50,000) | 9 min each |

7 weeks, found by `--weeks 7 --restarts` (seed 1), f(S) = 0:

```
Week  1: 0,1,2,3 | 4,13,25,27 | 5,14,20,28 | 6,9,30,31 | 7,12,17,29 | 8,15,22,23 | 10,18,19,24 | 11,16,21,26
Week  2: 0,4,5,6 | 1,21,28,29 | 2,7,16,19 | 3,22,26,31 | 8,20,25,30 | 9,11,13,18 | 10,15,17,27 | 12,14,23,24
Week  3: 0,7,8,9 | 1,4,10,14 | 2,20,23,29 | 3,6,13,17 | 5,26,27,30 | 11,15,19,28 | 12,18,21,31 | 16,22,24,25
Week  4: 0,10,11,12 | 1,15,16,20 | 2,5,8,17 | 3,18,27,28 | 4,22,29,30 | 6,19,23,26 | 7,13,24,31 | 9,14,21,25
Week  5: 0,13,14,15 | 1,7,18,30 | 2,4,28,31 | 3,19,25,29 | 5,10,21,23 | 6,11,20,22 | 8,12,16,27 | 9,17,24,26
Week  6: 0,16,17,18 | 1,8,11,24 | 2,13,21,30 | 3,4,9,23 | 5,15,29,31 | 6,12,25,28 | 7,10,20,26 | 14,19,22,27
Week  7: 0,19,20,21 | 1,5,13,22 | 2,9,12,15 | 3,7,11,14 | 4,8,18,26 | 6,24,27,29 | 10,16,28,30 | 17,23,25,31
```

**Answer.** In theory the golfers can play for at most **10 weeks**, and a 10-week schedule is
known to exist (CSPLib problem 010). Our uninformed search gets to **7 weeks**:
- Plain DFS with backtracking finds 6 weeks in under a second.
- For 7 weeks it thrashes: a bad choice made in an early week only shows up weeks later, and
  chronological backtracking has to work through every combination in between.
- DFS with restarts, which is the same blind DFS with a random order and a node cutoff, finds
  7 weeks in under half a second for every seed tried.
- For 8 weeks, 12 restart runs of 9 minutes each (≈ 1.8 billion nodes) found nothing. The
  deepest runs complete 7 of the 8 weeks.

The 8 to 10 weeks need more than blind search. Local search with an evaluation function
(Dotú and Van Hentenryck) is one way. Constructions from algebra are another: the 2-dimensional
subspaces of GF(2)⁵ give 9 weeks, and Aguado found the 10-week schedule in 2004. Both are later
course topics, or outside the course.
