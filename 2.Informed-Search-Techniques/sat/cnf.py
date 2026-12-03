"""CNF formulas: variables, clauses, cardinality constraints and DIMACS.

A literal is a non-zero int: +v is variable v, -v its negation (as in DIMACS).

Cardinality constraints
  at_most_one(xs)   pairwise: for every pair (-a v -b); n(n-1)/2 clauses, no new variables
  at_most_k(xs, k)  sequential counter (Sinz 2005): s[i][j] = "at least j of x_1..x_i are
                    true", for i < n and j <= k; O(n k) clauses and new variables, and unit
                    propagation alone keeps it consistent
  at_least_k(xs, k) at_most_k of the negations, with bound n - k
"""


class CNF:
    def __init__(self):
        self.n_vars = 0
        self.clauses = []
        self.names = {}                 # variable -> readable name (only for named variables)
        self.families = {}              # family label -> number of clauses, for the statistics
        self.family_of = []             # clause index -> its family label
        self.owners = []                # (first var, last var, label, part): who owns helper variables
        self._family = "clauses"

    # ---- variables and clauses
    def var(self, name=None):
        self.n_vars += 1
        if name is not None:
            self.names[self.n_vars] = name
        return self.n_vars

    def family(self, label):
        """Count the next clauses under `label` (used for the clause table)."""
        self._family = label
        return self

    def add(self, clause):
        clause = list(clause)
        if not clause:
            raise ValueError("empty clause")
        self.clauses.append(clause)
        self.family_of.append(self._family)
        self.families[self._family] = self.families.get(self._family, 0) + 1

    # ---- cardinality constraints
    def at_least_one(self, lits):
        self.add(lits)

    def at_most_one(self, lits):
        lits = list(lits)
        for i in range(len(lits)):
            for j in range(i + 1, len(lits)):
                self.add([-lits[i], -lits[j]])

    def exactly_one(self, lits):
        self.at_least_one(lits)
        self.at_most_one(lits)

    def at_most_k(self, lits, k):
        xs = list(lits)
        n = len(xs)
        if k >= n:
            return
        if k <= 0:
            for x in xs:
                self.add([-x])
            return
        s = [[self.var() for _ in range(k)] for _ in range(n - 1)]     # s[i][j]: >= j+1 true among x_0..x_i
        self.add([-xs[0], s[0][0]])
        for j in range(1, k):
            self.add([-s[0][j]])
        for i in range(1, n - 1):
            self.add([-xs[i], s[i][0]])
            self.add([-s[i - 1][0], s[i][0]])
            for j in range(1, k):
                self.add([-xs[i], -s[i - 1][j - 1], s[i][j]])
                self.add([-s[i - 1][j], s[i][j]])
            self.add([-xs[i], -s[i - 1][k - 1]])
        self.add([-xs[n - 1], -s[n - 2][k - 1]])

    def at_least_k(self, lits, k):
        lits = list(lits)
        if k <= 0:
            return
        if k > len(lits):
            raise ValueError("at_least_k with k > number of literals can never hold")
        self.at_most_k([-x for x in lits], len(lits) - k)

    # ---- checking and output
    def satisfied_by(self, model):
        """model: dict or list indexed by variable -> bool."""
        return all(any((lit > 0) == bool(model[abs(lit)]) for lit in clause) for clause in self.clauses)

    def to_dimacs(self, comments=()):
        lines = [f"c {c}" for c in comments]
        lines.append(f"p cnf {self.n_vars} {len(self.clauses)}")
        lines += [" ".join(map(str, clause)) + " 0" for clause in self.clauses]
        return "\n".join(lines) + "\n"

    @classmethod
    def from_dimacs(cls, text):
        cnf, current = cls(), []
        for line in text.splitlines():
            line = line.strip()
            if not line or line[0] in "c%":
                continue
            if line.startswith("p"):
                cnf.n_vars = int(line.split()[2])
                continue
            for tok in line.split():
                lit = int(tok)
                if lit == 0:
                    if current:
                        cnf.add(current)
                    current = []
                else:
                    current.append(lit)
                    cnf.n_vars = max(cnf.n_vars, abs(lit))
        if current:
            cnf.add(current)
        return cnf
