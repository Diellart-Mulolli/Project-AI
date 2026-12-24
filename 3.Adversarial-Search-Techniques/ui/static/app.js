"use strict";
/* Adversarial Search: the page for Detyra 3.
   The server runs the searches (/api/run); this file draws what comes back. The shell (tabs,
   parameters, player, pop-up) is the one of the Detyra 2 page; the chess board, the game tree and
   the performance chart are new. */

const $ = (id) => document.getElementById(id);
const NS = "http://www.w3.org/2000/svg";
const ORDER = ["white", "black", "compare"];
const COLORS = { "MiniMax": "var(--s6)", "Alpha-Beta": "var(--s1)", "Alpha-Beta + ordering": "var(--s2)" };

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
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } },
};

const S = { problems: null, current: null, params: store.get("d3-params", {}), seg: {}, data: null, token: 0,
  steps: 1, step: 0, timer: null, onStep: null, clock: null, mode: store.get("d3-mode", {}), repr: null, metric: "nodes",
  delta: 0, intro: false };             // delta: +1 / -1 when the player moved one step, else 0; intro: first drawing of a run

/* ------------------------------------------------------------------ effects (Web Animations API, no library) */

const calm = matchMedia("(prefers-reduced-motion: reduce)");
const EASE = "cubic-bezier(.2, .8, .2, 1)", SPRING = "cubic-bezier(.3, 1.6, .5, 1)";
/* the time one step may take: while playing, an effect must end before the next step */
const stepTime = () => (S.timer ? 1000 / +$("speed").value : 1000);
/* From `from` to the element's normal look. The element itself is already final, so stopping an effect
   half-way, or having none at all, never shows a wrong state. */
function fx(node, from, { duration = 350, delay = 0, easing = EASE } = {}) {
  if (!node || calm.matches || !node.animate) return;
  node.animate([from, {}], { duration, delay, easing, fill: "backwards" });
}
const pop = (node, o) => fx(node, { opacity: 0, transform: "scale(0)" }, { easing: SPRING, ...o });
/* length of an effect inside a step; 0 when the player is too fast for effects */
const within = (ms) => (stepTime() < 90 ? 0 : Math.min(ms, stepTime() * 0.8));
function drawIn(line, o) {
  if (calm.matches) return;
  line.setAttribute("pathLength", 1);
  line.style.strokeDasharray = "1";
  const a = line.animate([{ strokeDashoffset: 1 }, { strokeDashoffset: 0 }], { duration: 700, easing: "ease-in-out", fill: "backwards", ...o });
  a.onfinish = a.oncancel = () => { line.style.strokeDasharray = ""; };
}
/* count up to the number already in the element */
function countUp(node, value, ms = 600) {
  if (calm.matches || document.hidden) return;
  const final = node.textContent, t0 = performance.now();
  const tick = (now) => {
    const k = Math.min(1, (now - t0) / ms);
    node.textContent = k < 1 ? fmt(Math.round(value * (1 - (1 - k) ** 3))) : final;
    if (k < 1 && node.isConnected) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

/* ------------------------------------------------------------------ start-up */

async function init() {
  initTheme();
  try {
    S.problems = await (await fetch("/api/problems")).json();
  } catch (e) {
    $("viz").replaceChildren(el("div", { class: "msg", html: "<b>No server</b>Start it with <code>python3 ui/app.py</code>." }));
    return;
  }
  ORDER.forEach((key, i) => {
    const p = S.problems[key];
    S.params[key] = Object.assign(Object.fromEntries(p.params.map((s) => [s.key, s.value])), S.params[key] || {});
    $("tabs").append(el("button", { "data-key": key, title: `${p.title} (${i + 1})`, onclick: () => select(key) },
      [el("span", { text: p.icon }), el("span", { class: "tab-text", text: p.title })]));
  });
  document.querySelectorAll("#player [data-go]").forEach((b) => b.addEventListener("click", () => playerAction(b.dataset.go)));
  document.querySelectorAll("#mode button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));
  $("sol-play").addEventListener("click", playSolution);
  $("step").addEventListener("input", (e) => { pause(); go(+e.target.value); });
  $("speed").addEventListener("input", () => { if (S.timer) { pause(); play(); } });
  $("keys-btn").addEventListener("click", () => $("keys-pop").classList.toggle("on"));
  $("repr").addEventListener("click", () => S.repr && openModal(`Python value: ${S.repr.type}`, S.repr.note || "",
    el("pre", { class: "full-value", text: S.repr.full })));
  $("chart-card").addEventListener("click", openCompare);
  $("modal-close").addEventListener("click", closeModal);
  $("modal").addEventListener("click", (e) => { if (e.target === $("modal")) closeModal(); });
  document.addEventListener("keydown", onKey);
  window.addEventListener("resize", moveInk);
  const saved = store.get("d3-tab", "white");
  select(ORDER.includes(saved) ? saved : "white");
}

function initTheme() {
  const saved = store.get("d3-theme", null);
  if (saved) document.documentElement.dataset.theme = saved;
  $("theme-btn").addEventListener("click", () => {
    const dark = document.documentElement.dataset.theme
      ? document.documentElement.dataset.theme === "dark"
      : matchMedia("(prefers-color-scheme: dark)").matches;
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    store.set("d3-theme", document.documentElement.dataset.theme);
  });
}

function onKey(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === "Escape") { closeModal(); $("keys-pop").classList.remove("on"); return; }
  if ($("modal").classList.contains("on")) return;
  if (e.key >= "1" && e.key <= "3") { select(ORDER[+e.key - 1]); return; }
  if (e.key === "s" || e.key === "S") { toggleMode(); return; }
  if (e.key === "c" || e.key === "C") { openCompare(); return; }
  const actions = { " ": "play", ArrowLeft: "prev", ArrowRight: "next", Home: "first", End: "last" };
  if (!actions[e.key] || S.steps <= 1) return;
  if (e.key === " " && e.target.tagName === "BUTTON") return;             // Space presses the focused button
  if (e.target.tagName === "INPUT" && e.target.id !== "step") return;      // arrows move the other sliders
  e.preventDefault();
  playerAction(actions[e.key]);
}

function select(key) {
  closeModal();
  S.current = key;
  store.set("d3-tab", key);
  document.body.dataset.problem = key;
  document.querySelectorAll("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.key === key));
  moveInk();
  const p = S.problems[key];
  $("title").textContent = p.title;
  $("task").textContent = p.task;
  $("method").textContent = p.method;
  renderParams();
  renderModel();
  document.querySelectorAll("main .card").forEach((c, i) => fx(c, { opacity: 0, transform: "translateY(10px)" }, { duration: 420, delay: i * 45 }));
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
  const values = S.params[S.current], box = $("params");
  box.replaceChildren();
  for (const spec of S.problems[S.current].params) {
    if (spec.kind === "slider") {
      values[spec.key] = clamp(+values[spec.key] || spec.value, spec.min, spec.max);
      const label = el("b", { text: values[spec.key] });
      const input = el("input", { type: "range", min: spec.min, max: spec.max, step: 1, value: values[spec.key], "aria-label": spec.label });
      const fill = () => input.style.setProperty("--fill", ((input.value - spec.min) / (spec.max - spec.min)) * 100 + "%");
      fill();
      input.addEventListener("input", () => { label.textContent = input.value; fill(); });
      input.addEventListener("change", () => { values[spec.key] = +input.value; changed(spec.key); });
      box.append(el("label", { class: "slider" }, [el("span", {}, [el("span", { text: spec.label }), label]), input]));
    } else {
      if (!spec.options.some(([v]) => v === values[spec.key])) values[spec.key] = spec.value;
      const off = spec.key === "ordering" && values.algorithm === "minimax";   // MiniMax visits every move anyway
      const opts = el("div", { class: "options", role: "radiogroup", "aria-label": spec.label });
      for (const [value, text] of spec.options) {
        const on = values[spec.key] === value;
        opts.append(el("button", { class: on ? "on" : "", text, role: "radio", "aria-checked": String(on), disabled: off,
          onclick: () => { values[spec.key] = value; changed(spec.key); } }));
      }
      box.append(el("div", { class: "radio" + (off ? " param-off" : "") }, [el("span", { text: spec.label }), opts]));
    }
  }
}

function changed(name) {
  store.set("d3-params", S.params);
  renderParams();
  if (["algorithm", "ordering"].includes(name) && S.data && S.data.problem === S.current) { pause(); draw(); return; }
  run();                                        // the answer holds every algorithm; only depth and side need a new one
}

function renderModel() {
  const p = S.problems[S.current];
  const i = Math.min(S.seg[S.current] || 0, p.model.length - 1);
  $("segments").replaceChildren(...p.model.map(([name], k) =>
    el("button", { class: k === i ? "on" : "", text: name, onclick: () => { S.seg[S.current] = k; renderModel(); fx($("model-body"), { opacity: 0, transform: "translateX(10px)" }, { duration: 260 }); } })));
  $("model-body").innerHTML = p.model[i][1];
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
  try {
    const res = await fetch("/api/run?" + new URLSearchParams({ problem: key, ...S.params[key] }))
      .catch(() => { throw new Error("The server does not answer. Is ui/app.py still running?"); });
    const data = await res.json();
    if (token !== S.token) return;
    if (data.error) throw new Error(data.error);
    S.data = data;
    S.intro = true;
    draw();
    S.intro = false;
    $("status").textContent = `${fmt(data.server_ms)} ms on the server`;
  } catch (e) {
    if (token !== S.token) return;
    S.data = null;
    setSteps(1, null);
    noRepr();
    for (const id of ["results", "chart", "info"]) $(id).replaceChildren();
    $("viz").replaceChildren(el("div", { class: "msg error" }, [el("p", { text: String(e.message || e) }), el("button", { class: "retry", text: "Try again", onclick: run })]));
    $("status").textContent = "";
  } finally {
    if (token === S.token) { clearInterval(S.clock); $("loader").classList.remove("on"); }
  }
}

function draw() {
  const d = S.data;
  if (!d || d.problem !== S.current) return;
  if (d.problem === "compare") drawPerformance(d); else drawSide(d);
}

/* ------------------------------------------------------------------ search / solution modes */

function currentMode() { return S.mode[S.current] || "solution"; }
function showModes(on) {
  $("mode").style.display = $("sol-play").style.display = on ? "" : "none";
  document.querySelectorAll("#mode button").forEach((b) => b.classList.toggle("on", b.dataset.mode === currentMode()));
}
function setMode(m) {
  S.mode[S.current] = m;
  store.set("d3-mode", S.mode);
  pause();
  draw();
  fx($("viz"), { opacity: 0, transform: "scale(.985)" }, { duration: 300 });
}
function toggleMode() { if (S.current !== "compare") setMode(currentMode() === "search" ? "solution" : "search"); }
function playSolution() {
  if (!S.data || S.data.problem !== S.current) return;
  pause();
  if (currentMode() !== "solution") setMode("solution");
  go(0);
  play();
}

/* ------------------------------------------------------------------ step player */

function setSteps(n, onStep, start = 0) {
  S.steps = Math.max(1, n);
  S.step = start;
  S.onStep = onStep;
  $("step").max = S.steps - 1;
  $("player").classList.toggle("hidden", S.steps <= 1);
  go(start);
}
function go(i) {
  const next = clamp(i, 0, S.steps - 1), delta = next - S.step;
  S.delta = Math.abs(delta) === 1 ? delta : 0;
  S.step = next;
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

function bars(rows) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  const scale = (v) => Math.log10(1 + v) / Math.log10(1 + max);
  const box = el("div", { class: "bars" }, rows.map((r) => el("div", { class: "bar" }, [
    el("span", { text: r.label }),
    el("div", { class: "track" }, el("div", { class: "fill", style: `width:${scale(r.value) * 100}%;background:${r.color}` })),
    el("span", { class: "v", text: fmt(r.value) }),
  ])));
  requestAnimationFrame(() => box.querySelectorAll(".fill").forEach((f, i) => fx(f, { width: "0%" }, { duration: 700, delay: i * 90 })));
  return box;
}

/* series: [{name, color, points: [[depth, value]]}], logarithmic vertical axis */
function logChart(series, { w = 620, h = 380, yLabel = "" } = {}) {
  const L = 62, R = 16, T = 24, B = 36;
  const xs = series.flatMap((s) => s.points.map((p) => p[0])), ys = series.flatMap((s) => s.points.map((p) => Math.max(p[1], 0.01)));
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const lo = Math.floor(Math.log10(Math.min(...ys))), hi = Math.max(lo + 1, Math.ceil(Math.log10(Math.max(...ys))));
  const X = (x) => (x1 === x0 ? (L + w - R) / 2 : L + 14 + ((x - x0) / (x1 - x0)) * (w - L - R - 28));
  const Y = (y) => h - B - ((Math.log10(Math.max(y, 0.01)) - lo) / (hi - lo)) * (h - T - B);
  const svg = sv("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart perf", role: "img", "aria-label": yLabel + " by search depth" });
  for (let e = lo; e <= hi; e++) {
    svg.append(sv("line", { x1: L, x2: w - R, y1: Y(10 ** e), y2: Y(10 ** e), class: "grid" }));
    svg.append(sv("text", { x: L - 6, y: Y(10 ** e) + 3, "text-anchor": "end", text: e >= 0 ? fmt(10 ** e) : String(+(10 ** e).toFixed(-e)) }));
  }
  for (let x = x0; x <= x1; x++) svg.append(sv("text", { x: X(x), y: h - B + 16, "text-anchor": "middle", text: x }));
  svg.append(sv("text", { x: w - R, y: h - 4, "text-anchor": "end", text: "search depth (plies)" }));
  svg.append(sv("text", { x: 4, y: 12, text: yLabel + " (log scale)" }));
  for (const [si, s] of series.entries()) {
    const line = sv("polyline", { points: s.points.map(([x, y]) => `${X(x)},${Y(y)}`).join(" "), class: "series", stroke: s.color, "stroke-width": 2 });
    svg.append(line);
    drawIn(line, { duration: 900, delay: si * 180 });
    for (const [k, [x, y]] of s.points.entries()) {
      const dot = sv("circle", { cx: X(x), cy: Y(y), r: 4.5, fill: s.color, class: "dot" }, sv("title", { text: `${s.name}, depth ${x}: ${fmt(y)}` }));
      svg.append(dot);
      pop(dot, { duration: 400, delay: si * 180 + (900 * k) / Math.max(1, s.points.length - 1) });
    }
  }
  return el("div", { style: "width:100%" }, [svg, el("div", { class: "legend" }, series.map((s) =>
    el("span", {}, [el("i", { style: `background:${s.color}` }), s.name])))]);
}

function stage(title, badge, good) {
  $("stage-title").textContent = title;
  $("badge").textContent = badge || "";
  $("badge").style.display = badge ? "" : "none";
  $("badge").className = "badge" + (good === true ? " good" : good === false ? " bad" : "");
}

/* ------------------------------------------------------------------ chess board */

const GLYPH = { k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟" };
const signed = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + fmt(Math.abs(v));
const bound = (v, inf) => (v === null || v === undefined ? inf : signed(v));

/* board: 64 characters from a1 to h8; move: [from, to] of the last move
   slide: [from, to, taken]: the piece now on `to` glides there, and a piece it takes fades out;
   back: the square on which a taken piece returns when the player steps back */
function boardSvg(board, move, { slide = null, back = null } = {}) {
  const svg = sv("svg", { viewBox: "-0.45 -0.1 8.6 8.6", role: "img", "aria-label": "chess board" });
  const at = (s) => [s % 8, 7 - Math.floor(s / 8)];
  for (let s = 0; s < 64; s++) {
    const [x, y] = at(s);
    const sq = sv("rect", { x, y, width: 1, height: 1, class: "sq" + ((x + y) % 2 ? " dark" : "") + (move && move.includes(s) ? " last" : "") });
    svg.append(sq);
    if (S.intro) fx(sq, { opacity: 0 }, { duration: 380, delay: (x + y) * 22 });
  }
  for (let i = 0; i < 8; i++) {
    svg.append(sv("text", { x: i + 0.5, y: 8.25, class: "coord", text: "abcdefgh"[i] }));
    svg.append(sv("text", { x: -0.25, y: i + 0.5, class: "coord", text: 8 - i }));
  }
  const ms = within(380);
  const piece = (p, s) => {
    const [x, y] = at(s);
    return svg.appendChild(sv("text", { x: x + 0.5, y: y + 0.53, class: "piece " + (p === p.toUpperCase() ? "w" : "b"),
      text: GLYPH[p.toLowerCase()] + "\uFE0E" }));               // U+FE0E: the text form, not an emoji
  };
  if (slide && slide[2] !== "." && ms && !calm.matches && svg.animate) {      // the taken piece, under the one that takes it
    const ghost = piece(slide[2], slide[1]);
    ghost.classList.add("ghost");
    ghost.animate([{ opacity: 1 }, { opacity: 0, transform: "scale(.3) rotate(25deg)" }], { duration: ms, easing: "ease-in", fill: "forwards" })
      .onfinish = () => ghost.remove();
  }
  let count = 0, glider = null;
  for (let s = 0; s < 64; s++) {
    if (board[s] === ".") continue;
    const node = piece(board[s], s);
    if (S.intro) fx(node, { opacity: 0, transform: "translateY(-1.2px) scale(1.3)" }, { duration: 550, delay: 260 + 60 * count++, easing: SPRING });
    if (slide && s === slide[1]) glider = node;
    if (s === back && ms) pop(node, { duration: ms });
  }
  if (glider) {
    svg.append(glider);                                           // drawn last: it passes over the other pieces
    if (ms) {
      const [a, b] = at(slide[0]), [c, e] = at(slide[1]);
      fx(glider, { transform: `translate(${a - c}px, ${b - e}px)` }, { duration: ms, easing: "cubic-bezier(.4, 0, .2, 1)" });
    }
  }
  if (move) {
    const [a, b] = at(move[0]), [c, e] = at(move[1]), len = Math.hypot(c - a, e - b), ux = (c - a) / len, uy = (e - b) / len;
    const tx = c + 0.5 - ux * 0.36, ty = e + 0.5 - uy * 0.36;     // the arrow stops before the piece
    const arrow = svg.appendChild(sv("g"));
    arrow.append(sv("line", { x1: a + 0.5, y1: b + 0.5, x2: tx - ux * 0.2, y2: ty - uy * 0.2, class: "move-line" }));
    arrow.append(sv("polygon", { points: `${tx},${ty} ${tx - ux * 0.28 - uy * 0.15},${ty - uy * 0.28 + ux * 0.15} ${tx - ux * 0.28 + uy * 0.15},${ty - uy * 0.28 - ux * 0.15}`, class: "move-head" }));
    if (slide && ms) fx(arrow, { opacity: 0 }, { duration: ms / 2, delay: ms / 2 });
  }
  return svg;
}

/* ------------------------------------------------------------------ White to move / Black to move */

function chosenRun(d) {
  const p = S.params[S.current];
  return p.algorithm === "minimax" ? "minimax" : p.ordering === "on" ? "ordered" : "alphabeta";
}

function drawSide(d) {
  const key = chosenRun(d), r = d.runs[key];
  showModes(true);
  stage(`${d.white ? "White" : "Black"} to move · ${r.name} · depth ${d.depth}`, r.best ? `best move ${r.best}` : "game over", true);
  if (currentMode() === "search") drawSearch(d, r); else drawLine(d, r);

  $("results-title").textContent = `${r.name}: result`;
  const facts = [["Best move", r.best || "–"], ["Evaluation score", r.score_text], ["Nodes explored", fmt(r.nodes)],
    ["Execution time", `${fmt(r.ms)} ms`], ["Principal variation", r.pv || "–"]];
  const keys = Object.keys(d.runs), mm = d.runs.minimax;
  $("results").replaceChildren(
    el("dl", { class: "keyfacts" }, facts.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])),
    table(["", "nodes", "ms", "move", "score"], keys.map((k) => {
      const x = d.runs[k];
      return [x.name.replace("Alpha-Beta + ordering", "α-β + order"), fmt(x.nodes), fmt(x.ms), x.best || "–", signed(x.score)];
    }), { num: [1, 2, 4], sel: keys.indexOf(key), pick: (i) => {
      Object.assign(S.params[S.current], { algorithm: keys[i] === "minimax" ? "minimax" : "alphabeta" },
        keys[i] === "minimax" ? {} : { ordering: keys[i] === "ordered" ? "on" : "off" });
      changed("algorithm");
    } }),
    bars(keys.map((k) => ({ label: k === "ordered" ? "α-β + order" : d.runs[k].name, value: d.runs[k].nodes, color: COLORS[d.runs[k].name] }))),
    el("p", { class: "note", style: "margin-top:8px", text: `Bars: nodes explored, log scale. Alpha-Beta skips ${saved(d.runs.alphabeta, mm)} of MiniMax's nodes, `
      + `with captures first ${saved(d.runs.ordered, mm)}. Click a row to show that search.` }));
  document.querySelectorAll("#results .keyfacts dd").forEach((dd, i) => fx(dd, { opacity: 0, transform: "translateX(8px)" }, { duration: 320, delay: i * 50 }));
  countUp(document.querySelectorAll("#results .keyfacts dd")[2], r.nodes);
  if (S.intro) fx($("badge"), { opacity: 0, transform: "scale(.7)" }, { duration: 450, delay: 300, easing: SPRING });
}
const saved = (x, base) => (100 * (1 - x.nodes / base.nodes)).toFixed(1) + " %";

function drawLine(d, r) {
  setSteps(r.line.length, (i) => {
    const f = r.line[i], motion = {};
    if (S.delta === 1 && f.move) motion.slide = [...f.move, r.line[i - 1].board[f.move[1]]];
    if (S.delta === -1) {                                         // one step back: the piece returns, and so does a taken one
      const [from, to] = r.line[i + 1].move;
      motion.slide = [to, from, "."];
      if (f.board[to] !== ".") motion.back = to;
    }
    $("viz").replaceChildren(el("div", { class: "board-only" }, boardSvg(f.board, f.move, motion)));
    $("info").innerHTML = (i ? `Move <b>${i}</b> of ${r.line.length - 1}: ${f.white ? "Black" : "White"} plays <b>${f.san}</b>` : "<b>The position of the assignment.</b> Play the best line for both sides.")
      + ` · Eval = <b>${signed(f.eval)}</b>` + (i && i === r.line.length - 1 ? ` · the end of the search: score <b>${signed(r.score)}</b>` : "")
      + `<div class="chips"><span class="chip">${r.pv}</span></div>`;
    setRepr("FEN", f.fen, "the position in Forsyth–Edwards Notation");
    drawElements(d, f);
    if (S.delta) flashElements(f, r.line[i - S.delta]);
  });
}

function drawElements(d, f) {
  const [w, b] = f.elements, names = ["Material", "Placement", "King safety", "Positional"];
  const total = (x) => x.reduce((a, v) => a + v, 0);
  $("chart-title").textContent = "Evaluation of the shown position";
  $("chart").replaceChildren(
    table(["element", "White", "Black", "W − B"], names.map((n, i) => [n, fmt(w[i]), fmt(b[i]), signed(w[i] - b[i])])
      .concat([["<b>Eval</b>", fmt(total(w)), fmt(total(b)), `<b>${signed(f.eval)}</b>`]]), { num: [1, 2, 3] }),
    el("p", { class: "note", text: "Centipawns. Positive: good for White (MAX). Negative: good for Black (MIN). Click for all algorithms side by side." }));
}

/* the rows of the evaluation that this move changed light up: green for White, red for Black */
function flashElements(now, before) {
  const diff = (f) => f.elements[0].map((v, i) => v - f.elements[1][i]).concat(f.eval);
  const a = diff(before), b = diff(now), ms = within(700);
  $("chart").querySelectorAll("tr").forEach((tr, i) => {
    if (!i || a[i - 1] === b[i - 1] || !ms) return;
    const color = `color-mix(in srgb, var(${b[i - 1] > a[i - 1] ? "--good" : "--bad"}) 35%, transparent)`;
    for (const td of tr.children) fx(td, { backgroundColor: color }, { duration: ms, easing: "ease-out" });
  });
}

/* ------------------------------------------------------------------ the search, step by step */

/* what is known after the first i + 1 events: value, alpha, beta, pruned moves of every node */
function replay(trace, i) {
  const state = trace.nodes.map(() => ({ value: null, alpha: null, beta: null, pruned: 0, done: false, seen: false }));
  for (const [kind, id, ...rest] of trace.events.slice(0, i + 1)) {
    const s = state[id];
    if (kind === "enter") { s.seen = true; [s.alpha, s.beta] = rest; }
    else if (kind === "better") [s.value, s.alpha, s.beta] = rest;
    else if (kind === "cut") [s.pruned, s.alpha, s.beta] = rest;
    else { [s.value] = rest; s.done = true; }
  }
  return state;
}

function drawSearch(d, r) {
  const t = r.trace, kids = t.nodes.map(() => []);
  t.nodes.forEach((n, id) => { if (n.parent !== null) kids[n.parent][n.index] = id; });
  const nameOf = (id) => { const n = t.nodes[id]; return n.parent === null ? "the root" : t.nodes[n.parent].moves[n.index]; };
  const windowOf = (s) => (r.name === "MiniMax" ? "" : ` · α = <b>${bound(s.alpha, "−∞")}</b>, β = <b>${bound(s.beta, "+∞")}</b>`);
  setSteps(t.events.length, (i) => {
    const [kind, id, x] = t.events[i], n = t.nodes[id], state = replay(t, i), s = state[id];
    const player = n.white ? "MAX (White)" : "MIN (Black)", line = [];
    for (let k = id; t.nodes[k].parent !== null; k = t.nodes[k].parent) line.unshift(nameOf(k));
    const move = n.parent === null ? null : t.nodes[n.parent].squares[n.index];
    $("viz").replaceChildren(el("div", { class: "split" }, [
      boardSvg(n.board, move, S.delta === 1 && kind === "enter" && move ? { slide: [...move, t.nodes[n.parent].board[move[1]]] } : {}),
      treeSvg(t, kids, state, id, S.delta === 1 ? kind : null)]));
    const leaf = !n.moves.length;
    const text = {
      enter: leaf ? `Leaf after <b>${nameOf(id)}</b>: the search stops here` : `<b>${player}</b> to move at ${nameOf(id)}: ${n.moves.length} legal moves${windowOf(s)}`,
      better: `<b>${player}</b> finds a better move: value <b>${signed(x)}</b>${windowOf(s)}`,
      cut: `<b class="no">Cut-off</b>: α ≥ β${windowOf(s)}. The other <b>${x}</b> moves at ${nameOf(id)} are pruned`,
      leave: `Value of ${nameOf(id)}: <b>${signed(x)}</b>${leaf ? "" : s.pruned ? `, only a ${n.white ? "lower" : "upper"} bound: the node was cut off` : `, the ${n.white ? "largest" : "smallest"} of its children`}`,
    }[kind];
    $("info").innerHTML = text + (!t.complete && i === t.events.length - 1
      ? `<br>The replay keeps the first <b>${fmt(t.nodes.length)}</b> of ${fmt(r.nodes)} nodes; the results on the right are from the whole search.` : "")
      + `<div class="chips"><span class="chip">${line.length ? line.join(" ") : "root"}</span></div>`;
    setRepr("board", n.board.match(/.{8}/g).reverse().join("/"), "the 64 squares, rank 8 first");
    treeLegend(r);
  });
}

function treeLegend(r) {
  $("chart-title").textContent = "How to read the tree";
  const item = (cls, text) => el("div", { style: "display:flex;gap:8px;align-items:center;margin-bottom:4px" }, [
    sv("svg", { width: 18, height: 18, viewBox: "-9 -9 18 18" }, [sv("circle", { r: 5.5, class: "t-node " + cls }),
      cls === "pruned" ? sv("path", { d: "M-5,-5L5,5M5,-5L-5,5", class: "t-cross" }) : null]), el("span", { text })]);
  $("chart").replaceChildren(item("now", "the node of this step"), item("seen", "searched; its value is next to the move"),
    item("best", "the best move of its parent so far"), item("", "not reached yet"),
    ...(r.name === "MiniMax" ? [] : [item("pruned", "pruned by Alpha-Beta")]),
    el("p", { class: "note", style: "margin-top:8px", text: "Each row shows all moves of one node on the current path. Rows alternate between MAX (White) and MIN (Black). Click for all algorithms side by side." }));
}

/* the nodes on the current path, each with the row of its moves */
function treeSvg(t, kids, state, current, kind = null) {
  const ms = kind ? within(320) : 0;               // kind: the event to animate, null when the player jumped
  const path = [];
  for (let k = current; k !== null; k = t.nodes[k].parent) path.unshift(k);
  const rows = path.filter((id) => t.nodes[id].moves.length);
  const W = 620, GAP = 82, H = 50 + Math.max(2, rows.length) * GAP;
  const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "game tree" });
  const edges = sv("g"), nodes = sv("g");
  svg.append(edges, nodes);
  const mark = (x, y, cls, title) => nodes.appendChild(sv("circle", { cx: x, cy: y, r: 5.5, class: "t-node " + cls }, sv("title", { text: title })));
  let px = W / 2, py = 16;
  mark(px, py, "seen" + (current === path[0] ? " now" : ""), "root");
  const rootValue = state[path[0]].value;
  nodes.append(sv("text", { x: px + 12, y: py + 4, class: "t-label", text: "root" + (rootValue === null ? "" : ` ${signed(rootValue)}`) }));
  rows.forEach((id, depth) => {
    const n = t.nodes[id], s = state[id], y = py + (depth ? GAP : 50), step = (W - 60) / n.moves.length;
    nodes.append(sv("text", { x: 2, y: y + 4, class: "t-side", text: n.white ? "MAX" : "MIN" }));
    let next = null, bestShown = false;
    const fresh = ms && kind === "enter" && id === current;       // the row of the node just reached unfolds
    n.moves.forEach((move, k) => {
      const x = 46 + step * (k + 0.5), kid = kids[id][k], ks = kid === undefined ? null : state[kid];
      const seen = ks && ks.seen, pruned = k >= n.moves.length - s.pruned, onPath = seen && path[depth + 1] === kid;
      const best = seen && ks.done && !bestShown && s.value !== null && ks.value === s.value;
      if (best) bestShown = true;
      const wait = (k / n.moves.length) * ms * 0.6;
      const edge = edges.appendChild(sv("line", { x1: px, y1: py, x2: x, y2: y, class: "t-edge" + (onPath ? " path" : "") }));
      if (fresh) drawIn(edge, { duration: ms * 0.6, delay: wait });
      else if (ms && kid === current && kind === "enter") drawIn(edge, { duration: ms });
      const value = seen && ks.value !== null ? signed(ks.value) : "";
      const circle = mark(x, y, (seen ? "seen" : pruned ? "pruned" : "") + (best ? " best" : "") + (kid === current ? " now" : ""),
        move + (value ? `: ${value}` : pruned ? ": pruned" : seen ? "" : ": not reached yet"));
      if (fresh) pop(circle, { duration: ms * 0.6, delay: wait });
      else if (ms && ((kid === current && kind !== "cut") || (best && kind === "better" && id === current))) {
        fx(circle, { transform: "scale(2)" }, { duration: ms, easing: SPRING });      // the node of this step, or the new best move
      }
      if (pruned) {
        const cross = nodes.appendChild(sv("path", { d: `M${x - 5},${y - 5}l10,10M${x + 5},${y - 5}l-10,10`, class: "t-cross" }));
        if (ms && kind === "cut" && id === current) pop(cross, { duration: ms * 0.6, delay: wait });
      }
      const label = nodes.appendChild(sv("text", { x: x + 3, y: y + 11, transform: `rotate(90 ${x} ${y + 11})`, class: "t-label" + (pruned ? " pruned" : seen ? "" : " off"),
        text: move + (value ? ` ${value}` : "") }));
      if (fresh) fx(label, { opacity: 0 }, { duration: ms * 0.6, delay: wait });
      if (onPath) next = [x, y];
    });
    if (next) [px, py] = next;
  });
  return svg;
}

/* ------------------------------------------------------------------ performance */

function perfSeries(d, metric) {
  return Object.keys(COLORS).map((name) => ({ name, color: COLORS[name],
    points: d.rows.filter((r) => r.algorithm === name).map((r) => [r.depth, r[metric]]) }));
}

function drawPerformance(d) {
  showModes(false);
  setSteps(1, null);
  noRepr();
  const deepest = d.rows[d.rows.length - 1].depth, last = d.rows.filter((r) => r.depth === deepest);
  const [mm, ab, ord] = last;
  stage(`${d.white ? "White" : "Black"} to move, depth 1–${deepest}`, `Alpha-Beta: ${ab.saved} % fewer nodes at depth ${deepest}`, true);
  const label = { nodes: "nodes explored", ms: "execution time (ms)" }[S.metric];
  $("viz").replaceChildren(el("div", { class: "perf" }, [
    toggle("Measure", [["nodes", "Nodes explored"], ["ms", "Execution time"]], S.metric, (v) => { S.metric = v; draw(); }),
    logChart(perfSeries(d, S.metric), { yLabel: label })]));
  const same = d.rows.every((r) => { const b = d.rows.find((x) => x.depth === r.depth); return b.score === r.score && b.best_move === r.best_move; });
  $("info").innerHTML = `At depth ${deepest}: MiniMax <b>${fmt(mm.nodes)}</b> nodes, Alpha-Beta <b>${fmt(ab.nodes)}</b> (${ab.speedup}× faster), `
    + `with captures first <b>${fmt(ord.nodes)}</b> (${ord.speedup}× faster). `
    + (same ? "Every algorithm returned <b>the same best move and score</b> at every depth." : "The algorithms did not agree at every depth: see the table.");
  $("results-title").textContent = "Comparison table";
  $("results").replaceChildren(table(["depth", "algorithm", "nodes", "ms", "best"], d.rows.map((r) =>
    [r.depth, r.algorithm.replace("Alpha-Beta + ordering", "α-β + order"), fmt(r.nodes), fmt(r.ms), r.best_move]), { num: [2, 3] }));
  if (S.intro) $("results").querySelectorAll("tr").forEach((tr, i) => fx(tr, { opacity: 0, transform: "translateY(6px)" }, { duration: 300, delay: i * 35 }));
  $("chart-title").textContent = "Effect of depth and pruning";
  const at = (name, depth) => d.rows.find((r) => r.algorithm === name && r.depth === depth);
  const depths = [...new Set(d.rows.map((r) => r.depth))];
  $("chart").replaceChildren(
    table(["depth", "MiniMax grows", "α-β saves", "α-β + order saves"], depths.map((k) => [k,
      k > 1 ? `× ${(at("MiniMax", k).nodes / at("MiniMax", k - 1).nodes).toFixed(1)}` : "–",
      `${at("Alpha-Beta", k).saved.toFixed(1)} %`, `${at("Alpha-Beta + ordering", k).saved.toFixed(1)} %`]), { num: [1, 2, 3] }),
    el("p", { class: "note", text: "Growth: nodes compared with one ply less. Saved: nodes that Alpha-Beta did not visit. Times vary between runs; node counts do not." }));
}

/* ------------------------------------------------------------------ the full comparison (click the card or press C) */

function openCompare() {
  const d = S.data;
  if (!d || d.problem !== S.current) return;
  if (d.problem === "compare") {
    openModal("MiniMax against Alpha-Beta", `${d.white ? "White" : "Black"} to move · nodes and time by depth`, el("div", {}, [
      table(["depth", "algorithm", "nodes", "ms", "best move", "score", "principal variation"], d.rows.map((r) =>
        [r.depth, r.algorithm, fmt(r.nodes), fmt(r.ms), r.best_move, signed(r.score), r.pv]), { num: [2, 3, 5] }),
      logChart(perfSeries(d, "ms"), { w: 1000, h: 320, yLabel: "execution time (ms)" })]));
    return;
  }
  const runs = Object.values(d.runs), fewest = Math.min(...runs.map((r) => r.nodes)), fastest = Math.min(...runs.map((r) => r.ms));
  openModal("Every algorithm on this position", `${d.white ? "White" : "Black"} to move, depth ${d.depth} · ★ = fewest nodes / fastest`,
    el("div", {}, [el("div", { class: "cards" }, runs.map((r) => card(r.name, COLORS[r.name], [
      ["best move", r.best || "–"], ["score", signed(r.score)], ["nodes", fmt(r.nodes)], ["leaves", fmt(r.leaves)],
      ["cut-offs", fmt(r.cutoffs)], ["ms", fmt(r.ms)]], [r.nodes === fewest ? 2 : -1, r.ms === fastest ? 5 : -1]))),
    table(["algorithm", "principal variation"], runs.map((r) => [r.name, r.pv])),
    el("p", { class: "note", text: "Alpha-Beta returns MiniMax's score, move and variation: it only skips branches that cannot change them." })]));
}

init();
