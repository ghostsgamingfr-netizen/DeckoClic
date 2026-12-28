"""
Bandeau des réseaux sociaux dans OBS (page web/reseaux.html) : il revient tout seul toutes les X minutes, ou sur un bouton.

config.json « reseaux » : {on, items [{icon (emoji), img (image de data/alertes), name, text, color, on, secs (0 = durée commune)}],
  gap (s entre deux passages), first (s avant le premier, depuis le début du live), secs (s par réseau), rest (pause entre deux réseaux),
  mode one (un réseau à chaque passage, à tour de rôle) | all (tous à la suite), style, anim, font, live (seulement en live), chat (message facultatif)}.
Les icônes sont des emojis ou les images de l'utilisateur : aucun logo de marque n'est fourni. Place et scènes : studio (id « social »).
"""
import re
import threading
import time

import polices

MAX = 12
STYLES = ("carte", "plein", "simple", "neon")
ANIMS = ("slide", "zoom", "fade", "bounce")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
DO = ("show", "toggle")


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return d


def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def clean(c, img_ok=None):
    """img_ok(nom) lève ValueError si l'image n'existe pas (à l'enregistrement seulement)."""
    c = c if isinstance(c, dict) else {}
    items = []
    for i in (c.get("items") if isinstance(c.get("items"), list) else [])[:MAX]:
        if not isinstance(i, dict):
            continue
        name, text, img = _line(i.get("name"), 30), _line(i.get("text"), 80), _line(i.get("img"), 200)
        if not name and not text:
            continue
        if img and img_ok:
            img_ok(img)
        items.append({"icon": _line(i.get("icon"), 8), "img": img, "name": name, "text": text, "on": i.get("on", True) is not False,
                      "color": i["color"] if COLOR_RE.match(str(i.get("color") or "")) else "#9146ff",
                      "secs": _int(i.get("secs"), 2, 300, 0) if i.get("secs") else 0})
    chat = _line(c.get("chat"), 400)
    if chat.startswith(("/", ".", "!")):
        if img_ok:
            raise ValueError("le message ne peut pas commencer par / . ou !")
        chat = ""
    return {"on": bool(c.get("on")), "items": items, "gap": _int(c.get("gap", _int(c.get("every"), 1, 240, 10) * 60), 10, 43200, 600),
            "first": _int(c.get("first"), 0, 43200, 60), "secs": _int(c.get("secs"), 2, 300, 8), "rest": _int(c.get("rest"), 0, 300, 0),
            "mode": c.get("mode") if c.get("mode") in ("one", "all") else "all", "style": c.get("style") if c.get("style") in STYLES else "carte",
            "anim": c.get("anim") if c.get("anim") in ANIMS else "slide", "font": polices.ref(c.get("font")),
            "live": c.get("live", True) is not False, "chat": chat}


def clean_action(a):
    if a.get("do") not in DO:
        raise ValueError("action du bandeau inconnue")
    return {"type": "socials", "do": a["do"]}


class Socials:
    def __init__(self, config, live, busy, say, clock=time.monotonic):
        """config() → config.json ; live() → True / False / None (OBS muet) ; busy() = une alerte est à l'écran ; say(message) dans le chat."""
        self.config, self.live, self.busy, self.say, self.clock = config, live, busy, say, clock
        self.lock = threading.RLock()
        self.on_air, self.check = False, 0  # dernier état connu du live, prochaine vérification
        self.paused, self.i, self.n, self.cur, self.next, self.wait, self.error, self.key = False, 0, 0, None, None, None, None, None

    def cfg(self):
        return clean(self.config().get("reseaux"))

    def running(self):
        return self.cfg()["on"] and not self.paused

    def show(self, c=None):
        c = c or self.cfg()
        with self.lock:
            lst = [x for x in c["items"] if x["on"]]
            if not lst:
                raise ValueError("ajoute d'abord un réseau dans ⚙️ › Bandeau des réseaux")
            if c["mode"] == "one":
                lst, self.i = [lst[self.i % len(lst)]], self.i + 1
            now = self.clock()
            lst = [{**x, "secs": x["secs"] or c["secs"]} for x in lst]
            total = sum(x["secs"] for x in lst) + c["rest"] * (len(lst) - 1)
            self.n += 1
            self.cur = {"n": self.n, "at": now, "total": total, "rest": c["rest"], "items": lst}
            self.next, self.wait = now + max(c["gap"], total + 2), None  # jamais deux passages en même temps
        if c["chat"]:
            label = lambda x: " : ".join(v for v in (x["name"], x["text"]) if v)  # noqa: E731
            msg = c["chat"].replace("{reseau}", lst[0]["name"] or lst[0]["text"]).replace("{lien}", lst[0]["text"] or lst[0]["name"])
            threading.Thread(target=self._say, args=(msg.replace("{liste}", " · ".join(map(label, lst))).lstrip("/.!")[:500],), daemon=True).start()

    def _say(self, msg):
        try:
            self.say(msg)
            self.error = None
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            print(f"[bandeau] message non envoyé : {e}")

    def act(self, do):
        if do == "show":
            return self.show()
        if do != "toggle":
            raise ValueError("action du bandeau inconnue")
        if not self.cfg()["on"]:
            raise ValueError("active d'abord le passage automatique dans ⚙️ › Bandeau des réseaux")
        with self.lock:
            self.paused, self.next = not self.paused, None
            if self.paused:
                self.cur = None

    def tick(self):
        c, now = self.cfg(), self.clock()
        with self.lock:
            if not c["on"] or self.paused or not any(x["on"] for x in c["items"]):
                self.next = self.wait = None
                return
        if c["live"]:
            if now >= self.check:
                self.check, on = now + 10, self.live()
                self.on_air = self.on_air if on is None else on
            if not self.on_air:
                self.next = self.wait = None
                return
        with self.lock:
            key = (c["gap"], c["first"])
            if self.next is None:  # activé, repris, ou le live commence
                self.next = now + c["first"]
            elif self.key != key:  # rythme changé
                self.next = now + min(c["gap"], max(0, self.next - now))
            self.key = key
            if now < self.next:
                return
        if self.busy():  # une alerte est affichée : on attend sa fin, 2 min au plus
            self.wait = self.wait or now
            if now - self.wait < 120:
                return
        self.show(c)

    def start(self):
        def loop():
            while True:
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001
                    print(f"[bandeau] erreur : {e}")
                time.sleep(1)
        threading.Thread(target=loop, daemon=True).start()

    def view(self, font="", preview=False):
        c, cur = self.cfg(), self.cur
        out = {k: c[k] for k in ("style", "anim", "rest")}
        out.update(font=c["font"] or font, n=0, age=0, stop=self.paused, items=[{**x, "secs": x["secs"] or c["secs"]} for x in c["items"] if x["on"]])
        if cur and not preview:  # sinon : les réseaux à préparer pour le prochain passage
            age = self.clock() - cur["at"]
            if age < cur["total"]:
                out.update(n=cur["n"], age=round(age, 2), items=cur["items"], rest=cur["rest"])
        return out

    def status(self):
        n = self.next
        return {"cfg": self.cfg(), "paused": self.paused, "offline": self.cfg()["live"] and not self.on_air, "next": max(0, round(n - self.clock())) if n is not None else None, "error": self.error}
