"""Guest Seating - SAT (Detyra 2, task 2).

Seat 100 guests at 10 tables of 10 chairs. Some pairs of guests may not sit at the same
table, some pairs must sit at the same table, and at every table the difference between the
numbers of men and women may not exceed 3.

Assignment
  - define the SAT formula that solves the problem

SAT formula (G guests, T tables of S chairs, G = T * S, gender difference at most D)
  Variables   x[g,t] = guest g sits at table t                       G * T = 1,000
  (1) every guest at a table          (x[g,1] v ... v x[g,T])                    for every g
  (2) at most one table per guest     (-x[g,t] v -x[g,u])                        for t < u
  (3) at most S guests per table      sum_g x[g,t] <= S       sequential counter, for every t
      With (1)-(3) and G = T * S every table is full.
  (4) apart pairs (a, b)              (-x[a,t] v -x[b,t])                        for every t
  (5) together pairs (a, b)           (-x[a,t] v x[b,t]) and (x[a,t] v -x[b,t]) for every t
  (6) gender: at a full table |men - women| = |2 men - S| <= D, so
      ceil((S - D) / 2) <= men <= floor((S + D) / 2); for S = 10, D = 3: 4 <= men <= 6.
      Encoded as  sum_{g man} x[g,t] <= 6  and  sum_{g woman} x[g,t] <= 6      for every t
  The "+-3" is read per table: an overall difference would allow a table of 10 men.

Solving: our DPLL (unit propagation with two watched literals). Its value ordering seats the
next guest at the open table with the fewest guests of the same gender. The seating read off
the model is checked again against the instance, independently of the formula.

Instances: the assignment gives no guest lists, so a generator plants a valid seating, then
draws "apart" pairs from different tables and "together" pairs from the same table. --unsat
adds a chain of S + 1 guests that must sit together, which cannot fit at one table.

Usage
  python3 problems/guest_seating/guest_seating.py                       # 100 guests, 10 tables of 10
  python3 problems/guest_seating/guest_seating.py --apart 300 --together 60 --seed 2
  python3 problems/guest_seating/guest_seating.py --unsat               # DPLL proves it unsatisfiable
  python3 problems/guest_seating/guest_seating.py --dimacs seating.cnf  # write the formula as DIMACS
  python3 problems/guest_seating/guest_seating.py --save guests.txt     # write the instance as text
  python3 problems/guest_seating/guest_seating.py guests.txt            # read an instance
"""
import argparse
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)                    # make `sat` importable

from sat.cnf import CNF                         # noqa: E402
from sat.dpll import dpll                       # noqa: E402


class Instance:
    """Guests 0..G-1 (printed as M1..MG), tables 0..T-1 (printed as 1..T)."""

    def __init__(self, guests, tables, seats, men, apart=(), together=(), difference=3):
        if guests != tables * seats:
            raise ValueError("this model needs guests = tables x seats (every table full)")
        self.guests, self.tables, self.seats, self.difference = guests, tables, seats, difference
        self.men = frozenset(men)
        self.apart = [tuple(p) for p in apart]
        self.together = [tuple(p) for p in together]

    @property
    def men_range(self):
        s, d = self.seats, self.difference
        return math.ceil((s - d) / 2), math.floor((s + d) / 2)

    @classmethod
    def generate(cls, guests=100, tables=10, seats=10, difference=3, apart=150, together=30, seed=1):
        rng = random.Random(seed)
        lo, hi = math.ceil((seats - difference) / 2), math.floor((seats + difference) / 2)
        order = list(range(guests))
        rng.shuffle(order)
        planted, men = [], set()
        for t in range(tables):
            group = order[t * seats:(t + 1) * seats]
            planted.append(group)
            men.update(group[:rng.randint(lo, hi)])
        table_of = {g: t for t, group in enumerate(planted) for g in group}
        apart_pairs, together_pairs = set(), set()
        while len(apart_pairs) < apart:
            a, b = rng.sample(range(guests), 2)
            if table_of[a] != table_of[b]:
                apart_pairs.add((min(a, b), max(a, b)))
        while len(together_pairs) < together:
            group = rng.choice(planted)
            a, b = rng.sample(group, 2)
            together_pairs.add((min(a, b), max(a, b)))
        return cls(guests, tables, seats, men, sorted(apart_pairs), sorted(together_pairs), difference)

    def make_unsatisfiable(self):
        """Chain seats + 1 guests with 'together' pairs: they cannot fit at one table."""
        chain = list(range(self.seats + 1))
        self.together += [(chain[i], chain[i + 1]) for i in range(self.seats)]
        self.apart = [(a, b) for a, b in self.apart if not (a in chain and b in chain)]
        return self

    # ---- text format
    def to_text(self):
        lines = ["# guest seating: guests are numbered from 1",
                 f"guests {self.guests}", f"tables {self.tables}", f"seats {self.seats}",
                 f"difference {self.difference}",
                 "men " + " ".join(str(g + 1) for g in sorted(self.men))]
        lines += [f"apart {a + 1} {b + 1}" for a, b in self.apart]
        lines += [f"together {a + 1} {b + 1}" for a, b in self.together]
        return "\n".join(lines) + "\n"

    @classmethod
    def from_text(cls, text):
        info, men, apart, together = {}, [], [], []
        for line in text.splitlines():
            parts = line.split("#")[0].split()
            if not parts:
                continue
            key, nums = parts[0], [int(x) for x in parts[1:]]
            if key == "men":
                men += [g - 1 for g in nums]
            elif key == "apart":
                apart.append((nums[0] - 1, nums[1] - 1))
            elif key == "together":
                together.append((nums[0] - 1, nums[1] - 1))
            else:
                info[key] = nums[0]
        return cls(info["guests"], info["tables"], info["seats"], men, apart, together,
                   info.get("difference", 3))


def encode(inst):
    """The SAT formula: returns the CNF and x[g][t] -> variable."""
    cnf = CNF()
    x = [[cnf.var(f"x[M{g + 1},{t + 1}]") for t in range(inst.tables)] for g in range(inst.guests)]
    cnf.family("(1) every guest at a table")
    for g in range(inst.guests):
        cnf.at_least_one(x[g])
    cnf.family("(2) at most one table per guest")
    for g in range(inst.guests):
        cnf.at_most_one(x[g])
    cnf.family("(3) at most S guests per table")
    for t in range(inst.tables):
        cnf.at_most_k([x[g][t] for g in range(inst.guests)], inst.seats)
    cnf.family("(4) apart pairs")
    for a, b in inst.apart:
        for t in range(inst.tables):
            cnf.add([-x[a][t], -x[b][t]])
    cnf.family("(5) together pairs")
    for a, b in inst.together:
        for t in range(inst.tables):
            cnf.add([-x[a][t], x[b][t]])
            cnf.add([x[a][t], -x[b][t]])
    cnf.family("(6) gender balance")
    lo, hi = inst.men_range
    men = [g for g in range(inst.guests) if g in inst.men]
    women = [g for g in range(inst.guests) if g not in inst.men]
    for t in range(inst.tables):
        cnf.at_most_k([x[g][t] for g in men], hi)
        cnf.at_most_k([x[g][t] for g in women], inst.seats - lo)
    return cnf, x


def balanced_choice(inst, x):
    """DPLL value ordering: the next unseated guest goes to the open table with the fewest guests
    of the same gender, then the fewest guests."""
    def decide(value):
        count = [[0, 0] for _ in range(inst.tables)]
        waiting = None
        for g in range(inst.guests):
            seated = False
            for t in range(inst.tables):
                if value[x[g][t]]:
                    count[t][g in inst.men] += 1
                    seated = True
            if not seated and waiting is None:
                waiting = g
        if waiting is None:
            return None
        man = waiting in inst.men
        options = [t for t in range(inst.tables) if value[x[waiting][t]] is None]
        if not options:
            return None
        best = min(options, key=lambda t: (count[t][man], sum(count[t]), t))
        return x[waiting][best]
    return decide


def solve(inst, max_conflicts=200_000):
    cnf, x = encode(inst)
    res = dpll(cnf, decide=balanced_choice(inst, x), max_conflicts=max_conflicts)
    seating = decode(inst, x, res.model) if res.sat else None
    return cnf, res, seating


def decode(inst, x, model):
    return [next(t for t in range(inst.tables) if model[x[g][t]]) for g in range(inst.guests)]


def violations(inst, seating):
    """Check a seating against the instance itself, not against the formula."""
    bad = []
    lo, hi = inst.men_range
    for t in range(inst.tables):
        at = [g for g in range(inst.guests) if seating[g] == t]
        men = sum(1 for g in at if g in inst.men)
        if len(at) > inst.seats:
            bad.append(f"table {t + 1} has {len(at)} guests")
        if abs(men - (len(at) - men)) > inst.difference:
            bad.append(f"table {t + 1}: {men} men and {len(at) - men} women")
    bad += [f"M{a + 1} and M{b + 1} sit together" for a, b in inst.apart if seating[a] == seating[b]]
    bad += [f"M{a + 1} and M{b + 1} are apart" for a, b in inst.together if seating[a] != seating[b]]
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="Guest seating as SAT")
    ap.add_argument("file", nargs="?", help="instance in the text format (default: a generated one)")
    ap.add_argument("--guests", type=int, default=100)
    ap.add_argument("--tables", type=int, default=10)
    ap.add_argument("--seats", type=int, default=10)
    ap.add_argument("--difference", type=int, default=3)
    ap.add_argument("--apart", type=int, default=150, help="number of apart pairs (generator)")
    ap.add_argument("--together", type=int, default=30, help="number of together pairs (generator)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--unsat", action="store_true", help="add S + 1 guests that must sit together")
    ap.add_argument("--dimacs", metavar="FILE", help="write the formula in DIMACS format")
    ap.add_argument("--save", metavar="FILE", help="write the instance in the text format")
    args = ap.parse_args(argv)

    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            inst = Instance.from_text(fh.read())
    else:
        inst = Instance.generate(args.guests, args.tables, args.seats, args.difference,
                                 args.apart, args.together, args.seed)
    if args.unsat:
        inst.make_unsatisfiable()
    if args.save:
        with open(args.save, "w", encoding="utf-8") as fh:
            fh.write(inst.to_text())
        print(f"instance written to {args.save}")

    lo, hi = inst.men_range
    print(f"{inst.guests} guests ({len(inst.men)} men), {inst.tables} tables x {inst.seats} chairs, "
          f"{len(inst.apart)} apart pairs, {len(inst.together)} together pairs, {lo}-{hi} men per table")
    cnf, res, seating = solve(inst)
    print(f"\nSAT formula: {cnf.n_vars:,} variables ({inst.guests * inst.tables:,} x[g,t] + "
          f"{cnf.n_vars - inst.guests * inst.tables:,} counter variables), {len(cnf.clauses):,} clauses")
    for family, count in cnf.families.items():
        print(f"  {family:<36}{count:>8,}")
    if args.dimacs:
        with open(args.dimacs, "w", encoding="utf-8") as fh:
            fh.write(cnf.to_dimacs([f"guest seating: {inst.guests} guests, {inst.tables} tables",
                                    "variable (g-1)*T + t is x[g,t] (guest g at table t)"]))
        print(f"  written to {args.dimacs}")

    print(f"\nDPLL: {('SAT' if res.sat else 'UNSAT') if res.sat is not None else 'stopped'}, "
          f"{res.decisions:,} decisions, {res.propagations:,} propagations, {res.conflicts:,} conflicts, "
          f"{res.seconds:.2f} s")
    if seating:
        for t in range(inst.tables):
            at = [g for g in range(inst.guests) if seating[g] == t]
            men = sum(1 for g in at if g in inst.men)
            names = " ".join(f"M{g + 1}{'m' if g in inst.men else 'f'}" for g in at)
            print(f"  table {t + 1:>2} ({men} men, {len(at) - men} women): {names}")
        bad = violations(inst, seating)
        print("\nChecked against the instance: " + ("every condition holds" if not bad else "; ".join(bad)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
