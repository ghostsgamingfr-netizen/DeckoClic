// Polices des affichages OBS : sdFont(référence, clé de la page) → valeur CSS font-family. Voir app/polices.py.
const SD_FONTS = {
  sys: '"Segoe UI", system-ui, sans-serif',
  round: 'ui-rounded, "Nunito", "Quicksand", "Varela Round", "Segoe UI Variable Display", system-ui, sans-serif',
  cond: '"Bahnschrift", "Roboto Condensed", "Arial Narrow", system-ui, sans-serif',
  impact: 'Impact, Haettenschweiler, "Arial Black", sans-serif',
  mono: '"Cascadia Code", Consolas, "Courier New", monospace',
  serif: 'Georgia, "Times New Roman", serif',
  comic: '"Comic Sans MS", "Comic Neue", cursive',
};
const sdLoaded = {};
async function sdFont(v, key) {
  v = String(v || "");
  if (!v.startsWith("f:")) return SD_FONTS[v] || SD_FONTS.sys;
  const name = v.slice(2), family = "SD " + name;
  sdLoaded[name] = sdLoaded[name] || new FontFace(family, `url("/alertes/police/${encodeURIComponent(name)}?k=${encodeURIComponent(key)}")`).load()
    .then((f) => { document.fonts.add(f); return true; }, () => { delete sdLoaded[name]; return false; });  // police supprimée : police standard
  return (await sdLoaded[name]) ? `"${family}", ${SD_FONTS.sys}` : SD_FONTS.sys;
}
