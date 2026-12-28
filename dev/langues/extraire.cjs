/* Sort tous les textes français montrés par les pages (utilisé par dev/langues/langues.py ; node --expose-internals).
   Les gabarits `…${x}…` sont suivis branche par branche : « {} participant » et « {} participants » donnent deux textes.
   node --expose-internals extraire.cjs page.html [page2.html…] → JSON [texte…] ; {} = partie variable */
const acorn = require("internal/deps/acorn/acorn/dist/acorn"), fs = require("fs");
const HOLE = "\u0001", CAP = 48;
// Fonctions qui renvoient des balises (le texte s'arrête avant) ; esc() laisse passer son contenu ; les autres = partie variable
const TAGS = new Set("fld opt sec more cell gmChan msgVars gzCard grp gmPlace gvChats stuBtns stuOld fontSel alThumb notesHtml sceneList fontOpts lvChart lvCompare gzStep gtStep gcStep obsTuto slTuto actOptions actFields iconPicks det0 wait tb box rng md instHtml pyHtml hotkeyFields alertFields".split(" "));
const PASS = new Set(["esc", "String"]);
const SKIP_CALL = new Set("querySelector querySelectorAll $ api addEventListener removeEventListener add remove toggle contains get set getItem setItem removeItem closest matches getAttribute removeAttribute createElement split join startsWith endsWith padStart padEnd localeCompare toLocaleString toLocaleTimeString toLocaleDateString encodeURIComponent getContext insertAdjacentElement setProperty getPropertyValue createElementNS indexOf lastIndexOf fetch open dispatchEvent CustomEvent Event WebSocket URL C".split(" "));
const ATTR = new Set(["title", "placeholder", "aria-label", "alt", "label", "data-pn"]);
const out = new Map();
const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', nbsp: "\u00a0", "#39": "'", hellip: "…", rsquo: "’" };
const deco = (s) => s.replace(/&(#?\w+);/g, (m, e) => ENT[e] ?? (/^#\d+$/.test(e) ? String.fromCodePoint(+e.slice(1)) : m));
function emit(s, html = true) {
  if (html) s = deco(s);
  s = s.replace(/[ \t\r\n]+/g, " ").trim();
  const bare = s.split(HOLE).join("");
  if (!/\p{L}{2}/u.test(bare)) return;
  if (!/[\s\p{Lu}À-ÿ’'…!?]/u.test(bare.trim()) && !s.includes(HOLE)) { if (/^[\w:#.\-/[\]="@%()*+,;>~^$|\\]*$/.test(s)) return; }
  if (/^(https?:|\/api|data:|#[\w-]+$|\.[\w-]+$)/.test(s) || /^[\w-]+((?<! ):[^\p{L}]*[\w-]*|\s*[=>.#[][^\p{L}]*[\w-]*)+[;\]]?$/u.test(s) && !/[À-ÿ]/.test(s)) return;
  out.set(s, (out.get(s) || 0) + 1);
}
const T0 = { m: "t", b: "", a: "", q: "" };
const flush = (st, html) => { if (st.m === "t" || st.m === "v" && ATTR.has(st.a)) emit(st.b, html); };
const uniq = (L) => { const S = new Map(); for (const s of L) { const k = s.m + "|" + s.a + "|" + s.q + "|" + s.b; if (!S.has(k)) S.set(k, s); } return [...S.values()].slice(0, CAP); };
function feed(L, txt) {  // avance de `txt` dans du HTML, sans jamais interpréter : balise, attribut, texte
  return uniq(L.map((s0) => {
    let s = { ...s0 };
    for (let i = 0; i < txt.length; i++) {
      const c = txt[i];
      if (s.m === "t") { if (c === "<" && /[a-z!/]/i.test(txt[i + 1] || "a")) { flush(s, true); s = { m: "g", b: "", a: "", q: "" }; } else s.b += c; }
      else if (s.m === "g") {
        if (c === ">") { const st = /^(style|script)\b/i.test(s.b) ? "x" : "t"; s = { m: st, b: "", a: "", q: "" }; }
        else if ((c === '"' || c === "'") && /=$/.test(s.b)) { s = { m: "v", b: "", a: (/([\w-]+)=$/.exec(s.b) || ["", ""])[1], q: c }; }
        else s.b += c;
      } else if (s.m === "v") { if (c === s.q) { flush(s, true); s = { m: "g", b: " ", a: "", q: "" }; } else s.b += c; }
      else { s.b += c; if (/<\/(style|script)>$/i.test(s.b)) s = { ...T0 }; }
    }
    return s;
  }));
}
const hole = (L) => uniq(L.map((s) => (s.m === "t" || s.m === "v" ? { ...s, b: s.b.endsWith(HOLE) ? s.b : s.b + HOLE } : s)));
const edge = (L) => uniq(L.map((s) => { if (s.m !== "t") return s; flush(s, true); return { ...T0 }; }));
const seen = new Set();
const nameOf = (c) => (c.type === "Identifier" ? c.name : c.type === "MemberExpression" && !c.computed ? c.property.name : "");
function run(n, L) {  // suit une expression qui fabrique du texte
  if (!n) return hole(L);
  if (n.type === "Literal") { if (typeof n.value === "string") { seen.add(n); return feed(L, n.value); } return typeof n.value === "number" ? feed(L, String(n.value)) : hole(L); }
  if (n.type === "TemplateLiteral") { seen.add(n); n.quasis.forEach((q, i) => { L = feed(L, q.value.cooked ?? ""); if (i < n.expressions.length) L = run(n.expressions[i], L); }); return L; }
  if (n.type === "ConditionalExpression") return uniq([...run(n.consequent, L), ...run(n.alternate, L)]);
  if (n.type === "LogicalExpression") return n.operator === "&&" ? uniq([...run(n.right, L), ...L]) : uniq([...run(n.left, L), ...run(n.right, L)]);
  if (n.type === "BinaryExpression" && n.operator === "+" && hasText(n)) return run(n.right, run(n.left, L));
  if (n.type === "ParenthesizedExpression") return run(n.expression, L);
  if (n.type === "CallExpression") {
    const f = nameOf(n.callee);
    if (PASS.has(f) && n.arguments[0]) return run(n.arguments[0], L);
    if (TAGS.has(f)) return edge(L);
    if (f === "join") {  // liste.map((x) => `…`).join(sép)
      let o = n.callee.object;
      while (o && o.type === "CallExpression" && nameOf(o.callee) !== "map") o = o.callee.object;
      const cb = o && o.type === "CallExpression" && o.arguments[0];
      if (cb && /Function/.test(cb.type) && cb.body.type !== "BlockStatement") {
        const body = run(cb.body, [{ ...T0 }]);
        if (body.some((s) => s.b === "" || s.m !== "t") || L.some((s) => s.m !== "t")) return edge(L);  // des balises
      }
      return hole(L);
    }
  }
  return hole(L);
}
function root(n) { const html = n.type === "TemplateLiteral" || n.type === "BinaryExpression"; run(n, [{ ...T0 }]).forEach((s) => flush(s, html || true)); }
function walk(n, p, key) {
  if (!n || typeof n !== "object") return;
  if (Array.isArray(n)) return n.forEach((x) => walk(x, p, key));
  if (typeof n.type !== "string") return;
  if (p && p.type === "BinaryExpression" && /^(===|!==|==|!=|in)$/.test(p.operator)) { if (n.type === "Literal") return; }
  if (p && (p.type === "SwitchCase" && key === "test" || p.type === "Property" && key === "key" || p.type === "MemberExpression" && key === "property")) { if (n.type === "Literal") return; }
  if (p && p.type === "AssignmentExpression" && key === "right" && p.left.type === "MemberExpression" && (/^(className|id|type|cssText|href|src|name|rel|target|cursor|method|onclick)$/.test(nameOf(p.left)) && n.type !== "ArrowFunctionExpression" || p.left.object.type === "MemberExpression" && nameOf(p.left.object) === "style")) return;
  if (n.type === "CallExpression" || n.type === "NewExpression") {
    const f = nameOf(n.callee);
    walk(n.callee, n, "callee");
    if (f === "setAttribute") { if (n.arguments[0]?.type === "Literal" && ATTR.has(n.arguments[0].value)) walk(n.arguments[1], n, "arg"); return; }
    if (f === "el") { n.arguments.slice(2).forEach((a) => walk(a, n, "arg")); return; }
    if (f === "opt") { n.arguments.slice(1).forEach((a) => walk(a, n, "arg")); if (n.arguments[0]?.type !== "Literal") walk(n.arguments[0], n, "arg"); return; }
    n.arguments.forEach((a) => { if (!(SKIP_CALL.has(f) && a.type !== "ArrowFunctionExpression" && a.type !== "FunctionExpression")) walk(a, n, "arg"); });
    return;
  }
  if (!seen.has(n) && (n.type === "TemplateLiteral" || n.type === "Literal" && typeof n.value === "string" || n.type === "BinaryExpression" && n.operator === "+" && hasText(n))) { root(n); for (let b = n; b.type === "BinaryExpression"; b = b.left) { seen.add(b); if (b.right.type === "BinaryExpression") seen.add(b.right); } }
  for (const k of Object.keys(n)) if (k !== "type" && k !== "start" && k !== "end" && n[k] && typeof n[k] === "object" && !(n[k] instanceof RegExp)) walk(n[k], n, k);
}
const hasText = (n) => n.type === "TemplateLiteral" || n.type === "Literal" && typeof n.value === "string" || n.type === "BinaryExpression" && n.operator === "+" && (hasText(n.left) || hasText(n.right)) || n.type === "ConditionalExpression" && (hasText(n.consequent) || hasText(n.alternate));
const res = {};
for (const file of process.argv.slice(2)) {
  out.clear();
  const h = file.endsWith(".js") ? `<script>${fs.readFileSync(file, "utf8")}</script>` : fs.readFileSync(file, "utf8");
  const page = h.replace(/<!--[\s\S]*?-->/g, "").replace(/<script\b[^>]*>([\s\S]*?)<\/script>/g, (m, js) => {
    if (js.trim()) walk(acorn.parse(js, { ecmaVersion: "latest" }), null, "");
    return "";
  });
  const js = new Map(out);
  out.clear();
  feed([{ ...T0 }], page).forEach((s) => flush(s, true));
  res[file] = [...new Set([...out.keys(), ...js.keys()])].map((s) => { let i = 0; return s.split(HOLE).reduce((a, b) => a + "{" + i++ + "}" + b); });
}
process.stdout.write(JSON.stringify(res));
