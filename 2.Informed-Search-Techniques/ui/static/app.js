"use strict";
/* Informed Search Techniques: the page for the four Detyra 2 problems.
   The server runs the searches (/api/run); this file draws what comes back.
   Like the Detyra 1 page: a Search / Solution switch with a player, the Python value of the
   state, and a full comparison in a pop-up (click the chart or press C). */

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
  for (const kid of [].concat(kids)) if (kid !== null && kid !== undefined && kid !== false) e.append(kid);
  return e;
}
function sv(tag, attrs = {}, kids = []) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v);
  }
  for (const kid of [].concat(kids)) if (kid !== null && kid !== undefined && kid !== false) e.append(kid);
  return e;
}
const wait = (node, ms) => { node.style.setProperty("--d", `${Math.round(ms)}ms`); return node; };   // animation delay
const fmt = (x) => (x === null || x === undefined ? "–" : typeof x === "number" ? x.toLocaleString("en-US") : x);
const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } },
};

const S = { problems: null, current: null, params: store.get("d2-params", {}), seg: {}, data: null, token: 0,
  steps: 1, step: 0, timer: null, onStep: null, clock: null, intro: false, mode: store.get("d2-mode", {}),
  repr: null, logx: true, zoom: true };

/* ------------------------------------------------------------------ start-up */

async function init() {
  initTheme();
  if (!window.anime) document.documentElement.classList.add("css-fx");   // offline: the CSS effects play instead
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
    for (const spec of p.params) {                      // drop saved values a parameter no longer offers
      if (spec.kind === "radio" && !spec.options.some(([v]) => v === S.params[key][spec.key])) S.params[key][spec.key] = spec.value;
    }
    nav.append(el("button", { "data-key": key, title: `${p.title} (${i + 1})`, onclick: () => select(key) },
      [el("span", { text: p.icon }), el("span", { class: "tab-text", html: `${p.title} <small>· ${p.method}</small>` })]));
  });
  document.querySelectorAll("#player [data-go]").forEach((b) => b.addEventListener("click", () => playerAction(b.dataset.go)));
  document.querySelectorAll("#mode button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
  $("sol-play").addEventListener("click", playSolution);
  $("step").addEventListener("input", (e) => { pause(); go(+e.target.value); });
  $("speed").addEventListener("input", () => { if (S.timer) { pause(); play(); } });
  $("keys-btn").addEventListener("click", () => $("keys-pop").classList.toggle("on"));
  $("repr").addEventListener("click", () => S.repr && openModal(`Python value: ${S.repr.type}`, S.repr.note || "",
    el("pre", { class: "full-value", text: S.repr.full })));
  $("chart-card").addEventListener("click", (e) => { if (!e.target.closest("tr[data-pick], .options")) openCompare(); });
  $("modal-close").addEventListener("click", closeModal);
  $("modal").addEventListener("click", (e) => { if (e.target === $("modal")) closeModal(); });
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
  if (e.key === "Escape") { closeModal(); $("keys-pop").classList.remove("on"); return; }
  if ($("modal").classList.contains("on")) return;
  if (e.key >= "1" && e.key <= "4") { select(ORDER[+e.key - 1]); return; }
  if (e.key === "s" || e.key === "S") { toggleMode(); return; }
  if (e.key === "c" || e.key === "C") { openCompare(); return; }
  const actions = { " ": "play", ArrowLeft: "prev", ArrowRight: "next", Home: "first", End: "last" };
  if (actions[e.key] && S.steps > 1) { e.preventDefault(); playerAction(actions[e.key]); }
}

function select(key) {
  closeModal();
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

function optionsFor(key, spec, values) {
  if (key === "killer" && spec.key === "pick") {        // the stored puzzles of the chosen level, then "new"
    const count = S.problems.killer.stored[values.level] || 0;
    const opts = Array.from({ length: count }, (_, i) => [String(i + 1), String(i + 1)]);
    return opts.concat([["new", values.level === "expert" ? "new (≈1 min)" : "new"]]);
  }
  return spec.options;
}

function renderParams() {
  const key = S.current, specs = S.problems[key].params, values = S.params[key];
  const box = $("params");
  box.replaceChildren();
  for (const spec of specs) {
    const hidden = paramHidden(key, spec.key) ? " param-hidden" : "";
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
      box.append(el("label", { class: "slider" + hidden }, [el("span", {}, [el("span", { text: spec.label }), label]), input]));
    } else {
      const options = optionsFor(key, spec, values);
      if (!options.some(([v]) => v === values[spec.key])) values[spec.key] = options[0][0];
      const opts = el("div", { class: "options", role: "radiogroup", "aria-label": spec.label });
      for (const [value, text] of options) {
        opts.append(el("button", { class: values[spec.key] === value ? "on" : "", text, role: "radio",
          "aria-checked": values[spec.key] === value ? "true" : "false",
          onclick: () => { values[spec.key] = value; changed(spec.key); } }));
      }
      box.append(el("div", { class: "radio" + hidden }, [el("span", { text: spec.label }), opts]));
    }
  }
}

function paramHidden(key, name) {
  const v = S.params[key];
  if (key === "killer" && name === "seed") return v.pick !== "new";
  if (key === "torso" && ["budget", "starts", "seed"].includes(name)) return v.graph === "example";
  return false;
}

function changed(name) {
  store.set("d2-params", S.params);
  renderParams();
  if (S.current === "queens" && (name === "heuristic" || name === "search") && S.data && S.data.problem === "queens") { draw(); return; }
  run();
}

function renderModel() {
  const p = S.problems[S.current];
  const i = Math.min(S.seg[S.current] || 0, p.model.length - 1);
  $("segments").replaceChildren(...p.model.map(([name], k) =>
    el("button", { class: k === i ? "on" : "", text: name, onclick: () => { S.seg[S.current] = k; renderModel(); } })));
  $("model-body").innerHTML = p.model[i][1];
  if (S.current === "seating" && p.model[i][0] === "Counter") {
    $("model-body").append(el("button", { class: "icon-btn sol-play", style: "margin-top:6px", text: "⤢ open the counter circuit",
      onclick: openCircuit }));
  }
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
    S.intro = true;                       // the first drawing of a new run plays the start-up effects
    draw();
    S.intro = false;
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

/* ------------------------------------------------------------------ start-up effects with anime.js */

/* Every element carries its start time in --d (set by wait()); anime.js plays the effect at that
   time, then clears its inline styles so hover effects keep working. Without anime.js the root
   keeps its "intro" class and style.css plays the same effects. */
function playIntro(root) {
  if (!root) return;
  root.classList.add("intro");
  if (!window.anime) return;
  const at = (node) => parseFloat(node.style.getPropertyValue("--d")) || 0;
  const all = (sel) => [...root.querySelectorAll(sel)];
  const clean = (anim) => anim.animatables.forEach(({ target }) => {
    target.style.opacity = ""; target.style.transform = ""; target.style.strokeDasharray = ""; target.style.strokeDashoffset = "";
  });
  const run = (targets, props) => targets.length && anime({ targets, delay: at, complete: clean, ...props });
  run(all(".sq, .kcell, .cross, .tbl-label, .tbl-sub, .ord-fill, .ord-label"), { opacity: [0, 1], duration: 450, easing: "easeOutQuad" });
  const fade = { value: [0, 1], easing: "linear", duration: 250 };   // opacity never overshoots
  run(all(".queen"), { translateY: [-1.6, 0], scale: [1.4, 1], opacity: fade, duration: 950, easing: "easeOutElastic(1, .55)" });
  const lines = all(".attack, .ord-edge, .series.draw");
  lines.forEach((l) => { l.style.strokeDasharray = "1"; l.style.strokeDashoffset = "1"; });
  run(lines, { strokeDashoffset: [1, 0], duration: 650, easing: "easeInOutSine" });
  run(all(".tbl-shape"), { scale: [0.2, 1], rotate: [-30, 0], opacity: fade, duration: 750, easing: "easeOutBack" });
  run(all(".chair"), { scale: [0, 1], opacity: fade, duration: 420, easing: "easeOutBack" });
  run(all(".guest"), { translateY: [-16, 0], scale: [0.5, 1], opacity: fade, duration: 700, easing: "easeOutBounce" });
  run(all(".kval.fixed, .ord-node, .dot.pop"), { scale: [0, 1], opacity: fade, duration: 700, easing: "easeOutElastic(1, .5)" });
}

/* ------------------------------------------------------------------ search / solution modes */

function modes(available, fallback) {
  let m = S.mode[S.current];
  if (!available.includes(m)) m = available.includes(fallback) ? fallback : available[0];
  document.querySelectorAll("#mode button").forEach((b) => {
    if (b.dataset.mode === "build") b.style.display = available.includes("build") ? "" : "none";
    b.disabled = !available.includes(b.dataset.mode);
    b.classList.toggle("on", b.dataset.mode === m);
    b.title = b.disabled ? "Not recorded for this problem" : { search: "Replay the search (S)", solution: "Play the solution (S)",
      build: "Assemble the structure concurrently (S)" }[b.dataset.mode];
  });
  $("sol-play").style.display = available.includes("solution") ? "" : "none";
  return m;
}
function setMode(m) {
  if (document.querySelector(`#mode button[data-mode="${m}"]`).disabled) return;
  S.mode[S.current] = m;
  store.set("d2-mode", S.mode);
  pause();
  draw();
}
function toggleMode() {
  const all = [...document.querySelectorAll("#mode button")].filter((b) => !b.disabled && b.style.display !== "none");
  const i = all.findIndex((b) => b.classList.contains("on"));
  if (all.length > 1) setMode(all[(i + 1) % all.length].dataset.mode);
}
function playSolution() {
  if (S.mode[S.current] !== "solution") setMode("solution");
  go(0);
  play();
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

/* the Python value of the shown state, like the Detyra 1 page */
function setRepr(type, full, note) {
  S.repr = { type, full, note };
  const preview = full.length > 160 ? full.slice(0, 160) + " …" : full;
  $("repr").innerHTML = `<b>${type}</b> ${preview.replace(/</g, "&lt;")}`;
  $("repr").style.display = "";
}
function noRepr() { S.repr = null; $("repr").style.display = "none"; }

/* ------------------------------------------------------------------ the pop-up */

function openModal(title, sub, body, tools = []) {
  $("modal-title").textContent = title;
  $("modal-sub").textContent = sub || "";
  $("modal-tools").replaceChildren(...tools);
  $("modal-body").replaceChildren(body);
  $("modal").classList.add("on");
  $("modal").setAttribute("aria-hidden", "false");
  pause();
}
function closeModal() {
  $("modal").classList.remove("on");
  $("modal").setAttribute("aria-hidden", "true");
}
function toggle(label, options, value, onPick) {
  const box = el("div", { class: "options", role: "radiogroup", "aria-label": label, title: label });
  for (const [v, text] of options) {
    box.append(el("button", { class: v === value ? "on" : "", text, onclick: () => onPick(v) }));
  }
  return box;
}
function card(title, color, rows, best = []) {
  return el("div", { class: "cmp-card" }, [
    el("h3", {}, [color ? el("i", { style: `background:${color}` }) : null, title]),
    el("dl", {}, rows.flatMap(([k, v], i) => [el("dt", { text: k }), el("dd", { class: best.includes(i) ? "best" : "", html: String(v) })])),
  ]);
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

/* series: [{name, color, points: [[x, y]], step, dots, dash, extendTo}]
   options: w, h, xMin, xMax, yMin, yMax, xLabel, yLabel, cursor, marker [x, y], intro,
            xLog (log10(1 + x) axis), hover (vertical line + read-out of every series) */
function lineChart(series, o = {}) {
  const W = o.w || 560, H = o.h || 220, L = 46, R = 10, T = 10, B = 30;
  const xs = series.flatMap((s) => s.points.map((p) => p[0]).concat(s.extendTo !== undefined ? [s.extendTo] : []));
  const ys = series.flatMap((s) => s.points.map((p) => p[1]));
  const x0 = o.xMin ?? Math.min(...xs), x1 = o.xMax ?? Math.max(...xs);
  const y0 = o.yMin ?? Math.min(0, ...ys), y1 = o.yMax ?? Math.max(...ys, 1);
  const lx = (x) => (o.xLog ? Math.log10(1 + Math.max(0, x)) : x);
  const X = (x) => L + ((lx(x) - lx(x0)) / ((lx(x1) - lx(x0)) || 1)) * (W - L - R);
  const Y = (y) => H - B - ((y - y0) / ((y1 - y0) || 1)) * (H - T - B);
  const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart" + (o.intro ? " intro" : ""), role: "img", "aria-label": o.label || "chart" });
  for (const t of ticks(y0, y1, 4)) {
    svg.append(sv("line", { x1: L, x2: W - R, y1: Y(t), y2: Y(t), class: "grid" }));
    svg.append(sv("text", { x: L - 6, y: Y(t) + 3, "text-anchor": "end", text: fmt(t) }));
  }
  const xt = o.xLog ? [0, 1, 10, 100, 1000, 10000, 100000].filter((v) => v >= x0 && v <= x1) : ticks(x0, x1, 6);
  for (const t of xt) svg.append(sv("text", { x: X(t), y: H - B + 14, "text-anchor": "middle", text: fmt(t) }));
  svg.append(sv("line", { x1: L, x2: W - R, y1: H - B, y2: H - B, class: "axis" }));
  svg.append(sv("line", { x1: L, x2: L, y1: T, y2: H - B, class: "axis" }));
  if (o.xLabel) svg.append(sv("text", { x: W - R, y: H - 3, "text-anchor": "end", text: o.xLabel + (o.xLog ? " (log)" : "") }));
  if (o.yLabel) svg.append(sv("text", { x: 4, y: T + 2, "dominant-baseline": "hanging", text: o.yLabel }));
  const clip = (p) => p.filter(([x]) => x >= x0 && x <= x1);
  // the hypervolume: the area the points dominate up to the reference point (rt, rw), drawn
  // under the series; above the chart's top it continues to rw
  for (const [ai, ar] of (o.areas || []).entries()) {
    const pts = [...ar.points].sort((a, b) => a[0] - b[0]);
    const [rt, rw] = ar.ref, top = Math.min(rw, y1);
    let dpath = "";
    pts.forEach(([t, w], k) => {
      const next = k + 1 < pts.length ? pts[k + 1][0] : rt;
      const a = Math.max(t, x0), b = Math.min(next, x1);
      if (b <= a || w >= top) return;
      dpath += `M${X(a)},${Y(top)}V${Y(w)}H${X(b)}V${Y(top)}Z`;
    });
    if (dpath) svg.append(sv("path", { d: dpath, class: "hv-area" + (ai ? " second" : "") }, sv("title", { text: ar.name || "hypervolume" })));
  }
  if (o.slab) {
    const [a, b, w, rw] = o.slab, top = Math.min(rw, y1);
    const xa = Math.max(a, x0), xb = Math.min(b, x1);
    if (xb > xa && w < top) svg.append(sv("rect", { x: X(xa), y: Y(top), width: X(xb) - X(xa), height: Y(w) - Y(top), class: "hv-slab" }));
  }
  series.forEach((s, si) => {
    const pts = clip(s.points);
    if (!pts.length) return;
    let d = `M${X(pts[0][0])},${Y(pts[0][1])}`;
    for (let i = 1; i < pts.length; i++) d += s.step ? `H${X(pts[i][0])}V${Y(pts[i][1])}` : `L${X(pts[i][0])},${Y(pts[i][1])}`;
    if (s.extendTo !== undefined) d += `H${X(Math.min(s.extendTo, x1))}`;
    const drawIn = o.intro && !s.dash;
    if (!s.dotsOnly) {
      svg.append(wait(sv("path", { d, class: "series" + (drawIn ? " draw" : ""), stroke: s.color, "stroke-dasharray": s.dash || null,
        opacity: s.opacity || 1, pathLength: drawIn ? 1 : null }), si * 160));
    }
    if (s.dots) pts.forEach(([x, y], k) => svg.append(wait(sv("circle", { cx: X(x), cy: Y(y), r: 3.2, fill: s.color,
      class: "dot" + (o.intro ? " pop" : "") }, sv("title", { text: `${s.name}: (${fmt(x)}, ${fmt(y)})` })), 900 + 40 * k)));
  });
  if (o.cursor !== undefined) svg.append(sv("line", { x1: X(o.cursor), x2: X(o.cursor), y1: T, y2: H - B, stroke: "var(--accent)", "stroke-width": 1.5 }));
  if (o.marker) svg.append(sv("circle", { cx: X(o.marker[0]), cy: Y(o.marker[1]), r: 6, fill: "none", stroke: "var(--accent)", "stroke-width": 2.5 }));
  if (o.refPoint && o.refPoint[0] <= x1 && o.refPoint[1] <= y1) {
    svg.append(sv("circle", { cx: X(o.refPoint[0]), cy: Y(o.refPoint[1]), r: 4, class: "hv-ref" }, sv("title", { text: `reference point (${fmt(o.refPoint[0])}, ${fmt(o.refPoint[1])})` })));
    svg.append(sv("text", { x: X(o.refPoint[0]) - 6, y: Y(o.refPoint[1]) + 14, "text-anchor": "end", class: "hv-note", text: "reference point" }));
  }
  const wrap = el("div", { class: "chart-wrap" }, [svg]);
  if (o.hover) {
    const tip = el("div", { class: "chart-tip" });
    const line = sv("line", { y1: T, y2: H - B, class: "hover-line", visibility: "hidden" });
    svg.append(line);
    const area = sv("rect", { x: L, y: T, width: W - L - R, height: H - T - B, fill: "transparent" });
    svg.append(area);
    const valueAt = (s, x) => {
      let best = null;
      const first = s.points[0], last = s.points[s.points.length - 1];
      if (!first || x < first[0] - 0.5) return null;
      if (!s.step && s.extendTo === undefined && x > last[0] + 0.5) return null;   // this run had already ended
      for (const p of s.points) {
        if (s.step || s.extendTo !== undefined) { if (p[0] <= x) best = p; else break; }
        else if (!best || Math.abs(p[0] - x) < Math.abs(best[0] - x)) best = p;
      }
      return best;
    };
    area.addEventListener("mousemove", (ev) => {
      const box = svg.getBoundingClientRect();
      const px = ((ev.clientX - box.left) / box.width) * W;
      const f = (px - L) / (W - L - R);
      const lxv = lx(x0) + f * (lx(x1) - lx(x0));
      const xv = o.xLog ? 10 ** lxv - 1 : lxv;
      line.setAttribute("x1", px); line.setAttribute("x2", px); line.setAttribute("visibility", "visible");
      const rows = series.filter((s) => s.name && !s.dotsOnly).map((s) => {
        const p = valueAt(s, xv);
        return p ? `<div><i style="background:${s.color}"></i>${s.name}: <b>${fmt(p[1])}</b></div>` : "";
      }).join("");
      tip.innerHTML = `<div><b>${o.xLabel || "x"} = ${fmt(Math.round(xv))}</b></div>` + rows;
      tip.style.display = "block";
      const wb = wrap.getBoundingClientRect();
      const left = ev.clientX - wb.left + 14;
      tip.style.left = Math.min(left, wb.width - tip.offsetWidth - 4) + "px";
      tip.style.top = Math.max(0, ev.clientY - wb.top - tip.offsetHeight - 8) + "px";
    });
    area.addEventListener("mouseleave", () => { tip.style.display = "none"; line.setAttribute("visibility", "hidden"); });
    wrap.append(tip);
  }
  const legend = el("div", { class: "legend" }, series.filter((s) => s.name).map((s) =>
    el("span", {}, [el("i", { style: `background:${s.color}` }), s.name])));
  return el("div", {}, [wrap, legend]);
}

function stage(title, badge, good) {
  $("stage-title").textContent = title;
  $("badge").textContent = badge || "";
  $("badge").className = "badge" + (good === true ? " good" : good === false ? " bad" : "");
}

/* ------------------------------------------------------------------ Blocked N-Queens */

const sqName = ([r, c]) => `(${r + 1},${c + 1})`;

/* attacking pairs of a board, in the version's own rules (walls stop attacks) */
function conflictsOf(d, queens) {
  const blocked = new Set(d.blocked.map(([a, b]) => a * 100 + b));
  const out = [];
  for (let i = 0; i < queens.length; i++) for (let j = i + 1; j < queens.length; j++) {
    const [r1, c1] = queens[i], [r2, c2] = queens[j];
    const dr = Math.sign(r2 - r1), dc = Math.sign(c2 - c1);
    if (!(r1 === r2 || c1 === c2 || Math.abs(r1 - r2) === Math.abs(c1 - c2))) continue;
    let free = true;
    if (d.walls) for (let r = r1 + dr, c = c1 + dc; r !== r2 || c !== c2; r += dr, c += dc) if (blocked.has(r * 100 + c)) { free = false; break; }
    if (free) out.push([i, j]);
  }
  return out;
}

function queensRepr(d, queens) {
  if (!d.walls) {
    const rows = [...queens].sort((a, b) => a[1] - b[1]).map(([r]) => r);
    return [`tuple[${rows.length}]`, `(${rows.join(", ")})`];
  }
  const sq = [...queens].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  return [`tuple[${sq.length}]`, `(${sq.map(([r, c]) => `(${r}, ${c})`).join(", ")})`];
}

function renderBoard(d, queens, conflicts, move, intro, newest) {
  const n = d.n, blocked = new Set(d.blocked.map(([a, b]) => a * 100 + b));
  const svg = sv("svg", { viewBox: `-0.05 -0.05 ${n + 0.1} ${n + 0.1}`, width: "100%", height: "100%", role: "img",
    "aria-label": "board" });
  // start-up: the squares fade in as a wave, the blocked squares get their cross, the queens are
  // placed column by column, then the attack lines are drawn from queen to queen
  const placed = 380 + n * 95;
  for (let a = 0; a < n; a++) for (let b = 0; b < n; b++) {
    svg.append(wait(sv("rect", { x: b, y: a, width: 1, height: 1,
      class: "sq" + (blocked.has(a * 100 + b) ? " blocked" : (a + b) % 2 ? " dark" : "") }), (a + b) * 14));
    if (blocked.has(a * 100 + b)) {
      const at = 220 + (a + b) * 14;
      svg.append(wait(sv("line", { x1: b + 0.25, y1: a + 0.25, x2: b + 0.75, y2: a + 0.75, class: "cross" }), at));
      svg.append(wait(sv("line", { x1: b + 0.75, y1: a + 0.25, x2: b + 0.25, y2: a + 0.75, class: "cross" }), at + 60));
    }
  }
  conflicts.forEach(([i, j], k) => {
    const [p, q] = [queens[i], queens[j]];
    svg.append(wait(sv("line", { x1: p[1] + 0.5, y1: p[0] + 0.5, x2: q[1] + 0.5, y2: q[0] + 0.5, class: "attack", pathLength: 1 }),
      placed + 60 + k * 45));
  });
  if (move) svg.append(sv("line", { x1: move[0][1] + 0.5, y1: move[0][0] + 0.5, x2: move[1][1] + 0.5, y2: move[1][0] + 0.5, class: "move-arrow" }));
  for (const [a, b] of queens) {
    const moved = (move && move[1][0] === a && move[1][1] === b) || (newest && newest.some(([r, c]) => r === a && c === b));
    svg.append(wait(sv("text", { x: b + 0.5, y: a + 0.56, "text-anchor": "middle", "dominant-baseline": "middle", "font-size": 0.72,
      class: "queen" + (moved ? " queen-moved" : ""), text: "♛" }), 380 + b * 95 + (a % 2) * 25));
  }
  $("viz").replaceChildren(svg);
  if (intro) playIntro(svg);
}

function queensRun(d) {
  const search = S.params.queens.search || "astar";
  const runs = search === "greedy" ? d.greedy : d.results;
  const name = runs[S.params.queens.heuristic] ? S.params.queens.heuristic : "h4";
  return { search, runs, name, r: runs[name], algo: search === "greedy" ? "Greedy best-first" : "A*" };
}

function drawQueens(d) {
  const { search, runs, name, r, algo } = queensRun(d);
  const mode = modes(["search", "solution"], "search");
  stage(`${d.n} × ${d.n} board, ${d.blocked.length} blocked · ${d.walls ? "walls" : "positions"} version · ${algo} with ${name}`,
    r.found ? `✓ ${r.cost} moves${r.cost === d.optimal ? " · optimal" : ` · optimal is ${d.optimal}`}` : r.stopped ? "budget used up" : "no solution",
    r.found ? r.cost === d.optimal : false);

  if (mode === "search") {
    // the states in the order A* (or greedy) took them out of the frontier, then the goal
    const boards = r.boards.slice();
    const goal = r.found ? r.path[r.path.length - 1].queens : null;
    if (goal) boards.push(goal);
    setSteps(boards.length, (i) => {
      const qs = boards[i], isGoal = goal && i === boards.length - 1;
      const prev = i > 0 ? boards[i - 1] : null;
      const newest = prev ? qs.filter(([a, b]) => !prev.some(([c, e]) => c === a && e === b)) : null;
      renderBoard(d, qs, conflictsOf(d, qs), null, S.intro && i === 0, newest);
      const [g, h] = isGoal ? [r.cost, 0] : r.trace[i] || [null, null];
      const f = search === "greedy" ? `priority h = <b>${h}</b>` : `f = g + h = <b>${g + h}</b>`;
      $("info").innerHTML = (isGoal
        ? `<b>Goal</b> taken out of the frontier after ${fmt(r.expanded)} expansions: ${r.cost} moves`
        : `Expanded state <b>${i + 1}</b>${r.boards.length < r.expanded && i === r.boards.length - 1 ? ` (the replay keeps the first ${r.boards.length} of ${fmt(r.expanded)})` : ""}: g = <b>${g}</b> moves, h = <b>${h}</b>, ${f}`)
        + ` · <b>${conflictsOf(d, qs).length}</b> attacking pairs · moved queen in orange`
        + (isGoal ? `<div class="chips"><span class="chip">${r.answer}</span></div>` : "");
      const [type, full] = queensRepr(d, qs);
      setRepr(type, full, d.walls ? "the set of queen squares (row, column), sorted" : "rows[c] = the row of the queen in column c (from 0)");
      queensChart(d, i);
    }, 0);
  } else {
    const path = r.found ? r.path : [{ queens: d.initial.queens, conflicts: d.initial.conflicts, g: 0, h: {} }];
    setSteps(path.length, (i) => {
      const st = path[i], move = i > 0 ? r.moves[i - 1] : null;
      renderBoard(d, st.queens, st.conflicts, move, S.intro && i === 0);
      const hs = st.h && st.h.h1 !== undefined ? ` · h1 ${st.h.h1}, h2 ${st.h.h2}, h3 ${st.h.h3}, h4 ${st.h.h4}` : "";
      const exact = r.found && r.cost === d.optimal ? ` · h* = <b>${r.cost - i}</b>` : "";
      $("info").innerHTML = (move ? `Move <b>${i}</b> of ${path.length - 1}: queen ${sqName(move[0])} → ${sqName(move[1])}`
        : `Initial board: every queen on the first free square of its column`)
        + `<br>g = <b>${i}</b>${hs}${exact} · <b>${st.conflicts.length}</b> attacking pairs`
        + (i === path.length - 1 && r.found ? `<div class="chips"><span class="chip">${r.answer}</span></div>` : "");
      const [type, full] = queensRepr(d, st.queens);
      setRepr(type, full, d.walls ? "the set of queen squares (row, column), sorted" : "rows[c] = the row of the queen in column c (from 0)");
      queensChart(d, null);
    }, 0);
  }

  $("results-title").textContent = "A* and greedy best-first, each heuristic";
  const names = Object.keys(d.results);
  const moves = (x) => (!x ? "–" : x.found ? x.cost + (x.cost === d.optimal ? " ★" : "") : x.stopped ? "budget" : "–");
  const res = el("div");
  res.append(table(["h", "A*", "exp.", "b*", "greedy", "exp."],
    names.map((h) => {
      const a = d.results[h], g = d.greedy[h];
      return [`<span class="${a.admissible ? "ok" : "no"}">${h}</span>`, moves(a), fmt(a.expanded), a.b ?? "–",
        moves(g), g ? fmt(g.expanded) : "–"];
    }), { num: [1, 2, 3, 4, 5], sel: names.indexOf(name),
      pick: (k) => { S.params.queens.heuristic = names[k]; changed("heuristic"); } }));
  res.append(el("p", { class: "note", html: `Green h = admissible. ★ = fewest moves. b* = effective branching factor of A* `
    + `(N + 1 = 1 + b* + … + b*<sup>d</sup>): the smaller, the better the heuristic. Budget ${fmt(d.budget)} expansions; click a row to replay it.` }));
  res.append(bars(names.filter((h) => runs[h]).map((h, k) => ({ label: `${h} expanded`, value: runs[h].expanded, color: SERIES[k] })), { log: true }));
  res.append(el("p", { class: "note", html: d.min_conflicts
    ? `<b>Min-conflicts:</b> as a CSP with one variable per column, this board is solved in <b>${fmt(d.min_conflicts.steps)}</b> steps (${d.min_conflicts.ms} ms), no search tree at all.`
    : "<b>Min-conflicts:</b> the one-variable-per-column CSP fits the positions version only." }));
  if (d.admissibility) {
    res.append(el("h2", { style: "margin-top:12px", text: "h compared with the exact h*" }));
    res.append(table(["h", "h > h*", "worst h − h*", "mean h/h*"], d.admissibility.rows.map((x) =>
      [x.h, `<span class="${x.over ? "no" : "ok"}">${(x.over * 100).toFixed(1)} %</span>`, x.worst, x.ratio.toFixed(2)]),
      { num: [1, 2, 3] }));
    res.append(el("p", { class: "note", text: `Random states of this board; h* from its ${d.admissibility.solutions} solutions.` }));
  }
  $("results").replaceChildren(res);
}

function queensChart(d, cursor) {
  const { search, name, r } = queensRun(d);
  $("chart-title").textContent = search === "greedy" ? `Greedy with ${name}: h of each expanded state`
    : `A* with ${name}: f = g + h of each expanded state`;
  const tr = r.trace;
  $("chart").replaceChildren(tr.length ? lineChart(search === "greedy" ? [
    { name: "h (the priority)", color: "var(--accent)", points: tr.map(([, h], k) => [k + 1, h]) },
    { name: "g (moves so far)", color: "var(--s6)", points: tr.map(([g], k) => [k + 1, g]), dash: "4 3" },
  ] : [
    { name: "f = g + h", color: "var(--accent)", points: tr.map(([g, h], k) => [k + 1, g + h]) },
    { name: "h", color: "var(--s6)", points: tr.map(([, h], k) => [k + 1, h]), dash: "4 3" },
  ], { xLabel: "expanded state", yLabel: "moves", h: 200, cursor: cursor !== null && cursor < tr.length ? cursor + 1 : undefined })
    : el("p", { class: "note", text: "No state expanded." }),
  el("p", { class: "note", text: (search === "greedy"
    ? "Greedy best-first orders the frontier by h alone and ignores the cost already paid: it expands few states, but its path can be longer than the optimum."
    : name === "h0" ? "h0 = 0 is consistent: f = g never falls, A* is uniform-cost search."
      : name === "h4" ? "h4 is admissible, so the first goal taken out is optimal. It is not consistent (the matching can drop by more than 1 in one move), so f can dip."
        : "Not admissible: the search is greedier, and the first goal found may need more moves than the optimum.") + " Click for every heuristic side by side." }));
}

/* ------------------------------------------------------------------ Guest seating */

/* rows x columns for T tables that fill the stage best: 10 -> 5 x 2, 9 -> 3 x 3, 8 -> 4 x 2, 6 -> 3 x 2 ...
   a layout without empty cells wins; empty cells are only worth it when T has no good factors
   (7 -> 4 x 2 instead of 7 x 1) */
function tableGrid(T, W, H, gap = 10) {
  let best = null;
  for (let c = 1; c <= T; c++) {
    const r = Math.ceil(T / c);
    const size = Math.min((W - gap * (c - 1)) / c, (H - gap * (r - 1)) / r);
    const score = size * (r * c === T ? 1 : 0.6);
    if (!best || score > best.score) best = { c, r, size, score };
  }
  return best;
}

function drawSeating(d) {
  const sat = d.dpll.sat;
  const haveFrames = d.frames && d.frames.length;
  const mode = modes([haveFrames ? "search" : null, d.layout ? "solution" : null].filter(Boolean), "search");
  stage(`${d.guests} guests at ${d.tables} tables × ${d.seats} · ${d.men_range[0]}–${d.men_range[1]} men per table`,
    sat === true ? "SAT: seating found" : sat === false ? "UNSAT: no seating exists" : "stopped", sat === true);
  const men = new Set(d.men);
  const mates = new Map(), foes = new Map();
  const add = (m, a, b) => { (m.get(a) || m.set(a, []).get(a)).push(b); (m.get(b) || m.set(b, []).get(b)).push(a); };
  d.together.forEach(([a, b]) => add(mates, a, b));
  d.apart.forEach(([a, b]) => add(foes, a, b));
  const final = new Array(d.guests).fill(-1);
  if (d.layout) d.layout.forEach((gs, t) => gs.forEach((g) => { final[g] = t; }));

  const name = (g) => `M${g + 1}`;
  const gender = (g) => (men.has(g) ? "man" : "woman");
  // the heuristic's own reasoning, as recorded when it chose
  const heuristic = (w) => {
    if (!w) return "";
    const same = w.man ? "men" : "women";
    const opts = [...w.options].sort((a, b) => a[1] - b[1] || a[2] - b[2] || a[0] - b[0]);
    const shown = opts.slice(0, 4).map(([t, sm, all]) => `table ${t + 1}: ${sm} ${same}, ${all} guests`).join(" · ");
    return `<br><span class="muted">Heuristic: ${name(w.guest)} (${w.man ? "a man" : "a woman"}) is the first guest without a table. `
      + `Open tables, fewest ${same} first, then fewest guests: ${shown}${opts.length > 4 ? " …" : ""}`
      + (w.closed.length ? `; already ruled out: ${w.closed.map((t) => t + 1).join(", ")}` : "") + ` → table ${w.best + 1}.</span>`;
  };
  // what the clause that became false says, in words
  const clauseText = (f) => {
    const c = f.clause;
    if (!c) return "a clause became false";
    const t = c.tables.length ? c.tables[0] : f.table;
    const at = f.seats.filter((x) => x === t).length;
    const who = c.guests.map(name).join(" and ");
    const lead = `clause family <b>${c.family}</b>`;
    if (c.family.startsWith("(1)")) return `${lead}: ${who} has no table left`;
    if (c.family.startsWith("(2)")) return `${lead}: ${who} would sit at two tables`;
    if (c.family.startsWith("(3)")) return `${lead}: table ${t + 1} would get more than ${d.seats} guests (${at} placed)`;
    if (c.family.startsWith("(4)")) return `${lead}: ${who} must sit apart but would share table ${t + 1}`;
    if (c.family.startsWith("(5)")) {
      const [a, b] = c.guests, ta = f.seats[a], tb = f.seats[b];
      const count = (x) => f.seats.filter((y) => y === x).length;
      // why guest g cannot be at table x in this frame: check the causes against the seats
      const blocker = (g, x) => {
        const menAt = f.seats.filter((y, k) => y === x && men.has(k)).length, womenAt = count(x) - menAt;
        if (count(x) >= d.seats) return `table ${x + 1} is full (${count(x)} guests, ${d.seats} chairs: the counter (3))`;
        if (men.has(g) && menAt >= d.men_range[1]) return `table ${x + 1} already has ${menAt} men, the most (6) allows`;
        if (!men.has(g) && womenAt >= d.seats - d.men_range[0]) return `table ${x + 1} already has ${womenAt} women, the most (6) allows`;
        const foe = (foes.get(g) || []).find((k) => f.seats[k] === x);
        if (foe !== undefined) return `${name(foe)}, who must sit apart from ${name(g)}, is already at table ${x + 1} (4)`;
        return `earlier propagation had already ruled table ${x + 1} out for ${name(g)}`;
      };
      if (ta >= 0 && tb >= 0 && ta !== tb) {
        return `${lead}: ${who} must sit together, but propagation put ${name(a)} at table ${ta + 1} and ${name(b)} at table ${tb + 1}: `
          + `${name(b)} cannot be at table ${ta + 1} because ${blocker(b, ta)}`;
      }
      const [inG, outG] = ta >= 0 ? [a, b] : [b, a];
      const tt = f.seats[inG] >= 0 ? f.seats[inG] : t;
      return `${lead}: ${name(outG)} must join ${name(inG)} at table ${tt + 1}, but ${blocker(outG, tt)}`;
    }
    if (c.family.startsWith("(6)")) return `${lead}: table ${t + 1} would break the gender limit (${d.men_range[0]}–${d.men_range[1]} men)`;
    return `${lead} became false`;
  };
  const frameText = (f, prevSeated, seated) => {
    const who = name(f.guest), tab = `table ${f.table + 1}`;
    const extra = seated - prevSeated - (f.kind === "decide" && f.positive ? 1 : 0);
    const prop = extra > 0 ? ` · unit propagation seated <b>${extra}</b> more (together pairs, full tables)` : "";
    if (f.kind === "decide") return `<b>Decision:</b> ${who} → ${tab}${prop}${heuristic(f.why)}`;
    if (f.kind === "conflict") {
      const t = f.seats[f.guest] >= 0 ? f.seats[f.guest] : f.table;      // where the guest ended up
      const head = f.positive ? `after ${who} → ${tab}` : `after the other value (${who} not at ${tab}), propagation forced ${who} to table ${t + 1}`;
      return `<b class="no">Conflict</b> ${head}: propagation seated ${f.seats.filter((x) => x === t).length} guests `
        + `at table ${t + 1}, then ${clauseText(f)}. DPLL undoes the newest decision.${heuristic(f.why)}`;
    }
    return `<b>Other value:</b> ${who} is <i>not</i> at ${tab}; propagation continues from there${prop}`;
  };
  // why there is no seating: the reasons read off the instance, and what DPLL did
  const unsatProof = () => {
    if (sat !== false) return null;
    const first = d.frames.find((f) => f.kind === "conflict");
    const tried = d.frames.filter((f) => f.kind === "conflict" && first && f.guest === first.guest);
    const reasons = (d.why_unsat || []).map((r) => `<li>${r.text}</li>`).join("");
    return `<b>Why no seating exists.</b>`
      + (reasons ? `<ul style="margin:4px 0">${reasons}</ul>` : " No simple reason in the instance itself; DPLL's exhaustive search is the proof. ")
      + (first ? `What DPLL did: ${name(first.guest)} went to table ${tried.map((f) => (f.seats[f.guest] >= 0 ? f.seats[f.guest] : f.table) + 1).join(", ")} `
        + `(the heuristic's choice each time, the last one forced once the others were ruled out). `
        + `Every try ended in a conflict (${[...new Set(tried.map((f) => (f.clause || {}).family).filter(Boolean))].join(", ")}), `
        + `so ${name(first.guest)} has no table, clause (1) cannot hold, and no decision is left: UNSAT. `
        + `This is a proof by exhaustion; the reasons above explain why every try had to fail.` : "");
  };

  if (mode === "search" && haveFrames) {
    const frames = d.frames;
    setSteps(frames.length + 1, (i) => {
      const f = i > 0 ? frames[i - 1] : null;
      const seats = f ? f.seats : new Array(d.guests).fill(-1);
      const seated = seats.filter((s) => s >= 0).length;
      const prevSeated = i > 1 ? frames[i - 2].seats.filter((s) => s >= 0).length : 0;
      renderTables(d, seats, men, mates, foes, { intro: S.intro && i === 0, focus: f, newSeats: i > 1 ? frames[i - 2].seats : null });
      $("info").innerHTML = (f ? frameText(f, prevSeated, seated) : "Empty tables: DPLL has made no decision yet")
        + `<br><b>${seated}</b> of ${d.guests} guests seated`
        + (i === frames.length && d.frames_truncated ? ` · the replay keeps the first ${frames.length} steps` : "")
        + (i === frames.length && !d.frames_truncated && sat ? ' · <span class="ok">every guest seated</span>' : "")
        + (i === frames.length && sat === false ? `<br>${unsatProof()}` : "");
      setRepr(`list[${d.guests}]`, `[${seats.map((s) => (s < 0 ? "None" : s)).join(", ")}]`,
        "seating[g] = the table of guest g (from 0); None = not seated yet");
      seatingChart(d, seats, men);
    }, 0);
  } else if (d.layout) {
    // the solution, seated table by table, chair by chair
    const order = d.layout.flat();
    setSteps(order.length + 1, (i) => {
      const seats = new Array(d.guests).fill(-1);
      for (let k = 0; k < i; k++) seats[order[k]] = final[order[k]];
      renderTables(d, seats, men, mates, foes, { intro: S.intro && i === 0, newSeats: null, latest: i > 0 ? order[i - 1] : null });
      $("info").innerHTML = (i === 0 ? "The tables are set; the guests come in table by table" :
        `M${order[i - 1] + 1} sits at table ${final[order[i - 1]] + 1}`) + ` · <b>${i}</b> of ${d.guests} seated`
        + (i === order.length && d.violations ? (d.violations.length ? ` · <span class="error">${d.violations.join("; ")}</span>`
          : " · checked against the instance itself: <b>every condition holds</b>") : "");
      setRepr(`list[${d.guests}]`, `[${seats.map((s) => (s < 0 ? "None" : s)).join(", ")}]`,
        "seating[g] = the table of guest g (from 0); None = not seated yet");
      seatingChart(d, seats, men);
    }, S.intro ? order.length : 0);
  } else {
    setSteps(1, null);
    noRepr();
    $("viz").replaceChildren(el("div", { class: "msg", html: sat === false ? `<b>UNSAT</b>${unsatProof() || ""}`
      : "<b>Stopped</b>The conflict budget ran out." }));
    $("info").innerHTML = "";
    seatingChart(d, null, men);
  }

  $("results-title").textContent = "The SAT formula and DPLL";
  const res = el("div");
  res.append(table(["", ""], [
    ["variables", `<b>${fmt(d.variables)}</b> = ${fmt(d.x_variables)} x[g,t] + ${fmt(d.variables - d.x_variables)} counter`],
    ["clauses", `<b>${fmt(d.clauses)}</b>`],
    ["pairs", `${fmt(d.apart.length)} apart · ${fmt(d.together.length)} together`],
    ["DPLL", `${sat === true ? '<span class="ok">SAT</span>' : sat === false ? '<span class="no">UNSAT</span>' : "stopped"} in ${fmt(d.dpll.ms)} ms`],
    ["", `${fmt(d.dpll.decisions)} decisions · ${fmt(d.dpll.propagations)} propagations · ${fmt(d.dpll.conflicts)} conflicts`],
  ]));
  if (sat === false) {
    res.append(el("h2", { style: "margin-top:10px", text: "Why UNSAT" }));
    res.append(el("div", { class: "note", style: "margin:0 0 8px", html: unsatProof() }));
  }
  if (d.local) {
    res.append(el("h2", { style: "margin-top:10px", text: "Complete vs local search" }));
    res.append(table(["solver", "result", "flips", "ms"], [
      ["DPLL", sat ? '<span class="ok">model</span>' : '<span class="no">UNSAT</span>', "–", d.dpll.ms],
      ...Object.entries(d.local).map(([k, x]) => [k, x.sat ? '<span class="ok">model</span>'
        : `<span class="no">none</span>${x.best_unsat !== null && x.best_unsat !== undefined ? ` (best: ${x.best_unsat} false)` : ""}`, fmt(x.flips), x.ms])],
    { num: [2, 3] }));
    res.append(el("p", { class: "note", text: "GSAT climbs on make − break; WalkSAT adds random-walk flips on a false clause. Both are incomplete: no model found proves nothing, and only DPLL can say UNSAT." }));
  } else {
    res.append(el("p", { class: "note", text: "GSAT and WalkSAT run for parties of up to 30 guests. On this formula the counter variables leave them far from a model: for 100 guests GSAT still had 1,177 false clauses." }));
  }
  res.append(el("h2", { style: "margin-top:10px", text: "Clauses per condition" }));
  res.append(bars(d.families.map(([label, count], k) => ({ label: label.slice(0, 3), value: count, color: SERIES[k % SERIES.length] }))));
  res.append(el("p", { class: "note", html: d.families.map(([l]) => l).join(" · ") }));
  res.append(el("button", { class: "icon-btn sol-play", text: "⤢ the counter circuit of (3) and (6)", onclick: openCircuit }));
  $("results").replaceChildren(res);
}

function renderTables(d, seats, men, mates, foes, opt) {
  const viz = $("viz");
  const W = viz.clientWidth || 600, H = viz.clientHeight || 400;
  const grid = tableGrid(d.tables, W, H);
  const box = el("div", { class: "tables",
    style: `grid-template-columns:repeat(${grid.c}, minmax(0, 1fr));overflow:hidden;align-content:center` });
  const cell = Math.max(80, Math.floor(grid.size) - 4);
  const dots = new Map();
  const highlight = (g) => dots.forEach((c, k) => {
    c.classList.toggle("dim", g !== null && k !== g && !(mates.get(g) || []).includes(k) && !(foes.get(g) || []).includes(k));
    c.classList.toggle("me", k === g);
    c.classList.toggle("mate", g !== null && (mates.get(g) || []).includes(k));
    c.classList.toggle("foe", g !== null && (foes.get(g) || []).includes(k));
  });
  for (let t = 0; t < d.tables; t++) {
    const guests = [];
    seats.forEach((s, g) => { if (s === t) guests.push(g); });
    const m = guests.filter((g) => men.has(g)).length;
    const svg = sv("svg", { viewBox: "0 0 160 160", role: "img", "aria-label": `table ${t + 1}`,
      style: `width:${cell}px;height:${cell}px;max-width:100%` });
    const set = t * 110;
    for (let k = 0; k < d.seats; k++) {                              // empty chairs first
      const a = (2 * Math.PI * k) / d.seats - Math.PI / 2;
      svg.append(wait(sv("circle", { cx: 80 + 60 * Math.cos(a), cy: 80 + 60 * Math.sin(a), r: 11, class: "chair" }), set + 160 + k * 35));
    }
    svg.append(wait(sv("circle", { cx: 80, cy: 80, r: 40, class: "tbl-shape" }), set));
    svg.append(wait(sv("text", { x: 80, y: 78, class: "tbl-label", text: `Table ${t + 1}` }), set + 180));
    svg.append(wait(sv("text", { x: 80, y: 94, class: "tbl-sub", text: `${m} m · ${guests.length - m} f`,
      style: guests.length > d.seats ? "fill:var(--bad);font-weight:700" : null }), set + 240));
    const spots = Math.max(d.seats, guests.length);                  // more guests than chairs: a conflict is coming
    guests.forEach((g, k) => {
      const a = (2 * Math.PI * k) / spots - Math.PI / 2;
      const fresh = (opt.newSeats && opt.newSeats[g] !== t) || opt.latest === g;
      const c = sv("circle", { cx: 80 + 60 * Math.cos(a), cy: 80 + 60 * Math.sin(a), r: 9,
        class: "guest " + (men.has(g) ? "m" : "f") + (fresh ? " new" : ""),
        onmouseenter: () => highlight(g), onmouseleave: () => highlight(null) },
      sv("title", { text: `M${g + 1} (${men.has(g) ? "man" : "woman"})` +
        ((mates.get(g) || []).length ? ` · together with ${mates.get(g).map((x) => "M" + (x + 1)).join(", ")}` : "") +
        ((foes.get(g) || []).length ? ` · apart from ${foes.get(g).map((x) => "M" + (x + 1)).join(", ")}` : "") }));
      wait(c, set + 160 + d.seats * 35 + 120 + k * 45);
      dots.set(g, c);
      svg.append(c);
    });
    const focus = opt.focus && opt.focus.table === t;
    box.append(el("div", { class: "table-card" + (focus ? (opt.focus.kind === "conflict" ? " conflict" : " decided") : "") }, svg));
  }
  viz.replaceChildren(box);
  if (opt.intro) playIntro(box);
}

function seatingChart(d, seats, men) {
  $("chart-title").textContent = "Men and women per table";
  if (!seats) { $("chart").replaceChildren(el("p", { class: "note", text: "No seating to show." })); return; }
  const rows = [];
  for (let t = 0; t < d.tables; t++) {
    let m = 0, w = 0;
    seats.forEach((s, g) => { if (s === t) { if (men.has(g)) m++; else w++; } });
    rows.push(el("div", { class: "bar" }, [el("span", { text: `table ${t + 1}` }),
      el("div", { class: "track", style: "display:flex" }, [
        el("div", { class: "fill", style: `width:${(m / d.seats) * 100}%;background:var(--man);border-radius:0` }),
        el("div", { class: "fill", style: `width:${(w / d.seats) * 100}%;background:var(--woman);border-radius:0` })]),
      el("span", { class: "v", text: `${m} / ${w}` })]));
  }
  $("chart").replaceChildren(el("div", { class: "bars" }, rows),
    el("p", { class: "note", text: `Allowed: ${d.men_range[0]}–${d.men_range[1]} men at each table of ${d.seats} (|men − women| ≤ ${d.difference}).` }));
}

/* ------------------------------------------------------------------ the counter circuit (a full window) */

function openCircuit() {
  const st = { n: 5, k: 2, x: [true, false, true, false, false] };
  const tools = [];
  const body = el("div", { class: "circuit" });
  const render = () => {
    const { n, k } = st;
    while (st.x.length < n) st.x.push(false);
    st.x.length = n;
    const x = st.x;
    const count = (i) => x.slice(0, i).filter(Boolean).length;           // true among x1..xi
    const s = (i, j) => count(i) >= j;                                      // the value unit propagation gives s[i][j]
    const violatedAt = [];
    for (let i = 2; i <= n; i++) if (x[i - 1] && s(i - 1, k)) violatedAt.push(i);
    // layout: column i for x_i and s[i][*]; row 0 inputs, rows 1..k counters, row k+1 conflicts
    const colW = 96, rowH = 74, left = 70, top = 46;
    const W = left + n * colW + 30, H = top + (k + 1) * rowH + 70;
    const cx = (i) => left + (i - 1) * colW + colW / 2, cy = (row) => top + row * rowH;
    const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "sequential counter circuit" });
    svg.append(sv("text", { x: 8, y: cy(0) + 4, class: "c-label", text: "inputs" }));
    for (let j = 1; j <= k; j++) svg.append(sv("text", { x: 8, y: cy(j) + 4, class: "c-label", text: `count ≥ ${j}` }));
    svg.append(sv("text", { x: 8, y: cy(k + 1) + 4, class: "c-label", text: `more than ${k}` }));
    const wire = (x1, y1, x2, y2, cls) => svg.append(sv("line", { x1, y1, x2, y2, class: "c-wire " + cls }));
    for (let i = 1; i <= n; i++) {
      const xi = x[i - 1];
      if (i < n) {
        // x_i -> s[i][1]: clause (¬x_i ∨ s[i][1])
        wire(cx(i), cy(0) + 16, cx(i), cy(1) - 16, xi ? "on" : "");
        for (let j = 1; j <= k; j++) {
          // s[i-1][j] -> s[i][j]: clause (¬s[i-1][j] ∨ s[i][j])
          if (i > 1) wire(cx(i - 1) + 16, cy(j), cx(i) - 16, cy(j), s(i - 1, j) ? "on" : "");
          // x_i ∧ s[i-1][j-1] -> s[i][j]: clause (¬x_i ∨ ¬s[i-1][j-1] ∨ s[i][j])
          if (j > 1 && i > 1) {
            const on = xi && s(i - 1, j - 1);
            const gx = cx(i) - 30, gy = cy(j) - 26;
            wire(cx(i - 1) + 12, cy(j - 1) + 12, gx - 8, gy, s(i - 1, j - 1) ? "on" : "");
            wire(cx(i) - 6, cy(0) + 16, gx + 4, gy - 8, xi ? "on" : "");
            svg.append(sv("rect", { x: gx - 9, y: gy - 9, width: 18, height: 18, rx: 4, class: "c-gate" + (on ? " on" : "") }));
            svg.append(sv("text", { x: gx, y: gy + 4, "text-anchor": "middle", text: "∧" }));
            wire(gx + 9, gy + 6, cx(i) - 12, cy(j) - 12, on ? "on" : "");
          }
        }
      }
      if (i > 1) {
        // x_i ∧ s[i-1][k] -> ⊥: clause (¬x_i ∨ ¬s[i-1][k])
        const bad = xi && s(i - 1, k);
        const gx = cx(i) - 24, gy = cy(k + 1) - 26;
        wire(cx(i - 1) + 10, cy(k) + 14, gx - 8, gy, s(i - 1, k) ? (bad ? "bad" : "on") : "");
        wire(cx(i) - 4, cy(0) + 16, gx + 2, gy - 9, xi ? (bad ? "bad" : "on") : "");
        svg.append(sv("rect", { x: gx - 9, y: gy - 9, width: 18, height: 18, rx: 4, class: "c-gate" + (bad ? " bad" : "") }));
        svg.append(sv("text", { x: gx, y: gy + 4, "text-anchor": "middle", text: "∧" }));
        wire(gx + 8, gy + 8, cx(i) - 10, cy(k + 1) - 10, bad ? "bad" : "");
        svg.append(sv("circle", { cx: cx(i), cy: cy(k + 1), r: 14, class: "c-bad" + (bad ? " on" : "") }));
        svg.append(sv("text", { x: cx(i), y: cy(k + 1) + 5, "text-anchor": "middle", text: "⊥" }));
      }
    }
    for (let i = 1; i <= n; i++) {
      const node = sv("circle", { cx: cx(i), cy: cy(0), r: 16, class: "c-node input" + (x[i - 1] ? " on" : ""),
        onclick: () => { st.x[i - 1] = !st.x[i - 1]; render(); } }, sv("title", { text: `click to make x${i} ${x[i - 1] ? "false" : "true"}` }));
      svg.append(node);
      svg.append(sv("text", { x: cx(i), y: cy(0) + 4, "text-anchor": "middle", text: `x${i}`, style: "pointer-events:none;font-weight:700" }));
      svg.append(sv("text", { x: cx(i), y: cy(0) - 22, "text-anchor": "middle", class: "c-label", text: x[i - 1] ? "true" : "false" }));
      if (i < n) for (let j = 1; j <= k; j++) {
        const locked = i === 1 && j > 1;                                    // clause (¬s[1][j]) for j > 1
        svg.append(sv("circle", { cx: cx(i), cy: cy(j), r: 16, class: "c-node" + (s(i, j) ? " on" : "") + (locked ? " locked" : "") },
          sv("title", { text: `s[${i}][${j}] = "at least ${j} of x1..x${i} are true"` + (locked ? "; forced false by (¬s[1][" + j + "])" : "") })));
        svg.append(sv("text", { x: cx(i), y: cy(j) + 4, "text-anchor": "middle", text: `s${i},${j}`, style: "font-size:10.5px" }));
      }
    }
    // the clauses, in the order sat/cnf.py writes them
    const lits = [];
    const v = { x: (i) => x[i - 1], s: (i, j) => s(i, j) };
    const add = (txt, val, why) => lits.push({ txt, val, why });
    add(`¬x1 ∨ s1,1`, !v.x(1) || v.s(1, 1), "x1 starts the count");
    for (let j = 2; j <= k; j++) add(`¬s1,${j}`, !v.s(1, j), `one variable cannot count to ${j}`);
    for (let i = 2; i < n; i++) {
      add(`¬x${i} ∨ s${i},1`, !v.x(i) || v.s(i, 1), `x${i} true → count ≥ 1`);
      add(`¬s${i - 1},1 ∨ s${i},1`, !v.s(i - 1, 1) || v.s(i, 1), "a count never falls");
      for (let j = 2; j <= k; j++) {
        add(`¬x${i} ∨ ¬s${i - 1},${j - 1} ∨ s${i},${j}`, !v.x(i) || !v.s(i - 1, j - 1) || v.s(i, j), `x${i} adds one: ${j - 1} → ${j}`);
        add(`¬s${i - 1},${j} ∨ s${i},${j}`, !v.s(i - 1, j) || v.s(i, j), "a count never falls");
      }
      add(`¬x${i} ∨ ¬s${i - 1},${k}`, !v.x(i) || !v.s(i - 1, k), `x${i} would make it ${k + 1}`);
    }
    add(`¬x${n} ∨ ¬s${n - 1},${k}`, !v.x(n) || !v.s(n - 1, k), `x${n} would make it ${k + 1}`);
    const total = count(n);
    const verdict = el("p", { class: "verdict " + (total <= k ? "ok" : "no"),
      text: total <= k ? `Σ x = ${total} ≤ ${k}: every clause holds` : `Σ x = ${total} > ${k}: clause ¬x${violatedAt[0]} ∨ ¬s${violatedAt[0] - 1},${k} is false, the constraint is broken` });
    const list = el("ul", { class: "clauses" }, lits.map((c) => el("li", { class: c.val ? "" : "bad" },
      [el("span", { text: c.val ? "✓" : "✕" }), el("span", { text: `(${c.txt})` }), el("span", { class: "why", text: c.why })])));
    body.replaceChildren(
      el("div", { class: "circuit-controls" }, [
        el("label", {}, ["n variables", rangeInput(3, 8, n, (val) => { st.n = val; st.k = Math.min(st.k, val - 1); render(); }), el("b", { text: n })]),
        el("label", {}, ["at most k", rangeInput(1, n - 1, k, (val) => { st.k = val; render(); }), el("b", { text: k })]),
        el("span", { class: "note", text: "Click an input x to switch it." }),
      ]),
      el("div", { class: "circuit-grid" }, [
        el("div", {}, [svg, el("p", { class: "note", html:
          `Each <b>s<sub>i,j</sub></b> means "at least j of x<sub>1</sub>…x<sub>i</sub> are true". `
          + `Every clause is one wire: a true input pushes truth along it, exactly what unit propagation does. `
          + `An ∧ gate is a three-literal clause: x<sub>i</sub> and "j − 1 so far" give "j so far". `
          + `A ⊥ output lights up when an input would count past k: that clause is then false.` })]),
        el("div", {}, [verdict, list, el("p", { class: "note", text:
          `${lits.length} clauses and ${(n - 1) * k} counter variables for n = ${n}, k = ${k}: O(n·k). `
          + `The direct encoding forbids every set of k + 1 true variables: C(${n}, ${k + 1}) = ${binom(n, k + 1)} clauses, `
          + `and for one table of the party (n = 100, k = 10) that is ${binom(100, 11).toExponential(1)}, against 2,069 with the counter.` })]),
      ]));
  };
  render();
  openModal("The sequential counter: Σ x ≤ k as a circuit", "clauses (3) and (6) of the seating formula, on a small example", body, tools);
}
function rangeInput(lo, hi, value, onChange) {
  const input = el("input", { type: "range", min: lo, max: hi, value });
  input.style.setProperty("--fill", ((value - lo) / ((hi - lo) || 1)) * 100 + "%");
  input.addEventListener("input", () => onChange(+input.value));
  return input;
}
function binom(n, k) { let r = 1; for (let i = 1; i <= k; i++) r = (r * (n - k + i)) / i; return Math.round(r); }

/* ------------------------------------------------------------------ Killer Sudoku */

const cellName = ([r, c]) => "ABCDEFGHI"[r] + (c + 1);

function drawKiller(d) {
  const m = d.method, cmp = d.compare[m];
  const mode = modes(["search", "solution"], "search");
  stage(`${d.title} · ${d.cages.length} cages, ${d.singles.length} single-cell`,
    cmp.solved ? `✓ ${m}: ${fmt(cmp.nodes)} nodes` : "budget used up", cmp.solved);
  const cageOf = new Map();
  d.cages.forEach(([, cells], k) => cells.forEach(([r, c]) => cageOf.set(r * 9 + c, k)));
  const singles = new Map(d.singles.map(([[r, c], v]) => [r * 9 + c, v]));
  const base = new Int8Array(81);
  singles.forEach((v, k) => { base[k] = v; });
  const final = Int8Array.from(d.solution.flat());

  const grids = [base], depth = [singles.size], events = [null];
  let extra = false;
  if (mode === "search") {
    // grids[i] = the assignment after i events; step 0 = only the single-cell cages
    let cur = base.slice(), assigned = singles.size;
    for (const ev of d.trace) {
      const [[r, c], val, ok] = ev;
      if (val === null) { cur[r * 9 + c] = 0; assigned--; } else if (ok) { cur[r * 9 + c] = val; assigned++; }
      grids.push(cur.slice()); depth.push(assigned); events.push(ev);
    }
    extra = d.truncated || !cmp.solved;
    if (extra) { grids.push(final); depth.push(81); events.push(null); }
  } else {
    // the solution: single cages first, then the other cells row by row
    let cur = base.slice();
    for (let k = 0; k < 81; k++) if (!singles.has(k)) {
      cur = cur.slice(); cur[k] = final[k];
      grids.push(cur); depth.push(depth[depth.length - 1] + 1); events.push([[Math.floor(k / 9), k % 9], final[k], true]);
    }
  }

  setSteps(grids.length, (i) => {
    const g = grids[i], ev = events[i];
    const intro = S.intro && i === 0;
    const svg = sv("svg", { viewBox: "-0.05 -0.05 9.1 9.1", width: "100%", height: "100%", role: "img", "aria-label": "grid" });
    let order = 0;
    for (let r = 0; r < 9; r++) for (let c = 0; c < 9; c++) {
      const k = r * 9 + c;
      let cls = "kcell" + (singles.has(k) ? " single" : "");
      if (ev && ev[0][0] === r && ev[0][1] === c) cls += ev[1] === null ? " undo" : ev[2] ? " ok" : " bad";
      svg.append(wait(sv("rect", { x: c, y: r, width: 1, height: 1, class: cls }), (r + c) * 12));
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
      if (v) svg.append(wait(sv("text", { x: c + 0.5, y: r + 0.56, class: cls, text: v }), 420 + 90 * order++));
    }
    $("viz").replaceChildren(svg);
    if (intro) playIntro(svg);
    let text;
    if (i === 0) text = `<b>Step 1:</b> the ${singles.size} single-cell cages are placed first: `
      + d.singles.map(([cell, v]) => `${cellName(cell)}=${v}`).join(", ");
    else if (mode === "solution") text = `Solution: <b>${cellName(ev[0])} = ${ev[1]}</b>`;
    else if (!ev) text = d.truncated ? `The replay stops after ${fmt(d.trace.length)} events; this is the solution.` : "The solution.";
    else if (ev[1] === null) text = `Event ${i}: <b>${cellName(ev[0])}</b> cleared: every value below it failed, the search backs up`;
    else text = `Event ${i}: <b>${cellName(ev[0])} = ${ev[1]}</b> ${ev[2] ? '<span class="ok">kept</span>' : '<span class="no">rejected</span>'}`
      + (ev[2] ? "" : m === "bt" ? " (breaks a constraint)" : " (a domain became empty)");
    $("info").innerHTML = text + `<br><b>${depth[i]}</b> of 81 cells filled` + (mode === "search" ? ` · method <b>${m}</b>` : "")
      + (i === grids.length - 1 && (mode === "solution" || !extra) ? ' · <span class="ok">solved</span>' : "");
    const cells = [];
    for (let k = 0; k < 81; k++) if (g[k]) cells.push(`(${Math.floor(k / 9)}, ${k % 9}): ${g[k]}`);
    setRepr(`dict[${cells.length}]`, `{${cells.join(", ")}}`, "assignment[(row, column)] = digit, both from 0");
    drawDepthChart(d, depth, i, mode);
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
  const w = d.without_search;
  res.append(el("h2", { style: "margin-top:10px", text: "Without search" }));
  res.append(table(["", "result"], [
    ["propagation only", `${w.fixed} of 81 cells fixed, ${w.values_left} values left` + (w.solved ? ' · <span class="ok">solved</span>' : ' · <span class="no">not solved</span>')],
    ["min-conflicts", w.mc_solved ? `<span class="ok">solved</span> in ${fmt(w.mc_steps)} steps`
      : `<span class="no">stuck</span>: ${w.mc_conflicts} violations after ${fmt(w.mc_steps)} steps`],
  ]));
  res.append(el("p", { class: "note", text: "Propagation alone fixes what is forced; on harder puzzles values remain, so search is still needed. Min-conflicts is local search: on a tightly constrained puzzle it gets stuck in local minima." }));
  $("results").replaceChildren(res);
}

function drawDepthChart(d, depth, i, mode) {
  $("chart-title").textContent = mode === "solution" ? "Filled cells of the solution" : "Filled cells during the search";
  const step = Math.max(1, Math.floor(depth.length / 600));
  const pts = [];
  for (let k = 0; k < depth.length; k += step) pts.push([k, depth[k]]);
  pts.push([depth.length - 1, depth[depth.length - 1]]);
  $("chart").replaceChildren(lineChart([{ name: "filled cells", color: "var(--accent)", points: pts }],
    { xLabel: mode === "solution" ? "cell" : "event", yLabel: "cells", yMin: 0, yMax: 81, cursor: i, h: 190 }),
  el("p", { class: "note", text: "Every drop is backtracking. Click for the four methods side by side." }));
}

/* ------------------------------------------------------------------ Torso decompositions */

function torsoSeries(d, zoomed) {
  const best = d.rows.find((r) => r.label === d.best) || d.rows[d.rows.length - 1];
  const others = d.rows.flatMap((r) => (r.front.length > 1 ? [r.front[1][0]] : []));
  const zoom = zoomed ? Math.max(0, Math.min(...others) - Math.round(d.n * 0.02)) : 0;
  const series = d.rows.map((r, k) => ({ name: r.label, color: SERIES[k], points: r.front, step: true, extendTo: d.n,
    opacity: r === best ? 1 : 0.8 }));
  series.push({ name: "20 submitted points", color: "var(--text)", points: best.chosen, dots: true, dotsOnly: true });
  return { best, zoom, series };
}

function drawTorso(d) {
  if (d.graph === "example") return drawTorsoExample(d);
  const mode = modes(["solution", "build"], "solution");
  if (mode === "build") {
    torsoResults(d, d.rows.find((r) => r.label === d.best) || d.rows[d.rows.length - 1], d.rows[0]);
    const k = clamp(S.buildVec ?? Math.floor(d.vectors.length / 2), 0, d.vectors.length - 1);
    const vec = d.vectors[k];
    drawBuild(d, vec.slice(0, -1), d.trees[k], vec[vec.length - 1],
      `vector ${k + 1} of the ${d.vectors.length} submitted (${d.best})`, (i) => { S.buildVec = i; draw(); },
      d.vectors.map((v, i) => [i, `t = ${v[v.length - 1]}`]), k);
    return;
  }
  const { best, zoom, series } = torsoSeries(d, true);
  const base = d.rows[0];
  stage(`ESA ${d.graph === "random" ? "random graph" : d.graph + ".gr"}: ${fmt(d.n)} vertices, ${fmt(d.m)} edges`,
    `best: ${best.label}, HV ${fmt(best.hv20)}`, true);
  const chosen = best.chosen;
  const [rt, rw] = d.ref;
  const capped = (w) => Math.min(w, 501);
  const slabOf = (i) => [chosen[i][0], i + 1 < chosen.length ? chosen[i + 1][0] : rt, capped(chosen[i][1]), rw];
  const area = (i) => (slabOf(i)[1] - slabOf(i)[0]) * (rw - slabOf(i)[2]);
  setSteps(chosen.length, (i) => {
    const [t, w] = chosen[i];
    const chart = lineChart(series, { xMin: zoom, xMax: d.n, yMin: 0, xLabel: "t (vertices set aside)", yLabel: "width", w: 640, h: 330,
      intro: S.intro && i === 0, label: "Pareto fronts", hover: true, cursor: t >= zoom ? t : undefined, marker: t >= zoom ? [t, w] : undefined,
      areas: [{ points: chosen, ref: d.ref, name: `hypervolume of the 20 points of ${best.label}` }], slab: slabOf(i) });
    $("viz").replaceChildren(el("div", { style: "width:100%" }, [chart]));
    if (S.intro && i === 0) playIntro(chart);
    const [a, b] = slabOf(i);
    $("info").innerHTML = `Submitted vector <b>${i + 1}</b> of ${chosen.length} (${best.label}): t = <b>${fmt(t)}</b>, torso of `
      + `<b>${fmt(d.n - t)}</b> vertices, width <b>${w}</b>` + (t < zoom ? ` (left of the chart, which starts at t = ${fmt(zoom)})` : "")
      + `<br>Its slab of the hypervolume (orange): (${fmt(b)} − ${fmt(a)}) × (${fmt(rw)} − ${capped(w)}) = <b>${fmt(area(i))}</b> of ${fmt(best.hv20)}. `
      + `Shaded: everything the 20 points dominate, up to the reference point (${fmt(rt)}, ${fmt(rw)}).`;
    const vec = d.vectors[i];
    setRepr(`list[${vec.length}]`, `[${vec.join(", ")}]`, "the decision vector x = [p1, …, pn, t]: an order of the vertices, then t");
    $("chart-title").textContent = "The hypervolume, to scale";
    let sum = 0;
    for (let k = 0; k <= i; k++) sum += area(k);
    $("chart").replaceChildren(
      lineChart([{ name: best.label, color: SERIES[d.rows.indexOf(best)], points: chosen, step: true, extendTo: rt },
        { name: "20 points", color: "var(--text)", points: chosen, dots: true, dotsOnly: true }],
      { xMin: 0, xMax: rt, yMin: 0, yMax: rw, xLabel: "t", yLabel: "width", h: 200, refPoint: d.ref,
        areas: [{ points: chosen, ref: d.ref }], slab: slabOf(i), marker: [t, w] }),
      el("p", { class: "note", html: `HV = Σ (t<sub>i+1</sub> − t<sub>i</sub>)(r<sub>w</sub> − w<sub>i</sub>) = <b>${fmt(best.hv20)}</b>. `
        + `Slabs 1–${i + 1} add up to ${fmt(sum)} (${((sum / best.hv20) * 100).toFixed(1)} %). At full scale the widths hug the floor, `
        + `so almost the whole square is dominated: the score is decided by the small widths at small t.` }),
      el("div", { class: "chips" }, chosen.map(([tt, ww], k) =>
        el("span", { class: "chip", style: k === i ? "border-color:var(--accent);color:var(--accent);font-weight:700" : "", text: `(${tt}, ${ww})` }))));
  }, 0);

  torsoResults(d, best, base);
}

function torsoResults(d, best, base) {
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
}

function drawTorsoExample(d) {
  if (modes(["solution", "build"], "solution") === "build") {
    exampleResults(d);
    const k = S.buildOrder || 0, o = d.orders[k];
    drawBuild(d, o.order, o.parent, 6, `${o.label}, t = 6`, (i) => { S.buildOrder = i; draw(); },
      d.orders.map((x, i) => [i, x.label]), k);
    return;
  }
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
        svg.append(wait(sv("path", { d: `M${X(u)},${y - 14} Q${(X(u) + X(v)) / 2},${y - 14 - 2 * h} ${X(v)},${y - 14}`,
          class: "ord-edge", pathLength: 1 }), 500 + pos.get(u) * 60));
      }
      for (const [a, b] of o.fill) {
        const h = 8.5 * Math.abs(pos.get(b) - pos.get(a));
        svg.append(wait(sv("path", { d: `M${X(a)},${y + 14} Q${(X(a) + X(b)) / 2},${y + 14 + 2 * h} ${X(b)},${y + 14}`,
          class: "ord-fill" }), 1100 + Math.min(pos.get(a), pos.get(b)) * 80));
      }
      o.order.forEach((v, i) => {
        svg.append(wait(sv("circle", { cx: X(v), cy: y, r: 13, class: "ord-node" + (i >= t ? " torso" : "") }), i * 55));
        svg.append(wait(sv("text", { x: X(v), y, class: "ord-label", text: v }), i * 55 + 80));
        svg.append(sv("text", { x: X(v), y: k * rowH + rowH - 6, "text-anchor": "middle",
          style: `fill:${i >= t && o.out[i] === o.width[t] ? "var(--bad)" : "var(--muted)"};font-weight:700`, text: o.out[i] }));
      });
    });
    $("viz").replaceChildren(svg);
    if (S.intro && t === 6) playIntro(svg);
    $("info").innerHTML = `t = <b>${t}</b>: the torso is the last <b>${d.n - t}</b> vertices (shaded). Grey arcs: edges, pointing right; `
      + `red dashed: fill edges added while scanning left to right. The number under a vertex is its outdegree; `
      + `width(t) is the largest one in the torso (red).`;
    setRepr(`list[${d.n + 1}]`, `[${d.orders[0].order.join(", ")}, ${t}]`, "the decision vector of the page's order with this t");
    $("chart-title").textContent = "Pareto points and hypervolume of both orders";
    $("chart").replaceChildren(lineChart(d.orders.map((o, k) => ({ name: `${o.label}: HV ${o.hv}`, color: SERIES[k + 1], step: true,
      points: o.front, extendTo: d.n, dots: true })), { xLabel: "t", yLabel: "width", xMin: 0, xMax: d.n, yMin: 0, yMax: d.n, cursor: t, h: 210,
      refPoint: [d.n, d.n], areas: d.orders.map((o) => ({ points: o.front, ref: [d.n, d.n], name: `${o.label}: ${o.hv}` })) }),
    el("p", { class: "note", html: `Each order's non-dominated points (t, width) and the area they dominate up to the reference point (10, 10). `
      + `The page's order covers ${d.orders[0].hv}, the min-degree order ${d.orders[1].hv}: its single point (0, 1) dominates almost everything.` }));
  }, 6);
  exampleResults(d);
}

function exampleResults(d) {
  $("results-title").textContent = "Two orders of the same graph";
  $("results").replaceChildren(table(["order", "width(0)", "points (t, width)", "HV"], d.orders.map((o) =>
    [o.label, o.width[0], o.front.map(([t, w]) => `(${t},${w})`).join(" "), fmt(o.hv)]), { num: [1, 3] }),
  el("p", { class: "note", text: "One order gives the width for every t (a suffix maximum), so the search is over orders. Reference point (10, 10)." }));
}

/* ------------------------------------------------------------------ the Torso build: concurrent assembly */

/* The challenge text: the order "indicates parts of the structure that can be assembled
   concurrently". Fast fill hands every block's connections to its earliest later neighbour,
   its parent; the parents form the elimination tree. A block can be assembled once its subtree
   is done, so round(v) = 1 + max(round of its children), and all blocks of one round are
   independent: they are built at the same time (anime.js plays them together). */
function drawBuild(d, order, parent, t, what, pick, choices, chosen) {
  stage(`Building the megastructure: ${fmt(order.length)} blocks`, what, true);
  const n = order.length, pos = new Map(order.map((v, i) => [v, i]));
  const kids = new Map(order.map((v) => [v, []]));
  order.forEach((v) => { if (parent[v] >= 0) kids.get(parent[v]).push(v); });
  const round = new Map();
  order.forEach((v) => {                                   // children come before their parent in the order
    const r = Math.max(-1, ...kids.get(v).map((c) => round.get(c))) + 1;
    round.set(v, r);
  });
  const R = Math.max(...round.values()) + 1;
  // tidy layout: leaves left to right in depth-first order, a parent above the middle of its children
  const x = new Map();
  let leaf = 0;
  const roots = order.filter((v) => parent[v] < 0);
  for (const root of roots) {
    const stack = [[root, false]];
    while (stack.length) {
      const [v, done] = stack.pop();
      const ch = kids.get(v);
      if (!ch.length) { x.set(v, leaf++); continue; }
      if (done) { x.set(v, ch.reduce((s, c) => s + x.get(c), 0) / ch.length); continue; }
      stack.push([v, true]);
      for (let i = ch.length - 1; i >= 0; i--) stack.push([ch[i], false]);
    }
  }
  const pad = 24;
  const W = Math.max(320, Math.min(1000, leaf * 70 + 2 * pad)), H = Math.max(240, Math.min(560, R * 64 + 2 * pad));   // small trees get big blocks
  const X = (v) => pad + (leaf > 1 ? (x.get(v) / (leaf - 1)) : 0.5) * (W - 2 * pad);
  const Y = (r) => H - pad - (R > 1 ? r / (R - 1) : 0.5) * (H - 2 * pad);
  const bw = clamp((W - 2 * pad) / Math.max(leaf, 1) * 0.8, 2, 30), bh = clamp((H - 2 * pad) / Math.max(R, 1) * 0.6, 2, 26);
  const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", height: "100%", role: "img", "aria-label": "assembly" });
  if (R <= 40) for (let r = 0; r < R; r++) svg.append(sv("line", { x1: pad, x2: W - pad, y1: Y(r), y2: Y(r), class: "round-line" }));
  const nodes = new Map(), edges = new Map(), labels = new Map();
  order.forEach((v) => {
    if (parent[v] >= 0) {
      const e = sv("line", { x1: X(v), y1: Y(round.get(v)), x2: X(parent[v]), y2: Y(round.get(parent[v])),
        class: "build-edge" + (pos.get(v) >= t ? " torso" : ""), pathLength: 1, visibility: "hidden" });
      edges.set(v, e);
      svg.append(e);
    }
  });
  order.forEach((v) => {
    const node = sv("rect", { x: X(v) - bw / 2, y: Y(round.get(v)) - bh / 2, width: bw, height: bh, rx: Math.min(4, bw / 4),
      class: "build-node" + (pos.get(v) >= t ? " torso" : ""), visibility: "hidden" },
    sv("title", { text: `block ${v}: position ${pos.get(v) + 1}, round ${round.get(v) + 1}` + (parent[v] >= 0 ? `, attached to ${parent[v]}` : ", the last block") }));
    nodes.set(v, node);
    svg.append(node);
    if (bw >= 18) {
      const lab = sv("text", { x: X(v), y: Y(round.get(v)), class: "build-label", text: v, visibility: "hidden" });
      labels.set(v, lab);
      svg.append(lab);
    }
  });
  $("viz").replaceChildren(svg);
  const perRound = Array.from({ length: R }, () => []);
  order.forEach((v) => perRound[round.get(v)].push(v));
  let shown = -1;
  const everything = [...nodes.values(), ...labels.values(), ...edges.values()];
  setSteps(R, (i) => {
    const forward = i === shown + 1;
    if (!forward && window.anime) {                         // a jump: stop the effects and show the state as it is
      anime.remove(everything);
      everything.forEach((e) => { e.style.transform = ""; e.style.opacity = ""; e.style.strokeDasharray = ""; e.style.strokeDashoffset = ""; });
    }
    order.forEach((v) => {
      const vis = round.get(v) <= i ? "visible" : "hidden";
      nodes.get(v).setAttribute("visibility", vis);
      nodes.get(v).classList.toggle("now", round.get(v) === i);
      if (edges.has(v)) edges.get(v).setAttribute("visibility", round.get(parent[v]) <= i ? "visible" : "hidden");
      if (labels.has(v)) labels.get(v).setAttribute("visibility", vis);
    });
    if (forward && window.anime) {                         // this round's blocks, all at the same time
      const now = perRound[i].map((v) => nodes.get(v)).concat(perRound[i].filter((v) => labels.has(v)).map((v) => labels.get(v)));
      anime({ targets: now, translateY: [40, 0], scale: [0.2, 1], opacity: { value: [0, 1], easing: "linear", duration: 200 },
        duration: 650, delay: anime.stagger(Math.min(4, 400 / Math.max(1, now.length))), easing: "easeOutBack",
        complete: (a) => a.animatables.forEach(({ target }) => { target.style.transform = ""; target.style.opacity = ""; }) });
      const links = perRound[i].flatMap((v) => kids.get(v)).map((c) => edges.get(c)).filter(Boolean);
      links.forEach((l) => { l.style.strokeDasharray = "1"; l.style.strokeDashoffset = "1"; });
      if (links.length) anime({ targets: links, strokeDashoffset: [1, 0], duration: 500, delay: 250, easing: "easeInOutSine",
        complete: (a) => a.animatables.forEach(({ target }) => { target.style.strokeDasharray = ""; target.style.strokeDashoffset = ""; }) });
    }
    shown = i;
    const now = perRound[i], inTorso = now.filter((v) => pos.get(v) >= t).length;
    const done = perRound.slice(0, i + 1).reduce((s, r) => s + r.length, 0);
    $("info").innerHTML = `Round <b>${i + 1}</b> of ${R}: <b>${now.length}</b> block${now.length === 1 ? "" : "s"} assembled at the same time`
      + ` (${inTorso} in the torso, the core of the last ${fmt(n - t)}) · ${fmt(done)} of ${fmt(n)} done`
      + `<br>The order lists ${fmt(n)} blocks one by one; its elimination tree builds them in <b>${R}</b> rounds. `
      + `Each block is attached to its parent, the earliest later neighbour after the fill; blocks in different branches never wait for each other.`;
    setRepr(`list[${n}]`, `[${order.map((v) => parent[v]).join(", ")}]`, "parent[v] for v in the order: the block it is attached to (-1 = the last block)");
    $("chart-title").textContent = "Blocks per round: the concurrency";
    $("chart").replaceChildren(
      lineChart([{ name: "blocks assembled in the round", color: "var(--accent)", points: perRound.map((r, k) => [k + 1, r.length]), step: true }],
        { xLabel: "round", yLabel: "blocks", yMin: 0, h: 170, cursor: i + 1, hover: true }),
      el("p", { class: "note", text: `${R} rounds instead of ${fmt(n)} steps; the widest round builds ${Math.max(...perRound.map((r) => r.length))} blocks at once.` }),
      el("div", { class: "chips" }, choices.map(([k, label]) => el("button", { class: "chip", text: label,
        style: k === chosen ? "border-color:var(--accent);color:var(--accent);font-weight:700;cursor:pointer" : "cursor:pointer",
        onclick: (e) => { e.stopPropagation(); pick(k); } }))));
  }, 0);
}

/* ------------------------------------------------------------------ the full comparison (click the chart or press C) */

function openCompare() {
  const d = S.data;
  if (!d || d.problem !== S.current) return;
  const open = () => ({ queens: compareQueens, seating: compareSeating, killer: compareKiller, torso: compareTorso })[d.problem](d);
  S.reopen = open;
  open();
}
function logToggle(redraw) {
  return toggle("x axis", [["lin", "linear"], ["log", "log"]], S.logx ? "log" : "lin", (v) => { S.logx = v === "log"; redraw(); });
}

function compareQueens(d) {
  const search = S.params.queens.search || "astar";
  const runs = search === "greedy" ? d.greedy : d.results;
  const names = Object.keys(runs);
  const best = Math.min(...names.map((h) => (runs[h].found ? runs[h].cost : Infinity)));
  const fewest = Math.min(...names.map((h) => runs[h].expanded));
  const cards = el("div", { class: "cards" }, names.map((h) => {
    const x = runs[h];
    return card(`${h} ${x.admissible ? "(admissible)" : ""}`, SERIES[Object.keys(d.results).indexOf(h)], [
      ["moves", x.found ? x.cost : x.stopped ? "budget" : "–"], ["expanded", fmt(x.expanded)], ["generated", fmt(x.generated)],
      ["max frontier", fmt(x.max_frontier)], ["b*", x.b ?? "–"], ["ms", x.ms]],
    [x.found && x.cost === best ? 0 : -1, x.expanded === fewest ? 1 : -1]);
  }));
  const series = names.map((h) => ({ name: h, color: SERIES[Object.keys(d.results).indexOf(h)],
    points: runs[h].trace.map(([g, hv], k) => [k + 1, search === "greedy" ? hv : g + hv]) })).filter((s) => s.points.length);
  const chart = lineChart(series, { w: 1060, h: 360, xLog: S.logx, hover: true, xLabel: "expanded state",
    yLabel: search === "greedy" ? "h of the expanded state" : "f = g + h of the expanded state" });
  openModal(`${search === "greedy" ? "Greedy best-first" : "A*"}: every heuristic on this board`,
    `${d.n} × ${d.n}, ${d.walls ? "walls" : "positions"} version · ★ = fewest moves / fewest expansions`,
    el("div", {}, [cards, chart, el("p", { class: "note", text: search === "greedy"
      ? "Greedy expands the smallest h first: the curves fall fast, but the goal it reaches may need more moves."
      : "A* expands in order of f. With an admissible h every f stays ≤ the optimal cost until the goal; the higher the curve starts, the more of the true cost h sees. Hover for the values." })]),
    [toggle("search", [["astar", "A*"], ["greedy", "greedy"]], search, (v) => { S.params.queens.search = v; store.set("d2-params", S.params); renderParams(); draw(); compareQueens(d); }),
      logToggle(() => compareQueens(d))]);
}

function compareKiller(d) {
  const methods = Object.keys(d.compare);
  const fewest = Math.min(...methods.filter((k) => d.compare[k].solved).map((k) => d.compare[k].nodes));
  const w = d.without_search;
  const cards = el("div", { class: "cards" }, methods.map((k, j) => {
    const x = d.compare[k];
    return card(k, SERIES[j + 1], [["result", x.solved ? '<span class="ok">solved</span>' : '<span class="no">budget</span>'],
      ["nodes", fmt(x.nodes)], ["rejected", fmt(x.fails)], ["ms", x.ms]], [x.solved && x.nodes === fewest ? 1 : -1]);
  }).concat([
    card("propagation only", "var(--muted)", [["cells fixed", `${w.fixed} / 81`], ["values left", fmt(w.values_left)], ["result", w.solved ? "solved" : "not solved"]]),
    card("min-conflicts", "var(--bad)", [["result", w.mc_solved ? "solved" : "stuck"], ["steps", fmt(w.mc_steps)], ["violations left", w.mc_conflicts], ["ms", w.mc_ms]]),
  ]));
  const series = methods.map((k, j) => ({ name: k, color: SERIES[j + 1], points: d.curves[k] }));
  const chart = lineChart(series, { w: 1060, h: 340, xLog: S.logx, hover: true, xLabel: "search event", yLabel: "filled cells", yMin: 0, yMax: 81 });
  openModal(`Killer Sudoku: the four CSP methods on ${d.title}`, `${d.cages.length} cages, ${d.singles.length} single-cell · single cages placed first`,
    el("div", {}, [cards, chart, el("p", { class: "note", text: "Filled cells after each search event (first 6,000 events per method). Every drop is backtracking; with more propagation the curve climbs straight to 81. Hover for the values." })]),
    [logToggle(() => compareKiller(d))]);
}

function compareSeating(d) {
  const sat = d.dpll.sat;
  const cards = [card("the formula", "var(--accent)", [["variables", fmt(d.variables)], ["x[g,t]", fmt(d.x_variables)],
    ["counter", fmt(d.variables - d.x_variables)], ["clauses", fmt(d.clauses)]]),
  card("DPLL (complete)", SERIES[2], [["result", sat === true ? '<span class="ok">SAT</span>' : sat === false ? '<span class="no">UNSAT</span>' : "stopped"],
    ["decisions", fmt(d.dpll.decisions)], ["propagations", fmt(d.dpll.propagations)], ["conflicts", fmt(d.dpll.conflicts)], ["ms", d.dpll.ms]])];
  if (d.local) Object.entries(d.local).forEach(([k, x], j) => cards.push(card(`${k} (local)`, SERIES[3 + j], [["result", x.sat ? '<span class="ok">model</span>' : '<span class="no">none</span>'],
    ["flips", fmt(x.flips)], ["best false clauses", x.best_unsat ?? (x.sat ? 0 : "–")], ["ms", x.ms]])));
  openModal("Guest seating: the formula and the solvers", `${d.guests} guests, ${d.tables} tables × ${d.seats}`,
    el("div", {}, [el("div", { class: "cards" }, cards),
      el("h2", { text: "Clauses per condition" }),
      bars(d.families.map(([label, count], k) => ({ label: label.slice(0, 3), value: count, color: SERIES[k % SERIES.length] }))),
      el("p", { class: "note", html: d.families.map(([l]) => l).join(" · ") }),
      el("button", { class: "icon-btn sol-play", text: "⤢ the counter circuit of (3) and (6)", onclick: openCircuit })]));
}

function compareTorso(d) {
  if (d.graph === "example") {
    openModal("Torso: the page's example", "two orders of the same graph",
      el("div", {}, [lineChart(d.orders.map((o, k) => ({ name: o.label, color: SERIES[k + 1], step: true, points: o.width.map((w, i) => [i, w]) })),
        { w: 1060, h: 340, hover: true, xLabel: "t", yLabel: "width", yMin: 0 })]));
    return;
  }
  const { best, zoom, series } = torsoSeries(d, S.zoom);
  const cards = el("div", { class: "cards" }, d.rows.map((r, k) => card(r.label, SERIES[k], [["evaluations", fmt(r.evaluations)],
    ["front points", r.front.length], ["HV (front)", fmt(r.hv)], ["HV (20)", fmt(r.hv20)], ["width(0)", r.width0], ["seconds", (r.ms / 1000).toFixed(1)]],
  [r === best ? 3 : -1])));
  const chart = lineChart(series, { w: 1060, h: 380, xMin: zoom, xMax: d.n, yMin: 0, hover: true, xLabel: "t", yLabel: "width",
    areas: [{ points: best.chosen, ref: d.ref, name: `hypervolume of ${best.label}` }] });
  openModal(`Torso: construction and the four metaheuristics`, `${fmt(d.n)} vertices, ${fmt(d.m)} edges · ★ = best hypervolume of the 20 points`,
    el("div", {}, [cards, chart, el("p", { class: "note", text: "The Pareto front of every run as a staircase: lower and further left is better. Hover for the width of every front at a t." })]),
    [toggle("range", [["zoom", "where it drops"], ["full", "all of t"]], S.zoom ? "zoom" : "full", (v) => { S.zoom = v === "zoom"; compareTorso(d); })]);
}

init();
