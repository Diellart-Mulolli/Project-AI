"""Training run for Torso Decompositions: a long, resumable optimisation of the ESA graphs.

"Training" here means search, not machine learning: the run keeps a Pareto archive (the best
width found for every t, with an order that reaches it), improves it round after round with the
metaheuristics of localsearch/methods.py, and saves it after every improvement. The next run
starts from the saved archive, so every run continues where the last one stopped.

Each round
  1. targets: 20 thresholds spread over t, plus the t of every point currently submitted
  2. one independent search per target, in parallel worker processes, with the local search
     methods of the course (section 5): the method rotates between simulated annealing, tabu
     search and hill climbing; each starts from the best order known for its target
  3. the workers' points are merged into the archive
  4. the 20 submitted points are chosen by an exact dynamic program that maximises their
     hypervolume (the greedy choice of torso_decompositions.py is only a heuristic)

On the GPU (--gpu, gpu.py, CUDA through CuPy in the project venv) the same archive is improved by
simulated annealing chains, hill climbing chains and a tabu walker per target, whose proposals,
for every target at once, are evaluated by one kernel launch: thousands of orders per second
instead of a few per core. It loads and saves the
same files, so CPU and GPU runs can take turns on a graph (never both at once).

Files, per graph, in problems/torso_decompositions/results/
  <graph>.json             the archive: front points, their orders, the best 20, the history
  <graph>.submission.json  the 20 decision vectors in the challenge's JSON format

Usage
  python3 problems/torso_decompositions/train.py easy --minutes 20
  python3 problems/torso_decompositions/train.py easy medium hard --minutes 30 --workers 5
  python3 problems/torso_decompositions/train.py easy --report        # the saved state, no run
  ../.venv/bin/python problems/torso_decompositions/train.py hard --gpu --minutes 30
"""
import argparse
import json
import multiprocessing as mp
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from problems.torso_decompositions import torso_decompositions as td      # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, RESULTS = os.path.join(HERE, "data"), os.path.join(HERE, "results")
PROBLEM_IDS = {"easy": "small-graph", "medium": "medium-graph", "hard": "large-graph"}
TASK_BUDGET = {"easy": 1500, "medium": 400, "hard": 80}          # evaluations per search task
STARTS = {"easy": 200, "medium": 40, "hard": 16}                 # randomised min-degree orders at the start
CYCLE = ("sa", "tabu", "sa", "hc")


# ---------------------------------------------------------------- the exact best 20

def best_subset(points, k, ref):
    """The k points of a front with the largest hypervolume, by dynamic programming.

    Sorted by t, the chosen points form a staircase, and point i contributes
    (t of the next chosen point - t_i) * (r_w - w_i). g[c][i] = the best hypervolume of c points
    whose leftmost is i; g[1][i] = (r_t - t_i)(r_w - w_i), g[c][i] = max over j > i of
    (t_j - t_i)(r_w - w_i) + g[c-1][j]. O(k m^2) for m front points."""
    rt, rw = ref
    pts = sorted((t, min(w, td.WIDTH_CAP)) for t, w in points if t < rt and min(w, td.WIDTH_CAP) < rw)
    front, last = [], None
    for t, w in pts:
        if last is None or w < last:
            front.append((t, w))
            last = w
    m = len(front)
    if m <= k:
        return front
    ts = [t for t, _ in front]
    hs = [rw - w for _, w in front]
    g = [(rt - ts[i]) * hs[i] for i in range(m)]
    choice = []                                    # choice[c][i] = the next chosen point after i
    for _ in range(2, k + 1):
        new, nxt = [float("-inf")] * m, [None] * m
        for i in range(m):
            best, arg = float("-inf"), None
            for j in range(i + 1, m):
                if g[j] == float("-inf"):
                    continue
                value = (ts[j] - ts[i]) * hs[i] + g[j]
                if value > best:
                    best, arg = value, j
            new[i], nxt[i] = best, arg
        choice.append(nxt)
        g = new
    i = max(range(m), key=lambda x: g[x])
    chosen = [i]
    for nxt in reversed(choice):
        i = nxt[i]
        chosen.append(i)
    return [front[i] for i in chosen]


# ---------------------------------------------------------------- the archive on disk

def load_state(name, graph):
    path = os.path.join(RESULTS, f"{name}.json")
    archive = td.Archive(graph.n)
    state = {"rounds": 0, "gpu_generations": 0, "evaluations": 0, "seconds": 0.0, "history": []}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            saved = json.load(fh)
        orders = saved["orders"]
        if saved.get("scoring_version") == 2:
            for t, w, k in saved["front"]:
                archive.best[t] = (w, tuple(orders[k]))
        else:
            # Old checkpoints ignored ESA's early abort before t. Rebuild from orders.
            for order in orders:
                archive.add(td.Order(graph, order))
        fill_gaps(archive)
        state.update({k: saved[k] for k in state if k in saved})
    return archive, state


def fill_gaps(archive):
    """Every t gets the best width of any t' <= t (a torso of the same order with t' <= t
    only shrinks), so a target always has an order to start from."""
    best = None
    for t in range(archive.n):
        entry = archive.best[t]
        if best is not None and (entry is None or best[0] < entry[0]):
            archive.best[t] = best
        best = archive.best[t]


def save_state(name, graph, archive, state, chosen, hv20):
    os.makedirs(RESULTS, exist_ok=True)
    front = archive.front()
    orders, index = [], {}
    rows = []
    for t, w in front:
        order = archive.best[t][1]
        key = id(order)
        if key not in index:
            index[key] = len(orders)
            orders.append(list(order))
        rows.append([t, w, index[key]])
    data = {"scoring_version": 2, "graph": name, "n": graph.n, "m": graph.m, "ref": [graph.n, graph.n], "front": rows, "orders": orders,
            "chosen": chosen, "hv20": hv20, "hv_front": td.hypervolume(front, (graph.n, graph.n)), **state}
    tmp = os.path.join(RESULTS, f"{name}.json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"))
    os.replace(tmp, os.path.join(RESULTS, f"{name}.json"))
    vectors = [list(archive.best[t][1]) + [t] for t, _ in chosen]
    sub = os.path.join(RESULTS, f"{name}.submission.json")
    with open(sub + ".tmp", "w", encoding="utf-8") as fh:
        json.dump([{"decisionVector": vectors, "problem": PROBLEM_IDS[name], "challenge": "spoc-3-torso-decompositions"}], fh)
    os.replace(sub + ".tmp", sub)


# ---------------------------------------------------------------- worker processes

_GRAPH = None


def _init(path):
    global _GRAPH
    _GRAPH = td.Graph.read(path)


def _construct(seed):
    rng = random.Random(seed)
    o = td.Order(_GRAPH, td.min_degree_order(_GRAPH, rng))
    return td.front_of(o.width), o.order


def _search(task):
    target, method, start, budget, seed = task
    g, rng = _GRAPH, random.Random(seed)
    local = td.Archive(g.n)
    problem = td.TargetSearch(g, target, local)
    td.METHODS[method](td.Order(g, start), problem.neighbour, problem.score, rng, budget=budget)
    return [(t, local.best[t][0], local.best[t][1]) for t, _ in local.front()]


# ---------------------------------------------------------------- the training loop

def construct_phase(name, graph, archive, state, pool, seed):
    """The initial solutions: the min-degree order and randomised min-degree orders (ties broken
    at random), built in parallel; the archive keeps the best width of each t over all of them."""
    archive.add(td.Order(graph, td.min_degree_order(graph)))
    for front, order in pool.imap_unordered(_construct, [seed * 100_000 + i for i in range(STARTS[name])]):
        for t, w in front:
            if archive.best[t] is None or w < archive.best[t][0]:
                archive.best[t] = (w, order)
    fill_gaps(archive)
    state["evaluations"] += STARTS[name] + 1


def train(name, minutes, workers, seed=1, log=print):
    path = os.path.join(DATA, f"{name}.gr")
    graph = td.Graph.read(path)
    ref = (graph.n, graph.n)
    archive, state = load_state(name, graph)
    run_start = time.time()
    deadline = run_start + minutes * 60

    def merge(points):
        changed = 0
        for t, w, order in points:
            cur = archive.best[t]
            if cur is None or w < cur[0]:
                archive.best[t] = (w, order)
                changed += 1
        return changed

    def score():
        chosen = best_subset(archive.front(), 20, ref)
        return [list(p) for p in chosen], td.hypervolume(chosen, ref)

    with mp.get_context("fork").Pool(workers, initializer=_init, initargs=(path,)) as pool:
        if archive.best[0] is None:                               # first run: the construction phase
            construct_phase(name, graph, archive, state, pool, seed)
        chosen, hv20 = score()
        log(f"[{name}] start: HV(20) {hv20:,}, width(0) {archive.best[0][0]}, front {len(archive.front())} points, "
            f"{state['rounds']} rounds so far")
        save_state(name, graph, archive, state, chosen, hv20)
        t_round = time.time()
        while time.time() < deadline:
            r = state["rounds"]
            targets = sorted({i * graph.n // 20 for i in range(20)} | {t for t, _ in chosen})
            tasks = [(target, CYCLE[(r + k) % len(CYCLE)], archive.best[target][1], TASK_BUDGET[name],
                      seed * 1_000_003 + r * 1000 + k) for k, target in enumerate(targets)]
            improved = 0
            for points in pool.imap_unordered(_search, tasks):
                improved += merge(points)
            fill_gaps(archive)
            state["rounds"] = r + 1
            state["evaluations"] += len(tasks) * TASK_BUDGET[name]
            state["seconds"] = round(state["seconds"] + time.time() - t_round, 1)
            t_round = time.time()
            new_chosen, new_hv = score()
            gain = new_hv - hv20
            if new_hv > hv20:
                chosen, hv20 = new_chosen, new_hv
            state["history"].append([state["evaluations"], hv20, "cpu"])
            save_state(name, graph, archive, state, chosen, hv20)
            log(f"[{name}] round {state['rounds']}: HV(20) {hv20:,} ({'+' + format(gain, ',') if gain > 0 else 'no gain'}), "
                f"width(0) {archive.best[0][0]}, front {len(archive.front())}, {improved} better t's, "
                f"{state['evaluations']:,} evaluations, {time.time() - run_start:.0f} s")
    return hv20, chosen


def train_gpu(name, minutes, seed=1, targets=40, sa=24, hc=8, sample=32, workers=4, save_every=60, log=print):
    """The GPU run: generations of GpuSearch on 'targets' spread thresholds plus the t of every
    submitted point; every save_every seconds the exact best 20 are chosen again, the state is
    saved and the targets follow the new choice."""
    from problems.torso_decompositions import gpu            # needs CuPy (the project venv)
    path = os.path.join(DATA, f"{name}.gr")
    graph = td.Graph.read(path)
    ref = (graph.n, graph.n)
    archive, state = load_state(name, graph)
    if archive.best[0] is None:                               # no saved state: construct on the CPU
        with mp.get_context("fork").Pool(workers, initializer=_init, initargs=(path,)) as pool:
            construct_phase(name, graph, archive, state, pool, seed)

    def score():
        chosen = best_subset(archive.front(), 20, ref)
        return [list(p) for p in chosen], td.hypervolume(chosen, ref)

    chosen, hv20 = score()
    log(f"[{name}] GPU start: HV(20) {hv20:,}, width(0) {archive.best[0][0]}, front {len(archive.front())} points, "
        f"{state['evaluations']:,} evaluations so far")
    search = gpu.GpuSearch(graph, archive, seed=seed * 7919 + state["gpu_generations"], sa=sa, hc=hc, sample=sample,
                           log=log)
    run_start = time.time()
    deadline, last_save, run_evals = run_start + minutes * 60, run_start, 0
    while True:
        ts = sorted({i * graph.n // targets for i in range(targets)} | {t for t, _ in chosen})
        improved = 0
        while time.time() < deadline and time.time() - last_save < save_every:
            evaluated, better = search.generation(ts)
            fill_gaps(archive)
            improved += better
            run_evals += evaluated
            state["gpu_generations"] += 1
            state["evaluations"] += evaluated
        now = time.time()
        state["seconds"] = round(state["seconds"] + now - last_save, 1)
        last_save = now
        new_chosen, new_hv = score()
        gain = new_hv - hv20
        if new_hv > hv20:
            chosen, hv20 = new_chosen, new_hv
        state["history"].append([state["evaluations"], hv20, "gpu"])
        save_state(name, graph, archive, state, chosen, hv20)
        log(f"[{name}] GPU generation {state['gpu_generations']}: HV(20) {hv20:,} "
            f"({'+' + format(gain, ',') if gain > 0 else 'no gain'}), width(0) {archive.best[0][0]}, "
            f"front {len(archive.front())}, {improved} better t's, {state['evaluations']:,} evaluations, "
            f"{run_evals / (now - run_start):,.0f}/s, {search.accepted_worse:,} worse moves accepted (SA), "
            f"{now - run_start:.0f} s")
        if now >= deadline:
            return hv20, chosen


def report(name):
    path = os.path.join(RESULTS, f"{name}.json")
    if not os.path.exists(path):
        print(f"[{name}] no training state yet")
        return
    with open(path, encoding="utf-8") as fh:
        s = json.load(fh)
    print(f"[{name}] n={s['n']} m={s['m']}: HV(20) {s['hv20']:,} (front {s['hv_front']:,}), {len(s['front'])} front points, "
          f"{s['rounds']} rounds, {s['evaluations']:,} evaluations")
    print(f"  the 20 points: {s['chosen']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Resumable training run for Torso Decompositions")
    ap.add_argument("graphs", nargs="+", choices=list(PROBLEM_IDS))
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--report", action="store_true", help="print the saved state and stop")
    ap.add_argument("--gpu", action="store_true", help="evaluate on the NVIDIA GPU (gpu.py, needs CuPy)")
    ap.add_argument("--targets", type=int, default=40, help="GPU: spread target thresholds")
    ap.add_argument("--sa", type=int, default=24, help="GPU: simulated annealing chains per target")
    ap.add_argument("--hc", type=int, default=8, help="GPU: hill climbing chains per target")
    ap.add_argument("--sample", type=int, default=32, help="GPU: neighbours the tabu walker looks at per step")
    args = ap.parse_args(argv)
    for name in args.graphs:
        if args.report:
            report(name)
        elif args.gpu:
            train_gpu(name, args.minutes, args.seed, args.targets, args.sa, args.hc, args.sample, args.workers,
                      log=lambda s: print(s, flush=True))
        else:
            train(name, args.minutes, args.workers, args.seed, log=lambda s: print(s, flush=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
