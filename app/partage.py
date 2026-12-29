"""
Partager une section de boutons : un fichier « .livesection » (zip avec page.json, sons/ et images/) à envoyer à un autre streameur.

Rien de personnel ne part : programmes, commandes et requêtes brutes sont remplacés par un bouton « à régler », les lampes, compteurs,
roues… par des repères (« @l0 », « @c0 »), et les liens qui ressemblent à une adresse privée ne partent que si la personne les coche.

Un fichier reçu vient d'un inconnu : il ne peut JAMAIS lancer un programme. Sont refusés les programmes, commandes et requêtes brutes, les
raccourcis clavier qui permettraient d'écrire (touche Windows, lettres seules, Entrée…) et les liens vers le réseau de la maison.
Ce qui est refusé, ou n'existe pas sur ce PC, devient un bouton « à régler » {"type": "todo", "was", "hint"}.
"""
import io
import ipaddress
import json
import re
import zipfile
from urllib.parse import urlparse

import acces
import alertes
import sons

FORMAT, EXT = 1, ".livesection"
MAX_ZIP, MAX_JSON, MAX_FILES, MAX_BUTTONS = 80 * 1024 * 1024, 2 * 1024 * 1024, 80, 100
STORES = {"counter": "c", "goal": "g", "wheel": "w", "countdown": "t"}  # éléments joints à la page : repère « @c0 »
LISTS = {"counter": "counters", "goal": "goals", "wheel": "wheels", "countdown": "countdowns"}
NAMES = ("scene", "audio", "source", "ms", "vscene")  # noms à relier chez la personne qui importe
KNOWN = {"stream", "hotkey", "url", "obshotkey", "multistream", "vertical", "twitch", "hue", "alert", "alert_replay", "wheel", "giveaway", "songs",
         "countdown", "counter", "socials", "credits", "goal", "tts", "sound", "multi", "later", "cancel", "wait"}
WAS = KNOWN | {"launch", "cmd", "obs", "streamlabs"}
COUNTER_RE = re.compile(r"\{compteur:([^{}]{1,30})\}", re.I)
REF_RE = re.compile(r"^@([a-z])(\d{1,2})$")
STATES = {"scene": "scene", "muted": "audio", "unmuted": "audio", "hue": "lamp", "sound": "sound", "timer": "timer",
          "countdown": "countdown", "counter": "counter", "multistream": "ms"}


# --------------------------------------------------------------------------- #
#  Ce qui est dangereux, ou personnel
# --------------------------------------------------------------------------- #
def safe_keys(keys):
    """Raccourci venu d'un inconnu : multimédia, F1 à F24, ou UNE touche avec Ctrl ou Alt. Le reste permettrait d'ouvrir le menu Démarrer
    et d'y écrire une commande touche par touche (Windows, Ctrl+Échap, lettres seules, Entrée, codes Alt + pavé numérique)."""
    ks = [k.strip().lower() for k in str(keys or "").split("+") if k.strip()]
    main = [k for k in ks if k not in ("ctrl", "shift", "alt")]
    if len(main) != 1 or ks.count("alt") and main[0] == "f4":
        return False
    if re.match(r"^(media_\w+|volume_\w+|f\d{1,2})$", main[0]):
        return True
    return main[0] not in ("win", "enter", "esc", "tab", "space") and not main[0].startswith("numpad") and ("ctrl" in ks or "alt" in ks)


def safe_link(url):
    """Lien public : ni identifiants dans l'adresse, ni appareil du réseau de la maison."""
    try:
        u = urlparse(str(url or "").strip())
        host = u.hostname or ""
        if u.scheme.lower() not in ("http", "https") or "@" in u.netloc or "." not in host or host.endswith(acces.PRIVATE):
            return False
    except ValueError:
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return bool(re.search(r"[a-z]", host.rsplit(".", 1)[-1]))  # « 0x7f.1 », « 127.1 » : autres façons d'écrire une adresse IP


def personal_link(url):
    """Ce lien contient peut-être une clé ou un identifiant (adresse d'overlay, invitation…) : décoché au départ."""
    u = urlparse(str(url or ""))
    return bool(u.query or u.fragment) or any(len(x) >= 20 and re.search(r"\d", x) for x in u.path.split("/"))


# --------------------------------------------------------------------------- #
#  Passage d'un PC à l'autre : chaque nom ou identifiant passe par fn(sorte, valeur) → nouvelle valeur, ou None (n'existe pas ici)
# --------------------------------------------------------------------------- #
def convert(a, fn, ok=lambda a: None, lost=None, depth=0):
    """Action adaptée, ou None. lost reçoit ce qui a été retiré : {"was": type, "hint": détail}. ok(action) → raison du refus, ou None."""
    lost = lost if lost is not None else []
    t = a.get("type") if isinstance(a, dict) else None
    if not isinstance(t, str):
        return None

    def drop(hint="", was=t):
        lost.append({"was": was if was in WAS else "?", "hint": " ".join(str(hint or "").split())[:60]})
        return None
    if t not in KNOWN:
        return drop(a.get("hint") if t == "todo" else "", a.get("was") if t == "todo" else a.get("kind") if t == "advanced" else t)
    why = ok(a)
    if why is not None:
        return drop(why)
    out = {k: v for k, v in a.items() if v is not None}

    def swap(kind, key, needed=True):
        v = out.get(key)
        new = fn(kind, v) if v not in (None, "") else None
        if new is None and needed:
            return drop(v if kind == "sound" or kind == "link" and not getattr(fn, "leaving", False) else "")  # un lien décoché ne part pas
        out[key] = new or ""
        return True
    if t in ("multi", "later"):
        if depth > (0 if t == "multi" else 1):
            return drop()
        raw = a.get("steps") if isinstance(a.get("steps"), list) else []
        out["steps"] = [x for x in (convert(s, fn, ok, lost, depth + 1) for s in raw[:20]) if x]
        if all(x["type"] == "wait" for x in out["steps"]):
            return drop()
        if t == "later" and not (swap("timer", "id") and swap("scene", "si_scene", False)):
            return None
    elif t == "stream":
        do = str(a.get("do"))
        if do == "scene" and not swap("scene", "scene") or do.endswith("mute") and not swap("audio", "source"):
            return None
        if do.endswith("_source") and not (swap("source", "source") and swap("scene", "scene", False)):
            return None
    elif t == "multistream":
        if a.get("name") != "*" and not swap("ms", "name"):
            return None
    elif t == "vertical":
        if a.get("do") == "scene" and not swap("vscene", "scene"):
            return None
    elif t == "hue":
        if a.get("do") == "scene":  # une scène du pont n'existe que chez son propriétaire
            return drop()
        if not swap("lamp", "target"):
            return None
    elif t == "url":
        if not swap("link", "url"):
            return None
    elif t == "sound":
        if a.get("do") != "stop" and not swap("sound", "file"):
            return None
    elif t == "alert":
        swap("sound", "sound", False)
        swap("link" if alertes.URL_RE.match(str(a.get("gif") or "")) else "image", "gif", False)
        out["font"] = "" if str(a.get("font") or "").startswith("f:") else a.get("font") or ""
    elif t in STORES:
        if not swap(t, "id"):
            return None
    elif t == "cancel" and a.get("id") and not swap("timer", "id"):
        return None
    return out


def state(st, fn):
    """« S'allume quand… » adapté de la même façon ("" s'il n'en reste rien)."""
    st, out = str(st or ""), []
    for p in (st[4:].split("\n") if st.startswith("all:") else [st])[:12]:
        k, _, v = p.partition(":")
        if k == "visible":
            sc, _, src = v.partition("\t")
            src = fn("source", src) if src else None
            if not src:
                continue
            p = f"visible:{(fn('scene', sc) or '') if sc else ''}\t{src}"
        elif k in STATES and v and v != "*":
            new = fn(STATES[k], v)
            if new is None:
                continue
            p = f"{k}:{new}"
        if p and p not in out:
            out.append(p)
    return "all:" + "\n".join(out) if len(out) > 1 else "".join(out)


def button(b, fn, ok=lambda a: None):
    """(bouton adapté, ce qui a été retiré). Un bouton dont il ne reste rien garde son nom et son icône : « à régler »."""
    lost, out = [], {k: b[k] for k in ("label", "icon", "color", "w", "wn", "confirm") if b.get(k) not in (None, "")}
    if out.pop("wn", None):
        out["w"] = f"{b['w']}/{b['wn']}"
    if b.get("kind") == "slider":
        return {**out, "kind": "slider", "source": fn("audio", b.get("source")) or ""}, lost
    if b.get("kind") == "hue":
        lamp = fn("lamp", b.get("hue"))
        if lamp:
            return {**out, "kind": "hue", "hue": lamp}, lost
        out.pop("w", None)
        lost.append({"was": "hue", "hint": ""})
        return {**out, "kind": "button", "action": {"type": "todo", **lost[0]}}, lost
    a = convert(b.get("action"), fn, ok, lost)
    out.update(kind="button", action=a or {"type": "todo", **(lost[0] if lost else {"was": "?", "hint": ""})})
    st = state(b.get("state"), fn) if a and b.get("state") else ""
    return {**out, "state": st} if st else out, lost


def clean_todo(a):
    """Action « à régler » d'une page partagée : ne fait rien, rappelle ce que faisait le bouton."""
    return {"type": "todo", "was": a.get("was") if a.get("was") in WAS else "?", "hint": " ".join(str(a.get("hint") or "").split())[:60]}


class Refs:
    """Ce qu'un ou plusieurs boutons utilisent, noté au passage."""

    def __init__(self):
        self.names, self.files = {k: [] for k in NAMES}, {"sound": [], "image": [], "link": []}
        self.lamps, self.joined = [], {}  # joined = {« @c0 »: (sorte, nom)}

    def note(self, lst, v):
        if v not in lst:
            lst.append(v)

    def seen(self):
        return {"names": {k: v for k, v in self.names.items() if v}, "lamps": self.lamps, "sounds": self.files["sound"], "images": self.files["image"],
                "links": self.files["link"], "joined": [{"ref": r, "kind": k, "name": n} for r, (k, n) in self.joined.items()]}


def rows(buttons, new_refs, ok=lambda a: None):
    """Aperçu bouton par bouton : ce qu'il fera, ce qui est retiré, ce qu'il utilise."""
    out = []
    for n, b in enumerate(buttons):
        fn = new_refs()
        new, lost = button(b, fn, ok)
        fn.quoted(new)
        out.append({"i": n, "b": new, "lost": lost, **fn.seen()})
    return out


# --------------------------------------------------------------------------- #
#  Partager
# --------------------------------------------------------------------------- #
class Out(Refs):
    """Les références d'une page qui part. store(sorte, id) → l'élément sans ses valeurs du live, ou None ; counters() → [(id, nom)] ;
    links = liens que la personne accepte de partager (None = tous)."""
    leaving = True

    def __init__(self, store, counters, timers, links=None):
        super().__init__()
        self.store, self.counters, self.timers, self.allowed = store, counters, timers, links
        self.refs, self.made = {}, {k: [] for k in STORES}

    def _ref(self, letter, v, count):
        return self.refs.setdefault((letter, v), f"@{letter}{count}")

    def __call__(self, kind, v):
        v = str(v or "")
        if kind == "link" and not safe_link(v):  # appareil de la maison, identifiants dans l'adresse
            return None
        if kind in NAMES or kind in self.files:
            self.note(self.names[kind] if kind in NAMES else self.files[kind], v)
            return v if kind != "link" or self.allowed is None or v in self.allowed else None
        if kind == "timer":
            return self._ref("m", v, sum(k[0] == "m" for k in self.refs)) if v in self.timers else None
        if kind == "lamp":
            if ("l", v) not in self.refs:
                self.lamps.append({"all": v in ("group:0", "lsc:all")})
            return self._ref("l", v, len(self.lamps) - 1)
        letter = STORES[kind]
        if (letter, v) not in self.refs:
            d = self.store(kind, v)
            if not d:
                return None
            ref, d = self._ref(letter, v, len(self.made[kind])), dict(d)
            self.made[kind].append(d)  # rangé AVANT ses alarmes : une alarme peut relancer le même minuteur
            self.joined[ref] = (kind, d.get("name") or d.get("title") or "")
            for k in ("id", "font"):
                if k == "id" or str(d.get(k) or "").startswith("f:"):
                    d.pop(k, None)
            if isinstance(d.get("alarms"), list):
                d["alarms"] = alarms(d["alarms"], self)
            return ref
        return self.refs[(letter, v)]

    def quoted(self, what):
        """Compteurs seulement cités dans un message, « {compteur:Morts} » : joints aussi."""
        names = counter_names([what, self.made])
        for cid, name in self.counters():
            if name.casefold() in names:
                self("counter", cid)


def alarms(lst, fn, ok=lambda a: None):
    """Alarmes d'un minuteur : une alarme qui ne fait plus rien disparaît."""
    out = []
    for x in lst[:20]:
        if isinstance(x, dict):
            x = {"at": x.get("at"), "chat": x.get("chat") or "", "action": convert(x.get("action"), fn, ok) if x.get("action") else None}
            if x["chat"] or x["action"]:
                out.append({k: v for k, v in x.items() if v is not None})
    return out


def timer_ids(o):
    """Minuteurs créés par les boutons de la page (« annuler » n'a de sens que pour eux)."""
    if isinstance(o, dict):
        return ({str(o.get("id"))} if o.get("type") == "later" else set()).union(*[timer_ids(v) for v in o.values()])
    return set().union(*[timer_ids(v) for v in o]) if isinstance(o, list) else set()


def counter_names(o):
    """Compteurs cités dans un message : « {compteur:Morts} »."""
    return {n.strip().casefold() for n in COUNTER_RE.findall(json.dumps(o, ensure_ascii=False))}


def pack(name, author, note, buttons, out, files):
    """Le fichier à envoyer. files = [(« sons/x.mp3 », contenu)]."""
    d = {"format": FORMAT, "kind": "page", "name": name, "author": author, "note": note, "buttons": buttons, "lamps": out.lamps,
         **{LISTS[k]: v for k, v in out.made.items()}}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("page.json", json.dumps(d, ensure_ascii=False, indent=1))
        for n, body in files:
            z.writestr(n, body, zipfile.ZIP_STORED)  # sons et images : déjà compressés
    return buf.getvalue()


# --------------------------------------------------------------------------- #
#  Importer
# --------------------------------------------------------------------------- #
def _line(v, limit):
    return " ".join(str(v if isinstance(v, (str, int, float)) else "").split())[:limit]


def read(data):
    """Vérifie un fichier reçu. Renvoie (page, {« sons »: {nom: contenu}, « images »: {…}})."""
    if len(data) > MAX_ZIP:
        raise ValueError("fichier trop gros (80 Mo maximum)")
    page, files, total = None, {"sons": {}, "images": {}}, 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            total = sum(i.file_size for i in infos)
            if len(infos) <= MAX_FILES + 1 and total <= MAX_ZIP:
                if "config.json" in z.namelist() and "page.json" not in z.namelist():
                    page = "backup"
                for i in infos:
                    folder, _, n = i.filename.partition("/")
                    if i.filename == "page.json" and i.file_size <= MAX_JSON:
                        page = json.loads(z.read(i).decode("utf-8"), parse_constant=int)  # NaN et Infinity : refusés
                        json.dumps(page, ensure_ascii=False, allow_nan=False).encode("utf-8")  # trop imbriqué, ou caractères impossibles à enregistrer : refusé
                    elif folder == "sons" and sons.valid_name(n) and i.file_size <= sons.MAX_FILE:
                        body = z.read(i)
                        if sons.looks_like_audio(body, n):
                            files["sons"][n] = body
                    elif folder == "images" and alertes.valid_name(n) and i.file_size <= alertes.MAX_FILE:
                        body = z.read(i)
                        if alertes.looks_like(body, n):
                            files["images"][n] = body
    except Exception as e:  # noqa: BLE001 : fichier abîmé, faux zip, JSON piégé…
        raise ValueError("ce fichier n'est pas une section partagée, ou il est abîmé") from e
    if page == "backup":
        raise ValueError("c'est une sauvegarde complète, pas une section : utilise ⚙️ › Sauvegarde")
    if total > MAX_ZIP:
        raise ValueError("fichier trop gros (80 Mo maximum)")
    if not isinstance(page, dict) or page.get("kind") != "page" or not isinstance(page.get("buttons"), list):
        raise ValueError("ce fichier n'est pas une section partagée, ou il est abîmé")
    if not isinstance(page.get("format"), int) or page["format"] > FORMAT:
        raise ValueError("cette section vient d'une version plus récente du programme : mets-le à jour d'abord")
    btns = [b for b in page["buttons"] if isinstance(b, dict)]
    if not 1 <= len(btns) <= MAX_BUTTONS:
        raise ValueError(f"cette section doit avoir entre 1 et {MAX_BUTTONS} boutons")
    out = {"name": _line(page.get("name"), 30) or "Section", "author": _line(page.get("author"), 40), "note": _line(page.get("note"), 300), "buttons": btns,
           "lamps": [{"all": bool(isinstance(x, dict) and x.get("all"))} for x in (page.get("lamps") if isinstance(page.get("lamps"), list) else [])[:50]]}
    for k in LISTS.values():
        out[k] = [x if isinstance(x, dict) else {} for x in (page.get(k) if isinstance(page.get(k), list) else [])[:20]]
    return out, files


def refuse(a):
    """Contrôle d'une action reçue : raison du refus, ou None."""
    if a.get("type") == "hotkey":
        keys = a.get("keys")
        keys = "+".join(map(str, keys)) if isinstance(keys, list) else str(keys or "")
        return None if safe_keys(keys) else keys
    return None


class In(Refs):
    """Les références d'une page qui arrive. maps = {sorte: {nom reçu: nom d'ici}}, make(sorte, élément) → id créé, file(sorte, nom) → nom
    du fichier sur ce PC ou None, lamp(cible) → cible vérifiée ou None. Sans make : simple aperçu, rien n'est créé."""

    def __init__(self, page, file, lamp=None, make=None, maps=None, timer=None):
        super().__init__()
        self.page, self.file, self.lamp, self.make, self.timer = page, file, lamp, make, timer
        self.maps, self.ids = maps if isinstance(maps, dict) else {}, {}

    def _mapped(self, kind, v):
        m = self.maps.get(kind)
        return str((m.get(v) if isinstance(m, dict) else "") or "")

    def __call__(self, kind, v):
        if not isinstance(v, str) or len(v) > 500:
            return None
        if kind in NAMES:
            if any(ord(c) < 32 for c in v) or len(v) > 100:
                return None
            self.note(self.names[kind], v)
            return self._mapped(kind, v)[:100] or v
        if kind == "link":
            if not safe_link(v):
                return None
            self.note(self.files["link"], v)
            return v
        if kind in ("sound", "image"):
            got = self.file(kind, v)
            if got:
                self.note(self.files[kind], v)
            return got
        if kind == "timer":
            return self.ids.setdefault(("m", v), self.timer() if self.timer else v[:40])
        m = REF_RE.match(v)
        if not m:
            return None
        n = int(m.group(2))
        if kind == "lamp":
            if m.group(1) != "l" or n >= len(self.page["lamps"]):
                return None
            self.note(self.lamps, v)
            return self.lamp(self._mapped("lamp", v)) if self.make else v
        lst = self.page[LISTS[kind]]
        if m.group(1) != STORES[kind] or n >= len(lst):
            return None
        if (kind, n) not in self.ids:
            self.ids[(kind, n)] = None  # en cours : une alarme qui relance son propre minuteur est retirée
            self.joined[v] = (kind, _line(lst[n].get("name") or lst[n].get("title"), 60))
            if self.make:
                self.ids[(kind, n)] = self.make(kind, dict(lst[n]))
            else:
                if isinstance(lst[n].get("alarms"), list):
                    alarms(lst[n]["alarms"], self, refuse)
                self.ids[(kind, n)] = v
        return self.ids[(kind, n)]

    def quoted(self, what):
        """Compteurs seulement cités dans un message : à créer aussi."""
        names = counter_names([what] + [self.page[LISTS[k]][int(r[2:])] for r, (k, _) in self.joined.items()])
        for n, c in enumerate(self.page["counters"]):
            if str(c.get("name") or "").strip().casefold() in names:
                self("counter", f"@c{n}")
