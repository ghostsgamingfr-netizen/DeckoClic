"""
Générique de fin de live dans OBS (page web/generique.html) : remercie les pseudos du live, comme au cinéma.

config.json « generique » : {on (retenir les pseudos), sections [{k, on, title, text}] dans l'ordre, scene (démarre quand elle s'affiche),
  mode speed | time, speed (px/s), secs, loop, hold (le dernier texte reste), detail (quantités), uniq, max (par rubrique), cols, align,
  size, tcolor, color, look ombre|contour|fond|none, font, ignore}.
data/generique.json : {"live_at", "people": {rubrique: {clé: {w: pseudo, n: quantité, t: vu à}}}} : seulement sur ce PC, effacé au live suivant,
jamais dans les sauvegardes. « Présents » = ceux qui ont écrit dans le chat.
"""
import json
import os
import re
import threading
import time

import fichiers
import langue
import commandes
import evenements
import polices

TEXTS = ("debut", "libre", "fin")
TITLES = {"debut": "", "raid": "🚀 Merci pour les raids", "sub": "⭐ Nouveaux abonnés", "resub": "💜 Toujours là", "gift": "🎁 Subs offerts", "bits": "💎 Merci pour les bits",
          "follow": "💜 Nouveaux follows", "yt_super": "▶️ Super Chat", "yt_member": "▶️ Membres YouTube", "mods": "🛡️ Modération", "regular": "🏅 Les habitués", "chat": "💬 Merci d'avoir été là",
          "social": "📣 Retrouve-moi", "libre": "", "fin": ""}
TEXT = {"debut": "Merci d'avoir suivi ce live !", "libre": "", "fin": "À bientôt ! 💜"}
SUM = ("gift", "bits", "raid", "yt_super")  # rubriques avec une quantité, les plus grandes d'abord
LOOKS = ("ombre", "contour", "fond", "none")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
DO = ("toggle", "start", "stop")
KEEP = 5000        # pseudos par rubrique
SAME_LIVE = 1800   # live relancé moins de 30 min après : le même


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return d


def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def clean(c):
    c = c if isinstance(c, dict) else {}
    secs = {}
    for s in c.get("sections") if isinstance(c.get("sections"), list) else []:
        if isinstance(s, dict) and s.get("k") in TITLES and s["k"] not in secs:
            secs[s["k"]] = {"k": s["k"], "on": s.get("on", True) is not False, "title": _line(s.get("title", langue.d(TITLES[s["k"]])), 80)}
            if s["k"] in TEXTS:
                secs[s["k"]]["text"] = "\n".join(_line(x, 200) for x in str(s.get("text") or "").split("\n")[:20]).strip()
    old = len(secs)
    keys = list(TITLES)
    for n, k in enumerate(keys):
        if k not in secs:
            secs[k] = {"k": k, "on": k != "libre" and not old, "title": langue.d(TITLES[k]), **({"text": langue.d(TEXT[k])} if k in TEXTS else {})}
            nxt = next((x for x in list(secs) if x in keys[n + 1:]), None) if old else None
            if nxt:  # rubrique ajoutée par une mise à jour : à sa place, pas après le texte de fin
                order = [x for x in secs if x != k]
                order.insert(order.index(nxt), k)
                secs = {x: secs[x] for x in order}
    col = lambda k, d: c[k] if COLOR_RE.match(str(c.get(k) or "")) else d  # noqa: E731
    return {"on": bool(c.get("on")), "sections": list(secs.values()), "scene": str(c.get("scene") or "")[:200], "mode": "time" if c.get("mode") == "time" else "speed",
            "speed": _int(c.get("speed"), 20, 600, 110), "secs": _int(c.get("secs"), 5, 1800, 90), "loop": bool(c.get("loop")), "hold": c.get("hold", True) is not False,
            "detail": c.get("detail", True) is not False, "uniq": c.get("uniq", True) is not False, "max": _int(c.get("max"), 5, 1000, 100),
            "cols": _int(c.get("cols"), 1, 4, 2), "align": c.get("align") if c.get("align") in ("left", "center", "right") else "center",
            "size": _int(c.get("size"), 16, 90, 38), "tcolor": col("tcolor", "#c9a6ff"), "color": col("color", "#ffffff"),
            "look": c.get("look") if c.get("look") in LOOKS else "ombre", "font": polices.ref(c.get("font")), "ignore": _line(c.get("ignore"), 500)}


def clean_action(a):
    if a.get("do") not in DO:
        raise ValueError("action du générique inconnue")
    return {"type": "credits", "do": a["do"]}


def _num(n):
    return f"{n:,.0f}".replace(",", " ") if float(n).is_integer() else f"{n:.2f}".replace(".", ",")


def amount(k, n):
    return {"raid": f"({_num(n)})", "gift": f"× {_num(n)}", "bits": f"{_num(n)} bits", "yt_super": _num(n), "resub": f"{_num(n)} mois", "regular": f"{_num(n)} live" + ("s" if n > 1 else "")}.get(k, "") if n else ""


class Credits:
    def __init__(self, path, config, live, scene, channel, socials=lambda: [], fill=lambda t: t, clock=time.time):
        """live() → (True / False / None, début) ; scene() → scène affichée ou None ; channel() = le streamer ; socials() = réseaux du bandeau."""
        self.path, self.config, self.live, self.scene, self.channel = path, config, live, scene, channel
        self.socials, self.fill, self.clock = socials, fill, clock
        self.regulars = lambda: {}  # habitués présents (fidelite.py)
        self.lock, self.dirty, self.saved, self.n = threading.RLock(), False, 0, 0
        self.cur, self.last_scene, self.check = None, None, 0
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            self.live_at = float(d["live_at"])
            self.people = {k: {str(i): {"w": str(x["w"])[:40], "n": float(x.get("n") or 0), "t": int(x.get("t") or 0)} for i, x in v.items()} for k, v in d["people"].items() if k in TITLES}
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            self.live_at, self.people = 0.0, {}

    def cfg(self):
        return clean(self.config().get("generique"))

    def _save(self):
        tmp = self.path + ".tmp"
        with self.lock:
            txt = json.dumps({"live_at": self.live_at, "people": self.people}, ensure_ascii=False)
            self.dirty, self.saved = False, self.clock()
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(txt)
        fichiers.replace(tmp, self.path)

    # ---- pseudos du live ----
    def wants(self, *kinds):
        c = self.cfg()
        return c["on"] and any(s["on"] and s["k"] in kinds for s in c["sections"])

    def _add(self, kind, who, n=0, key=None, add=True):
        who = _line(who, 40).lstrip("@")
        if not who or who == "?":
            return
        if who.lower() in ("ananonymousgifter", "anonymous"):
            who = langue.tv("Anonyme")
        with self.lock:
            d = self.people.setdefault(kind, {})
            k = str(key or who).lower()
            if k not in d and len(d) >= KEEP:
                return
            old = d.get(k, {"n": 0})["n"]
            d[k] = {"w": who, "n": round(old + n, 2) if add else max(old, n), "t": int(self.clock())}
            self.dirty = True

    def count(self, ev):
        e, who = ev.get("event"), ev.get("who")
        try:
            n = float(ev.get("n") or 0)
        except (TypeError, ValueError):
            n = 0
        if e not in ("sub", "gift", "bits", "raid", "follow", "yt_super", "yt_member", "yt_gift", "yt_hello") or not self.cfg()["on"]:
            return
        if e == "sub":
            if ev.get("sub") == "resub":
                self._add("resub", who, ev.get("months") or 0, add=False)
            else:
                self._add("sub", who)
        elif e == "yt_gift":
            self._add("yt_member", who)
        elif e == "yt_hello":
            self._add("chat", who, key="yt:" + str(who))
        elif e in SUM:
            self._add(e, who, n)
        else:
            self._add(e, who)

    def line(self, line):
        """Chaque message Twitch : présents et modérateurs."""
        if " PRIVMSG #" not in line or not self.cfg()["on"]:
            return
        p = commandes.parse(line)
        if not p:
            return
        tags, login, _ = p
        badges = tags.get("badges") or ""
        if "broadcaster/" in badges or tags.get("source-room-id") and tags["source-room-id"] != tags.get("room-id"):
            return
        who = (tags.get("display-name") or login).replace("\\s", " ").strip()
        self._add("mods" if "moderator/" in badges or "lead_moderator/" in badges else "chat", who, key=who)

    def clear(self):
        with self.lock:
            self.people = {}
        self._save()

    # ---- contenu ----
    def content(self, c=None, demo=False):
        c = c or self.cfg()
        no = {x.strip().lstrip("@").lower() for x in c["ignore"].split(",") if x.strip()} | evenements.BOTS | {str(self.channel() or "").lower()}
        out, seen = [], set()
        with self.lock:
            people = DEMO if demo else {**{k: dict(v) for k, v in self.people.items()}, "regular": self.regulars()}
        shown = {s["k"] for s in c["sections"] if s["on"]}
        for k in shown - {"chat", "mods"}:
            seen |= {x["w"].lower() for x in people.get(k, {}).values()}
        for s in c["sections"]:
            k = s["k"]
            if not s["on"]:
                continue
            names, more = [], 0
            if k == "social":
                names = [{"w": x["name"], "d": x["text"]} if x["name"] and x["text"] else {"w": x["name"] or x["text"], "d": ""} for x in self.socials()]
            elif k not in TEXTS:
                lst = [x for x in people.get(k, {}).values() if x["w"].lower() not in no]
                if k == "chat" and c["uniq"]:
                    lst = [x for x in lst if x["w"].lower() not in seen]
                if k in SUM or k in ("resub", "regular"):
                    lst.sort(key=lambda x: -x["n"])
                more = max(0, len(lst) - c["max"])
                names = [{"w": x["w"], "d": langue.tv(amount(k, x["n"])) if c["detail"] else ""} for x in lst[:c["max"]]]
            text = self.fill(s.get("text") or "")
            if names or text or k in TEXTS and s["title"]:
                out.append({"k": k, "title": self.fill(s["title"]), "text": text, "names": names, "more": more})
        return out

    # ---- lecture ----
    def start_show(self, auto=False):
        c = self.cfg()
        data = self.content(c)
        if not data:
            raise ValueError("le générique est vide : coche au moins une rubrique ou écris un texte")
        with self.lock:
            self.n += 1
            self.cur = {"n": self.n, "at": self.clock(), "auto": auto, "cfg": c, "data": data, "len": None}

    def stop(self):
        with self.lock:
            self.cur = None

    def playing(self):
        c = self.cur
        if c and c["len"] and not c["cfg"]["loop"] and not c["cfg"]["hold"] and self.clock() - c["at"] > c["len"] + 1:
            self.cur = c = None
        return c is not None

    def act(self, do):
        if do not in DO:
            raise ValueError("action du générique inconnue")
        if do == "stop" or do == "toggle" and self.playing():
            return self.stop()
        self.start_show()

    def view(self, font="", preview=False, n=None, length=None):
        """length : durée calculée par la page d'OBS pour le passage n (dépend de la hauteur du texte)."""
        on = self.playing()
        cur = self.cur
        if preview or not on or not cur:
            c = self.cfg()
            out = {"n": 0, "age": 0, "data": self.content(c, demo=True) if preview else []}
        else:
            if n == cur["n"] and length:
                cur["len"] = max(1.0, min(36000.0, length))
            c = cur["cfg"]
            out = {"n": cur["n"], "age": round(self.clock() - cur["at"], 2), "data": cur["data"]}
        out.update({k: c[k] for k in ("mode", "speed", "secs", "loop", "hold", "cols", "align", "size", "tcolor", "color", "look")})
        out["font"] = c["font"] or font
        return out

    def status(self):
        on, cur = self.playing(), self.cur
        with self.lock:
            counts = {k: len(v) for k, v in self.people.items() if v}
        return {"cfg": self.cfg(), "counts": counts, "playing": on, "len": cur["len"] if on and cur else None, "age": round(self.clock() - cur["at"]) if on and cur else 0}

    def tick(self):
        c, now = self.cfg(), self.clock()
        if c["scene"]:
            name = self.scene()
            if name is not None and name != self.last_scene:
                first, self.last_scene = self.last_scene is None, name
                if name == c["scene"] and not first:  # pas au lancement du programme
                    self.start_show(auto=True)
                elif name != c["scene"] and self.cur and self.cur["auto"]:
                    self.stop()
        else:
            self.last_scene = None
        if c["on"] and now - self.check >= 20:
            self.check = now
            on, start = self.live()
            if on:
                if start - self.live_at > SAME_LIVE:  # nouveau live : on repart de zéro
                    with self.lock:
                        self.people = {k: {i: x for i, x in v.items() if x["t"] >= start} for k, v in self.people.items()}  # sauf les tout premiers arrivés
                self.live_at, self.dirty = now, True
        if self.dirty and now - self.saved >= 15:
            self._save()

    def start(self):
        def loop():
            while True:
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001
                    print(f"[générique] erreur : {e}")
                time.sleep(1)
        threading.Thread(target=loop, daemon=True).start()


def _demo(names, n=0):
    return {w: {"w": w, "n": n * (len(names) - i)} for i, w in enumerate(names)}


DEMO = {"raid": _demo(["Pixel_Demo", "Comete_Demo"], 25), "sub": _demo(["Luna_Demo", "Tofu_Demo", "Kiwi_Demo"]), "resub": _demo(["Nova_Demo", "Ours_Demo"], 6), "gift": _demo(["Panda_Demo"], 5),
        "bits": _demo(["Mango_Demo", "Robot_Demo"], 100), "follow": _demo(["Lune_Demo", "Orage_Demo", "Citron_Demo", "Hibou_Demo"]), "yt_super": _demo(["Astro_Demo"], 5),
        "yt_member": _demo(["Vega_Demo"]), "regular": _demo(["Biscuit_Demo", "Moka_Demo", "Tempo_Demo"], 9), "mods": _demo(["Renard_Demo", "Loutre_Demo"]), "chat": _demo([f"Viewer_{i:02d}" for i in range(1, 15)])}
