# Guest Seating — SAT

Detyra 2, task 2 ([Detyra2.md](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/Detyra2.md)).

Seat 100 guests at 10 tables of 10 chairs. Some pairs of guests may not sit at the same table,
some guests must sit at the same table, and the gender difference may not exceed ±3.

**The assignment asks to:**
- define the SAT formula that solves the problem.

Code: [guest_seating.py](guest_seating.py); CNF, DPLL and WalkSAT in [sat/](../../sat/cnf.py).

## Model and representation

- **Data:** G = 100 guests (M1 … M100, each a man or a woman), T = 10 tables of S = 10 chairs,
  a list of *apart* pairs, a list of *together* pairs, and D = 3.
- **Reading of "±3":** at **each table**, |men − women| ≤ 3. A rule for the whole party would
  allow a table of 10 men, which is clearly not meant.
- **Variables:** x[g,t] is true when guest g sits at table t: G·T = **1,000** Boolean variables.
  A seating is the table of each guest; it is read from a model as the t with x[g,t] true.

## SAT formula

| # | Condition | Clauses | Count (100 guests) |
|---|---|---|---|
| 1 | every guest sits at a table | (x[g,1] ∨ … ∨ x[g,T]) for every g | 100 |
| 2 | at most one table per guest | (¬x[g,t] ∨ ¬x[g,u]) for every g and t < u | 4,500 |
| 3 | at most S guests per table | Σ_g x[g,t] ≤ S, sequential counter, for every t | 20,690 |
| 4 | apart pair (a, b) | (¬x[a,t] ∨ ¬x[b,t]) for every t | 10 per pair |
| 5 | together pair (a, b) | (¬x[a,t] ∨ x[b,t]) ∧ (x[a,t] ∨ ¬x[b,t]) for every t | 20 per pair |
| 6 | gender balance | Σ_{g man} x[g,t] ≤ 6 and Σ_{g woman} x[g,t] ≤ 6 for every t | 12,620 |

- **Why (6) is enough:** with (1)–(3) and G = T·S every table is full, so
  |men − women| = |2·men − S| ≤ D gives ⌈(S − D)/2⌉ ≤ men ≤ ⌊(S + D)/2⌋, that is
  **4 ≤ men ≤ 6**. "At most 6 women" is the same as "at least 4 men".
- **Sequential counter (Sinz 2005)** for Σ x_i ≤ k:
  - new variables s[i][j] mean "at least j of x_1 … x_i are true";
  - clauses: (¬x_i ∨ s[i][1]), (¬s[i−1][j] ∨ s[i][j]), (¬x_i ∨ ¬s[i−1][j−1] ∨ s[i][j]) and
    (¬x_i ∨ ¬s[i−1][k]);
  - this takes O(n·k) clauses instead of the C(n, k+1) clauses of the direct encoding, and unit
    propagation alone keeps it consistent.
- **Formula size:** for the default instance (150 apart and 30 together pairs) it has 16,780
  variables (1,000 x[g,t] plus 15,780 counter variables) and 40,010 clauses.
- **DIMACS:** `--dimacs FILE` writes the formula, so any SAT solver can check it.

## Landscape

There are 2^1,000 assignments of the x variables, and 10^100 seatings that respect (1) and (2).
The together pairs shrink this space sharply: a pair acts like one guest. Every model
corresponds to exactly one seating.

## Solving

[sat/dpll.py](../../sat/dpll.py) is DPLL: unit propagation with two watched literals, and
chronological backtracking that tries the other value of the newest decision.

Its **value ordering** is the only problem-specific part: the next unseated guest goes to the
open table with the fewest guests of the same gender. That ordering keeps the tables balanced,
so the gender limit seldom fails late.

Every seating read off a model is checked again against the instance, independently of the
formula. [sat/walksat.py](../../sat/walksat.py) (local search) is also there, but the
counter variables make this formula a poor fit for it.

Instances: the assignment gives no guest lists, so a generator plants a valid seating, then
draws apart pairs from different tables and together pairs from the same table. `--unsat` adds
a chain of S + 1 = 11 guests who must sit together; they cannot fit at one table.

## Results

| Instance | Result | Decisions | Conflicts | Time |
|---|---|---|---|---|
| 100 guests, 150 apart, 30 together (default) | SAT, every condition holds | 1,044 | 0 | 0.65 s |
| 100 guests, 400 apart, 80 together (seed 3) | SAT, every condition holds | 26,332 | 25,392 | 15 s |
| default + 11 guests chained together (`--unsat`) | UNSAT | 9 | 10 | 0.03 s |

On the UNSAT instance:
1. The first decision seats guest 1.
2. Propagation then pulls the whole chain of 11 guests to the same table, which overflows the
   counter.
3. DPLL tries each of the 10 tables this way, then reports UNSAT.
