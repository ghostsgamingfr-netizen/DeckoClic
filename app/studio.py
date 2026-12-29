"""Studio des affichages OBS : UNE source navigateur transparente (page web/affichages.html) qui réunit les affichages déjà
existants (alertes, chat à l'écran, objectifs), placés à la souris ou au doigt depuis l'interface.

data/studio.json : {"font": référence de police commune, "items": [{id, on, x, y, w, h, scenes[]}]} dans un écran de 1920 × 1080.
  id = "alerts" | "chat" | "wheel" | "giveaway" | "songs" (place du lecteur de chansons : il a sa propre source dans OBS) | "social" | "latest" (derniers évènements) | "credits" | "goal:<id de l'objectif>" | "timer:<id du minuteur>" | "count:<id du compteur>". scenes = scènes d'OBS où l'afficher ([] = toutes).
Les anciennes sources séparées (/alertes, /chat-ecran, /objectif) continuent de marcher.
"""
import json
import os
import re
import threading

import fichiers
import polices
import marque

SOURCE = marque.source("Affichages")
W, H = 1920, 1080
MAX_ITEMS = 30
ID_RE = re.compile(r"^(alerts|chat|wheel|giveaway|songs|social|latest|credits|(goal|timer|count):[0-9a-f]{8})$")
SIZES = {"alerts": (1920, 1080), "chat": (500, 700), "goal": (900, 170), "wheel": (700, 800), "giveaway": (900, 220), "songs": (510, 380), "timer": (900, 260), "count": (600, 160), "social": (900, 160), "latest": (1800, 110), "credits": (900, 1080)}
FIXED = ("goal", "giveaway", "timer", "count", "social")  # gardent leurs proportions


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(round(float(v)))))
    except (TypeError, ValueError, OverflowError):
        return d


def clean_item(it):
    if not isinstance(it, dict) or not ID_RE.match(str(it.get("id") or "")):
        raise ValueError("affichage inconnu")
    kind = it["id"].split(":")[0]
    dw, dh = SIZES[kind]
    lw, lh = (360, 300) if kind == "songs" else (120, 80)  # YouTube : lecteur de 200 × 200 au moins
    w = _int(it.get("w"), lw, W, dw)
    h = max(20, round(w * dh / dw)) if kind in FIXED else _int(it.get("h"), lh, H, dh)
    scenes = it.get("scenes") if isinstance(it.get("scenes"), list) else []
    return {"id": it["id"], "on": it.get("on", True) is not False, "w": w, "h": h,
            "x": _int(it.get("x"), 0, W - w, 0), "y": _int(it.get("y"), 0, H - h, 0),
            "scenes": list(dict.fromkeys(str(s)[:200] for s in scenes if s))[:50]}


def clean(d):
    if not isinstance(d, dict) or not isinstance(d.get("items"), list):
        raise ValueError("réglages du studio invalides")
    out = {}
    for it in d["items"][:MAX_ITEMS]:
        it = clean_item(it)
        out.setdefault(it["id"], it)
    return {"font": polices.ref(d.get("font")), "items": list(out.values())}


def default(goals):
    """Premier passage : les alertes sur tout l'écran et les objectifs déjà affichés, en haut à droite."""
    items = [{"id": "alerts", "on": True, "x": 0, "y": 0, "w": W, "h": H, "scenes": []}]
    for n, g in enumerate(g for g in goals if g.get("on", True)):
        items.append({"id": "goal:" + g["id"], "on": True, "x": 1290, "y": 30 + n * 125, "w": 600, "h": 113, "scenes": []})
    return clean({"font": "", "items": items})


class Studio:
    def __init__(self, path, goals):
        self.path, self.goals, self.lock = path, goals, threading.Lock()
        self.timers = self.counters = lambda: []  # minuteurs, compteurs (server.main)
        self.mtime, self.data = None, None

    def get(self):
        """Réglages (relus si le fichier change, ex. sauvegarde restaurée)."""
        with self.lock:
            try:
                m = os.stat(self.path).st_mtime_ns
                if m != self.mtime:
                    with open(self.path, encoding="utf-8") as f:
                        self.data, self.mtime = clean(json.load(f)), m
            except FileNotFoundError:
                self.data, self.mtime = None, None
            except (OSError, ValueError) as e:
                print(f"  Studio des affichages : réglages illisibles ({e})")
                self.data = self.data or None
            return self.data or default(self.goals())

    def save(self, d):
        d = clean(d)
        tmp = self.path + ".tmp"
        with self.lock:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            fichiers.replace(tmp, self.path)
            self.mtime = None
        return d

    def font(self):
        return self.get()["font"]

    def need_scene(self):
        return any(i["on"] and i["scenes"] for i in self.get()["items"])

    def visible(self, scene):
        """Affichages à montrer maintenant (scene = None : scène inconnue, on ne montre que ceux de toutes les scènes)."""
        ids = {"goal:" + g["id"] for g in self.goals() if g.get("on", True)} | {"timer:" + t["id"] for t in self.timers()} | {"count:" + c["id"] for c in self.counters()} | {"alerts", "chat", "wheel", "giveaway", "social", "latest", "credits"}
        items = sorted(self.get()["items"], key=lambda i: -i["w"] * i["h"])  # les petits devant les grands, comme dans le studio
        return [{k: i[k] for k in ("id", "x", "y", "w", "h")} for i in items
                if i["on"] and i["id"] in ids and (not i["scenes"] or scene in i["scenes"])]
