"use strict";
/* Informed Search Techniques: the page for the four Detyra 2 problems.
   The server runs the searches (/api/run); this file draws what comes back. */

const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const ORDER = ["queens", "seating", "killer", "torso"];
const SERIES = ["var(--s6)", "var(--s4)", "var(--s1)", "var(--s2)", "var(--s3)", "var(--s5)"];

function el(tag, attrs = {}, kids = []) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "html") e.innerHTML = v;
    else if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v);
  }
  for (const kid of [].concat(kids)) if (kid !== null && kid !== undefined) e.append(kid);
  return e;
}
function sv(tag, attrs = {}, kids = []) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v);
  }
  for (const kid of [].concat(kids)) if (kid !== null && kid !== undefined) e.append(kid);
  return e;
}
const fmt = (x) => (x === null || x === undefined ? "–" : typeof x === "number" ? x.toLocaleString("en-US") : x);
const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } },
};

const S = { problems: null, current: null, params: store.get("d2-params", {}), seg: {}, data: null, token: 0,
  steps: 1, step: 0, timer: null, onStep: null, clock: null };

/* ------------------------------------------------------------------ start-up */

async function init() {
  initTheme();
  try {
    S.problems = await (await fetch("/api/problems")).json();
  } catch (e) {
    $("viz").replaceChildren(el("div", { class: "msg", html: "<b>No server</b>Start it with <code>python3 ui/app.py</code>." }));
    return;
  }
  const nav = $("tabs");
  ORDER.forEach((key, i) => {
    const p = S.problems[key];
    S.params[key] = Object.assign(Object.fromEntries(p.params.map((s) => [s.key, s.value])), S.params[key] || {});
    nav.append(el("button", { "data-key": key, title: `${p.title} (${i + 1})`, onclick: () => select(key) },
      [el("span", { text: p.icon }), el("span", { class: "tab-text", html: `${p.title} <small>· ${p.method}</small>` })]));
  });
  document.querySelectorAll("#player [data-go]").forEach((b) => b.addEventListener("click", () => playerAction(b.dataset.go)));
  $("step").addEventListener("input", (e) => { pause(); go(+e.target.value); });
  $("speed").addEventListener("input", () => { if (S.timer) { pause(); play(); } });
  $("keys-btn").addEventListener("click", () => $("keys-pop").classList.toggle("on"));
  document.addEventListener("keydown", onKey);
  window.addEventListener("resize", () => { moveInk(); if (S.data) draw(); });
  select(ORDER.includes(store.get("d2-tab", "queens")) ? store.get("d2-tab", "queens") : "queens");
}

function initTheme() {
  const saved = store.get("d2-theme", null);
  if (saved) document.documentElement.dataset.theme = saved;
  $("theme-btn").addEventListener("click", () => {
    const dark = document.documentElement.dataset.theme
      ? document.documentElement.dataset.theme === "dark"
      : matchMedia("(prefers-color-scheme: dark)").matches;
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    store.set("d2-theme", document.documentElement.dataset.theme);
  });
}

function onKey(e) {
  if (e.target.tagName === "INPUT" && e.target.type !== "range") return;
  if (e.key >= "1" && e.key <= "4") { select(ORDER[+e.key - 1]); return; }
  const actions = { " ": "play", ArrowLeft: "prev", ArrowRight: "next", Home: "first", End: "last" };
  if (e.key === "Escape") $("keys-pop").classList.remove("on");
  else if (actions[e.key] && S.steps > 1) { e.preventDefault(); playerAction(actions[e.key]); }
}

function select(key) {
  S.current = key;
  store.set("d2-tab", key);
  document.body.dataset.problem = key;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.key === key));
  moveInk();
  const p = S.problems[key];
  $("title").textContent = p.title;
  $("task").textContent = p.task;
  $("method").textContent = p.method;
  renderParams();
  renderModel();
  run();
}

function moveInk() {
  const on = document.querySelector("#tabs button.on");
  if (!on) return;
  $("tab-ink").style.left = on.offsetLeft + "px";
  $("tab-ink").style.width = on.offsetWidth + "px";
}

/* ------------------------------------------------------------------ parameters and model text */

function renderParams() {
  const key = S.current, specs = S.problems[key].params, values = S.params[key];
  const box = $("params");
  box.replaceChildren();
  for (const spec of specs) {
    if (spec.kind === "slider") {
      let hi = spec.max;
      if (key === "queens" && spec.key === "n" && values.version === "walls") hi = 8;
      if (key === "torso" && spec.key === "budget" && values.graph === "medium") hi = 800;
      if (key === "torso" && spec.key === "starts" && values.graph === "medium") hi = 10;
      values[spec.key] = clamp(+values[spec.key], spec.min, hi);
      const label = el("b", { text: values[spec.key] + (spec.unit || "") });
      const input = el("input", { type: "range", min: spec.min, max: hi, step: spec.step, value: values[spec.key],
        "aria-label": spec.label });
      const fill = () => input.style.setProperty("--fill", ((input.value - spec.min) / ((hi - spec.min) || 1)) * 100 + "%");
      fill();
      input.addEventListener("input", () => { label.textContent = input.value + (spec.unit || ""); fill(); });
      input.addEventListener("change", () => { values[spec.key] = +input.value; changed(); });
      box.append(el("label", { class: "slider" + (paramOff(key, spec.key) ? " param-off" : "") },
        [el("span", {}, [el("span", { text: spec.label }), label]), input]));
    } else {
      const opts = el("div", { class: "options", role: "radiogroup", "aria-label": spec.label });
      for (const [value, text] of spec.options) {
        opts.append(el("button", { class: values[spec.key] === value ? "on" : "", text, role: "radio",
          "aria-checked": values[spec.key] === value ? "true" : "false",
          onclick: () => { values[spec.key] = value; changed(spec.key); } }));
      }
      box.append(el("div", { class: "radio" + (paramOff(key, spec.key) ? " param-off" : "") },
        [el("span", { text: spec.label }), opts]));
    }
  }
}

function paramOff(key, name) {
  const v = S.params[key];
  if (key === "killer" && (name === "level" || name === "seed")) return v.puzzle !== "new";
  if (key === "torso" && ["budget", "starts", "seed"].includes(name)) return v.graph === "example";
  return false;
}

function changed(name) {
  store.set("d2-params", S.params);
  renderParams();
  if (S.current === "queens" && name === "heuristic" && S.data && S.data.problem === "queens") { draw(); return; }
  run();
}

function renderModel() {
  const p = S.problems[S.current];
  const i = S.seg[S.current] || 0;
  $("segments").replaceChildren(...p.model.map(([name], k) =>
    el("button", { class: k === i ? "on" : "", text: name, onclick: () => { S.seg[S.current] = k; renderModel(); } })));
  $("model-body").innerHTML = p.model[i][1];
  $("model-body").style.animation = "none";
  void $("model-body").offsetWidth;
  $("model-body").style.animation = "";
}

/* ------------------------------------------------------------------ running */

async function run() {
  const key = S.current, token = ++S.token;
  pause();
  $("loader").classList.add("on");
  const started = performance.now();
  clearInterval(S.clock);
  S.clock = setInterval(() => { $("status").textContent = `running… ${((performance.now() - started) / 1000).toFixed(0)} s`; }, 250);
  $("status").textContent = "running…";
  const query = new URLSearchParams({ problem: key, ...S.params[key] });
  try {
    const res = await fetch("/api/run?" + query);
    const data = await res.json();
    if (token !== S.token) return;
    if (data.error) throw new Error(data.error);
    S.data = data;
    draw();
    $("status").textContent = `${fmt(data.server_ms)} ms on the server`;
  } catch (e) {
    if (token !== S.token) return;
    S.data = null;
    setSteps(1, null);
    $("viz").replaceChildren(el("div", { class: "msg error", text: String(e.message || e) }));
    $("status").textContent = "";
  } finally {
    if (token === S.token) { clearInterval(S.clock); $("loader").classList.remove("on"); }
  }
}

function draw() {
  const d = S.data;
  if (!d || d.problem !== S.current) return;
  ({ queens: drawQueens, seating: drawSeating, killer: drawKiller, torso: drawTorso })[d.problem](d);
}

/* ------------------------------------------------------------------ step player */

function setSteps(n, onStep, start = 0) {
  S.steps = Math.max(1, n);
  S.onStep = onStep;
  $("step").max = S.steps - 1;
  $("player").classList.toggle("hidden", S.steps <= 1);
  go(start);
}
function go(i) {
  S.step = clamp(i, 0, S.steps - 1);
  $("step").value = S.step;
  $("step").style.setProperty("--fill", (S.steps > 1 ? (S.step / (S.steps - 1)) * 100 : 0) + "%");
  $("step-val").textContent = `${S.step} / ${S.steps - 1}`;
  if (S.onStep) S.onStep(S.step);
}
function play() {
  if (S.step >= S.steps - 1) go(0);
  $("play").textContent = "⏸";
  S.timer = setInterval(() => { if (S.step >= S.steps - 1) pause(); else go(S.step + 1); }, 1000 / +$("speed").value);
}
function pause() { clearInterval(S.timer); S.timer = null; $("play").textContent = "▶"; }
function playerAction(a) {
  if (a === "play") return S.timer ? pause() : play();
  pause();
  go({ first: 0, prev: S.step - 1, next: S.step + 1, last: S.steps - 1 }[a]);
}

/* ------------------------------------------------------------------ small widgets */

function table(headers, rows, { num = [], sel = -1, pick = null } = {}) {
  const t = el("table", { class: "tbl" });
  t.append(el("tr", {}, headers.map((h, i) => el("th", { class: num.includes(i) ? "num" : "", html: h }))));
  rows.forEach((row, r) => {
    const tr = el("tr", { class: r === sel ? "sel" : "", "data-pick": pick ? "1" : null, onclick: pick ? () => pick(r) : null });
    row.forEach((cell, i) => tr.append(el("td", { class: num.includes(i) ? "num" : "", html: String(cell) })));
    t.append(tr);
  });
  return t;
}

function bars(rows, { log = false } = {}) {
  const max = Math.max(1, ...rows.map((r) => r.value || 0));
  const scale = (v) => (log ? Math.log10(1 + v) / Math.log10(1 + max) : v / max);
  return el("div", { class: "bars" }, rows.map((r) => el("div", { class: "bar" }, [
    el("span", { text: r.label }),
    el("div", { class: "track" }, el("div", { class: "fill", style: `width:${Math.max(0, scale(r.value || 0)) * 100}%;${r.color ? "background:" + r.color : ""}` })),
    el("span", { class: "v", text: r.text ?? fmt(r.value) }),
  ])));
}

function ticks(lo, hi, count = 5) {
  if (hi <= lo) return [lo];
  const raw = (hi - lo) / count, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) || raw;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

/* series: [{name, color, points: [[x, y]], step, dots, extendTo}] */
function lineChart(series, o = {}) {
  const W = o.w || 560, H = o.h || 220, L = 46, R = 10, T = 10, B = 30;
  const xs = series.flatMap((s) => s.points.map((p) => p[0]).concat(s.extendTo !== undefined ? [s.extendTo] : []));
  const ys = series.flatMap((s) => s.points.map((p) => p[1]));
  const x0 = o.xMin ?? Math.min(...xs), x1 = o.xMax ?? Math.max(...xs);
  const y0 = o.yMin ?? Math.min(0, ...ys), y1 = o.yMax ?? Math.max(...ys, 1);
  const X = (x) => L + ((x - x0) / ((x1 - x0) || 1)) * (W - L - R);
  const Y = (y) => H - B - ((y - y0) / ((y1 - y0) || 1)) * (H - T - B);
  const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": o.label || "chart" });
  for (const t of ticks(y0, y1, 4)) {
    svg.append(sv("line", { x1: L, x2: W - R, y1: Y(t), y2: Y(t), class: "grid" }));
    svg.append(sv("text", { x: L - 6, y: Y(t) + 3, "text-anchor": "end", text: fmt(t) }));
  }
  for (const t of ticks(x0, x1, 6)) svg.append(sv("text", { x: X(t), y: H - B + 14, "text-anchor": "middle", text: fmt(t) }));
  svg.append(sv("line", { x1: L, x2: W - R, y1: H - B, y2: H - B, class: "axis" }));
  svg.append(sv("line", { x1: L, x2: L, y1: T, y2: H - B, class: "axis" }));
  if (o.xLabel) svg.append(sv("text", { x: W - R, y: H - 3, "text-anchor": "end", text: o.xLabel }));
  if (o.yLabel) svg.append(sv("text", { x: 4, y: T + 2, "dominant-baseline": "hanging", text: o.yLabel }));
  const clip = (p) => p.filter(([x]) => x >= x0 && x <= x1);
  for (const s of series) {
    const pts = clip(s.points);
    if (!pts.length) continue;
    let d = `M${X(pts[0][0])},${Y(pts[0][1])}`;
    for (let i = 1; i < pts.length; i++) {
      d += s.step ? `H${X(pts[i][0])}V${Y(pts[i][1])}` : `L${X(pts[i][0])},${Y(pts[i][1])}`;
    }
    if (s.extendTo !== undefined) d += `H${X(Math.min(s.extendTo, x1))}`;
    svg.append(sv("path", { d, class: "series", stroke: s.color, "stroke-dasharray": s.dash || null, opacity: s.opacity || 1 }));
    if (s.dots) for (const [x, y] of pts) svg.append(sv("circle", { cx: X(x), cy: Y(y), r: 3.2, fill: s.color, class: "dot" },
      sv("title", { text: `${s.name}: (${fmt(x)}, ${fmt(y)})` })));
  }
  if (o.cursor !== undefined) svg.append(sv("line", { x1: X(o.cursor), x2: X(o.cursor), y1: T, y2: H - B, stroke: "var(--accent)", "stroke-width": 1.5 }));
  const legend = el("div", { class: "legend" }, series.filter((s) => s.name).map((s) =>
    el("span", {}, [el("i", { style: `background:${s.color}` }), s.name])));
  return el("div", {}, [svg, legend]);
}

function stage(title, badge, good) {
  $("stage-title").textContent = title;
  $("badge").textContent = badge || "";
  $("badge").className = "badge" + (good === true ? " good" : good === false ? " bad" : "");
}

/* ------------------------------------------------------------------ Blocked N-Queens */

const sqName = ([r, c]) => `(${r + 1},${c + 1})`;

function drawQueens(d) {
  const name = S.params.queens.heuristic, r = d.results[name];
  stage(`${d.n} × ${d.n} board, ${d.blocked.length} blocked · ${d.walls ? "walls" : "positions"} version`,
    r.found ? `✓ ${r.cost} moves${r.cost === d.optimal ? " · optimal" : ` · optimal is ${d.optimal}`}` : r.stopped ? "budget used up" : "no solution",
    r.found ? r.cost === d.optimal : false);
  const path = r.found ? r.path : [{ queens: d.initial.queens, conflicts: d.initial.conflicts, g: 0, h: {} }];
  const blocked = new Set(d.blocked.map(([a, b]) => a * 100 + b));

  setSteps(path.length, (i) => {
    const st = path[i], move = i > 0 ? r.moves[i - 1] : null, n = d.n;
    const svg = sv("svg", { viewBox: `-0.05 -0.05 ${n + 0.1} ${n + 0.1}`, width: "100%", height: "100%", role: "img",
      "aria-label": "board" });
    for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) {
      svg.append(sv("rect", { x: b, y: a, width: 1, height: 1,
        class: "sq" + (blocked.has(a * 100 + b) ? " blocked" : (a + b) % 2 ? " dark" : "") }));
      if (blocked.has(a * 100 + b)) {
        svg.append(sv("line", { x1: b + 0.25, y1: a + 0.25, x2: b + 0.75, y2: a + 0.75, class: "cross" }));
        svg.append(sv("line", { x1: b + 0.75, y1: a + 0.25, x2: b + 0.25, y2: a + 0.75, class: "cross" }));
      }
    }
    const qs = st.queens;
    for (const [a, b] of st.conflicts) {
      const [p, q] = [qs[a], qs[b]];
      svg.append(sv("line", { x1: p[1] + 0.5, y1: p[0] + 0.5, x2: q[1] + 0.5, y2: q[0] + 0.5, class: "attack" }));
    }
    if (move) svg.append(sv("line", { x1: move[0][1] + 0.5, y1: move[0][0] + 0.5, x2: move[1][1] + 0.5, y2: move[1][0] + 0.5, class: "move-arrow" }));
    for (const [a, b] of qs) {
      const moved = move && move[1][0] === a && move[1][1] === b;
      svg.append(sv("text", { x: b + 0.5, y: a + 0.56, "text-anchor": "middle", "dominant-baseline": "middle", "font-size": 0.72,
        class: "queen" + (moved ? " queen-moved" : ""), text: "♛" }));
    }
    $("viz").replaceChildren(svg);
    const hs = st.h && st.h.h1 !== undefined ? ` · h1 ${st.h.h1}, h2 ${st.h.h2}, h3 ${st.h.h3}, h4 ${st.h.h4}` : "";
    const exact = r.found && r.cost === d.optimal ? ` · h* = <b>${r.cost - i}</b>` : "";
    $("info").innerHTML = (move ? `Move <b>${i}</b> of ${path.length - 1}: queen ${sqName(move[0])} → ${sqName(move[1])}`
      : `Initial board: every queen on the first free square of its column`)
      + `<br>g = <b>${i}</b>${hs}${exact} · <b>${st.conflicts.length}</b> attacking pairs`
      + (i === path.length - 1 && r.found ? `<div class="chips"><span class="chip">${r.answer}</span></div>` : "");
  }, 0);

  $("results-title").textContent = "A* with each heuristic";
  const names = Object.keys(d.results);
  const res = el("div");
  res.append(table(["h", "adm.", "moves", "expanded", "frontier", "ms"],
    names.map((h) => {
      const x = d.results[h];
      return [h, x.admissible ? '<span class="ok">yes</span>' : '<span class="no">no</span>',
        x.found ? x.cost + (x.cost === d.optimal ? " ★" : "") : x.stopped ? "budget" : "–",
        fmt(x.expanded), fmt(x.max_frontier), x.ms];
    }), { num: [2, 3, 4, 5], sel: names.indexOf(name),
      pick: (k) => { S.params.queens.heuristic = names[k]; changed("heuristic"); } }));
  res.append(el("p", { class: "note", text: `★ = fewest moves. Budget: ${fmt(d.budget)} expansions. Click a row to replay it.` }));
  res.append(bars(names.map((h, k) => ({ label: `${h} expanded`, value: d.results[h].expanded, color: SERIES[k] })), { log: true }));
  if (d.admissibility) {
    res.append(el("h2", { style: "margin-top:12px", text: "h compared with the exact h*" }));
    res.append(table(["h", "h > h*", "worst h − h*", "mean h/h*"], d.admissibility.rows.map((x) =>
      [x.h, `<span class="${x.over ? "no" : "ok"}">${(x.over * 100).toFixed(1)} %</span>`, x.worst, x.ratio.toFixed(2)]),
      { num: [1, 2, 3] }));
    res.append(el("p", { class: "note", text: `Random states of this board; h* from its ${d.admissibility.solutions} solutions.` }));
  }
  $("results").replaceChildren(res);

  $("chart-title").textContent = `A* with ${name}: f = g + h of each expanded state`;
  const tr = r.trace;
  $("chart").replaceChildren(tr.length ? lineChart([
    { name: "f = g + h", color: "var(--accent)", points: tr.map(([g, h], k) => [k + 1, g + h]) },
    { name: "h", color: "var(--s6)", points: tr.map(([, h], k) => [k + 1, h]), dash: "4 3" },
  ], { xLabel: "expanded state", yLabel: "moves", h: 200 }) : el("p", { class: "note", text: "No state expanded." }),
  el("p", { class: "note", text: name === "h0"
    ? "h0 = 0 is consistent: f = g never falls, A* is uniform-cost search."
    : name === "h4"
      ? "h4 is admissible, so the first goal taken out is optimal. It is not consistent (the matching can drop by more than 1 in one move), so f can dip."
      : "Not admissible: the search is greedier, and the first goal found may need more moves than the optimum." }));
}

/* ------------------------------------------------------------------ Guest seating */

function drawSeating(d) {
  const sat = d.dpll.sat;
  stage(`${d.guests} guests at ${d.tables} tables × ${d.seats} · ${d.men_range[0]}–${d.men_range[1]} men per table`,
    sat === true ? "SAT: seating found" : sat === false ? "UNSAT: no seating exists" : "stopped", sat === true);
  setSteps(1, null);
  const men = new Set(d.men);
  const mates = new Map(), foes = new Map();
  const add = (m, a, b) => { (m.get(a) || m.set(a, []).get(a)).push(b); (m.get(b) || m.set(b, []).get(b)).push(a); };
  d.together.forEach(([a, b]) => add(mates, a, b));
  d.apart.forEach(([a, b]) => add(foes, a, b));

  if (d.layout) {
    const box = el("div", { class: "tables" });
    const dots = new Map();
    const highlight = (g) => dots.forEach((c, k) => {
      c.classList.toggle("dim", g !== null && k !== g && !(mates.get(g) || []).includes(k) && !(foes.get(g) || []).includes(k));
      c.classList.toggle("me", k === g);
      c.classList.toggle("mate", g !== null && (mates.get(g) || []).includes(k));
      c.classList.toggle("foe", g !== null && (foes.get(g) || []).includes(k));
    });
    d.layout.forEach((guests, t) => {
      const m = guests.filter((g) => men.has(g)).length;
      const svg = sv("svg", { viewBox: "0 0 160 160", role: "img", "aria-label": `table ${t + 1}` });
      svg.append(sv("circle", { cx: 80, cy: 80, r: 40, class: "tbl-shape" }));
      svg.append(sv("text", { x: 80, y: 78, class: "tbl-label", text: `Table ${t + 1}` }));
      svg.append(sv("text", { x: 80, y: 94, class: "tbl-sub", text: `${m} m · ${guests.length - m} f` }));
      guests.forEach((g, k) => {
        const a = (2 * Math.PI * k) / guests.length - Math.PI / 2;
        const c = sv("circle", { cx: 80 + 60 * Math.cos(a), cy: 80 + 60 * Math.sin(a), r: 9,
          class: "guest " + (men.has(g) ? "m" : "f"),
          onmouseenter: () => highlight(g), onmouseleave: () => highlight(null) },
        sv("title", { text: `M${g + 1} (${men.has(g) ? "man" : "woman"})` +
          ((mates.get(g) || []).length ? ` · together with ${mates.get(g).map((x) => "M" + (x + 1)).join(", ")}` : "") +
          ((foes.get(g) || []).length ? ` · apart from ${foes.get(g).map((x) => "M" + (x + 1)).join(", ")}` : "") }));
        dots.set(g, c);
        svg.append(c);
      });
      box.append(el("div", { class: "table-card" }, svg));
    });
    $("viz").replaceChildren(box);
  } else {
    $("viz").replaceChildren(el("div", { class: "msg", html: sat === false
      ? `<b>UNSAT</b>DPLL tried every table for the first guest. Each time, propagation pulled the chain of ${d.seats + 1} guests who must sit together to that table, more than its ${d.seats} chairs.`
      : "<b>Stopped</b>The conflict budget ran out." }));
  }
  $("info").innerHTML = `<div class="legend"><span><i style="background:var(--man)"></i>man</span>`
    + `<span><i style="background:var(--woman)"></i>woman</span><span>hover a guest: <b style="color:var(--good)">green</b> = must sit together, `
    + `<b style="color:var(--bad)">red</b> = must sit apart</span></div>`
    + (d.violations ? (d.violations.length ? `<span class="error">${d.violations.join("; ")}</span>`
      : `Checked against the instance itself: <b>every condition holds</b>.`) : "");

  $("results-title").textContent = "The SAT formula and DPLL";
  const res = el("div");
  res.append(table(["", ""], [
    ["variables", `<b>${fmt(d.variables)}</b> = ${fmt(d.x_variables)} x[g,t] + ${fmt(d.variables - d.x_variables)} counter`],
    ["clauses", `<b>${fmt(d.clauses)}</b>`],
    ["pairs", `${fmt(d.apart.length)} apart · ${fmt(d.together.length)} together`],
    ["DPLL", `${sat === true ? '<span class="ok">SAT</span>' : sat === false ? '<span class="no">UNSAT</span>' : "stopped"} in ${fmt(d.dpll.ms)} ms`],
    ["", `${fmt(d.dpll.decisions)} decisions · ${fmt(d.dpll.propagations)} propagations · ${fmt(d.dpll.conflicts)} conflicts`],
  ]));
  res.append(el("h2", { style: "margin-top:10px", text: "Clauses per condition" }));
  res.append(bars(d.families.map(([label, count], k) => ({ label: label.slice(0, 3), value: count, color: SERIES[k % SERIES.length] }))));
  res.append(el("p", { class: "note", html: d.families.map(([l]) => l).join(" · ") }));
  $("results").replaceChildren(res);

  $("chart-title").textContent = "Men and women per table";
  if (d.layout) {
    const rows = d.layout.map((guests, t) => {
      const m = guests.filter((g) => men.has(g)).length;
      return el("div", { class: "bar" }, [el("span", { text: `table ${t + 1}` }),
        el("div", { class: "track", style: "display:flex" }, [
          el("div", { class: "fill", style: `width:${(m / d.seats) * 100}%;background:var(--man);border-radius:0` }),
          el("div", { class: "fill", style: `width:${((guests.length - m) / d.seats) * 100}%;background:var(--woman);border-radius:0` })]),
        el("span", { class: "v", text: `${m} / ${guests.length - m}` })]);
    });
    $("chart").replaceChildren(el("div", { class: "bars" }, rows),
      el("p", { class: "note", text: `Allowed: ${d.men_range[0]}–${d.men_range[1]} men at each table of ${d.seats} (|men − women| ≤ ${d.difference}).` }));
  } else $("chart").replaceChildren(el("p", { class: "note", text: "No seating to show." }));
}

/* ------------------------------------------------------------------ Killer Sudoku */

const cellName = ([r, c]) => "ABCDEFGHI"[r] + (c + 1);

function drawKiller(d) {
  const m = d.method, cmp = d.compare[m];
  stage(`${d.title} · ${d.cages.length} cages, ${d.singles.length} single-cell`,
    cmp.solved ? `✓ ${m}: ${fmt(cmp.nodes)} nodes` : "budget used up", cmp.solved);
  const cageOf = new Map();
  d.cages.forEach(([, cells], k) => cells.forEach(([r, c]) => cageOf.set(r * 9 + c, k)));
  const singles = new Map(d.singles.map(([[r, c], v]) => [r * 9 + c, v]));

  // grids[i] = the assignment after i events; step 0 = only the single-cell cages
  const base = new Int8Array(81);
  singles.forEach((v, k) => { base[k] = v; });
  const grids = [base];
  const depth = [singles.size];
  let cur = base.slice(), assigned = singles.size;
  for (const [[r, c], val, ok] of d.trace) {
    if (val === null) { cur[r * 9 + c] = 0; assigned--; } else if (ok) { cur[r * 9 + c] = val; assigned++; }
    grids.push(cur.slice());
    depth.push(assigned);
  }
  const final = Int8Array.from(d.solution.flat());
  const extra = d.truncated || !cmp.solved;
  if (extra) { grids.push(final); depth.push(81); }

  setSteps(grids.length, (i) => {
    const g = grids[i], ev = i > 0 && i <= d.trace.length ? d.trace[i - 1] : null;
    const svg = sv("svg", { viewBox: "-0.05 -0.05 9.1 9.1", width: "100%", height: "100%", role: "img", "aria-label": "grid" });
    for (let r = 0; r < 9; r++) for (let c = 0; c < 9; c++) {
      const k = r * 9 + c;
      let cls = "kcell" + (singles.has(k) ? " single" : "");
      if (ev && ev[0][0] === r && ev[0][1] === c) cls += ev[1] === null ? " undo" : ev[2] ? " ok" : " bad";
      svg.append(sv("rect", { x: c, y: r, width: 1, height: 1, class: cls }));
      svg.append(sv("rect", { x: c, y: r, width: 1, height: 1, class: "kgrid", fill: "none" }));
    }
    const inset = 0.08;
    for (let r = 0; r < 9; r++) for (let c = 0; c < 9; c++) {
      const k = cageOf.get(r * 9 + c);
      const same = (rr, cc) => rr >= 0 && rr < 9 && cc >= 0 && cc < 9 && cageOf.get(rr * 9 + cc) === k;
      if (!same(r - 1, c)) svg.append(sv("line", { x1: c + inset, x2: c + 1 - inset, y1: r + inset, y2: r + inset, class: "kcage" }));
      if (!same(r + 1, c)) svg.append(sv("line", { x1: c + inset, x2: c + 1 - inset, y1: r + 1 - inset, y2: r + 1 - inset, class: "kcage" }));
      if (!same(r, c - 1)) svg.append(sv("line", { x1: c + inset, x2: c + inset, y1: r + inset, y2: r + 1 - inset, class: "kcage" }));
      if (!same(r, c + 1)) svg.append(sv("line", { x1: c + 1 - inset, x2: c + 1 - inset, y1: r + inset, y2: r + 1 - inset, class: "kcage" }));
    }
    d.cages.forEach(([total, cells]) => {
      const [r, c] = cells[0];
      svg.append(sv("text", { x: c + 0.12, y: r + 0.3, class: "ksum", text: total }));
    });
    for (let b = 0; b <= 9; b += 3) {
      svg.append(sv("line", { x1: b, x2: b, y1: 0, y2: 9, class: "kbox" }));
      svg.append(sv("line", { x1: 0, x2: 9, y1: b, y2: b, class: "kbox" }));
    }
    for (let r = 0; r < 9; r++) for (let c = 0; c < 9; c++) {
      const k = r * 9 + c;
      let v = g[k], cls = "kval" + (singles.has(k) ? " fixed" : "");
      if (ev && ev[0][0] === r && ev[0][1] === c && ev[1] !== null && !ev[2]) { v = ev[1]; cls += " bad"; }
      if (v) svg.append(sv("text", { x: c + 0.5, y: r + 0.56, class: cls, text: v }));
    }
    $("viz").replaceChildren(svg);
    let text;
    if (i === 0) text = `<b>Step 1:</b> the ${singles.size} single-cell cages are placed first: `
      + d.singles.map(([cell, v]) => `${cellName(cell)}=${v}`).join(", ");
    else if (!ev) text = d.truncated ? `The replay stops after ${fmt(d.trace.length)} events; this is the solution.` : "The solution.";
    else if (ev[1] === null) text = `Event ${i}: <b>${cellName(ev[0])}</b> cleared: every value below it failed, the search backs up`;
    else text = `Event ${i}: <b>${cellName(ev[0])} = ${ev[1]}</b> ${ev[2] ? '<span class="ok">kept</span>' : '<span class="no">rejected</span>'}`
      + (ev[2] ? "" : m === "bt" ? " (breaks a constraint)" : " (a domain became empty)");
    $("info").innerHTML = text + `<br><b>${depth[i]}</b> of 81 cells filled · method <b>${m}</b>`
      + (i === grids.length - 1 && !extra ? ' · <span class="ok">solved</span>' : "");
    drawDepthChart(depth, i);
  }, 0);

  $("results-title").textContent = "The four CSP methods";
  const methods = Object.keys(d.compare);
  const res = el("div");
  res.append(table(["method", "nodes", "rejected", "ms", "result"], methods.map((k) => {
    const x = d.compare[k];
    return [k, fmt(x.nodes), fmt(x.fails), x.ms, x.solved ? '<span class="ok">solved</span>' : '<span class="no">budget</span>'];
  }), { num: [1, 2, 3], sel: methods.indexOf(m), pick: (k) => { S.params.killer.method = methods[k]; changed("method"); } }));
  res.append(el("p", { class: "note", text: "Single-cell cages are placed first in every method. Budget 100,000 nodes. Click a row to replay it." }));
  res.append(bars(methods.map((k, j) => ({ label: k, value: d.compare[k].nodes, color: SERIES[j + 1] })), { log: true }));
  $("results").replaceChildren(res);
}

function drawDepthChart(depth, i) {
  $("chart-title").textContent = "Filled cells during the search";
  const step = Math.max(1, Math.floor(depth.length / 600));
  const pts = [];
  for (let k = 0; k < depth.length; k += step) pts.push([k, depth[k]]);
  pts.push([depth.length - 1, depth[depth.length - 1]]);
  $("chart").replaceChildren(lineChart([{ name: "filled cells", color: "var(--accent)", points: pts }],
    { xLabel: "event", yLabel: "cells", yMin: 0, yMax: 81, cursor: i, h: 190 }),
  el("p", { class: "note", text: "Every drop is backtracking. With strong propagation the line climbs almost straight to 81." }));
}

/* ------------------------------------------------------------------ Torso decompositions */

function drawTorso(d) {
  if (d.graph === "example") return drawTorsoExample(d);
  const best = d.rows.reduce((a, b) => (b.hv20 > a.hv20 ? b : a));
  const base = d.rows[0];
  stage(`ESA ${d.graph === "random" ? "random graph" : d.graph + ".gr"}: ${fmt(d.n)} vertices, ${fmt(d.m)} edges`,
    `best: ${best.label}, HV ${fmt(best.hv20)}`, true);
  setSteps(1, null);
  const others = d.rows.flatMap((r) => (r.front.length > 1 ? [r.front[1][0]] : []));
  const zoom = Math.max(0, Math.min(...others) - Math.round(d.n * 0.02));
  const series = d.rows.map((r, k) => ({ name: r.label, color: SERIES[k], points: r.front, step: true, extendTo: d.n,
    opacity: r === best ? 1 : 0.8 }));
  series.push({ name: "20 submitted points", color: "var(--text)", points: best.chosen, dots: true, step: false, dash: "0 1000" });
  $("viz").replaceChildren(el("div", { style: "width:100%" }, [
    lineChart(series, { xMin: zoom, xMax: d.n, yMin: 0, xLabel: "t (vertices set aside)", yLabel: "width", w: 640, h: 330,
      label: "Pareto fronts" })]));
  $("info").innerHTML = `The chart starts at t = ${fmt(zoom)}: before that every front is flat at its width(0) `
    + `(${d.rows.map((r) => r.width0).join(" / ")}). Lower is better; each step is a point (t, width) of the archive. `
    + `Hypervolume reference (${fmt(d.ref[0])}, ${fmt(d.ref[1])}).`;

  $("results-title").textContent = "Construction, then local search";
  const res = el("div");
  res.append(table(["", "evals", "HV (front)", "HV (20)", "w(0)", "s"], d.rows.map((r) =>
    [r.label, fmt(r.evaluations), fmt(r.hv), fmt(r.hv20) + (r === best ? " ★" : ""), r.width0, (r.ms / 1000).toFixed(1)]),
  { num: [1, 2, 3, 4, 5], sel: d.rows.indexOf(best) }));
  res.append(el("p", { class: "note", text: `${fmt(d.budget)} evaluations per method, ${d.starts} randomised starts. HV (20) is the score of what would be submitted.` }));
  res.append(el("h2", { style: "margin-top:10px", text: "Gain over min-degree (HV of 20)" }));
  res.append(bars(d.rows.slice(1).map((r, k) => ({ label: r.label.replace(" randomised", " rand."), value: r.hv20 - base.hv20,
    text: "+" + fmt(r.hv20 - base.hv20), color: SERIES[k + 1] }))));
  $("results").replaceChildren(res);

  $("chart-title").textContent = `The 20 points of ${best.label}`;
  $("chart").replaceChildren(el("div", { class: "chips" }, best.chosen.map(([t, w]) => el("span", { class: "chip", text: `(${t}, ${w})` }))),
    el("p", { class: "note", text: "Each point is one decision vector [order…, t]. The first point, t = 0, carries most of the hypervolume." }));
}

function drawTorsoExample(d) {
  stage("The problem page's example: 10 vertices, 9 edges", "t = 6: size 4, width 2", true);
  const W = 640, gap = 58, x0 = 58, rowH = 200;
  setSteps(d.n, (t) => {
    const svg = sv("svg", { viewBox: `0 0 ${W} ${rowH * 2}`, width: "100%", class: "ord-svg", role: "img", "aria-label": "orders" });
    d.orders.forEach((o, k) => {
      const y = k * rowH + 100, pos = new Map(o.order.map((v, i) => [v, i]));
      const X = (v) => x0 + pos.get(v) * gap;
      svg.append(sv("text", { x: 8, y: k * rowH + 16, text: `${o.label}: width(t = ${t}) = ${o.width[t]}`, style: "font-weight:700;fill:var(--text)" }));
      svg.append(sv("rect", { x: x0 + t * gap - gap / 2, y: k * rowH + 24, width: (d.n - t) * gap, height: rowH - 36, rx: 10,
        fill: "var(--soft)", stroke: "var(--accent)", "stroke-dasharray": "4 3" }));
      for (const [a, b] of d.edges) {
        const [u, v] = pos.get(a) < pos.get(b) ? [a, b] : [b, a];
        const h = 8.5 * (pos.get(v) - pos.get(u));
        svg.append(sv("path", { d: `M${X(u)},${y - 14} Q${(X(u) + X(v)) / 2},${y - 14 - 2 * h} ${X(v)},${y - 14}`, class: "ord-edge" }));
      }
      for (const [a, b] of o.fill) {
        const h = 8.5 * Math.abs(pos.get(b) - pos.get(a));
        svg.append(sv("path", { d: `M${X(a)},${y + 14} Q${(X(a) + X(b)) / 2},${y + 14 + 2 * h} ${X(b)},${y + 14}`, class: "ord-fill" }));
      }
      o.order.forEach((v, i) => {
        svg.append(sv("circle", { cx: X(v), cy: y, r: 13, class: "ord-node" + (i >= t ? " torso" : "") }));
        svg.append(sv("text", { x: X(v), y, class: "ord-label", text: v }));
        svg.append(sv("text", { x: X(v), y: k * rowH + rowH - 6, "text-anchor": "middle",
          style: `fill:${i >= t && o.out[i] === o.width[t] ? "var(--bad)" : "var(--muted)"};font-weight:700`, text: o.out[i] }));
      });
    });
    $("viz").replaceChildren(svg);
    $("info").innerHTML = `t = <b>${t}</b>: the torso is the last <b>${d.n - t}</b> vertices (shaded). Grey arcs: edges, pointing right; `
      + `red dashed: fill edges added while scanning left to right. The number under a vertex is its outdegree; `
      + `width(t) is the largest one in the torso (red).`;
    $("chart-title").textContent = "width(t) of both orders";
    $("chart").replaceChildren(lineChart(d.orders.map((o, k) => ({ name: o.label, color: SERIES[k + 1], step: true,
      points: o.width.map((w, i) => [i, w]) })), { xLabel: "t", yLabel: "width", yMin: 0, cursor: t, h: 190 }));
  }, 6);
  $("results-title").textContent = "Two orders of the same graph";
  $("results").replaceChildren(table(["order", "width(0)", "points (t, width)", "HV"], d.orders.map((o) =>
    [o.label, o.width[0], o.front.map(([t, w]) => `(${t},${w})`).join(" "), fmt(o.hv)]), { num: [1, 3] }),
  el("p", { class: "note", text: "One order gives the width for every t (a suffix maximum), so the search is over orders. Reference point (10, 10)." }));
}

init();
