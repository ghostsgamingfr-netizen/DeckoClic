/* Langue de l'interface. Le code est écrit en français ; le serveur ajoute devant ce fichier « window.LGD = {…} » (app/langue.py) :
   ui = langue de l'interface, view = langue de ce que voient les viewers, d = dictionnaires (app/langues/<langue>.json), w = mots de commande.
   En français, rien ne tourne. Sinon, tout ce qui s'affiche est traduit au passage (textes et bulles d'aide), SAUF :
     – ce que la personne a écrit elle-même (LG.mine : noms de boutons, de pages, de scènes, de sources…) ;
     – les zones translate="no" (chat, boutons) et les champs de saisie.
   Un texte sans traduction reste en français. Découpage des textes : le MÊME que cut() dans dev/langues/langues.py.
   LG.t(texte) = traduit pour l'interface · LG.v(objet) = modèles prêts à l'emploi dans la langue des viewers · LG.loc = format des nombres et des dates */
(() => {
  const C = window.LGD || { ui: "fr", view: "fr", d: {}, w: {}, auto: false };
  const LOC = { fr: "fr-FR", en: "en-GB", it: "it-IT", es: "es-ES" }, ATTR = ["title", "placeholder", "aria-label", "alt", "label", "data-pn"];
  const HEAD = /^[^\p{L}\p{N}_{«(@!#+/…"'-]+/u, TAIL = /(\s*[✓→←✕↗›▾]+|\s*:)+$/, LET = /\p{L}{2}/u, NUM = "[\\d\\s.,:/+−-]+";
  const SKIP = 'script,style,textarea,[translate="no"],[contenteditable="true"]';
  const MINE = new Set(), miss = new Set();
  const up = (s) => s[0].toUpperCase() + s.slice(1), low = (s) => s[0].toLowerCase() + s.slice(1);
  const core = (s) => s.trim().replace(HEAD, "").replace(TAIL, "").trim();

  function engine(D) {
    const exact = new Map(), weak = new Map(), pats = [], cache = new Map();
    const pat = (k, v) => {
      const bits = k.split(/\{\d+\}/), n = bits.join("").replace(/[^\p{L}]/gu, "").length;
      if (!n) return;
      const any = n < 4 ? NUM : "[^]+?", rx = bits.map((b, i) => (i || !/^[a-zà-ÿ]/i.test(b) ? b.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") : `[${b[0].toLowerCase()}${b[0].toUpperCase()}]` + b.slice(1).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))).join(`(${any})`);
      pats.push({ n, key: bits.reduce((a, b) => (b.length > a.length ? b : a), "").slice(1), rx: new RegExp(`^${rx}$`, "u"), v });
    };
    for (const [k, v] of Object.entries(D)) {
      if (!/\{\d+\}/.test(k)) { exact.set(k, v); continue; }
      pat(k, v);
      const order = (s) => (s.match(/\{\d+\}/g) || []).join("");
      if (order(k) !== order(v)) continue;
      // Partie variable au bord = souvent une balise à part : le texte arrive alors sans elle
      const cut = (s, a) => (a ? s.replace(/^\{\d+\}\s*/, "") : s.replace(/\s*\{\d+\}$/, "")), re = (s) => { let i = 0; return s.replace(/\{\d+\}/g, () => `{${i++}}`); };
      for (const a of [true, false]) { const x = re(core(cut(k, a))), y = re(core(cut(v, a))); if (x !== k && y !== v && /\{\d+\}/.test(x)) pat(x, y); }
      const A = k.split(/\{\d+\}/), B = v.split(/\{\d+\}/);
      A.forEach((a, i) => { const x = core(a), y = core(B[i]); if (LET.test(x) && y && !weak.has(x)) weak.set(x, y); });
    }
    pats.sort((a, b) => b.n - a.n);
    const strict = (s, k) => exact.get(`${s}§${k}`) ?? exact.get(s) ?? null;  // « Enregistrer§label » : le nom d'un bouton, pas le verbe
    function look(s, deep) {
      let r = strict(s); if (r != null) return r;
      r = exact.get(low(s)); if (r != null) return up(r);
      r = exact.get(up(s)); if (r != null) return low(r);
      for (const p of pats) {
        const m = s.includes(p.key) && p.rx.exec(s);
        if (m) return p.v.replace(/\{(\d+)\}/g, (_, i) => (deep > 2 || MINE.has(m[+i + 1].trim()) ? m[+i + 1] : text(m[+i + 1], deep + 1)));
      }
      r = weak.get(s) ?? (weak.has(low(s)) ? up(weak.get(low(s))) : null); if (r != null) return r;
      const ph = s.split(/(?<=[.!?…])\s+/);
      if (ph.length > 1 && deep < 3) { const t = ph.map((x) => piece(x, 3)); if (t.some((x, i) => x !== ph[i])) return t.join(" "); }
      return null;
    }
    function piece(p, deep) {
      const c = core(p).replace(/\s+/g, " ");
      if (!LET.test(c.replace(/\{[^{}]*\}/g, "")) || MINE.has(c) || MINE.has(p.trim())) return p;
      let r = cache.get(c);
      if (r === undefined) { r = look(c, deep); if (cache.size > 6000) cache.clear(); cache.set(c, r); if (r == null && !deep) miss.add(c); }
      if (r == null) return p;
      const m = /^(\s*)([^]*?)(\s*)$/.exec(p), b = m[2], h = (HEAD.exec(b) || [""])[0], t = (TAIL.exec(b.slice(h.length)) || [""])[0];
      // Pas d'espace avant « : » ; et « l'<b>adresse » → « the <b>address » : l'espace que le français n'a pas
      return (/^:/.test(h) ? "" : m[1]) + h.replace(/^\s*:/, ":") + r + t.replace(/\s+:/g, ":") + (m[3] || (/['’]$/.test(b) && !/['’]$/.test(r) ? " " : ""));
    }
    const text = (s, deep = 0) => s.split(" · ").map((p) => piece(p, deep)).join(" · ");
    const model = (s, k) => s.split("\n").map((l) => l.split(" · ").map((p) => { const c = core(p), r = c && strict(c, k); return r == null || r === "" ? p : p.replace(c, () => r).replace(/\s+:$/, ":"); }).join(" · ")).join("\n");
    return { text, model, clear: () => cache.clear() };
  }

  const eng = {}, get = (l) => (l === "fr" || !C.d[l] ? null : (eng[l] ??= engine(C.d[l])));
  const T = (s) => { const e = get(C.ui); return e && typeof s === "string" ? e.text(s) : s; };
  // Modèles prêts à l'emploi : seulement des textes connus, jamais les identifiants (kind: "duree"…)
  const ID = /^[a-z_]+$/, W = (C.w || {})[C.view] || {};
  const deep = (e, x, k) => (typeof x === "string" ? (k === "cmd" || k === "word" ? W[x] || x : ID.test(x) && !/^(t|label|name|text)$/.test(k) ? x : e.model(x, k))
    : Array.isArray(x) ? x.map((y) => deep(e, y, k)) : x && Object.getPrototypeOf(x) === Object.prototype ? Object.fromEntries(Object.entries(x).map(([a, b]) => [a, deep(e, b, a)])) : x);
  const KEYS = new Set("name label lot who channel source scene login file game user w pseudo title".split(" ")), LISTS = new Set("scenes sources audio names files".split(" "));
  function mine(x, k = "") {  // retient ce que la personne a écrit ou nommé, pour ne jamais le traduire
    if (C.ui === "fr") return;
    const n = MINE.size;
    (function go(v, key) {
      if (typeof v === "string") { if (KEYS.has(key) && v.length < 200 && v.trim()) MINE.add(v.trim()); }
      else if (Array.isArray(v)) v.forEach((y) => (typeof y === "string" ? LISTS.has(key) && MINE.add(y.trim()) : go(y, key)));
      else if (v && typeof v === "object") Object.entries(v).forEach(([a, b]) => { if (LISTS.has(a) && b && typeof b === "object" && !Array.isArray(b)) Object.keys(b).forEach((s) => MINE.add(s.trim())); go(b, a); });
    })(x, k);
    if (MINE.size !== n) get(C.ui).clear();
  }
  window.LG = { ui: C.ui, view: C.view, loc: LOC[C.ui] || "fr-FR", t: T, mine, miss, langs: C.langs || {},
    v: (o) => { const e = get(C.view); return e ? deep(e, o, "") : o; },
    word: (s) => W[s] || s };

  if (C.ui === "fr" || !C.auto || !get(C.ui)) return;
  document.documentElement.lang = C.ui;
  document.documentElement.style.setProperty("--tx-on", JSON.stringify(T("ACTIF")));
  ["confirm", "alert", "prompt"].forEach((f) => { const old = window[f].bind(window); window[f] = (m, ...a) => old(T(String(m ?? "")), ...a); });
  const done = new WeakMap();  // nœud → ce qu'on y a écrit : sinon on se traduirait soi-même en boucle
  const words = (n) => {
    const s = n.nodeValue;
    if (!s || done.get(n) === s || !LET.test(s) && !/^\s+:/.test(s) || n.parentElement?.closest(SKIP)) return;
    const r = T(s).replace(/^\s+:/, ":");
    if (r !== s) { done.set(n, r); n.nodeValue = r; }
  };
  const attrs = (e, only) => {
    for (const a of only ? [only] : ATTR) {
      const s = e.getAttribute(a), d = done.get(e);
      if (!s || d?.[a] === s || !LET.test(s) || e.closest('[translate="no"]')) continue;
      const r = T(s);
      if (r !== s) { done.set(e, { ...d, [a]: r }); e.setAttribute(a, r); }
    }
  };
  const tree = (n) => {
    if (n.nodeType === 3) return words(n);
    if (n.nodeType !== 1) return;
    attrs(n);
    n.querySelectorAll(ATTR.map((a) => `[${a}]`).join(",")).forEach((e) => attrs(e));
    const w = document.createTreeWalker(n, 4); while (w.nextNode()) words(w.currentNode);
  };
  tree(document.documentElement);
  new MutationObserver((L) => { for (const m of L) { if (m.type === "childList") m.addedNodes.forEach(tree); else if (m.type === "characterData") words(m.target); else attrs(m.target, m.attributeName); } })
    .observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTR });
})();
