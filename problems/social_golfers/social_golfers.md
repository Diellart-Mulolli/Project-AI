# Social Golfers Problem — DFS with backtracking

32 golfers play golf once a week, always in groups of 4. For how many weeks can they
play so that no two golfers play in the same group more than once?
General form: schedule `n = g × p` golfers in `g` groups of `p` for `w` weeks.

```bash
python3 problems/social_golfers/social_golfers.py                # how many weeks can DFS schedule? (32 = 8 x 4)
python3 problems/social_golfers/social_golfers.py --weeks 6      # exactly 6 weeks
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

## Results (32 golfers, 8 groups of 4)

| weeks | result | nodes | time |
|---:|---|---:|---:|
| 1–3 | solved | ≤ 105 | 0.00 s |
| 4 | solved | 155,796 | 0.3 s |
| 5 | solved | 256,210 | 0.5 s |
| 6 | **solved** | 374,166 | 0.9 s |
| 7 | not found | 400,000,000 | ≈ 10 min (budget used up) |

```
Week  1: 0,1,2,3 | 4,7,10,13 | 5,8,11,14 | 6,9,12,15 | 16,19,20,21 | 17,22,23,24 | 18,25,26,27 | 28,29,30,31
Week  2: 0,4,5,6 | 1,7,11,15 | 2,8,10,16 | 3,9,13,17 | 12,14,18,28 | 19,22,25,29 | 20,23,26,30 | 21,24,27,31
Week  3: 0,7,8,9 | 1,4,12,16 | 2,5,13,18 | 3,6,10,14 | 11,19,23,31 | 15,22,27,30 | 17,21,26,29 | 20,24,25,28
Week  4: 0,10,11,12 | 1,5,9,19 | 2,4,14,17 | 3,7,16,24 | 6,21,25,30 | 8,15,26,28 | 13,23,27,29 | 18,20,22,31
Week  5: 0,13,14,15 | 1,6,8,17 | 2,7,12,27 | 3,4,20,29 | 5,10,23,25 | 9,16,26,31 | 11,21,22,28 | 18,19,24,30
Week  6: 0,16,17,18 | 1,10,20,27 | 2,6,19,28 | 3,5,12,30 | 4,15,21,23 | 7,14,22,26 | 8,13,25,31 | 9,11,24,29
```

**Answer.** In theory the golfers can play for at most **10 weeks**, and a 10-week schedule is
known to exist (CSPLib problem 010). Plain DFS finds 6 weeks in under a second. For 7 or more
weeks, a bad choice made in an early week is only discovered weeks later. Chronological
backtracking then has to work through every combination in between ("thrashing"). This is the
expected limit of an uninformed technique: it has no information about which early choice was
wrong.
