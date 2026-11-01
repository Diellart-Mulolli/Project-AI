// Uninformed search UI. The Python server runs BFS, DFS and IDDFS (ui/engine.py); this file only
// draws: the sliders, the replay of the recorded steps, the frontier, the goal and the comparison.

const UI_VERSION = 7;                                    // must match UI_VERSION in ui/app.py
const BUDGETS = [1000, 10000, 50000, 100000, 200000, 500000];
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const LEVELS = ["", "Easy", "Medium", "Hard"];
const COLORS = { golfers: "#10b981", sudoku: "#3b82f6", latin: "#8b5cf6", puzzle: "#f59e0b", mc: "#06b6d4", rws: "#f43f5e" };
const ICONS = { golfers: "fa-golf-ball-tee", sudoku: "fa-table-cells", latin: "fa-chess-board",
                puzzle: "fa-puzzle-piece", mc: "fa-sailboat", rws: "fa-calendar-week" };
const CHOICES = { level: ["Easy", "Medium", "Hard"], puzzle: ["Puzzle 1", "Puzzle 2"], boat: ["2 seats", "3 seats"] };
const STRATS = ["bfs", "dfs", "ids"];
const NAME = { bfs: "BFS", dfs: "DFS", ids: "IDDFS" };   // IDDFS = Iterative Deepening Depth-First Search
const SEGMENTS = [["state", "State"], ["rules", "Rules"], ["eval", "f(x)"], ["search", "Search"], ["bigo", "Big-O"]];
const BIG_O_TEX = String.raw`N_{\mathrm{BFS}} = \sum_{i=0}^{d} b^i = \frac{b^{d+1} - 1}{b - 1} \\ N_{\mathrm{DFS}} = \sum_{i=0}^{m} b^i \\ N_{\mathrm{IDDFS}} = \sum_{i=0}^{d} (d + 1 - i)\, b^i \\ M = O(b^d) \;|\; O(b\,m) \;|\; O(b\,d)`;
const METRICS = [["Nodes visited", "expanded"], ["Max frontier (memory)", "max_frontier"],
                 ["Solution depth", "solution_depth"], ["Time (ms)", "time_ms"]];
const $ = (id) => document.getElementById(id);

let models = {};            // key -> description from /api/problems
let current = null;         // selected problem
let values = {};            // key -> {slider: value}
let segment = "state";      // visible part of the model card
let strategy = "bfs";
let mode = "search";        // "search": replay the search node by node; "solution": play the solution path
let solSteps = null;        // the solution path as replay steps (solution mode)
let searchStep = 0;         // where the search replay was before switching to the solution
const speeds = { search: 40, solution: 18 };   // speed slider per mode; 18 = 3 moves/s, slow enough to follow
let data = null;            // answer of /api/run for the current instance
const cache = new Map();    // query string -> answer (makes switching tabs instant)
let request = 0;
let playing = false, last = 0, carry = 0, timer = 0;
let runSeq = 0;             // changes whenever a new answer is shown (resets the tree animation)
let tree, bigTree;          // graphical search trees (tree.js)
let compare;                // BFS vs DFS vs IDDFS modal (compare.js)
let overlayMode = "graph";

// ------------------------------------------------------------------ helpers
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "style") node.style.cssText = v;
    else node.setAttribute(k, v);
  }
  node.append(...children);
  return node;
}
const fmt = (x) => (x === null || x === undefined ? "—" : typeof x === "number" ? x.toLocaleString("en") : x);
const short = (x) => (x >= 1e6 ? `${x / 1e6}M` : x >= 1000 ? `${x / 1000}k` : `${x}`);
const speed = () => Math.max(1, Math.round(Math.pow(500, $("speed").value / 100)));   // 1 .. 500 steps/s

function paint(input) {                 // coloured part of a range slider (and of its notches)
  const p = ((input.value - input.min) / (input.max - input.min || 1)) * 100;
  input.style.setProperty("--fill", `${p}%`);
  const box = input.parentElement.querySelector(".notches");
  if (box) {
    for (const n of box.children) {
      n.classList.toggle("on", +n.dataset.v <= +input.value);
      n.classList.toggle("at", +n.dataset.v === +input.value);
    }
  }
}

function notched(input) {               // the slider with a notch under it for every value it can take
  const min = +input.min, max = +input.max, step = +input.step || 1;
  const box = el("div", { class: "notches", "aria-hidden": "true" });
  for (let v = min; v <= max; v += step) box.append(el("i", { "data-v": v, style: `left:${((v - min) / (max - min || 1)) * 100}%` }));
  return el("div", { class: "range" }, box, input);
}

function query(key) {
  return new URLSearchParams({ problem: key, budget: BUDGETS[$("budget").value], ...values[key] }).toString();
}

async function fetchRun(q) {
  if (!cache.has(q)) cache.set(q, fetch(`/api/run?${q}`).then((r) => r.json()));
  return cache.get(q);
}

// ------------------------------------------------------------------ start-up
async function init() {
  checkServer();
  initTheme();
  const list = await (await fetch("/api/problems")).json();
  for (const m of list) {
    models[m.key] = m;
    values[m.key] = Object.fromEntries(m.params.map((p) => [p.name, p.value]));
    const b = el("button", { "data-k": m.key, title: m.title, style: `--c:${COLORS[m.key]}` },
                 el("i", { class: `fa-solid ${ICONS[m.key]}` }), el("span", { class: "tab-text" }, m.title));
    b.onclick = () => select(m.key);
    $("tabs").append(b);
    $("logo").append(el("i", { class: `fa-solid ${ICONS[m.key]}`, style: `color:${COLORS[m.key]}` }));
  }
  for (const [id, mini] of [["state-view", false], ["goal-view", true]]) {     // re-fit when a panel resizes
    new ResizeObserver(() => fit($(id), mini)).observe($(id));
  }
  new ResizeObserver(() => fitModel($("model-body"))).observe($("model-body"));   // e.g. when the sliders change height
  for (const [k, label] of SEGMENTS) {
    const b = el("button", { "data-seg": k }, label);
    b.onclick = () => { segment = k; renderModel(true); };
    $("segments").append(b);
  }

  $("budget-box").append(notched($("budget")));
  $("budget").oninput = () => { $("budget-val").textContent = short(BUDGETS[$("budget").value]); paint($("budget")); };
  $("budget").onchange = run;
  $("budget").oninput();
  $("speed").oninput = () => {
    $("speed-val").textContent = `${speed()} ${mode === "solution" ? "moves" : "steps"}/s`;
    paint($("speed"));
    document.body.classList.toggle("fast", playing && speed() > 25);
  };
  $("speed").oninput();
  $("step").oninput = () => { pause(); show(+$("step").value); };
  $("play").onclick = () => (playing ? pause() : play());
  $("prev").onclick = () => jump(-1);
  $("next").onclick = () => jump(1);
  $("first").onclick = () => jumpTo(0);
  $("last").onclick = () => jumpTo(+$("step").max);
  for (const b of $("strategy").querySelectorAll("button")) b.onclick = () => setStrategy(b.dataset.s);
  for (const b of $("mode").querySelectorAll("button")) b.onclick = () => setMode(b.dataset.m, b.dataset.m === "solution");
  $("sol-play").onclick = () => setMode("solution", true);
  for (const id of ["tree-legend", "overlay-legend"]) $(id).replaceChildren(...treeLegend());
  compare = new CompareView();
  $("chart").onclick = openCompare;
  $("chart").onkeydown = (e) => { if (e.key === "Enter") openCompare(); };
  $("cmp-open").onclick = openCompare;
  $("cmp-close").onclick = () => compare.close();
  $("cmp-overlay").onclick = (e) => { if (e.target === $("cmp-overlay")) compare.close(); };
  tree = new TreeView($("tree"), { maxNodes: 140, label: treeLabel,
                                   onFollowChange: (on) => $("tree-follow").classList.toggle("on", on) });
  bigTree = new TreeView($("overlay-tree"), { maxNodes: 700, depthWindow: 40, label: treeLabel });
  $("tree-follow").onclick = () => tree.setFollow(!tree.follow);
  $("tree-fit").onclick = () => { tree.setFollow(false); tree.fit(); };
  $("tree-big").onclick = openTree;
  for (const b of $("overlay-mode").querySelectorAll("button")) {
    b.onclick = () => { overlayMode = b.dataset.m; openTree(); };
  }
  $("repr-line").onclick = () => {
    const s = currentStep();
    if (!s) return;
    const which = mode === "solution" ? `the state after move ${s.depth}` : `node #${s.id}`;
    openOverlay(`Python value of ${which} — ${s.type}`, `${s.repr}\n\n${models[current].data_structure}`);
  };
  $("overlay-close").onclick = closeOverlay;
  $("overlay").onclick = (e) => { if (e.target === $("overlay")) closeOverlay(); };
  document.addEventListener("keydown", onKey);
  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      moveInk();
      if (data) { show(+$("step").value); renderGoal(); drawChart(); }
    }, 80);
  });

  await select(list[0].key);
  prefetch();
}

function initTheme() {                           // light / dark, remembered in this browser
  let saved = null;
  try { saved = localStorage.getItem("theme"); } catch (e) { /* storage blocked */ }
  if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;
  const effective = () => document.documentElement.dataset.theme ||
    (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const icon = () => { $("theme-btn").firstElementChild.className = `fa-solid ${effective() === "dark" ? "fa-sun" : "fa-moon"}`; };
  $("keys-btn").onclick = (e) => { e.stopPropagation(); $("keys-pop").classList.toggle("on"); };
  document.addEventListener("click", (e) => { if (!$("keys-pop").contains(e.target)) $("keys-pop").classList.remove("on"); });
  $("theme-btn").onclick = () => {
    const next = effective() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("theme", next); } catch (e) { /* storage blocked */ }
    icon();
  };
  icon();
}

async function checkServer() {                 // an old server process gives old data: say so
  let version = null;
  try {
    const r = await fetch("/api/version");
    if (r.ok) version = (await r.json()).version;
  } catch (e) { /* unreachable server is reported by the other requests */ }
  if (version !== UI_VERSION) {
    $("banner").textContent = "This page is newer than the server that is running it, so the search tree and " +
      "playback cannot work. Stop the server (Ctrl+C) and start it again:  python3 ui/app.py";
    $("banner").classList.add("on");
  }
}

function prefetch() {                    // warm the cache with the default instance of every tab
  (async () => {
    for (const key of Object.keys(models)) {
      try { await fetchRun(query(key)); } catch (e) { /* ignore */ }
    }
  })();
}

function onKey(e) {
  if (e.target.tagName === "INPUT" && e.key !== " ") return;
  if (e.key === "Escape") { $("keys-pop").classList.remove("on"); compare.close(); return closeOverlay(); }
  if (e.key === " ") { e.preventDefault(); playing ? pause() : play(); }
  else if (e.key === "ArrowRight") jump(1);
  else if (e.key === "ArrowLeft") jump(-1);
  else if (e.key === "Home") jumpTo(0);
  else if (e.key === "End") jumpTo(+$("step").max);
  else if (e.key === "b" || e.key === "B") setStrategy("bfs");
  else if (e.key === "d" || e.key === "D") setStrategy("dfs");
  else if (e.key === "i" || e.key === "I") setStrategy("ids");
  else if (e.key === "s" || e.key === "S") setMode(mode === "solution" ? "search" : "solution", true);
  else if (e.key === "t" || e.key === "T") openTree();
  else if (e.key === "c" || e.key === "C") openCompare();
}

// ------------------------------------------------------------------ problem + model card
async function select(key) {
  pause();
  current = key;
  data = null;                                    // the Big-O panel waits for the new run
  switchMode("search");
  document.body.dataset.problem = key;
  for (const b of $("tabs").querySelectorAll("button")) b.classList.toggle("on", b.dataset.k === key);
  moveInk();
  const m = models[key];
  $("model-title").textContent = m.title;
  $("model-task").textContent = `${m.kind} · ${m.graph_search ? "graph search (visited set)" : "tree search"}`;
  renderModel(false);
  renderParams();
  for (const c of document.querySelectorAll(".card")) {      // staggered entrance
    c.classList.remove("enter");
    void c.offsetWidth;
    c.classList.add("enter");
  }
  $("state-view").replaceChildren();
  $("goal-view").replaceChildren();
  await run();
}

function moveInk() {
  const on = $("tabs").querySelector("button.on");
  if (!on) return;
  $("tab-ink").style.left = `${on.offsetLeft}px`;
  $("tab-ink").style.width = `${on.offsetWidth}px`;
}

function renderModel(animate) {
  const m = models[current];
  for (const b of $("segments").querySelectorAll("button")) b.classList.toggle("on", b.dataset.seg === segment);
  const body = $("model-body");
  const list = (items) => el("ul", {}, ...items.map((t) => el("li", {}, t)));
  const formulas = (list) => list.map((tex) => formula(tex));
  const parts = {
    state: [el("h4", {}, "State"), el("p", {}, m.state),
            el("h4", {}, "Data structure"), el("p", {}, m.data_structure),
            el("h4", {}, "Initial state"), el("p", {}, m.initial),
            el("h4", {}, "Goal state"), el("p", {}, m.goal)],
    rules: [el("h4", {}, "Hard constraints — must hold"), list(m.hard),
            el("h4", {}, "Soft constraints — should hold, else penalty"), list(m.soft),
            el("h4", {}, "Actions"), el("p", {}, m.actions)],
    eval: [el("h4", {}, "Objective function"), ...formulas(m.objective_tex), el("p", { class: "where" }, m.objective),
           el("h4", {}, "Evaluation function"), ...formulas(m.evaluation_tex), el("p", { class: "where" }, m.evaluation)],
    search: [el("h4", {}, "BFS, DFS and IDDFS here"), list(m.strategies),
             el("h4", {}, "Repeated states"),
             el("p", {}, m.graph_search ? "BFS and DFS skip states already reached (visited set); IDDFS skips states on its own path."
                                        : "Every path builds a different partial assignment, so no state repeats (tree search).")],
    bigo: bigO(),
  };
  body.replaceChildren(...parts[segment]);
  fitModel(body);
  if (animate) { body.classList.remove("swap"); void body.offsetWidth; body.classList.add("swap"); }
}

function bigO() {
  if (!data || !data.complexity) return [el("p", { class: "muted" }, "Waiting for the search …")];
  const c = data.complexity;
  const variable = (sym, value, short, meaning) => {
    const symbol = el("span", { class: "sym" });
    symbol.innerHTML = texToMathML(sym, false);
    return el("span", { class: "var", title: meaning }, symbol, value === "" ? "" : el("b", {}, ` = ${value}`), el("span", {}, short));
  };
  const legend = el("div", { class: "vars" },
    variable("b", `${c.b}`, "branching", "branching factor: the most children one node can have"),
    variable("d", `${c.d ?? "—"}`, "goal depth", "depth of the shallowest goal = length of the best solution"),
    variable("m", `${c.m ?? "∞"}`, "max depth", "maximum depth of the tree (∞ when paths can loop)"),
    variable("i", "", "level", "a level of the tree, root = 0; level i holds up to b^i nodes"),
    variable("N", "", "visited", "nodes visited in the worst case (time)"),
    variable("M", "", "memory", `nodes kept in memory at once (space)${c.states ? `; the state space has ${fmt(c.states)} states` : ""}`));
  const table = el("table", { class: "bigo" },
    el("tr", {}, el("th", {}, ""), el("th", { title: "worst-case nodes visited" }, "N worst"),
       el("th", { title: "worst-case memory" }, "M"), el("th", { title: "nodes this run visited" }, "this run")),
    ...c.rows.map((row, j) => {
      const s = data[STRATS[j]].stats;
      return el("tr", {}, el("th", { class: STRATS[j] }, row.strategy),
        el("td", { title: row.time_formula }, row.time), el("td", { title: row.space_formula }, row.space),
        el("td", {}, fmt(s.expanded) + (s.found || s.exhausted ? "" : "+")));
    }));
  return [el("h4", {}, "Worst case (uniform tree)"), formula(BIG_O_TEX, true),
    el("h4", {}, "Variables"), legend, table];
}

const MODEL_FONT = [9, 17];                     // smallest and largest text (px); a wide card allows width / 13

// The largest text (and formulas) that fits the card: fills the card, and nothing is ever clipped,
// in height or in width. Binary search to 0.25 px; only a very small screen falls back to scrolling.
function fitModel(body) {
  body.classList.remove("overflowing");
  if (getComputedStyle(body).overflow === "visible") {      // narrow screens: the card grows with its text
    body.style.fontSize = "13.5px";
    fitFormulas(body, 16);
    return;
  }
  const fits = (size, slack = 2) => {            // exact positions: scrollHeight is rounded to whole pixels
    body.style.fontSize = `${size}px`;
    fitFormulas(body, Math.round(size * 1.2));
    const box = body.getBoundingClientRect();
    const scale = box.height / body.offsetHeight || 1;      // the card may still be scaled by its entrance animation
    const rects = [...body.children].map((c) => c.getBoundingClientRect());
    const bottom = Math.max(0, ...rects.map((r) => r.bottom - box.top)) / scale;
    const right = Math.max(0, ...rects.map((r) => r.right - box.left)) / scale;
    return bottom <= body.clientHeight - slack && right <= box.width / scale + 0.01 && body.scrollWidth <= body.clientWidth;
  };
  let [lo, hi] = MODEL_FONT;
  hi = Math.max(hi, body.clientWidth / 13);                 // bigger card (big screen): larger text may fill it
  if (fits(hi)) return;
  while (hi - lo > 0.25) {
    const mid = (lo + hi) / 2;
    if (fits(mid)) lo = mid; else hi = mid;
  }
  if (!fits(lo) && !fits(lo, 0)) body.classList.add("overflowing");   // smallest text, still too much: scroll
}

function paramText(p, v) {
  return p.name === "level" ? `${v} · ${LEVELS[v]}` : `${v}`;
}

function radioGroup(p) {                         // 2 or 3 choices: radio buttons instead of a slider
  const name = p.label.replace(/\s*\(.*\)$/, "");
  const opts = el("div", { class: "radio-opts", role: "radiogroup", "aria-label": name });
  for (let v = p.min; v <= p.max; v += p.step) {
    const input = el("input", { type: "radio", name: `${current}-${p.name}`, value: v });
    const label = el("label", { class: v === values[current][p.name] ? "on" : "" }, input,
                     (CHOICES[p.name] || [])[v - p.min] || `${v}`);
    input.checked = v === values[current][p.name];
    input.onchange = () => {
      values[current][p.name] = v;
      for (const l of opts.children) l.classList.toggle("on", l === label);
      run();
    };
    opts.append(label);
  }
  return el("div", { class: "radio" }, el("span", {}, name), opts);
}

function renderParams() {
  const box = $("params");
  box.replaceChildren($("budget-box"));
  for (const p of models[current].params) {
    if (p.max - p.min <= 2) { box.prepend(radioGroup(p)); continue; }          // full-width rows first
    const out = el("b", {}, paramText(p, values[current][p.name]));
    const input = el("input", { type: "range", min: p.min, max: p.max, step: p.step, value: values[current][p.name] });
    input.oninput = () => { values[current][p.name] = +input.value; out.textContent = paramText(p, input.value); paint(input); };
    input.onchange = run;
    box.insertBefore(el("label", { class: "slider" }, el("span", {}, p.label, out), notched(input)), $("budget-box"));
    paint(input);
  }
}

// ------------------------------------------------------------------ running the search
async function run() {
  pause();
  const id = ++request;
  const q = query(current);
  const pending = !cache.has(q);
  $("loader").classList.toggle("on", true);
  if (pending) $("run-status").textContent = "Running BFS, DFS and IDDFS …";
  let answer;
  try { answer = await fetchRun(q); } catch (e) { answer = { error: String(e) }; cache.delete(q); }
  if (id !== request) return;                                  // a newer request is on its way
  $("loader").classList.remove("on");
  if (answer.error) { $("run-status").textContent = answer.error; cache.delete(q); return; }
  data = answer;
  runSeq++;
  $("run-status").textContent = note();
  if (segment === "bigo") renderModel(false);
  renderCompare();
  if (compare.isOpen()) openCompare();             // a new run while the comparison is open
  loadStrategy();
}

function note() {
  if (current !== "golfers") return "Release a slider to run BFS, DFS and IDDFS again.";
  const { groups: g, size: p, weeks: w } = values.golfers;
  const bound = Math.floor((g * p - 1) / (p - 1));
  return w > bound ? `Weeks reduced to the upper bound ⌊(n−1)/(p−1)⌋ = ${bound}.` : `Upper bound on weeks: ⌊(n−1)/(p−1)⌋ = ${bound}.`;
}

function setStrategy(s) {
  if (s === strategy) return;
  strategy = s;
  $("strategy").dataset.s = s;
  $("stage").classList.toggle("dfs", s === "dfs");
  $("stage").classList.toggle("ids", s === "ids");
  if (data) loadStrategy();
}

function loadStrategy() {
  pause();
  if (!data[strategy].solution) {                // this strategy found no solution to play
    switchMode("search");
  }
  searchStep = 0;
  renderGoal();
  drawChart();
  setMode(mode);
}

// Solution mode replays the path root -> goal instead of the search: the same controls, with one
// step per move, starting from the initial state.
function setMode(m, autoplay = false) {
  if (!data) return;
  const r = data[strategy];
  if (m === "solution" && !r.solution) return;
  pause();
  if (mode === "search" && m === "solution") searchStep = +$("step").value;
  switchMode(m);
  solSteps = m === "solution" ? solutionSteps(r) : null;
  for (const b of $("mode").querySelectorAll("button")) b.classList.toggle("on", b.dataset.m === m);
  $("stage").classList.toggle("sol", m === "solution");
  $("step").max = stepsNow().length - 1;
  $("step").value = m === "solution" ? 0 : Math.min(searchStep, +$("step").max);
  show(+$("step").value);
  if (autoplay && m === "solution") play();
}

function switchMode(m) {                         // each mode keeps its own playback speed
  if (m !== mode) {
    speeds[mode] = +$("speed").value;
    $("speed").value = speeds[m];
  }
  mode = m;
  $("speed").oninput();
}

function solutionSteps(r) {                      // the solution path as replay steps: initial state -> goal
  const sol = r.solution, last = sol.length - 1;
  return sol.map((s, i) => ({
    ...s, id: `s${i}`, parent: i ? `s${i - 1}` : null, depth: i, status: i === last ? "goal" : "expanded",
    children: i < last ? [[`s${i + 1}`, sol[i + 1].action]] : [], pruned: 0, repeated: 0, frontier: last - i,
    next: sol.slice(i + 1, i + 9).map((n, k) => ({ id: `s${i + 1 + k}`, depth: i + 1 + k, action: n.action })),
    ...(i === last ? { path: r.goal.path } : {}),
  }));
}

function updateSolutionButtons() {
  const r = data[strategy];
  const why = r.solution ? "Play the solution from the initial state (S)"
    : r.goal ? `The solution has ${fmt(r.goal.depth)} moves: too long to play back` : `${NAME[strategy]} found no solution`;
  for (const b of [$("mode").querySelector('[data-m="solution"]'), $("sol-play")]) {
    b.disabled = !r.solution;
    b.title = why;
  }
  $("sol-play").hidden = !r.goal;
}

// ------------------------------------------------------------------ playback
function play() {
  const s = $("step");
  if (+s.value >= +s.max) { s.value = 0; show(0); }
  playing = true;
  $("play").textContent = "❚❚";
  document.body.classList.toggle("fast", speed() > 25);
  last = performance.now();
  carry = 1;                                     // first step right away
  tick();
}

function tick() {
  if (!playing) return;
  const t = performance.now();
  carry += ((t - last) / 1000) * speed();
  last = t;
  const n = Math.floor(carry);
  if (n > 0) {
    carry -= n;
    const s = $("step");
    const v = Math.min(+s.max, +s.value + n);
    s.value = v;
    try {
      show(v);                                     // at high speed only the newest step is drawn
    } catch (e) {                                  // never freeze silently: stop and say why
      pause();
      $("run-status").textContent = `Playback stopped: ${e.message}`;
      throw e;
    }
    if (v >= +s.max) return pause();
  }
  timer = setTimeout(tick, 16);                  // ~60 frames per second
}

function pause() {
  playing = false;
  clearTimeout(timer);
  $("play").textContent = "▶";
  document.body.classList.remove("fast");
}

function jump(d) { jumpTo(+$("step").value + d); }
function jumpTo(i) {
  pause();
  const s = $("step");
  s.value = Math.max(0, Math.min(+s.max, i));
  show(+s.value);
}

// ------------------------------------------------------------------ one step
const stepsNow = () => (mode === "solution" ? solSteps : data[strategy].steps);
const currentStep = () => data && stepsNow()[+$("step").value];

function treeSteps(i, span) {                    // a long solution path: only its end is drawn
  if (mode !== "solution" || i <= span) return [stepsNow(), i];
  return [solSteps.slice(i - span, i + 1), span];
}

function playedPath(path, i) {                   // a few moves around move i, the move just played in bold
  const lo = Math.max(1, i - 2), hi = Math.min(path.length, i + 4);
  const parts = [lo > 1 ? " … " : " "];
  for (let k = lo; k <= hi; k++) {
    parts.push(el("span", { class: k < i ? "done" : k === i ? "now" : "" }, path[k - 1]));
    if (k < hi) parts.push(" → ");
  }
  if (hi < path.length) parts.push(" …");
  return parts;
}

function show(i) {
  const r = data[strategy];
  const sol = mode === "solution";
  const steps = stepsNow();
  const step = steps[i];
  paint($("step"));
  $("step-val").textContent = sol ? `move ${fmt(i)} / ${fmt(steps.length - 1)}`
    : `${i + 1} / ${r.steps.length}${r.stats.expanded > r.steps.length ? ` of ${short(r.stats.expanded)}` : ""}`;
  draw($("state-view"), step.view, step.action, false);

  const badge = $("badge");
  const solved = step.status === "goal";
  badge.className = `badge ${sol && !solved ? "move" : { goal: "goal", "dead end": "dead", cutoff: "cut" }[step.status] || ""}`;
  badge.textContent = solved ? "✓ solution" : sol ? (i ? `move ${fmt(i)}` : "initial state") : step.status;
  const path = solved ? step.path ?? r.goal.path : [];          // root -> goal in the tree = the solution
  $("solution").replaceChildren(...(sol && !solved ? [el("b", {}, `${fmt(steps.length - 1)} moves:`), ...playedPath(r.goal.path, i)]
    : !solved ? [] : path.length
    ? [el("b", {}, `path root → goal, ${path.length} action${path.length === 1 ? "" : "s"}:`), ` ${path.join(" → ")}`]
    : [el("b", {}, "the initial state is already a goal")]));
  $("solution").title = solved || sol ? `Solution = the path from the root to the goal in the search tree:\n${["root", ...r.goal.path].join(" → ")}` : "";
  $("stage").classList.remove("reached");                  // glow when the goal is reached
  if (step.status === "goal") { void $("stage").offsetWidth; $("stage").classList.add("reached"); }

  $("repr-type").textContent = step.type;
  $("repr").textContent = step.repr;
  $("step-info").replaceChildren(
    ...(step.limit !== undefined ? ["iteration ", el("b", {}, `L = ${step.limit}`), " · "] : []),
    ...(sol ? ["solution · move ", el("b", {}, `${fmt(i)} of ${fmt(steps.length - 1)}`)] : ["node ", el("b", {}, `#${step.id}`)]),
    " · depth ", el("b", {}, `${step.depth}`),
    " · reached by ", el("b", {}, step.action ?? (sol ? "(initial state)" : "(root)")),
    " · eval ", el("b", { title: models[current].eval_label }, `${step.eval}`), ` (${models[current].eval_label})`);

  const [kind, full] = sol ? ["next moves", "the moves of the solution still to play, in order (1 = next)"]
    : strategy === "bfs" ? ["FIFO queue", "collections.deque used as a FIFO queue; the front is expanded next"]
    : strategy === "dfs" ? ["LIFO stack", "Python list used as a LIFO stack; the top is expanded next"]
    : [`stack, L = ${step.limit}`, `LIFO stack with depth limit L = ${step.limit}; the top is expanded next`];
  $("frontier-title").textContent = `${sol ? "Solution" : "Frontier"} · ${kind}`;
  $("frontier-title").title = full;
  $("frontier-count").textContent = fmt(step.frontier);
  $("frontier").replaceChildren(...step.next.map((n, k) =>
    el("span", { class: `chip${k === 0 ? " first" : ""}`, style: `--k:${k}` }, el("i", {}, `${k + 1}· d${n.depth} `), n.action)));
  if (!step.next.length) {
    $("frontier").append(el("span", { class: "empty" }, sol ? "goal reached — every move of the solution was played"
                                                              : "empty — nothing left to expand"));
  }

  $("tree-note").textContent = sol ? "· solution path from the initial state"
    : step.limit !== undefined ? `· iteration L = ${step.limit}` : "";
  tree.render(...treeSteps(i, 40), `${runSeq}|${strategy}|${mode}`);
  if ($("overlay").classList.contains("on") && overlayMode === "graph" && !$("overlay").classList.contains("textonly")) {
    bigTree.render(...treeSteps(i, 120), `${runSeq}|${strategy}|${mode}`);
  }
  moveCursor(i);
}

function treeText(i) {                           // the same steps as the graph: every recorded step up to i
  let steps = stepsNow().slice(0, i + 1);
  const limit = steps[steps.length - 1].limit;
  if (limit !== undefined) steps = steps.filter((s) => s.limit === limit);   // IDDFS: current iteration only
  const ids = new Set(steps.map((s) => s.id));
  const kids = new Map();
  for (const s of steps) {
    if (!kids.has(s.parent)) kids.set(s.parent, []);
    kids.get(s.parent).push(s);
  }
  const here = steps[steps.length - 1].id;
  const gutter = Math.max(String(Math.max(...steps.map((s) => s.depth))).length + 3, 7);   // "d12" column
  const line = (s, prefix) => `${`d${s.depth}`.padEnd(gutter)}${prefix}${s.action ?? "root"}${inline(s.view)}` +
    `${{ goal: "   [GOAL]", "dead end": "   [dead end]", cutoff: "   [cut off: depth limit]" }[s.status] || ""}` +
    `${s.id === here ? "   ◀ current" : ""}`;
  const lines = [`${"depth".padEnd(gutter)}tree   ↓ the path goes on (same column) · ├╴ a side child with nothing below it`];
  const leaf = (s) => !kids.has(s.id);
  // An explicit LIFO stack instead of recursion, so a DFS path ~1000 levels deep cannot overflow the call
  // stack. A child that continues the path keeps its parent's column (side children that end are stubs),
  // so a long DFS path stays one column instead of a staircase.
  const root = steps.find((s) => s.parent === null);           // none: IDDFS found the goal after the recording
  const todo = root ? [{ s: root, indent: "", branch: "" }] : [];
  while (todo.length) {
    const { s, indent, branch } = todo.pop();
    lines.push(line(s, indent + branch));
    const inner = indent + (branch === "├── " ? "│   " : branch === "└── " ? "    " : "");
    const children = kids.get(s.id) || [];
    const last = children.length - 1;
    if (children.length && (last === 0 || !leaf(children[last])) && children.slice(0, last).every(leaf)) {
      todo.push({ s: children[last], indent: inner, branch: "↓ " });
      for (let k = last - 1; k >= 0; k--) todo.push({ s: children[k], indent: inner, branch: "├╴ " });
    } else for (let k = children.length - 1; k >= 0; k--) {
      todo.push({ s: children[k], indent: inner, branch: k === children.length - 1 ? "└── " : "├── " });
    }
  }
  const late = steps.filter((s) => s.parent !== null && !ids.has(s.parent));   // goal found after the recorded steps
  const recorded = data[strategy].steps.length - late.length;
  for (const s of late) {
    lines.push(`${" ".repeat(gutter)}⋮   steps ${fmt(recorded + 1)} … ${fmt(data[strategy].stats.expanded - 1)} were not recorded`, line(s, ""));
  }
  return lines.join("\n");
}

function treeLegend() {                         // icons drawn with the same SVG classes as the tree nodes
  const node = (cls, extra = "") => `<svg class="lg-icon" viewBox="-8 -8 16 16"><g class="tn ${cls}"><circle r="6"/>${extra}</g></svg>`;
  const items = [
    [node("expanded"), "visited", "a node taken from the frontier and expanded"],
    [node("expanded current"), "current", "the node of the step shown"],
    [node("frontier", '<text class="t-order" y="3" text-anchor="middle">1</text>'), "frontier",
     "generated, waiting in the frontier; the number is the order in which it will be taken out (1 = next)"],
    [node("goal", '<text class="t-goal" y="3" text-anchor="middle">✓</text>'), "goal", "a goal state"],
    [node("dead"), "dead end", "every child broke a constraint (or was a repeated state)"],
    [node("cutoff"), "depth limit", "IDDFS: not expanded because of the depth limit of this iteration"],
    ['<svg class="lg-icon wide" viewBox="0 0 20 16"><path class="lg-path" d="M2 8h16"/></svg>', "path",
     "the path from the root to the current node"],
    ['<svg class="lg-icon wide" viewBox="0 0 20 16"><path class="lg-path solution" d="M2 8h16"/></svg>', "solution",
     "goal reached: the path from the root to the goal is the solution"],
    ['<b class="t-pruned">✕n</b>', "pruned", "n children broke a hard constraint and were pruned (backtracking)"],
    ['<b class="lg-stub">+N</b>', "hidden", "N children not drawn, to keep a big tree readable"],
  ];
  return items.map(([icon, text, meaning]) => {
    const item = el("span", { class: "lg-item", title: meaning });
    item.innerHTML = icon;
    item.append(text);
    return item;
  });
}

function treeLabel(action) {                    // short node label; golfers: the golfer just seated
  const m = current === "golfers" && /= (\d+)$/.exec(action);
  return m ? `#${m[1]}` : action;
}

function inline(v) {
  if (current === "puzzle") return "  " + [0, 3, 6].map((r) => v.tiles.slice(r, r + 3).map((t) => t || "_").join("")).join("/");
  if (current === "mc") return `  (${v.m},${v.c},${v.boat_left ? "L" : "R"})`;
  return "";
}

function openCompare() {                        // full BFS vs DFS vs IDDFS comparison
  if (!data) return;
  pause();
  const m = models[current];
  const params = m.params.map((p) => `${p.label.replace(/\s*\(.*\)$/, "")} ${paramText(p, values[current][p.name])}`);
  compare.open(data, m, `· ${m.title} · ${params.join(" · ")} · budget ${short(BUDGETS[$("budget").value])}`);
}

function openOverlay(title, text) {             // text only (Python value of a state)
  pause();
  $("overlay-title").textContent = title;
  $("overlay-body").textContent = text;
  $("overlay").classList.add("on", "textonly");
  $("overlay").querySelector(".sheet").className = "sheet textonly";
}

function openTree() {                            // large search tree: graph or text
  if (!data) return;
  pause();
  const i = +$("step").value;
  const s = currentStep();
  $("overlay-title").textContent = mode === "solution" ? `Solution path · ${NAME[strategy]} · move ${fmt(i)}`
    : s && s.limit !== undefined ? `Search tree · ${NAME[strategy]} iteration L = ${s.limit}` : `Search tree · ${NAME[strategy]} · step ${i + 1}`;
  for (const b of $("overlay-mode").querySelectorAll("button")) b.classList.toggle("on", b.dataset.m === overlayMode);
  $("overlay").classList.remove("textonly");
  $("overlay").classList.add("on");
  $("overlay").querySelector(".sheet").className = `sheet ${overlayMode === "graph" ? "graph" : ""}`;
  if (overlayMode === "graph") {
    setTimeout(() => { bigTree.setFollow(false); bigTree.render(...treeSteps(i, 120), `big|${runSeq}|${strategy}|${mode}|${i}`, { fit: true }); }, 30);
  } else {
    $("overlay-body").textContent = treeText(i);
  }
}

function closeOverlay() { $("overlay").classList.remove("on", "textonly"); }

// ------------------------------------------------------------------ goal + comparison
function renderGoal() {
  const r = data[strategy];
  const s = r.stats;
  const stat = (value, label, cls = "", title = "") => el("div", { class: `stat ${cls}`, title }, el("b", {}, value), el("span", {}, label));
  const iterations = s.per_iteration
    ? [stat(fmt(s.iterations), "iterations", "", `nodes per iteration: ${s.per_iteration.join(" ")}`)] : [];
  $("goal-who").textContent = `· ${NAME[strategy]}`;
  $("goal-who").className = `who ${strategy}`;
  updateSolutionButtons();
  if (r.goal) {
    $("goal-stats").replaceChildren(stat(fmt(r.goal.depth), "depth"),
      stat(fmt(s.expanded), "visited"), stat(`${r.goal.eval}`, "eval", "", models[current].eval_label), ...iterations);
    draw($("goal-view"), r.goal.view, null, true);  // after the stats, so it is fitted to the space left
  } else {
    const reason = s.exhausted ? "∅ The whole space was searched: no solution exists."
      : s.frontier_limit_hit ? "✗ Stopped: the frontier passed 500,000 nodes (out of memory)."
      : "✗ Stopped: the node budget was used up before a goal.";
    $("goal-stats").replaceChildren(stat(fmt(s.expanded), "visited"), ...iterations);
    $("goal-view").replaceChildren(el("div", { class: "empty" }, models[current].goal, el("p", { class: "goal-note" }, reason)));
  }
}

function verdict(s) {
  if (s.found) return ["✓ found", `depth ${fmt(s.solution_depth)}`];
  if (s.exhausted) return ["∅ none", "space exhausted"];
  return ["✗ stopped", s.frontier_limit_hit ? "out of memory" : "budget used up"];
}

function renderCompare() {
  $("results").replaceChildren(...STRATS.map((k) => {
    const [title, sub] = verdict(data[k].stats);
    return el("div", { class: `result ${k}` }, `${NAME[k]} ${title}`, el("small", {}, sub));
  }));
  const fills = [];
  $("bars").replaceChildren(...METRICS.map(([label, key]) => {
    const vals = STRATS.map((k) => data[k].stats[key]);
    const top = Math.log10(1 + Math.max(...vals.map((v) => v || 0))) || 1;
    const row = (k, v) => {
      const fill = el("div", { class: "fill" });
      fills.push([fill, v ? (Math.log10(1 + v) / top) * 100 : 0]);
      return el("div", { class: `bar ${k}` }, el("div", { class: "track" }, fill), el("b", {}, fmt(v)));
    };
    return el("div", { class: "metric" }, el("span", {}, label), ...STRATS.map((k, j) => row(k, vals[j])));
  }));
  setTimeout(() => { for (const [f, w] of fills) f.style.width = `${w}%`; }, 30);    // after the 0 % width is drawn
}

function drawChart() {
  const svg = $("chart");
  const W = 300, H = 100;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const series = Object.fromEntries(STRATS.map((k) => [k, data[k].series]));
  const maxX = Math.max(1, ...Object.values(series).map((s) => (s.length ? s[s.length - 1][0] : 1)));
  const maxY = Math.max(1, ...Object.values(series).flatMap((s) => s.map((p) => p[1])));
  const top = Math.log10(1 + maxY) || 1;
  svg.dataset.maxX = maxX;
  const X = (x) => (W * x) / maxX;
  const Y = (y) => H - 4 - ((H - 8) * Math.log10(1 + y)) / top;
  const ns = "http://www.w3.org/2000/svg";
  const lines = document.createElementNS(ns, "g");
  lines.setAttribute("class", "lines");
  svg.replaceChildren(lines);
  for (const s of STRATS) {
    const line = document.createElementNS(ns, "polyline");
    line.setAttribute("points", series[s].map(([x, y]) => `${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(" "));
    line.setAttribute("stroke", `var(--${s})`);
    lines.append(line);
  }
  const cursor = document.createElementNS(ns, "line");
  cursor.setAttribute("class", "cursor");
  cursor.setAttribute("y1", 0);
  cursor.setAttribute("y2", H);
  cursor.id = "cursor";
  svg.append(cursor);
}

function moveCursor(i) {
  const r = data[strategy];
  const svg = $("chart");
  const cursor = $("cursor");
  if (!cursor) return;
  cursor.style.display = mode === "solution" ? "none" : "";     // the chart is about the search
  const isGoalTail = r.goal && i === r.steps.length - 1;
  const x = (300 * (isGoalTail ? r.stats.expanded : i + 1)) / +svg.dataset.maxX;
  cursor.setAttribute("x1", x);
  cursor.setAttribute("x2", x);
}

// ------------------------------------------------------------------ drawing the states
function draw(box, view, action, mini) {
  const fn = { golfers, sudoku, latin, puzzle, mc: river, rws: workforce }[current];
  fn(box, view, action || "", mini);
  fit(box, mini);
}

function fit(box, mini) {               // scale the drawing so it fills its panel without scrolling
  const inner = box.firstElementChild;
  if (!inner) return;
  const w = inner.offsetWidth, h = inner.offsetHeight;
  if (!w || !h) return;
  const max = inner.tagName === "TABLE" ? (mini ? 1.1 : 1.7) : mini ? 1.3 : 2.4;
  const s = Math.min((box.clientWidth - 10) / w, (box.clientHeight - 10) / h, max);
  inner.style.transform = `scale(${Math.max(0.15, s)})`;
}

function golfers(box, v, action) {
  const m = action.match(/W(\d+) G(\d+)/);
  const table = el("table", { class: "sched" });
  table.append(el("tr", {}, el("th", {}, ""), ...Array.from({ length: v.g }, (_, k) => el("th", {}, `G${k + 1}`))));
  v.weeks.forEach((week, w) => {
    const tr = el("tr", {}, el("th", {}, `W${w + 1}`));
    for (let k = 0; k < v.g; k++) {
      const grp = week[k] || [];
      const text = Array.from({ length: v.p }, (_, s) => (s < grp.length ? grp[s] : "·")).join(",");
      const cls = m && +m[1] === w + 1 && +m[2] === k + 1 ? "last" : k === 0 ? "fixed" : "";
      tr.append(el("td", { class: cls }, text));
    }
    table.append(tr);
  });
  box.replaceChildren(table);
}

function cellGrid(box, n, cells, opts) {
  // the lines are the gaps of CSS grids (thin inside a box, thick between boxes), so they stay solid
  const cell = (i) => el("div", { class: ["cell", opts.given(i) ? "given" : cells[i] ? "filled" : "", i === opts.last ? "last" : ""].join(" ") },
                         cells[i] ? `${cells[i]}` : "");
  const b = opts.box;
  let grid;
  if (b) {
    grid = el("div", { class: "grid boxed", style: `grid-template-columns: repeat(${n / b}, auto)` });
    for (let br = 0; br < n / b; br++) {
      for (let bc = 0; bc < n / b; bc++) {
        const block = el("div", { class: "block", style: `grid-template-columns: repeat(${b}, auto)` });
        for (let r = 0; r < b; r++) for (let c = 0; c < b; c++) block.append(cell((br * b + r) * n + bc * b + c));
        grid.append(block);
      }
    }
  } else {
    grid = el("div", { class: "grid", style: `grid-template-columns: repeat(${n}, auto)` });
    cells.forEach((_, i) => grid.append(cell(i)));
  }
  box.replaceChildren(grid);
}

function sudoku(box, v, action) {
  const m = action.match(/r(\d)c(\d)/);
  cellGrid(box, 9, [...v.grid].map(Number), { box: 3, given: (i) => v.givens[i] !== "0", last: m ? (m[1] - 1) * 9 + (m[2] - 1) : -1 });
}

function latin(box, v, action) {
  const m = action.match(/\((\d+),(\d+)\)/);
  cellGrid(box, v.n, v.grid, { given: (i) => i < v.n || i % v.n === 0, last: m ? (m[1] - 1) * v.n + (m[2] - 1) : -1 });
}

function puzzle(box, v) {                // tiles are kept between steps so they slide
  let board = box.querySelector(".board");
  if (!board) {
    board = el("div", { class: "board" });
    for (let t = 1; t <= 8; t++) board.append(el("div", { class: "tile", "data-t": t }, `${t}`));
    box.replaceChildren(board);
  }
  v.tiles.forEach((t, pos) => {
    if (!t) return;
    const tile = board.querySelector(`[data-t="${t}"]`);
    tile.style.transform = `translate(${(pos % 3) * 60}px, ${Math.floor(pos / 3) * 60}px)`;
    tile.classList.toggle("home", t === pos + 1);
  });
}

// simple vector busts: missionary (blue robe, white cross), cannibal (red tunic, headband, beads)
const BUST = {
  M: `<svg viewBox="0 0 32 36" class="bust M"><title>missionary</title>
        <path class="body" d="M3 36c0-8 6-13 13-13s13 5 13 13z"/><circle class="skin" cx="16" cy="12" r="7"/>
        <path class="hair" d="M9 11a7 7 0 0 1 14 0c-2-2-4.5-3-7-3s-5 1-7 3z"/>
        <path class="mark" d="M16 26.5v7M13 29.5h6"/></svg>`,
  C: `<svg viewBox="0 0 32 36" class="bust C"><title>cannibal</title>
        <path class="body" d="M3 36c0-8 6-13 13-13s13 5 13 13z"/><circle class="skin" cx="16" cy="12" r="7"/>
        <path class="hair" d="M9 10.5c.8-4.6 4.2-7 7-7s6.2 2.4 7 7c-2-1.2-4.4-1.8-7-1.8s-5 .6-7 1.8z"/>
        <path class="band" d="M9.3 10.2h13.4"/>
        <circle class="bead" cx="12" cy="27.5" r="1.4"/><circle class="bead" cx="16" cy="28.6" r="1.4"/><circle class="bead" cx="20" cy="27.5" r="1.4"/></svg>`,
};
const ROWBOAT = `<svg viewBox="0 0 64 32" aria-label="rowboat for 2"><title>rowboat (2 seats)</title>
  <path d="M15 17L3 5M49 17l12-12" stroke="#a0662f" stroke-width="2.4" stroke-linecap="round"/>
  <ellipse cx="3.5" cy="5.5" rx="2.2" ry="4" transform="rotate(-45 3.5 5.5)" fill="#a0662f"/>
  <ellipse cx="60.5" cy="5.5" rx="2.2" ry="4" transform="rotate(45 60.5 5.5)" fill="#a0662f"/>
  <path d="M4 15h56l-7 11a6 6 0 0 1-5 3H16a6 6 0 0 1-5-3z" fill="#8b5a2b"/>
  <path d="M7 19.5h50M10 24h44" stroke="#6b4423" stroke-width="1.3"/>
  <path d="M4 15h56" stroke="#5a3a1e" stroke-width="2.4" stroke-linecap="round"/></svg>`;
const LEAF = `<svg viewBox="0 0 24 24"><path d="M3 21C3 10 10 3 21 3c0 11-7 18-18 18z"/><path class="vein" d="M3 21L15 9"/></svg>`;

function bank(side) {                             // ground with leaves blown by the wind + two rows of people
  const ground = el("div", { class: "ground" });
  [[12, 0, 7], [34, 2.3, 9], [58, 4.1, 8], [78, 1.2, 10], [22, 5.6, 7.5], [66, 3.4, 9.5]].forEach(([top, delay, dur], k) => {
    const leaf = el("span", { class: `leaf c${k % 3}`, style: `--t:${top}%; --d:-${delay}s; --s:${dur}s` });
    leaf.innerHTML = LEAF;
    ground.append(leaf);
  });
  return el("div", { class: `bank ${side}` }, ground, el("div", { class: "crowd" }, el("div", { class: "row" }), el("div", { class: "row" })));
}

function river(box, v) {                 // the boat is kept between steps so it sails across
  let r = box.querySelector(".river");
  if (!r) {
    r = el("div", { class: "river" }, bank("left"), el("div", { class: "water" }, el("span", { class: "boat" })), bank("right"));
    box.replaceChildren(r);
  }
  const [left, water, right] = r.children;
  const boat = water.firstElementChild;
  const kind = v.boat > 2 ? "sail" : "row";            // 2 seats: wooden rowboat, 3 seats: sailboat
  if (boat.dataset.kind !== kind) {
    boat.dataset.kind = kind;
    if (kind === "sail") boat.textContent = "⛵";
    else boat.innerHTML = ROWBOAT;
  }
  const people = (side, m, c) => {
    const key = `${m},${c}`;
    const changed = side.dataset.key !== undefined && side.dataset.key !== key;
    side.dataset.key = key;
    const [rowM, rowC] = side.querySelector(".crowd").children;
    for (const [row, kind, count] of [[rowM, "M", m], [rowC, "C", c]]) {
      row.innerHTML = BUST[kind].repeat(count);
      if (changed) row.classList.remove("pop"), void row.offsetWidth, row.classList.add("pop");
    }
  };
  people(left, v.m, v.c);
  people(right, v.n - v.m, v.n - v.c);
  water.classList.toggle("right", !v.boat_left);
}

function workforce(box, v) {
  const filled = v.rows[0] ? v.rows[0].length : 0;
  const table = el("table", { class: "sched" });
  table.append(el("tr", {}, el("th", {}, ""), ...DAYS.map((d) => el("th", {}, d))));
  v.rows.forEach((row, i) => {
    const tr = el("tr", {}, el("th", {}, `W${i + 1}`));
    for (let d = 0; d < 7; d++) {
      const s = row[d];
      const cls = [s === "-" ? "off" : s || "", d === filled - 1 ? "last" : ""].join(" ");
      tr.append(el("td", { class: cls }, s || "·"));
    }
    table.append(tr);
  });
  box.replaceChildren(table);
}

init();
