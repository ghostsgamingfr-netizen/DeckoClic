"""
Compteurs à l'écran (morts, victoires…) : page OBS web/compteur.html, valeur sur les boutons, commande du chat (!mort, !mort +1).

data/compteurs.json : {"counters": [{id, name, icon, color, style, font, value, cmd, level, pause, msg, reset_live}], "live_at": dernière fois vu en live}
  level : qui peut CHANGER la valeur dans le chat (all|sub|vip|mod|streamer) ; tout le monde peut la demander (pause entre deux réponses).
  msg : réponse ({nom}, {compteur}) ; vide = aucune réponse. reset_live : remis à 0 au début de chaque nouveau live.
« {compteur} » (le premier) ou « {compteur:Morts} » marchent aussi dans tous les messages envoyés par le programme.
"""
import json
import os
import re
import secrets
import threading
import time

import fichiers
import commandes
import polices

MAX, LIMIT = 20, 1_000_000
STYLES = ("carte", "simple", "neon")
NEED = {**commandes.NEED, "streamer": commandes.RANKS["broadcaster"]}
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
ID_RE = re.compile(r"^[0-9a-f]{8}$")
VAR_RE = re.compile(r"\{compteur(?::([^{}]{1,40}))?\}", re.I)
SAME_LIVE = 1800  # live relancé moins de 30 min après : le même (coupure), on ne remet pas à zéro
MSG = "{nom} : {compteur}"


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return d


def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def clean(d, old=None):
    if not isinstance(d, dict):
        raise ValueError("compteur invalide")
    old = old or {}
    name = _line(d.get("name"), 30)
    if not name or re.search(r"[{}]", name):
        raise ValueError("donne un nom au compteur (ex. Morts)")
    cmd = _line(d.get("cmd"), 26).lstrip("!").lower()
    if cmd and not re.match(r"^\w{1,25}$", cmd):
        raise ValueError("la commande du chat : un seul mot, sans espace (ex. mort)")
    msg = _line(d.get("msg", MSG), 300)
    if msg.startswith(("/", ".", "!")):
        raise ValueError("la réponse ne peut pas commencer par / . ou !")
    return {"id": old.get("id") or secrets.token_hex(4), "name": name, "icon": _line(d.get("icon"), 8),
            "color": d.get("color") if COLOR_RE.match(str(d.get("color") or "")) else "#e5484d",
            "style": d.get("style") if d.get("style") in STYLES else "carte", "font": polices.ref(d.get("font")),
            "value": _int(d.get("value", old.get("value")), -LIMIT, LIMIT, old.get("value") or 0), "cmd": cmd,
            "level": d.get("level") if d.get("level") in NEED else "mod", "pause": _int(d.get("pause"), 0, 3600, 5), "msg": msg,
            "reset_live": bool(d.get("reset_live"))}


def clean_action(a):
    if a.get("do") not in ("add", "set", "reset"):
        raise ValueError("action de compteur inconnue")
    if not ID_RE.match(str(a.get("id") or "")):
        raise ValueError("choisis le compteur")
    out = {"type": "counter", "id": a["id"], "do": a["do"]}
    if a["do"] != "reset":
        out["n"] = _int(a.get("n"), -LIMIT, LIMIT, 1)
    return out


def order(text):
    """« +1 », « -2 », « =5 », « reset » → (do, n) ; None = demande la valeur."""
    t = text.strip().lower().replace("−", "-").replace(" ", "")
    m = re.match(r"^([+\-=])(\d{1,6})?$", t)
    if m and (m.group(2) or m.group(1) != "="):
        n = int(m.group(2) or 1)
        return ("set", n) if m.group(1) == "=" else ("add", n if m.group(1) == "+" else -n)
    return ("reset", 0) if t in ("reset", "raz", "zero", "zéro") else None


class Counters:
    def __init__(self, path, say, live, clock=time.time):
        """say(message) dans le chat ; live() → (True / False / None si OBS ne répond pas, début du live en secondes epoch)."""
        self.path, self.say, self.live, self.clock = path, say, live, clock
        self.lock, self.cool = threading.RLock(), {}
        self.load()

    def load(self):
        with self.lock:
            try:
                with open(self.path, encoding="utf-8") as f:
                    d = json.load(f)
                self.items = [clean(c, c) for c in d.get("counters") or [] if isinstance(c, dict) and ID_RE.match(str(c.get("id") or ""))][:MAX]
                self.live_at = float(d.get("live_at") or 0)
            except (OSError, ValueError, TypeError, AttributeError):
                self.items, self.live_at = [], 0.0

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"counters": self.items, "live_at": self.live_at}, f, ensure_ascii=False, indent=1)
        fichiers.replace(tmp, self.path)

    def list(self):
        with self.lock:
            return [dict(c) for c in self.items]

    def get(self, cid):
        return next((c for c in self.items if c["id"] == cid), None)

    def words(self, but=""):
        return {c["cmd"] for c in self.items if c["cmd"] and c["id"] != but}

    def values(self):
        return {c["id"]: c["value"] for c in self.items}

    def edit(self, req, taken=()):
        """op : create {counter} | update {id, counter} | delete {id} | do {id, do, n}."""
        op = req.get("op")
        with self.lock:
            c = None if op == "create" else self.get(req.get("id"))
            if op != "create" and not c:
                raise ValueError("compteur introuvable, recharge la page")
            if op in ("create", "update"):
                new = clean(req.get("counter"), c)
                if new["cmd"] and new["cmd"] in set(taken) | self.words(new["id"]):
                    raise ValueError(f"!{new['cmd']} est déjà utilisée : choisis un autre mot")
                if any(x["name"].casefold() == new["name"].casefold() and x["id"] != new["id"] for x in self.items):
                    raise ValueError("un compteur a déjà ce nom")
                if new["reset_live"] and not (c or {}).get("reset_live"):
                    self.live_at = self.clock()  # activé maintenant : ne concerne que les prochains lives
                if c:
                    c.update(new)
                elif len(self.items) >= MAX:
                    raise ValueError(f"{MAX} compteurs maximum")
                else:
                    self.items.append(new)
                c = new
            elif op == "delete":
                self.items.remove(c)
            elif op == "do":
                return self.act(req)
            else:
                raise ValueError("opération inconnue")
            self._save()
            return c

    def act(self, a):
        with self.lock:
            c = self.get(a.get("id"))
            if not c:
                raise ValueError("compteur introuvable (supprimé ?) : modifie le bouton")
            do, n = a.get("do"), _int(a.get("n"), -LIMIT, LIMIT, 1)
            if do not in ("add", "set", "reset"):
                raise ValueError("action de compteur inconnue")
            c["value"] = max(-LIMIT, min(LIMIT, 0 if do == "reset" else n if do == "set" else c["value"] + n))
            self._save()
            return dict(c)

    def fill(self, msg):
        """« {compteur} » et « {compteur:Nom} » dans un message."""
        if "{compteur" not in str(msg).lower():
            return msg

        def one(m):
            name = (m.group(1) or "").strip().casefold()
            c = next((x for x in self.items if not name or x["name"].casefold() == name), None)
            return str(c["value"]) if c else "?"
        return VAR_RE.sub(one, msg)

    # ---- chat ----
    def line(self, line):
        p = commandes.parse(line) if self.words() else None
        if not p or not p[2].startswith("!"):
            return
        tags, _, text = p
        if tags.get("source-room-id") and tags["source-room-id"] != tags.get("room-id"):
            return
        m = re.match(r"^!(\w+)(.*)$", text.strip())
        c = next((x for x in self.items if x["cmd"] and x["cmd"] == m.group(1).lower()), None) if m else None
        if not c:
            return
        todo = order(m.group(2))
        if todo:
            if commandes.rank(tags.get("badges")) < NEED[c["level"]]:
                return
            c = self.act({"id": c["id"], "do": todo[0], "n": todo[1]})
        now = time.monotonic()
        if not todo and now - self.cool.get(c["id"], -1e9) < c["pause"]:
            return
        self.cool[c["id"]] = now
        if c["msg"]:
            msg = VAR_RE.sub(lambda v: str(c["value"]) if not v.group(1) else v.group(0), c["msg"].replace("{nom}", c["name"]))
            threading.Thread(target=self._say, args=(self.fill(msg).lstrip("/.!"),), daemon=True).start()

    def _say(self, msg):
        try:
            self.say(msg)
        except Exception as e:  # noqa: BLE001
            print(f"[compteurs] réponse impossible : {e}")

    # ---- nouveau live ----
    def tick(self):
        """Toutes les 20 s, seulement si un compteur se remet à zéro à chaque live."""
        if not any(c["reset_live"] for c in self.items):
            return
        on, start = self.live()
        if not on:
            return  # hors ligne, ou OBS ne répond pas
        with self.lock:
            if start - self.live_at > SAME_LIVE:
                for c in self.items:
                    if c["reset_live"]:
                        c["value"] = 0
                print("[compteurs] nouveau live : remise à zéro")
            self.live_at = self.clock()
            self._save()

    def start(self):
        def loop():
            while True:
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001
                    print(f"[compteurs] erreur : {e}")
                time.sleep(20)
        threading.Thread(target=loop, daemon=True).start()

    def view(self, cid):
        c = self.get(cid)
        return {k: c[k] for k in ("name", "icon", "color", "style", "font", "value")} if c else None
