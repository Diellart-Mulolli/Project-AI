"""Torso Decompositions on an NVIDIA GPU (CUDA through CuPy). Optional: needs the project venv.

    python3 -m venv .venv && .venv/bin/pip install cupy-cuda12x nvidia-cuda-nvrtc-cu12 \\
        nvidia-cuda-runtime-cu12 nvidia-cuda-cccl-cu12
    .venv/bin/python problems/torso_decompositions/train.py medium --gpu --minutes 20

The evaluation kernel: one warp (32 threads) per candidate order.
  1. pos[v] = position of v in the order
  2. row[i] = bitset of the later neighbours of the vertex at position i, bits = positions
     (each thread builds the rows of its own positions, so there are no write conflicts)
  3. for i = 0 .. n-1, all 32 threads together:
       outdegree[i] = popcount(row[i])                      (warp reduction)
       first        = the lowest set bit of row[i]          (warp min reduction)
       row[first]  |= row[i] without bit `first`            (the fast fill: hand the later
                                                             neighbours to the earliest one)
     row[i] is final when step i starts, because only earlier steps write to it.
Memory: n * ceil(n/32) words per candidate (hard: 0.74 MB), so batches of a few thousand fit in
8 GB.

The search around it (GpuSearch) uses only the course's local search methods (section 5:
simulated annealing, tabu search, hill climbing), many walkers per target threshold, with the
proposals of every walker of every target evaluated in one kernel launch.
"""
import math
import os
import random
import sys
import time

import numpy as np
import cupy as cp

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from problems.torso_decompositions import torso_decompositions as td      # noqa: E402

KERNEL = r'''
#define INT_MAX 0x7fffffff
extern "C" __global__ void eliminate(const int* __restrict__ offs, const int* __restrict__ nbrs,
                                     const int* __restrict__ orders, const int n, const int W,
                                     int* __restrict__ posbuf, unsigned int* __restrict__ rows,
                                     int* __restrict__ out)
{
    const int b = blockIdx.x, lane = threadIdx.x;
    const int* order = orders + (size_t)b * n;
    int* pos = posbuf + (size_t)b * n;
    unsigned int* R = rows + (size_t)b * n * W;
    int* o = out + (size_t)b * n;

    for (int i = lane; i < n; i += 32) pos[order[i]] = i;
    for (size_t k = lane; k < (size_t)n * W; k += 32) R[k] = 0u;
    __syncwarp();
    for (int i = lane; i < n; i += 32) {                 // later neighbours, by position
        const int v = order[i];
        unsigned int* row = R + (size_t)i * W;
        for (int e = offs[v]; e < offs[v + 1]; ++e) {
            const int p = pos[nbrs[e]];
            if (p > i) row[p >> 5] |= 1u << (p & 31);
        }
    }
    __syncwarp();
    for (int i = 0; i < n; ++i) {                        // the elimination, one vertex at a time
        unsigned int* row = R + (size_t)i * W;
        int cnt = 0, first = INT_MAX;
        for (int w = lane; w < W; w += 32) {
            const unsigned int x = row[w];
            cnt += __popc(x);
            if (x && first == INT_MAX) first = (w << 5) + __ffs(x) - 1;
        }
        for (int off = 16; off; off >>= 1) {
            cnt += __shfl_down_sync(0xffffffffu, cnt, off);
            first = min(first, __shfl_down_sync(0xffffffffu, first, off));
        }
        cnt = __shfl_sync(0xffffffffu, cnt, 0);
        first = __shfl_sync(0xffffffffu, first, 0);
        if (lane == 0) o[i] = cnt;
        if (cnt > 1) {
            unsigned int* dst = R + (size_t)first * W;
            const int fw = first >> 5;
            const unsigned int fbit = 1u << (first & 31);
            for (int w = lane; w < W; w += 32) {
                unsigned int x = row[w];
                if (w == fw) x &= ~fbit;
                dst[w] |= x;
            }
        }
        __syncwarp();
    }
}
'''


class GpuEvaluator:
    """Outdegrees (by position) of many orders at once."""

    def __init__(self, graph, max_batch=2048):
        self.n, self.W = graph.n, (graph.n + 31) // 32
        offs = np.zeros(graph.n + 1, dtype=np.int32)
        for v in range(graph.n):
            offs[v + 1] = offs[v] + len(graph.adj[v])
        nbrs = np.fromiter((w for v in range(graph.n) for w in sorted(graph.adj[v])), dtype=np.int32, count=int(offs[-1]))
        self.offs, self.nbrs = cp.asarray(offs), cp.asarray(nbrs)
        self.kernel = cp.RawKernel(KERNEL, "eliminate")
        free = cp.cuda.runtime.memGetInfo()[0]
        per = self.n * self.W * 4 + self.n * 12
        self.max_batch = int(max(1, min(max_batch, (free * 0.6) // per)))

    def outdegrees(self, orders):
        orders = np.ascontiguousarray(orders, dtype=np.int32)
        out = np.empty_like(orders)
        for start in range(0, len(orders), self.max_batch):
            chunk = orders[start:start + self.max_batch]
            B = len(chunk)
            d_orders = cp.asarray(chunk)
            pos = cp.empty((B, self.n), dtype=cp.int32)
            rows = cp.empty((B, self.n, self.W), dtype=cp.uint32)
            d_out = cp.empty((B, self.n), dtype=cp.int32)
            self.kernel((B,), (32,), (self.offs, self.nbrs, d_orders, np.int32(self.n), np.int32(self.W), pos, rows, d_out))
            out[start:start + B] = cp.asnumpy(d_out)
        return out


def widths(out):
    """Suffix maxima, with ESA's early abort applied to the entire order."""
    result = np.maximum.accumulate(out[:, ::-1], axis=1)[:, ::-1].copy()
    result[np.any(out >= td.WIDTH_CAP, axis=1)] = td.WIDTH_CAP
    return result


def move(order, i, j):
    """The neighbourhood: take the vertex at position i out and put it back at position j."""
    v = order[i]
    return np.insert(np.delete(order, i), j, v)


class Walker:
    """One local search walker on one target: its current order, curve and score."""
    __slots__ = ("kind", "order", "out", "width", "score", "best", "step", "temp", "tabu", "stale", "reseed")

    def __init__(self, kind, order, out, width, score, step=0):
        self.kind, self.order, self.out, self.width, self.score = kind, order, out, width, score
        self.best, self.step, self.temp, self.tabu, self.stale = score, step, None, {}, 0
        self.reseed = False


class GpuSearch:
    """Simulated annealing, hill climbing and tabu search per target threshold t*, the moves and
    the score of the CPU search (TargetSearch), with all proposals evaluated on the GPU at once.

    per target, per generation
      sa   chains:  one neighbour each; accepted if not worse, or with probability e^(-delta/T);
                    T falls geometrically from t_start to t_end over `cycle` steps, then the chain
                    restarts (reheats) from the best order known for t*
      hc   chains:  one neighbour each; accepted if not worse (sideways moves on plateaus);
                    after `patience` steps without a better score, restart from the best order
      tabu walker:  `sample` neighbours; moves to the best one whose moved vertex is not tabu,
                    even a worse one; the moved vertex stays tabu for `tenure` steps unless the
                    move beats the walker's best (aspiration)
    Every evaluated order offers its whole width curve to the archive (all t at once)."""

    def __init__(self, graph, archive, seed=1, sa=24, hc=8, sample=32, tenure=7, t_start=1.0, t_end=0.01,
                 cycle=400, patience=200, log=print):
        self.graph, self.n, self.archive = graph, graph.n, archive
        self.rng = random.Random(seed)
        self.sa, self.hc, self.sample, self.tenure = sa, hc, sample, tenure
        self.t_start, self.cooling, self.cycle, self.patience = t_start, (t_end / t_start) ** (1 / cycle), cycle, patience
        self.ev = GpuEvaluator(graph)
        self.walkers = {}                             # t -> [Walker]
        self.evaluations = 0
        self.accepted_worse = 0
        log(f"GPU: {cp.cuda.runtime.getDeviceProperties(0)['name'].decode()}, batch up to {self.ev.max_batch} orders; "
            f"per target {sa} SA + {hc} hill climbing chains + 1 tabu walker ({sample} neighbours)")

    def score(self, t, out, width):
        w = int(width[t])
        return w + int(np.count_nonzero(out[t:] == w)) / (self.n + 1)

    def evaluate(self, orders):
        """Evaluate, then offer every curve to the archive. Returns (orders, out, width, t's improved)."""
        orders = np.stack(orders)
        out = self.ev.outdegrees(orders)
        width = widths(out)
        self.evaluations += len(orders)
        col = width.argmin(axis=0)
        best = width[col, np.arange(self.n)]
        cur = np.array([e[0] if e is not None else 1 << 30 for e in self.archive.best])
        better = np.flatnonzero(best < cur)
        as_tuple = {}
        for t in better:
            c = int(col[t])
            if c not in as_tuple:
                as_tuple[c] = tuple(orders[c].tolist())
            self.archive.best[t] = (int(best[t]), as_tuple[c])
        return orders, out, width, len(better)

    def neighbour(self, w, t):
        """Move one vertex; half the time a torso vertex of maximum outdegree. Returns (vertex, order)."""
        rng = self.rng
        if rng.random() < 0.5:
            culprits = np.flatnonzero(w.out[t:] == w.width[t]) + t
            i = int(culprits[rng.randrange(len(culprits))])
        else:
            i = rng.randrange(self.n)
        j = rng.randrange(self.n - 1)
        j += j >= i
        return int(w.order[i]), move(w.order, i, j)

    def restart(self, w, order, out, width, sc):
        """Reheat / restart from the best order known for the target (from the archive)."""
        w.order, w.out, w.width, w.score = order, out, width, sc
        w.best, w.step, w.stale, w.tabu, w.reseed = sc, 0, 0, {}, False
        w.temp = self.t_start

    def generation(self, targets):
        rng = self.rng
        batch, slots = [], []                         # slots[k] = (t, walker or None, vertex)
        for t in targets:
            if t not in self.walkers:                 # a new target: evaluate its best order first
                batch.append(np.asarray(self.archive.best[t][1], dtype=np.int32))
                slots.append((t, None, None))
                continue
            for w in self.walkers[t]:
                if w.reseed:                          # the restart order is evaluated like a proposal
                    batch.append(np.asarray(self.archive.best[t][1], dtype=np.int32))
                    slots.append((t, w, "reseed"))
                    continue
                for _ in range(self.sample if w.kind == "tabu" else 1):
                    v, child = self.neighbour(w, t)
                    batch.append(child)
                    slots.append((t, w, v))
        orders, out, width, improved = self.evaluate(batch)
        proposals = {}
        for k, (t, w, v) in enumerate(slots):
            sc = self.score(t, out[k], width[k])
            if w is None:                             # create the walkers of a new target
                ws = []
                for kind, count in (("sa", self.sa), ("hc", self.hc), ("tabu", 1)):
                    for c in range(count):
                        x = Walker(kind, orders[k], out[k], width[k], sc)
                        x.temp = self.t_start * self.cooling ** (c * self.cycle // max(1, count))   # staggered
                        ws.append(x)
                self.walkers[t] = ws
                continue
            proposals.setdefault(id(w), (w, t, []))[2].append((sc, k, v))
        for w, t, props in proposals.values():
            if props[0][2] == "reseed":
                sc, k, _ = props[0]
                self.restart(w, orders[k], out[k], width[k], sc)
                continue
            if w.kind == "tabu":
                w.step += 1
                ok = [p for p in props if w.tabu.get(p[2], 0) <= w.step or p[0] < w.best]
                sc, k, v = min(ok or props)
                w.tabu[v] = w.step + self.tenure
                self._take(w, orders[k], out[k], width[k], sc)
                w.reseed = w.stale >= 5 * self.patience
                continue
            sc, k, v = props[0]
            delta = sc - w.score
            if w.kind == "sa":
                take = delta <= 0 or rng.random() < math.exp(-delta / w.temp)
                if take and delta > 0:
                    self.accepted_worse += 1
                w.temp *= self.cooling
                w.step += 1
            else:
                take = delta <= 0
            if take:
                self._take(w, orders[k], out[k], width[k], sc)
            else:
                w.stale += 1
            if w.kind == "sa":
                w.reseed = w.temp < self.t_start * self.cooling ** self.cycle    # cooled down: reheat
            else:
                w.reseed = w.stale >= self.patience                             # stuck: restart
        return len(batch), improved

    @staticmethod
    def _take(w, order, out, width, sc):
        w.stale = 0 if sc < w.best else w.stale + 1
        w.best = min(w.best, sc)
        w.order, w.out, w.width, w.score = order, out, width, sc
