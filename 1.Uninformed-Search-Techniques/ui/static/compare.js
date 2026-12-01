// BFS vs DFS vs IDDFS in a modal: one card per strategy (result and statistics, best value
// starred) and a large chart of the frontier size (= memory) against the nodes visited, with
// axes, log / linear scales, end markers and a hover read-out of all three strategies.

const CMP = ["bfs", "dfs", "ids"];
const CMP_NAME = { bfs: "BFS", dfs: "DFS", ids: "IDDFS" };
const CMP_FRONTIER = { bfs: "FIFO queue", dfs: "LIFO stack", ids: "LIFO stack + depth limit" };
const CMP_ROWS = [                                  // [label, stat key, lower is better?]
  ["Solution depth", "solution_depth", true],
  ["Nodes visited", "expanded", true],
  ["Peak frontier (memory)", "max_frontier", true],
  ["Nodes generated", "generated", null],
  ["Pruned by constraints", "pruned", null],
  ["Repeated states skipped", "repeated", null],
  ["Dead ends", "dead_ends", null],
  ["Time (ms)", "time_ms", true],
  ["Iterations", "iterations", null],
];
const SVGNS = "http://www.w3.org/2000/svg";

class CompareView {
  constructor() {
    this.scale = { x: "log", y: "log" };
    this.box = document.getElementById("cmp-chart-wrap");
    this.svg = document.getElementById("cmp-chart");
    this.tip = document.getElementById("cmp-tip");
    for (const b of document.querySelectorAll("#cmp-scale button")) {
      b.onclick = () => {
        this.scale[b.dataset.axis] = b.dataset.scale;
        for (const o of document.querySelectorAll(`#cmp-scale button[data-axis="${b.dataset.axis}"]`)) {
          o.classList.toggle("on", o === b);
        }
        this.drawChart();
      };
    }
    this.svg.addEventListener("pointermove", (e) => this.hover(e));
    this.svg.addEventListener("pointerleave", () => this.hover(null));
    new ResizeObserver(() => { if (this.isOpen()) this.drawChart(); }).observe(this.box);
  }

  isOpen() { return document.getElementById("cmp-overlay").classList.contains("on"); }

  open(data, model, subtitle) {
    this.data = data;
    this.model = model;
    document.getElementById("cmp-sub").textContent = subtitle;
    this.renderCards();
    this.renderNotes();
    document.getElementById("cmp-overlay").classList.add("on");
    requestAnimationFrame(() => this.drawChart());
    setTimeout(() => this.drawChart(), 60);             // also when animation frames are paused
  }

  close() { document.getElementById("cmp-overlay").classList.remove("on"); this.hover(null); }

  // ------------------------------------------------------------ cards
  renderCards() {
    const d = this.data;
    const found = CMP.filter((k) => d[k].stats.found);
    const best = {};
    for (const [, key, lower] of CMP_ROWS) {
      if (!lower || !found.length) continue;
      const vals = found.map((k) => d[k].stats[key]).filter((v) => v !== null && v !== undefined);
      if (vals.length) best[key] = Math.min(...vals);
    }
    const cards = CMP.map((k) => {
      const s = d[k].stats;
      const [icon, verdict, why] = s.found ? ["✓", "goal found", `at depth ${s.solution_depth.toLocaleString("en")}`]
        : s.exhausted ? ["∅", "no solution", "the whole space was searched"]
        : ["✗", "stopped", s.frontier_limit_hit ? "frontier passed 500,000 nodes (memory)" : "node budget used up"];
      const rows = CMP_ROWS.filter(([, key]) => s[key] !== undefined && s[key] !== null).map(([label, key]) => {
        const isBest = s.found && best[key] !== undefined && s[key] === best[key] && found.length > 1;
        return `<tr><td>${label}</td><td class="${isBest ? "best" : ""}">${s[key].toLocaleString("en")}${isBest ? " ★" : ""}</td></tr>`;
      }).join("");
      const card = document.createElement("div");
      card.className = `cmp-card ${k}`;
      card.innerHTML = `<div class="cmp-card-head"><b>${CMP_NAME[k]}</b><span class="muted">${CMP_FRONTIER[k]}</span></div>
        <div class="cmp-verdict ${s.found ? "ok" : s.exhausted ? "none" : "bad"}"><span>${icon}</span>${verdict}
          <small>${why}</small></div><table>${rows}</table>`;
      return card;
    });
    document.getElementById("cmp-cards").replaceChildren(...cards);
  }

  renderNotes() {
    const list = (items) => `<ul>${items.map((t) => `<li>${t}</li>`).join("")}</ul>`;
    document.getElementById("cmp-notes").innerHTML =
      `<h4>Reading the chart</h4>${list([
        "Each line is the <b>frontier size</b> (nodes waiting in memory) after every visited node.",
        "<b>BFS</b> keeps a whole level in its queue, so its line climbs with the width of the tree.",
        "<b>DFS</b> keeps one path and its siblings, so its line stays low.",
        "<b>IDDFS</b> restarts at every depth limit, so its line is a saw-tooth: one tooth per iteration.",
        "A line ends where the strategy stopped: ✓ goal found, ∅ space exhausted, ✗ budget or memory limit.",
        "Use the <b>log</b> scales to compare runs of very different lengths; ★ marks the best value among the strategies that found a goal.",
      ])}<h4>On this problem</h4>${list(this.model.strategies)}`;
  }

  // ------------------------------------------------------------ chart
  geometry() {
    const W = Math.max(200, this.box.clientWidth), H = Math.max(160, this.box.clientHeight);
    const M = { l: 70, r: 110, t: 18, b: 46 };
    const series = Object.fromEntries(CMP.map((k) => [k, this.data[k].series]));
    const maxX = Math.max(2, ...CMP.map((k) => this.data[k].stats.expanded));
    const maxY = Math.max(1, ...CMP.flatMap((k) => series[k].map((p) => p[1])));
    const xs = this.scale.x === "log"
      ? (x) => M.l + (W - M.l - M.r) * Math.log10(Math.max(1, x)) / Math.log10(maxX)
      : (x) => M.l + (W - M.l - M.r) * x / maxX;
    const ys = this.scale.y === "log"
      ? (y) => H - M.b - (H - M.t - M.b) * Math.log10(1 + y) / Math.log10(1 + maxY)
      : (y) => H - M.b - (H - M.t - M.b) * y / maxY;
    const xInv = this.scale.x === "log"
      ? (px) => Math.pow(10, ((px - M.l) / (W - M.l - M.r)) * Math.log10(maxX))
      : (px) => ((px - M.l) / (W - M.l - M.r)) * maxX;
    return { W, H, M, series, maxX, maxY, xs, ys, xInv };
  }

  ticks(max, kind) {
    if (kind === "log") {
      const t = [];
      for (let p = 1; p <= max * 1.0001; p *= 10) t.push(p);
      return t;
    }
    const raw = max / 5, mag = Math.pow(10, Math.floor(Math.log10(raw))), r = raw / mag;
    const step = (r <= 1 ? 1 : r <= 2 ? 2 : r <= 5 ? 5 : 10) * mag;
    const t = [];
    for (let v = 0; v <= max * 1.0001; v += step) t.push(v);
    return t;
  }

  drawChart() {
    if (!this.data) return;
    const g = this.geometry();
    this.g = g;
    const { W, H, M, xs, ys } = g;
    const svg = this.svg;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.replaceChildren();
    const add = (tag, attrs, text, parent = svg) => {
      const n = document.createElementNS(SVGNS, tag);
      for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
      if (text !== undefined) n.textContent = text;
      parent.append(n);
      return n;
    };
    const short = (v) => (v >= 1e6 ? `${+(v / 1e6).toFixed(1)}M` : v >= 1e3 ? `${+(v / 1e3).toFixed(1)}k` : `${+v.toFixed(0)}`);

    // grid, ticks, axis titles
    const yTicks = this.ticks(g.maxY, this.scale.y);
    if (this.scale.y === "log") yTicks.unshift(0);
    for (const v of yTicks) {
      const y = ys(v);
      add("line", { x1: M.l, x2: W - M.r, y1: y, y2: y, class: "grid" });
      add("text", { x: M.l - 8, y: y + 4, class: "tick", "text-anchor": "end" }, short(v));
    }
    for (const v of this.ticks(g.maxX, this.scale.x)) {
      const x = xs(v);
      add("line", { x1: x, x2: x, y1: M.t, y2: H - M.b, class: "grid" });
      add("text", { x, y: H - M.b + 16, class: "tick", "text-anchor": "middle" }, short(v));
    }
    add("line", { x1: M.l, x2: W - M.r, y1: H - M.b, y2: H - M.b, class: "axis" });
    add("line", { x1: M.l, x2: M.l, y1: M.t, y2: H - M.b, class: "axis" });
    add("text", { x: (M.l + W - M.r) / 2, y: H - 8, class: "axis-title", "text-anchor": "middle" },
        `nodes visited (${this.scale.x === "log" ? "log" : "linear"} scale)`);
    add("text", { x: 16, y: (M.t + H - M.b) / 2, class: "axis-title", "text-anchor": "middle",
                  transform: `rotate(-90 16 ${(M.t + H - M.b) / 2})` }, `frontier size = memory (${this.scale.y === "log" ? "log" : "linear"} scale)`);

    // one line per strategy, with an end marker and label
    const ends = [];
    const lines = add("g", { class: "lines" });
    for (const k of CMP) {
      const pts = g.series[k];
      if (!pts.length) continue;
      add("polyline", { points: pts.map(([x, y]) => `${xs(x).toFixed(1)},${ys(y).toFixed(1)}`).join(" "),
                        class: `line ${k}` }, undefined, lines);
      const s = this.data[k].stats;
      const [lx, ly] = [xs(s.expanded), ys(pts[pts.length - 1][1])];
      ends.push({ k, x: lx, y: ly, mark: s.found ? "✓" : s.exhausted ? "∅" : "✗",
                  text: `${CMP_NAME[k]} ${s.found ? `depth ${s.solution_depth.toLocaleString("en")}` : s.exhausted ? "no solution" : "stopped"}` });
    }
    ends.sort((a, b) => a.y - b.y);                                    // keep end labels apart
    for (let i = 1; i < ends.length; i++) ends[i].ly = Math.max(ends[i].y, (ends[i - 1].ly ?? ends[i - 1].y) + 16);
    for (const e of ends) {
      add("circle", { cx: e.x, cy: e.y, r: 6, class: `end ${e.k}` });
      add("text", { x: e.x, y: e.y + 3.5, class: "end-mark", "text-anchor": "middle" }, e.mark);
      add("text", { x: Math.min(e.x + 10, W - M.r + 6), y: (e.ly ?? e.y) + 4, class: `end-label ${e.k}` }, e.text);
    }
    this.cross = add("line", { y1: M.t, y2: H - M.b, class: "crosshair", visibility: "hidden" });
  }

  hover(e) {
    if (!e || !this.g) { this.tip.style.display = "none"; if (this.cross) this.cross.setAttribute("visibility", "hidden"); return; }
    const r = this.svg.getBoundingClientRect();
    const px = (e.clientX - r.left) * (this.g.W / r.width);
    const { M, W } = this.g;
    if (px < M.l || px > W - M.r) return this.hover(null);
    const x = this.g.xInv(px);
    this.cross.setAttribute("x1", px);
    this.cross.setAttribute("x2", px);
    this.cross.setAttribute("visibility", "visible");
    const lines = CMP.map((k) => {
      const pts = this.g.series[k], s = this.data[k].stats;
      if (x > s.expanded) return `<div><i class="sw ${k}"></i>${CMP_NAME[k]}: <span class="muted">finished at ${s.expanded.toLocaleString("en")}</span></div>`;
      let lo = 0, hi = pts.length - 1;                                  // last point with x' <= x
      while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (pts[mid][0] <= x) lo = mid; else hi = mid - 1; }
      return `<div><i class="sw ${k}"></i>${CMP_NAME[k]}: <b>${pts[lo][1].toLocaleString("en")}</b> in the frontier</div>`;
    });
    this.tip.innerHTML = `<div class="muted">after ${Math.round(x).toLocaleString("en")} visited nodes</div>${lines.join("")}`;
    this.tip.style.display = "block";
    const bx = this.box.getBoundingClientRect();
    const left = e.clientX - bx.left + 14, top = e.clientY - bx.top + 10;
    this.tip.style.left = `${Math.min(left, bx.width - this.tip.offsetWidth - 6)}px`;
    this.tip.style.top = `${Math.min(top, bx.height - this.tip.offsetHeight - 6)}px`;
  }
}
