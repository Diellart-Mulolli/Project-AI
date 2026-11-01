// Tiny TeX -> MathML converter for the formulas of the UI. Browsers draw MathML natively, so
// the formulas need no external library and work offline. Supported: letters, numbers,
// operators, {groups}, _sub, ^sup, \frac{a}{b}, \text{..}, \mathrm{..}, \sum, \max, \min,
// spacing (\, \; \quad) and the symbols listed below.

const TEX_SYMBOLS = {
  "\\le": "≤", "\\ge": "≥", "\\ne": "≠", "\\cdot": "·", "\\times": "×", "\\in": "∈", "\\notin": "∉",
  "\\lor": "∨", "\\land": "∧", "\\neg": "¬", "\\oplus": "⊕", "\\Leftrightarrow": "⇔", "\\Rightarrow": "⇒",
  "\\to": "→", "\\infty": "∞", "\\pi": "π", "\\lfloor": "⌊", "\\rfloor": "⌋", "\\{": "{", "\\}": "}",
  "\\#": "#", "\\mid": "|", "\\ldots": "…", "\\dots": "…", "\\sum": "∑", "\\prod": "∏", "\\forall": "∀",
  "\\exists": "∃", "\\subseteq": "⊆", "\\cup": "∪", "\\cap": "∩", "\\approx": "≈",
};
const TEX_SPACES = { "\\quad": "1em", "\\qquad": "2em", "\\;": "0.28em", "\\,": "0.17em", "\\ ": "0.25em" };
// Brackets and bars keep their normal size and sit right next to what they enclose. As stretchy
// MathML fences they would grow to the tallest thing on the line (e.g. min with a limit under it).
const TEX_FENCES = new Set(["(", ")", "[", "]", "|", "\\{", "\\}", "\\lfloor", "\\rfloor"]);
// Symbols that are variables or values, not operators: no operator spacing around them.
const TEX_IDENTIFIERS = new Set(["\\pi", "\\infty"]);
const fence = (c) => `<mo stretchy="false" lspace="0" rspace="0">${c}</mo>`;

function texToMathML(tex, display = true) {
  let i = 0;
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const skip = () => { while (tex[i] === " ") i++; };

  const command = () => {                       // at a backslash
    let j = i + 1;
    if (/[a-zA-Z]/.test(tex[j])) while (j < tex.length && /[a-zA-Z]/.test(tex[j])) j++;
    else j++;
    const name = tex.slice(i, j);
    i = j;
    return name;
  };

  const rawGroup = () => {                      // text of {...} without parsing it
    skip();
    if (tex[i] !== "{") return "";
    let depth = 0, j = i;
    for (; j < tex.length; j++) {
      if (tex[j] === "{") depth++;
      else if (tex[j] === "}" && --depth === 0) break;
    }
    const text = tex.slice(i + 1, j);
    i = j + 1;
    return text;
  };

  function atom() {
    skip();
    const c = tex[i];
    if (c === undefined) return null;
    if (c === "{") {
      i++;
      const inner = sequence("}");
      i++;
      return { xml: `<mrow>${inner}</mrow>` };
    }
    if (c === "\\") {
      const name = command();
      if (name in TEX_SPACES) return { xml: `<mspace width="${TEX_SPACES[name]}"/>` };
      if (name === "\\frac") { const a = atom(), b = atom(); return { xml: `<mfrac>${a.xml}${b.xml}</mfrac>` }; }
      if (name === "\\text") return { xml: `<mtext>${esc(rawGroup())}</mtext>` };
      if (name === "\\mathrm") return { xml: `<mi mathvariant="normal">${esc(rawGroup())}</mi>` };
      if (name === "\\max" || name === "\\min") return { xml: `<mi mathvariant="normal">${name.slice(1)}</mi>`, big: true };
      if (name === "\\sum" || name === "\\prod") return { xml: `<mo largeop="true" movablelimits="false">${TEX_SYMBOLS[name]}</mo>`, big: true };
      if (TEX_FENCES.has(name)) return { xml: fence(TEX_SYMBOLS[name]) };
      if (TEX_IDENTIFIERS.has(name)) return { xml: `<mi>${TEX_SYMBOLS[name]}</mi>` };
      if (name in TEX_SYMBOLS) return { xml: `<mo>${esc(TEX_SYMBOLS[name])}</mo>` };
      return { xml: `<mi>${esc(name.slice(1))}</mi>` };
    }
    i++;
    if (/[a-zA-Z]/.test(c)) return { xml: `<mi>${c}</mi>` };
    if (/[0-9]/.test(c)) {
      let j = i;
      while (j < tex.length && /[0-9.]/.test(tex[j])) j++;
      const number = c + tex.slice(i, j);
      i = j;
      return { xml: `<mn>${number}</mn>` };
    }
    if (c === "-") return { xml: "<mo>−</mo>" };
    if (TEX_FENCES.has(c)) return { xml: fence(esc(c)) };
    return { xml: `<mo>${esc(c)}</mo>` };
  }

  function sequence(end) {
    let out = "";
    for (;;) {
      skip();
      if (i >= tex.length || tex[i] === end) return out;
      const base = atom();
      if (!base) return out;
      let sub = null, sup = null;
      for (;;) {
        skip();
        if (tex[i] === "_" && !sub) { i++; sub = atom(); }
        else if (tex[i] === "^" && !sup) { i++; sup = atom(); }
        else break;
      }
      const stack = base.big && display;            // limits under/over the sign only in display style
      if (sub && sup) out += stack ? `<munderover>${base.xml}${sub.xml}${sup.xml}</munderover>`
                                   : `<msubsup>${base.xml}${sub.xml}${sup.xml}</msubsup>`;
      else if (sub) out += stack ? `<munder>${base.xml}${sub.xml}</munder>` : `<msub>${base.xml}${sub.xml}</msub>`;
      else if (sup) out += stack ? `<mover>${base.xml}${sup.xml}</mover>` : `<msup>${base.xml}${sup.xml}</msup>`;
      else out += base.xml;
    }
  }

  return `<math display="${display ? "block" : "inline"}"><mrow>${sequence()}</mrow></math>`;
}

// Element holding a formula ("\\" starts a new line); the font shrinks until it fits its box.
// compact: limits beside the sum sign (text style), for boxes with several lines.
function formula(tex, compact = false) {
  const box = document.createElement("div");
  box.className = `formula-box${compact ? " compact" : ""}`;
  box.innerHTML = tex.split("\\\\").map((line) => texToMathML(line.trim(), !compact)).join("");
  box.title = tex;
  return box;
}

// A centred formula that is too wide spills out on both sides, which scrollWidth does not report:
// every piece of every line must lie inside the box's content area (0.5 px for rounding).
function tooWide(box) {
  const cs = getComputedStyle(box);
  const r = box.getBoundingClientRect();
  const scale = r.width / box.offsetWidth || 1;                         // a card may be mid-animation
  const left = r.left + (box.clientLeft + parseFloat(cs.paddingLeft)) * scale - 0.5;
  const right = r.left + (box.clientLeft + box.clientWidth - parseFloat(cs.paddingRight)) * scale + 0.5;
  for (const line of box.querySelectorAll("math > mrow")) {
    for (const piece of line.children) {
      const p = piece.getBoundingClientRect();
      if (p.width && (p.left < left || p.right > right)) return true;
    }
  }
  return false;
}

function fitFormulas(root, start = 15) {
  for (const box of root.querySelectorAll(".formula-box")) {
    let size = start;
    box.style.fontSize = `${size}px`;
    while (size > 9 && tooWide(box)) box.style.fontSize = `${--size}px`;
  }
}
