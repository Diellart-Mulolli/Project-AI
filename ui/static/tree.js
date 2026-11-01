// Graphical search tree: draws, as SVG, the part of the tree explored up to the current step.
//   filled circle  = visited (expanded) node       hollow circle = in the frontier (number = order)
//   green = goal   red = dead end   amber = cut off by the IDDFS depth limit   ✕n = children pruned
// Big trees are trimmed around the current node; "+N" stubs stand for hidden children.

const SVG_NS = "http://www.w3.org/2000/svg";
const X_GAP = 50, Y_GAP = 58, R = 8;

function svgEl(tag, attrs = {}, text) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== undefined) node.textContent = text;
  return node;
}

class TreeView {
  constructor(svg, { maxNodes = 160, depthWindow = 12, onFollowChange = () => {}, label = (a) => a } = {}) {
    this.svg = svg;
    this.labelOf = label;                          // short text under a node (the full action is in its tooltip)
    this.maxNodes = maxNodes;
    this.depthWindow = depthWindow;
    this.onFollowChange = onFollowChange;
    this.follow = true;
    this.cam = { x: 0, y: 0, s: 0.8 };
    this.seen = new Set();
    this.context = "";
    this.layer = svgEl("g", { class: "cam" });
    svg.append(this.layer);
    this.bindPanZoom();
  }

  // ------------------------------------------------------------ building the visible tree
  build(steps, i) {
    const step = steps[i];
    let list = steps.slice(0, i + 1);
    if (step.limit !== undefined) list = list.filter((s) => s.limit === step.limit);   // IDDFS: this iteration
    const nodes = new Map();
    for (const s of list) {
      nodes.set(s.id, { id: s.id, parent: s.parent, action: s.action, depth: s.depth, status: s.status,
                        kids: (s.children || []).map((c) => c[0]), pruned: s.pruned, repeated: s.repeated });
    }
    if (!nodes.has(step.parent) && step.parent !== null && step.path) return this.pathOnly(step);
    for (const s of list) {                            // children not visited yet = frontier
      for (const [id, action] of s.children || []) {
        if (!nodes.has(id)) nodes.set(id, { id, parent: s.id, action, depth: s.depth + 1, status: "frontier", kids: [] });
      }
    }
    const order = new Map(step.next.map((n, k) => [n.id, k + 1]));
    const current = step.id;
    const top = Math.max(0, step.depth - this.depthWindow);

    const keep = new Set();
    const addChain = (id) => {
      const chain = [];
      for (let n = nodes.get(id); n && !keep.has(n.id) && n.depth >= top; n = nodes.get(n.parent)) chain.push(n.id);
      if (keep.size + chain.length > this.maxNodes) return false;
      chain.forEach((x) => keep.add(x));
      return true;
    };
    addChain(current);
    for (const k of nodes.get(current).kids) addChain(k);
    for (let n = nodes.get(current); n; n = nodes.get(n.parent)) {         // siblings along the path
      if (n.depth < top) break;
      const p = nodes.get(n.parent);
      if (p) p.kids.forEach((k) => addChain(k));
    }
    const ids = [...nodes.keys()].sort((a, b) => b - a);                    // most recent first
    for (const id of ids) {
      if (keep.size >= this.maxNodes) break;
      addChain(id);
    }

    const roots = [...keep].filter((id) => !keep.has(nodes.get(id).parent));
    const pathSet = new Set();
    for (let n = nodes.get(current); n; n = nodes.get(n.parent)) pathSet.add(n.id);
    return { nodes, keep, roots, order, current, top, pathSet };
  }

  pathOnly(step) {                                     // goal recorded after the step limit
    const nodes = new Map();
    const keep = new Set();
    const shown = step.path.slice(-this.depthWindow);
    const top = step.depth - shown.length;
    let parent = null;
    shown.forEach((action, k) => {
      const id = `p${k}`;
      nodes.set(id, { id, parent, action, depth: top + k + 1, status: k === shown.length - 1 ? "goal" : "expanded", kids: [] });
      if (parent) nodes.get(parent).kids.push(id);
      keep.add(id);
      parent = id;
    });
    const first = nodes.get("p0");
    const root = { id: "proot", parent: null, action: null, depth: top, status: "expanded", kids: ["p0"] };
    nodes.set("proot", root);
    first.parent = "proot";
    keep.add("proot");
    const pathSet = new Set(keep);
    return { nodes, keep, roots: ["proot"], order: new Map(), current: parent, top, pathSet, pathOnly: true };
  }

  // ------------------------------------------------------------ layout + drawing
  render(steps, i, context, opts = {}) {
    if (!steps || !steps.length) { this.layer.replaceChildren(); return; }
    const t = this.build(steps, i);
    this.svg.classList.toggle("solved", t.nodes.get(t.current)?.status === "goal");   // path to the goal = solution
    const fresh = context !== this.context || i < this.lastI;
    if (context !== this.context) { this.context = context; this.follow = true; this.onFollowChange(true); }
    this.lastI = i;

    // tidy layout: leaves get consecutive x, a parent sits over the middle of its children
    let nextX = 0;
    const pos = new Map();
    const stubs = [];
    const place = (id) => {
      const n = t.nodes.get(id);
      const kids = n.kids.filter((k) => t.keep.has(k));
      const hidden = n.kids.length - kids.length;
      const xs = kids.map((k) => place(k));
      if (hidden > 0) { stubs.push({ parent: id, n: hidden, x: nextX, y: n.depth - t.top + 1 }); xs.push(nextX++); }
      const x = xs.length ? (xs[0] + xs[xs.length - 1]) / 2 : nextX++;
      pos.set(id, { x, y: n.depth - t.top + (t.top > 0 ? 1 : 0) });
      return x;
    };
    t.roots.forEach((r) => place(r));
    if (t.top > 0) stubs.forEach((s) => (s.y += 1));

    const g = svgEl("g");
    const edges = svgEl("g", { class: "edges" });
    const marks = svgEl("g");
    g.append(edges, marks);
    const P = (p) => [p.x * X_GAP, p.y * Y_GAP];

    if (t.top > 0 || t.pathOnly) {                     // levels above the window
      const r = pos.get(t.roots[0]);
      const [x, y] = P(r);
      const label = t.pathOnly ? `⋮ ${t.top} levels · steps after the recorded ones` : `⋮ ${t.top} levels above`;
      marks.append(svgEl("text", { x, y: y - Y_GAP + 18, class: "t-more", "text-anchor": "middle" }, label));
      edges.append(svgEl("line", { x1: x, y1: y - Y_GAP + 24, x2: x, y2: y - R, class: "edge dashed" }));
    }
    for (const id of t.keep) {
      const n = t.nodes.get(id);
      if (!t.keep.has(n.parent)) continue;
      const [x1, y1] = P(pos.get(n.parent));
      const [x2, y2] = P(pos.get(id));
      const my = (y1 + y2) / 2;
      edges.append(svgEl("path", { d: `M${x1},${y1 + R}C${x1},${my} ${x2},${my} ${x2},${y2 - R}`,
                                   class: `edge${t.pathSet.has(id) ? " hot" : ""}${n.status === "frontier" ? " dashed" : ""}` }));
    }
    for (const s of stubs) {
      const [px, py] = P(pos.get(s.parent));
      const x = s.x * X_GAP, y = s.y * Y_GAP;
      const my = (py + y) / 2;
      edges.append(svgEl("path", { d: `M${px},${py + R}C${px},${my} ${x},${my} ${x},${y - 9}`, class: "edge dashed" }));
      marks.append(svgEl("rect", { x: x - 15, y: y - 9, width: 30, height: 18, rx: 9, class: "t-stub" }));
      marks.append(svgEl("text", { x, y: y + 4, class: "t-stub-text", "text-anchor": "middle" }, `+${s.n}`));
    }
    const nowSeen = new Set();
    for (const id of t.keep) {
      const n = t.nodes.get(id);
      const [x, y] = P(pos.get(id));
      const isCur = id === t.current;
      const cls = ["tn", n.status === "dead end" ? "dead" : n.status, isCur ? "current" : "",
                   !fresh && !this.seen.has(id) ? "new" : ""].join(" ");
      const node = svgEl("g", { class: cls, transform: `translate(${x},${y})` });
      node.append(svgEl("circle", { r: isCur ? R + 3 : R }));
      const o = t.order.get(id);
      if (n.status === "frontier" && o) node.append(svgEl("text", { y: 3.5, class: "t-order", "text-anchor": "middle" }, `${o}`));
      if (n.status === "goal") node.append(svgEl("text", { y: 3.5, class: "t-goal", "text-anchor": "middle" }, "✓"));
      const label = n.action === null ? "root" : String(n.action);
      const shortLabel = n.action === null ? "root" : String(this.labelOf(n.action));
      node.append(svgEl("text", { y: R + 13, class: "t-label", "text-anchor": "middle" },
                        shortLabel.length > 8 ? shortLabel.slice(0, 7) + "…" : shortLabel));
      if (n.pruned) node.append(svgEl("text", { x: R + 3, y: -R + 1, class: "t-pruned" }, `✕${n.pruned}`));
      node.append(svgEl("title", {}, `node #${typeof id === "number" ? id : "—"} · depth ${n.depth}\n` +
        `action: ${label}\nstatus: ${n.status}${o ? ` (frontier position ${o})` : ""}` +
        `${n.pruned ? `\n${n.pruned} children pruned by constraints` : ""}${n.repeated ? `\n${n.repeated} repeated states skipped` : ""}`));
      marks.append(node);
      nowSeen.add(id);
    }
    this.seen = nowSeen;
    this.layer.replaceChildren(g);
    this.bounds = { w: Math.max(1, nextX) * X_GAP, h: (Math.max(...[...pos.values()].map((p) => p.y)) + 1) * Y_GAP };
    this.curPos = pos.get(t.current) ? P(pos.get(t.current)) : [0, 0];
    if (opts.fit) this.fit();
    else if (this.follow) this.center();
    else this.apply();
  }

  // ------------------------------------------------------------ camera
  size() { const r = this.svg.getBoundingClientRect(); return [r.width || 1, r.height || 1]; }
  apply() { this.layer.style.transform = `translate(${this.cam.x}px, ${this.cam.y}px) scale(${this.cam.s})`; }

  center() {
    const [w, h] = this.size();
    const s = Math.min(1.1, Math.max(0.5, this.cam.s));
    this.cam = { s, x: w / 2 - this.curPos[0] * s, y: h * 0.62 - this.curPos[1] * s };   // ancestors above, children below
    this.apply();
  }

  fit() {
    const [w, h] = this.size();
    const s = Math.min(1.3, (w - 30) / (this.bounds.w + X_GAP), (h - 30) / (this.bounds.h + Y_GAP));
    this.cam = { s, x: (w - (this.bounds.w - X_GAP) * s) / 2, y: 24 + (Y_GAP / 2) * s };
    this.apply();
  }

  setFollow(on) {
    this.follow = on;
    this.onFollowChange(on);
    if (on) this.center();
  }

  bindPanZoom() {
    let drag = null;
    this.svg.addEventListener("pointerdown", (e) => {
      drag = { x: e.clientX, y: e.clientY, cx: this.cam.x, cy: this.cam.y };
      this.svg.setPointerCapture(e.pointerId);
      this.svg.classList.add("dragging");
    });
    this.svg.addEventListener("pointermove", (e) => {
      if (!drag) return;
      if (this.follow && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) > 3) this.setFollow(false);
      this.cam.x = drag.cx + e.clientX - drag.x;
      this.cam.y = drag.cy + e.clientY - drag.y;
      this.apply();
    });
    const end = () => { drag = null; this.svg.classList.remove("dragging"); };
    this.svg.addEventListener("pointerup", end);
    this.svg.addEventListener("pointercancel", end);
    this.svg.addEventListener("wheel", (e) => {
      e.preventDefault();
      if (this.follow) this.setFollow(false);
      const r = this.svg.getBoundingClientRect();
      const mx = e.clientX - r.left, my = e.clientY - r.top;
      const s = Math.min(3, Math.max(0.15, this.cam.s * Math.exp(-e.deltaY * 0.0015)));
      this.cam.x = mx - ((mx - this.cam.x) * s) / this.cam.s;
      this.cam.y = my - ((my - this.cam.y) * s) / this.cam.s;
      this.cam.s = s;
      this.apply();
    }, { passive: false });
  }
}
