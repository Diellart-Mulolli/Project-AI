"""Metaheuristics: hill climbing, simulated annealing and tabu search.

All three minimise score(state) by moving to neighbouring states. They work on any problem
that provides
  neighbour(state, rng) -> (move, new_state)   one random neighbour; `move` names what changed
                                                (tabu search forbids recently moved items)
  score(state) -> number                        lower is better

Hill climbing       take a random neighbour when it is not worse (equal scores are accepted,
                    so the search can walk along plateaus); stop after `patience` neighbours in
                    a row without a strict improvement
Simulated annealing take a better neighbour always and a worse one with probability
                    exp(-delta / T); the temperature T falls geometrically from t_start to t_end,
                    so early on the search can leave local minima and at the end it settles
Tabu search         look at `sample` random neighbours and move to the best one whose moved item
                    is not tabu, even when it is worse; the moved item stays tabu for `tenure`
                    steps; a tabu move is still allowed when it beats the best score so far
                    (aspiration)
Genetic algorithm  a population instead of one state: each generation keeps the `elite` best,
                    and fills up with children of two parents chosen by tournament (the best
                    of `tournament` random individuals), made by `crossover` and changed by a
                    mutation (one neighbour step) with probability `mutation`
Every method keeps the best state it has seen and counts score evaluations, so methods can be
compared with the same evaluation budget.
"""
import math
import time


class Result:
    def __init__(self, method):
        self.method = method
        self.best = None
        self.best_score = math.inf
        self.evaluations = 0
        self.accepted_worse = 0
        self.history = []               # best score after each evaluation
        self.seconds = 0.0

    def see(self, state, value):
        self.evaluations += 1
        if value < self.best_score:
            self.best, self.best_score = state, value
        self.history.append(self.best_score)

    def __repr__(self):
        return (f"Result({self.method}, best={self.best_score:.4f}, evaluations={self.evaluations}, "
                f"accepted_worse={self.accepted_worse}, {self.seconds:.2f} s)")


def hill_climbing(start, neighbour, score, rng, budget=1000, patience=200):
    t0 = time.perf_counter()
    res = Result("hill climbing")
    current, cur = start, score(start)
    res.see(current, cur)
    stale = 0
    while res.evaluations < budget and stale < patience:
        _, cand = neighbour(current, rng)
        value = score(cand)
        res.see(cand, value)
        stale = 0 if value < cur else stale + 1
        if value <= cur:
            current, cur = cand, value
    res.seconds = time.perf_counter() - t0
    return res


def simulated_annealing(start, neighbour, score, rng, budget=1000, t_start=1.0, t_end=0.01):
    t0 = time.perf_counter()
    res = Result("simulated annealing")
    current, cur = start, score(start)
    res.see(current, cur)
    steps = max(budget - 1, 1)
    cooling = (t_end / t_start) ** (1 / steps)
    temp = t_start
    while res.evaluations < budget:
        _, cand = neighbour(current, rng)
        value = score(cand)
        res.see(cand, value)
        delta = value - cur
        if delta <= 0 or rng.random() < math.exp(-delta / temp):
            if delta > 0:
                res.accepted_worse += 1
            current, cur = cand, value
        temp *= cooling
    res.seconds = time.perf_counter() - t0
    return res


def tabu_search(start, neighbour, score, rng, budget=1000, sample=10, tenure=7):
    t0 = time.perf_counter()
    res = Result("tabu search")
    current, cur = start, score(start)
    res.see(current, cur)
    tabu = {}                           # moved item -> last step at which it is tabu
    step = 0
    while res.evaluations < budget:
        step += 1
        best_move = None
        for _ in range(min(sample, budget - res.evaluations)):
            move, cand = neighbour(current, rng)
            value = score(cand)
            res.see(cand, value)
            allowed = tabu.get(move, 0) < step or value < res.best_score     # aspiration
            if allowed and (best_move is None or value < best_move[2]):
                best_move = (move, cand, value)
        if best_move is None:
            continue
        move, cand, value = best_move
        if value > cur:
            res.accepted_worse += 1
        current, cur = cand, value
        tabu[move] = step + tenure
    res.seconds = time.perf_counter() - t0
    return res


def genetic_algorithm(start, neighbour, score, rng, budget=1000, crossover=None, population=None,
                      size=20, tournament=3, mutation=0.3, elite=2):
    """`population` = the first generation (default: `start` and random neighbours of it);
    `crossover(a, b, rng)` makes a child of two parents (default: a copy of the first)."""
    t0 = time.perf_counter()
    res = Result("genetic algorithm")
    pop = list(population or [start])[:size]
    while len(pop) < size:
        pop.append(neighbour(rng.choice(pop), rng)[1])
    scored = []
    for x in pop:
        if res.evaluations >= budget:
            break
        value = score(x)
        res.see(x, value)
        scored.append((value, x))

    def pick():
        group = rng.sample(scored, min(tournament, len(scored)))
        return min(group, key=lambda p: p[0])[1]

    while res.evaluations < budget:
        ranked = sorted(scored, key=lambda p: p[0])
        new = ranked[:elite]
        while len(new) < size and res.evaluations < budget:
            child = crossover(pick(), pick(), rng) if crossover else pick()
            if rng.random() < mutation:
                child = neighbour(child, rng)[1]
            value = score(child)
            res.see(child, value)
            new.append((value, child))
        scored = new
    res.seconds = time.perf_counter() - t0
    return res


METHODS = {"hc": hill_climbing, "sa": simulated_annealing, "tabu": tabu_search, "ga": genetic_algorithm}
