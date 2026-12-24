"use strict";
/* The efficiency graphs: MiniMax, Alpha-Beta and Alpha-Beta with captures first.
   A port of the Detyra 1 comparison (BFS vs DFS vs IDDFS): one card per algorithm with the best values
   starred, lines that draw themselves, log / linear scales, end markers and a hover read-out of every
   algorithm. The same GraphView draws the pop-up and the stage of the Performance tab; miniGraph() is
   the small clickable chart next to every search. */

const ALGOS = ["minimax", "alphabeta", "ordered"];
const ALGO_SHORT = { minimax: "MiniMax", alphabeta: "Alpha-Beta", ordered: "α-β + order" };
const ALGO_HOW = { minimax: "visits every node", alphabeta: "prunes when α ≥ β", ordered: "captures first, then prunes" };
const lastRow = (e, k) => e.runs[k].rows[e.depth - 1];
const byDepth = (key) => (e, k) => e.runs[k].rows.map((r) => [r.depth, r[key]]);
/* nodes visited when the search first had its final score */
const settledBest = (e, k) => { const p = lastRow(e, k).progress; return p.length ? p.find((x) => x[2] === lastRow(e, k).score)[0] : 0; };
const list = (items) => `<ul>${items.map((t) => `<li>${t}</li>`).join("")}</ul>`;
const short = (v) => (v >= 1e6 ? `${+(v / 1e6).toFixed(1)}M` : v >= 1e3 ? `${+(v / 1e3).toFixed(1)}k` : `${+v.toPrecision(2)}`);
/* 99.96 must not read as 100.0: only MiniMax's own tree is the whole tree */
const percent = (v) => `${v.toFixed(v > 99.9 ? 3 : 1)} %`;
const less = (e, k) => percent(lastRow(e, k).saved);
const about = (r) => (r.estimated ? "≈ " : "");
const msText = (r) => about(r) + fmt(r.estimated ? Math.round(r.ms) : r.ms);
const faster = (e, k) => `${about(lastRow(e, "minimax"))}${fmt(lastRow(e, "minimax").estimated ? Math.round(lastRow(e, k).speedup) : lastRow(e, k).speedup)}×`;
const guessed = (e) => e.runs.minimax.rows.filter((r) => r.estimated).map((r) => r.depth);

/* discrete: x is a depth or a ply, else a number of nodes; scale: the starting scales */
const GRAPHS = {
  nodes: {
    label: "Nodes", x: "search depth (plies)", y: "nodes explored", discrete: true, scale: { y: "log" },
    points: byDepth("nodes"), dashed: (e) => ({ name: "best case", points: e.best_case.map((n, i) => [i + 1, n]) }),
    notes: (e) => ["Each point is <b>one whole search</b> to that depth.",
      "On the log scale a straight line is <b>exponential growth</b>. MiniMax is the steepest: O(b<sup>d</sup>).",
      `At depth ${e.depth}, Alpha-Beta visits <b>${less(e, "alphabeta")}</b> fewer nodes, and <b>${less(e, "ordered")}</b> fewer with captures first.`,
      "Dashed: the <b>best case</b> of Alpha-Beta in theory, about 2·b<sup>d/2</sup>: a uniform tree of MiniMax's size with the best move always first. The real tree is not uniform: a check leaves few replies, so a good order can even stay below this line."],
  },
  ms: {
    label: "Time", x: "search depth (plies)", y: "execution time (ms)", discrete: true, scale: { y: "log" }, points: byDepth("ms"),
    estimate: (e, k, x) => e.runs[k].rows[x - 1].estimated,
    notes: (e) => ["The time follows the number of nodes, so the lines look like those of the Nodes graph.",
      `Here one node takes ${ALGOS.map((k) => `<b>${(1000 * lastRow(e, k).ms / lastRow(e, k).nodes).toFixed(0)} µs</b> (${ALGO_SHORT[k]})`).join(", ")}. A pruned tree has fewer leaves for every node that generates moves, so its average node costs more.`,
      `At depth ${e.depth}, Alpha-Beta is <b>${faster(e, "alphabeta")}</b> faster than MiniMax, and <b>${faster(e, "ordered")}</b> with captures first.`,
      ...(guessed(e).length ? [`Dashed circles (≈) are <b>estimates</b>: at depth ${guessed(e).join(" and ")} MiniMax would take too long to run here, so its nodes are counted exactly and multiplied by its time per node at depth ${guessed(e)[0] - 1}.`] : []),
      "The rest is measured now on this computer, one run each: the times vary, the node counts do not."],
  },
  b: {
    label: "Branching b*", x: "search depth (plies)", y: "effective branching factor b*", discrete: true, scale: { y: "lin" }, points: byDepth("b"),
    notes: (e) => ["<b>b*</b> is the branching factor of a uniform tree with as many nodes: N = 1 + b* + … + b*<sup>d</sup>. Detyra 2 measures A* with the same number.",
      "It compares searches of different depths: one more ply costs about b* times more.",
      `At depth ${e.depth}: ${ALGOS.map((k) => `${ALGO_SHORT[k]} <b>${lastRow(e, k).b}</b>`).join(", ")}.`,
      "MiniMax stays near the real number of legal moves. With perfect ordering Alpha-Beta approaches √b."],
  },
  levels: {
    label: "Per level", x: (e) => `ply inside the search of depth ${e.depth} (0 = the position on the board)`, y: "nodes at this ply", discrete: true, scale: { y: "log" },
    points: (e, k) => lastRow(e, k).levels.map((n, ply) => [ply, n]),
    notes: (e) => [`One search of depth ${e.depth}, split by level. The nodes of a line add up to its total.`,
      "Plies 0 and 1 are the same for all: every root move has to be looked at.",
      "From ply 2 on, Alpha-Beta <b>cuts off</b> nodes: once α ≥ β, the other replies are never visited, nor anything below them.",
      "Most nodes are on the last ply, so that is where pruning saves most."],
  },
  progress: {
    label: "During the search", x: "nodes visited", y: "root moves settled", step: true, scale: { x: "log", y: "lin" },
    points: (e, k) => lastRow(e, k).progress,
    notes: (e) => ["How each search moves forward: a line goes up when <b>one more move of the root</b> has its value.",
      "<b>MiniMax</b> searches every move in full, whatever it has found before.",
      "<b>Alpha-Beta</b> remembers the best score so far. Once a good move is settled, the others are refuted with few nodes, so its line rises steeply.",
      `So the order matters. The best move was settled after ${ALGOS.map((k) => `<b>${fmt(settledBest(e, k))}</b> of ${fmt(lastRow(e, k).nodes)} nodes (${ALGO_SHORT[k]})`).join(", ")}.`,
      `✓ marks the end of a search. All three end with <b>${lastRow(e, "minimax").best_move}</b> and score <b>${signed(lastRow(e, "minimax").score)}</b>.`],
  },
};
const TABLE = "table";

class GraphView {
  constructor(data, key, { onclick = null } = {}) {
    this.data = data;
    this.scale = { x: "lin", y: "lin" };
    this.svg = sv("svg", { class: "cmp-chart" + (onclick ? " zoom" : ""), role: "img", onclick });
    this.tip = el("div", { class: "cmp-tip" });
    this.box = el("div", { class: "cmp-chart-wrap" }, [this.svg, this.tip]);
    this.svg.addEventListener("pointermove", (e) => this.hover(e));
    this.svg.addEventListener("pointerdown", (e) => this.hover(e));       // touch
    this.svg.addEventListener("pointerleave", () => this.hover(null));
    this.show(key);
    this.size = "";
    new ResizeObserver(() => {
      const size = `${this.box.clientWidth}x${this.box.clientHeight}`;
      if (!this.box.isConnected || size === this.size) return;
      this.draw(this.size === "");                                          // a new size alone does not replay the effects
      this.size = size;
    }).observe(this.box);
  }

  show(key) {
    this.key = key;
    this.graph = GRAPHS[key];
    this.scale = { x: "lin", y: "lin", ...this.graph.scale };
    if (this.box.isConnected) this.draw(true);
  }

  axis(values, kind, from, to, zero) {
    const max = Math.max(...values), positive = values.filter((v) => v > 0);
    if (kind === "log") {
      const lo = Math.floor(Math.log10(Math.min(...positive, max))), hi = Math.max(lo + 0.3, Math.log10(max));
      const at = (v) => from + ((to - from) * (Math.log10(Math.max(v, 10 ** lo)) - lo)) / (hi - lo);
      const ticks = [];
      for (let p = lo; p <= hi + 1e-9; p++) ticks.push(10 ** p);
      return { at, ticks, inverse: (px) => 10 ** (lo + ((px - from) / (to - from)) * (hi - lo)) };
    }
    const lo = zero ? 0 : Math.min(...values), top = max > lo ? max : lo + 1;
    const at = (v) => from + ((to - from) * (v - lo)) / (top - lo);
    const raw = (top - lo) / 5, mag = 10 ** Math.floor(Math.log10(raw)), r = raw / mag;
    const step = (r <= 1 ? 1 : r <= 2 ? 2 : r <= 5 ? 5 : 10) * mag, ticks = [];
    for (let v = lo; v <= top * 1.0001; v += step) ticks.push(v);
    return { at, ticks, inverse: (px) => lo + ((px - from) / (to - from)) * (top - lo) };
  }

  draw(animate) {
    const g = this.graph, e = this.data, W = Math.max(280, this.box.clientWidth), H = Math.max(180, this.box.clientHeight);
    const M = { l: 62, r: W < 520 || !g.discrete ? 24 : 112, t: 20, b: 46 }, svg = this.svg;
    this.series = ALGOS.map((k) => ({ k, name: ALGO_SHORT[k], points: g.points(e, k) || [] })).filter((s) => s.points.length);
    const dashed = g.dashed && g.dashed(e), all = this.series.flatMap((s) => s.points).concat(dashed ? dashed.points : []);
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.setAttribute("aria-label", `${g.y} of MiniMax and Alpha-Beta`);
    svg.replaceChildren();
    this.hover(null);
    this.g = null;
    if (!all.length) { svg.append(sv("text", { x: W / 2, y: H / 2, class: "axis-title", "text-anchor": "middle", text: "The game is over: nothing to search." })); return; }
    const pad = g.discrete ? 18 : 0;
    const X = this.axis(all.map((p) => p[0]), this.scale.x, M.l + pad, W - M.r - pad, !g.discrete);
    const Y = this.axis(all.map((p) => p[1]), this.scale.y, H - M.b, M.t, true);
    if (g.discrete) X.ticks = [...new Set(all.map((p) => p[0]))].sort((a, b) => a - b);
    this.g = { W, H, M, X, Y };
    const add = (tag, attrs, parent = svg) => parent.appendChild(sv(tag, attrs));

    for (const v of Y.ticks) {
      add("line", { x1: M.l, x2: W - M.r, y1: Y.at(v), y2: Y.at(v), class: "grid" });
      add("text", { x: M.l - 8, y: Y.at(v) + 4, class: "tick", "text-anchor": "end", text: short(v) });
    }
    for (const v of X.ticks) {
      add("line", { x1: X.at(v), x2: X.at(v), y1: M.t, y2: H - M.b, class: "grid" });
      add("text", { x: X.at(v), y: H - M.b + 16, class: "tick", "text-anchor": "middle", text: short(v) });
    }
    add("path", { d: `M${M.l},${M.t}V${H - M.b}H${W - M.r}`, class: "axis" });
    const named = (kind) => (kind === "log" ? " (log scale)" : ""), xName = typeof g.x === "function" ? g.x(e) : g.x;
    add("text", { x: (M.l + W - M.r) / 2, y: H - 8, class: "axis-title", "text-anchor": "middle", text: xName + (g.discrete ? "" : named(this.scale.x)) });
    const mid = (M.t + H - M.b) / 2;
    add("text", { x: 15, y: mid, class: "axis-title", "text-anchor": "middle", transform: `rotate(-90 15 ${mid})`, text: g.y + named(this.scale.y) });

    const lines = add("g", { class: "lines" + (animate ? " reveal" : "") }), ends = [];
    const path = (points) => points.map(([x, y], i) => {
      const at = `${X.at(x).toFixed(1)},${Y.at(y).toFixed(1)}`;
      return !i ? (g.step ? `M${X.at(x).toFixed(1)},${Y.at(0).toFixed(1)}L${at}` : `M${at}`) : g.step ? `H${X.at(x).toFixed(1)}V${Y.at(y).toFixed(1)}` : `L${at}`;
    }).join("");
    if (dashed) {
      add("path", { d: path(dashed.points), class: "line theory" }, lines);
      const p = dashed.points[dashed.points.length - 1];
      ends.push({ k: "theory", x: X.at(p[0]), y: Y.at(p[1]), text: dashed.name });
    }
    for (const s of this.series) {
      add("path", { d: path(s.points), class: `line ${s.k}` }, lines);
      const p = s.points[s.points.length - 1];
      if (g.discrete) s.points.forEach(([x, y], i) => {
        const dot = add("circle", { cx: X.at(x), cy: Y.at(y), r: 5, class: `end ${s.k}` + (g.estimate && g.estimate(e, s.k, x) ? " estimate" : "") });
        if (animate) pop(dot, { duration: 400, delay: 150 + (800 * i) / s.points.length });
      });
      else {
        const end = add("g", {});
        add("circle", { cx: X.at(p[0]), cy: Y.at(p[1]), r: 7, class: `end ${s.k}` }, end);
        add("text", { x: X.at(p[0]), y: Y.at(p[1]) + 3.5, class: "end-mark", "text-anchor": "middle", text: "✓" }, end);
        if (animate) fx(end, { opacity: 0 }, { duration: 300, delay: 700 });
      }
      ends.push({ k: s.k, x: X.at(p[0]), y: Y.at(p[1]), text: s.name });
    }
    if (g.discrete && M.r > 50) {                                         // names at the ends of the lines, kept apart
      ends.sort((a, b) => a.y - b.y).forEach((p, i) => { p.ly = i ? Math.max(p.y, ends[i - 1].ly + 15) : p.y; });
      ends.forEach((p, i) => add("text", { x: p.x + 13, y: Math.min(p.ly, H - M.b - 15 * (ends.length - 1 - i)) + 4, class: `end-label ${p.k}`, text: p.text }));
    }
    this.cross = add("line", { y1: M.t, y2: H - M.b, class: "crosshair", visibility: "hidden" });
  }

  hover(ev) {
    const off = () => { this.tip.style.display = "none"; if (this.cross) this.cross.setAttribute("visibility", "hidden"); };
    if (!ev || !this.g) return off();
    const { W, M, X } = this.g, g = this.graph, r = this.svg.getBoundingClientRect(), base = this.series.find((s) => s.k === "minimax");
    let px = (ev.clientX - r.left) * (W / r.width), title;
    if (px < M.l || px > W - M.r) return off();
    const num = (v) => fmt(+v.toFixed(2)), rows = [];
    const row = (k, name, html) => rows.push(`<div><i class="sw ${k}"></i>${name}: ${html}</div>`);
    if (g.discrete) {
      const x = X.ticks.reduce((a, b) => (Math.abs(X.at(b) - px) < Math.abs(X.at(a) - px) ? b : a));
      px = X.at(x);
      title = this.key === "levels" ? `ply ${x}` : `depth ${x}`;
      const at = (s) => (s.points.find((p) => p[0] === x) || [])[1], mm = base && at(base);
      for (const s of this.series) {
        const v = at(s);
        if (v === undefined) continue;
        const gain = s.k !== "minimax" && mm && this.key !== "b" ? (this.key === "ms" ? ` <span class="muted">${(mm / Math.max(v, 1e-6)).toFixed(1)}× faster</span>`
          : ` <span class="muted">${percent(100 * (1 - v / mm))} fewer</span>`) : "";
        row(s.k, s.name, `${g.estimate && g.estimate(this.data, s.k, x) ? "≈ " : ""}<b>${num(v)}</b>${this.key === "ms" ? " ms" : ""}${gain}`);
      }
      const d = g.dashed && g.dashed(this.data).points.find((p) => p[0] === x);
      if (d) row("theory", "best case in theory", `<b>${num(d[1])}</b>`);
    } else {
      const x = X.inverse(px);
      title = `after ${fmt(Math.round(x))} visited nodes`;
      for (const s of this.series) {
        const n = s.points.length, done = s.points.filter((p) => p[0] <= x).length;
        if (done === n) row(s.k, s.name, `<span class="muted">finished at</span> <b>${fmt(s.points[n - 1][0])}</b>`);
        else row(s.k, s.name, `<b>${done}</b> of ${n} moves` + (done ? ` <span class="muted">last ${s.points[done - 1][3]}, best score ${signed(s.points[done - 1][2])}</span>` : ""));
      }
    }
    this.cross.setAttribute("x1", px);
    this.cross.setAttribute("x2", px);
    this.cross.setAttribute("visibility", "visible");
    this.tip.innerHTML = `<div class="muted">${title}</div>${rows.join("")}`;
    this.tip.style.display = "block";
    const b = this.box.getBoundingClientRect(), left = ev.clientX - b.left + 14, top = ev.clientY - b.top + 10;
    this.tip.style.left = `${Math.max(4, Math.min(left, b.width - this.tip.offsetWidth - 6))}px`;
    this.tip.style.top = `${Math.max(4, Math.min(top, b.height - this.tip.offsetHeight - 6))}px`;
  }
}

/* one card per algorithm; ★ = the best value */
function algoCards(e, chosen) {
  const rows = [["Nodes explored", "nodes"], ["Time (ms)", "ms"], ["Branching b*", "b"], ["Leaves evaluated", "leaves"], ["Cut-offs", "cutoffs", true], ["Nodes saved", "saved", true]];
  return el("div", { class: "cmp-cards" }, ALGOS.map((k) => {
    const r = lastRow(e, k), best = (key) => r[key] === Math.min(...ALGOS.map((a) => lastRow(e, a)[key]));
    return el("div", { class: `cmp-algo ${k}` + (k === chosen ? " chosen" : "") }, [
      el("div", { class: "cmp-card-head" }, [el("b", { text: ALGO_SHORT[k] }), el("span", { class: "muted", text: ALGO_HOW[k] })]),
      el("div", { class: "cmp-verdict" }, [`✓ ${r.best_move}`, el("small", { text: `score ${signed(r.score)}` })]),
      el("table", {}, rows.map(([label, key, plain]) => {
        const star = !plain && best(key);
        return el("tr", {}, [el("td", { text: label }), el("td", { class: star ? "best" : "", text: key === "saved" ? (k === "minimax" ? "–" : percent(r.saved)) : key === "ms" ? msText(r) + (star ? " ★" : "") : fmt(r[key]) + (star ? " ★" : "") })]);
      }))]);
  }));
}

/* the pop-up: cards, one graph at a time, how to read it */
function openGraphs(key = store.get("d3-graph", "nodes")) {
  const e = S.data && S.data.problem === S.current && S.data.efficiency;
  if (!e) return;
  const chosen = S.current === "compare" ? null : chosenRun();
  const picker = el("div", { class: "cmp-picker" }), scales = el("div", { class: "cmp-scale" }), notes = el("div", { class: "cmp-notes" });
  const main = el("div", { class: "cmp-main" }), view = new GraphView(e, "nodes");
  const rows = Array.from({ length: e.depth }, (_, i) => ALGOS.map((k) => e.runs[k].rows[i])).flat();
  const drawScales = () => scales.replaceChildren(...(key === TABLE ? [] : view.graph.discrete ? ["y"] : ["x", "y"]).flatMap((axis) => [el("span", { text: axis }),
    toggle(`${axis} scale`, [["lin", "linear"], ["log", "log"]], view.scale[axis], (v) => { view.scale[axis] = v; view.draw(true); drawScales(); })]));
  const pick = (next) => {
    key = next === TABLE || GRAPHS[next] ? next : "nodes";
    store.set("d3-graph", key);
    picker.replaceChildren(toggle("Graph", [...Object.entries(GRAPHS).map(([k, g]) => [k, g.label]), [TABLE, "Table"]], key, pick));
    main.classList.toggle("whole", key === TABLE);
    if (key === TABLE) {
      main.replaceChildren(el("div", { class: "cmp-table" }, table(["depth", "algorithm", "nodes", "ms", "b*", "cut-offs", "best", "score", "principal variation"],
        rows.map((r) => [r.depth, r.algorithm, fmt(r.nodes), msText(r), r.b, fmt(r.cutoffs), r.best_move, signed(r.score), r.pv]), { num: [2, 3, 4, 5, 7] })));
    } else {
      main.replaceChildren(view.box, notes);
      view.show(key);
      notes.innerHTML = `<h4>Reading the graph</h4>${list(view.graph.notes(e))}<h4>Always true</h4>${list([
        "Alpha-Beta returns MiniMax's move and score: it only skips branches that cannot change them.",
        "Hover over the graph to read every algorithm at once; ★ marks the best value."])}`;
      fx(notes, { opacity: 0, transform: "translateX(10px)" }, { duration: 300 });
    }
    drawScales();
  };
  openModal("MiniMax vs Alpha-Beta", `${e.white ? "White" : "Black"} to move, depth ${e.depth}`, el("div", { class: "cmp-body" }, [algoCards(e, chosen), picker, main]), [scales], true);
  pick(key);
  document.querySelectorAll("#modal .cmp-algo").forEach((c, i) => fx(c, { opacity: 0, transform: "translateY(10px)" }, { duration: 380, delay: i * 70 }));
}

/* the card next to every search: bars, and the search as a small chart with a marker for the step shown */
function miniGraph(e, chosen) {
  const W = 300, H = 100, g = GRAPHS.progress, top = Math.log10(lastRow(e, "minimax").nodes) || 1;
  const X = (x) => (W * Math.log10(Math.max(1, x))) / top;
  const svg = $("mini"), lines = sv("g", { class: "lines" + (S.intro ? " reveal" : "") });
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  for (const k of [...ALGOS.filter((a) => a !== chosen), chosen]) {       // the search on the stage is drawn last
    const points = g.points(e, k) || [], Y = (y) => H - 5 - ((H - 10) * y) / Math.max(1, points.length);
    lines.append(sv("path", { d: `M0,${H - 5}` + points.map(([x, y]) => `H${X(x).toFixed(1)}V${Y(y).toFixed(1)}`).join(""), class: `line ${k}` + (k === chosen ? " chosen" : "") }));
  }
  svg.replaceChildren(sv("title", { text: "Click for all graphs (C)" }), lines, sv("line", { id: "mini-cursor", class: "cursor", y1: 0, y2: H, visibility: "hidden" }));
  $("mini-bars").replaceChildren(bars(ALGOS.map((k) => ({ label: ALGO_SHORT[k], value: lastRow(e, k).nodes, color: COLORS[e.runs[k].name] })), S.intro));
  $("mini-legend").replaceChildren(...ALGOS.map((k) => el("span", {}, [el("i", { style: `background:${COLORS[e.runs[k].name]}` }), ALGO_SHORT[k]])),
    el("span", { text: "root moves settled over nodes visited, log scale" }));
  S.miniX = X;
}
/* nodes: how many nodes the replay has visited, or null when it does not show the search */
function miniCursor(nodes) {
  const c = $("mini-cursor");
  if (!c) return;
  c.setAttribute("visibility", nodes === null ? "hidden" : "visible");
  if (nodes !== null) for (const a of ["x1", "x2"]) c.setAttribute(a, S.miniX(nodes));
}
