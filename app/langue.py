"""
Langues du programme. Le code est écrit en français ; app/langues/<langue>.json = {texte français: traduction}. Texte absent = affiché en français.

config.json `langue` (interface : page, icône de Windows, erreurs) et `langue_viewers` (affichages d'OBS et messages envoyés dans le chat ;
absent = comme l'interface). Sans rien : français, donc rien ne change pour les anciennes installations.
La page se traduit elle-même (app/web/langue.js, servi par /langue.js avec le dictionnaire) : ici, seulement ce qui n'y passe pas
(icône, notifications, messages du chat, Discord). Outil pour les textes qui manquent : dev/langues/langues.py.
"""
import json
import locale
import os
import re

LANGS = {"fr": "Français", "en": "English", "it": "Italiano", "es": "Español"}
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "langues")
WORDS = {"en": {"participer": "join", "fidelite": "loyalty", "mort": "death", "victoire": "win", "defaite": "loss", "roue": "wheel", "cadeau": "gift", "tombola": "raffle", "jeveux": "iwant",
                "planning": "schedule", "reseaux": "socials", "sursaut": "jumpscare",
                "musique": "song", "file": "queue", "annuler": "cancel", "suivant": "next"},
         "it": {"participer": "partecipo", "fidelite": "fedelta", "mort": "morte", "victoire": "vittoria", "defaite": "sconfitta", "roue": "ruota", "cadeau": "regalo", "tombola": "lotteria", "jeveux": "iovoglio",
                "planning": "orari", "reseaux": "social", "sursaut": "spavento",
                "musique": "canzone", "file": "coda", "annuler": "annulla", "suivant": "prossima"},
         "es": {"participer": "participo", "fidelite": "fidelidad", "mort": "muerte", "victoire": "victoria", "defaite": "derrota", "roue": "ruleta", "cadeau": "regalo", "tombola": "rifa", "jeveux": "yoquiero",
                "planning": "horario", "reseaux": "redes", "sursaut": "susto",
                "musique": "cancion", "file": "cola", "annuler": "cancelar", "suivant": "siguiente"}}  # mots de commande proposés
DAYS = {"en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
        "it": ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"),
        "es": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")}
HEAD = re.compile(r"^[^\w{«(@!#+/…\"'-]+")
TAIL = re.compile(r"(\s*[✓→←✕↗›▾]+|\s*:)+$")
_cfg = lambda: {"langue": system()}  # noqa: E731  config() → config.json, donné par server.py (avant : langue de Windows)
_dicts = {}


def setup(config):
    global _cfg
    _cfg = config


def ui():
    v = _cfg().get("langue")
    return v if v in LANGS else "fr"


def viewers():
    v = _cfg().get("langue_viewers")
    return v if v in LANGS else ui()


def system():
    """Langue de Windows (ou du système), pour la toute première utilisation ; STREAMDECK_LANGUE pour les tests."""
    v = os.environ.get("STREAMDECK_LANGUE")
    if v in LANGS:
        return v
    try:
        if os.name == "nt":
            import ctypes
            return {0x0C: "fr", 0x10: "it", 0x0A: "es"}.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")
        v = (locale.getdefaultlocale()[0] or "fr")[:2]
        return v if v in LANGS else "en"
    except Exception:  # noqa: BLE001
        return "fr"


def _load(lang):
    if lang not in _dicts:
        try:
            with open(os.path.join(FOLDER, lang + ".json"), encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        pats = []
        for k, v in d.items():
            if re.search(r"\{\d+\}", k):
                bits = re.split(r"\{\d+\}", k)
                n = len(re.sub(r"[\W\d_]", "", "".join(bits)))
                if n:
                    pats.append((n, re.compile("^" + ("([\\d\\s.,:/+−-]+)" if n < 4 else "(.+?)").join(re.escape(b) for b in bits) + "$", re.S), v))
        _dicts[lang] = (d, sorted(pats, key=lambda p: -p[0]))
    return _dicts[lang]


def _look(s, lang, deep):
    d, pats = _load(lang)
    for a, fix in ((s, str), (s[:1].lower() + s[1:], lambda x: x[:1].upper() + x[1:])):
        if a in d:
            return fix(d[a])
        for _, rx, v in pats:
            m = rx.match(a)
            if m:
                return fix(re.sub(r"\{(\d+)\}", lambda h, m=m: t(m.group(int(h.group(1)) + 1), lang, deep + 1) if deep < 3 else m.group(int(h.group(1)) + 1), v))
    parts = re.split(r"(?<=[.!?…])\s+", s)
    if len(parts) > 1 and deep < 3:
        return " ".join(t(p, lang, 3) for p in parts)
    return None


def _piece(p, lang, deep):
    b = p.strip()
    head = HEAD.match(b)
    head = head.group(0) if head else ""
    tail = TAIL.search(b[len(head):])
    tail = tail.group(0) if tail else ""
    core = b[len(head):len(b) - len(tail) if tail else None].strip()
    if not re.search(r"[^\W\d_]{2}", re.sub(r"\{[^{}]*\}", "", core)):
        return p
    r = _look(re.sub(r"\s+", " ", core), lang, deep)
    return p if r is None else p[:len(p) - len(p.lstrip())] + head + r + re.sub(r"\s+:", ":", tail) + p[len(p.rstrip()):]


def t(s, lang=None, deep=0):
    """Texte français → langue de l'interface (ou `lang`)."""
    lang = lang or ui()
    if lang == "fr" or not isinstance(s, str):
        return s
    return "\n".join(" · ".join(_piece(p, lang, deep) for p in line.split(" · ")) for line in s.split("\n"))


def tv(s):
    """Texte français → langue des viewers."""
    return t(s, viewers())


def d(s):
    """Message ou mot proposé par le programme, dans la langue des viewers (seulement si la personne n'a rien réglé)."""
    return _model(s, viewers())


def _model(s, lang):
    return s if lang == "fr" else WORDS.get(lang, {}).get(s) or t(s, lang)


def day(n):
    """Jour de la semaine (0 = lundi) dans la langue des viewers ; None en français."""
    return DAYS[viewers()][n] if viewers() in DAYS else None


def switch(cfg, old, new, defaults):
    """La langue des viewers change : les messages et mots encore égaux à ceux proposés par le programme changent aussi ; un texte écrit par la personne ne bouge pas."""
    swap = {_model(x, old): _model(x, new) for x in defaults if x}

    def put(o):
        if isinstance(o, list):
            return [put(x) for x in o]
        if isinstance(o, dict):
            return {k: swap.get(v, v) if isinstance(v, str) and k in ("word", "cmd", "title", "text") or k.startswith(("cmd_", "msg")) and isinstance(v, str) and v in swap
                    else v if isinstance(v, str) else put(v) for k, v in o.items()}
        return o
    for k in ("tirage", "fidelite", "minuteurs", "generique", "chansons"):
        if k in cfg:
            cfg[k] = put(cfg[k])


def example(cfg, old, new, example):
    """Boutons de départ : les noms encore identiques à ceux de l'exemple passent dans la nouvelle langue."""
    known = {}

    def name(s, k, lang):  # « Enregistrer§label » : le nom d'un bouton, pas le verbe
        return s if lang == "fr" else _load(lang)[0].get(f"{s}§{k}") or t(s, lang)

    def names(o):
        for x in o if isinstance(o, list) else o.values() if isinstance(o, dict) else ():
            names(x)
        if isinstance(o, dict):
            known.update({name(o[k], k, old): name(o[k], k, new) for k in ("label", "name", "title") if isinstance(o.get(k), str)})
    names(example)

    def put(o):
        for x in o if isinstance(o, list) else o.values() if isinstance(o, dict) else ():
            put(x)
        if isinstance(o, dict):
            for k in ("label", "name", "title"):
                if isinstance(o.get(k), str):
                    o[k] = known.get(o[k], o[k])
    put({"title": cfg.get("title"), "pages": cfg.get("pages")})
    if isinstance(cfg.get("title"), str):
        cfg["title"] = known.get(cfg["title"], cfg["title"])


def script(folder, screen=False):
    """/langue.js : le moteur et les dictionnaires utiles. screen = page affichée dans OBS (langue des viewers, rien d'automatique)."""
    u, v = viewers() if screen else ui(), viewers()
    data = {"ui": u, "view": v, "auto": not screen, "langs": LANGS, "w": WORDS, "d": {x: _load(x)[0] for x in {u, v} - {"fr"}}}
    with open(os.path.join(folder, "langue.js"), encoding="utf-8") as f:
        return ("window.LGD = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n" + f.read()).encode("utf-8")
