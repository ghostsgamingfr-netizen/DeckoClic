"""Tirage au sort dans le chat Twitch : les viewers écrivent le mot-clé (ex. !participer), le PC tire un gagnant au hasard.

Réglages : config.json « tirage » (clean()). Participants et gagnants : data/tirage.json (gardés après un redémarrage, jamais
dans les sauvegardes). Une personne = son identifiant Twitch, une seule participation. Page OBS : web/tirage.html.
"""
import json
import os
import random
import threading
import time

import commandes
import polices
from evenements import BOTS
from roues import COLOR_RE, one_line

_int = commandes._int
LEVELS = {"all": None, "sub": ("subscriber", "founder"), "vip": ("vip",), "subvip": ("subscriber", "founder", "vip")}
DEFAULT = {"word": "participer", "lot": "", "level": "all", "mins": 0, "ignore": "", "confirm": 0, "auto": False, "wheel": False,
           "color": "#9146ff", "font": "", "on_msgs": True, "remind": 0,
           "msg_open": "🎁 Tirage au sort : {lot} ! Écris !{mot} dans le chat pour participer.",
           "msg_remind": "🎁 Le tirage est toujours ouvert ({lot}) : écris !{mot} pour participer. Déjà {n} participants !",
           "msg_win": "🎉 Bravo @{pseudo}, tu gagnes {lot} !"}
MAX_PEOPLE = 20000
WHEEL_NAMES = 24     # pseudos visibles sur la roue ; tous les participants gardent leur chance
SHOW = 20            # secondes d'affichage d'un gagnant
DO = ("toggle", "open", "close", "draw", "redraw")
RNG = random.SystemRandom()


def clean(c):
    c = c if isinstance(c, dict) else {}
    word = str(c.get("word", DEFAULT["word"]) or "").strip().lstrip("!").lower()
    if not commandes.NAME_RE.match(word):
        raise ValueError("mot-clé invalide : un seul mot, sans espace (ex. participer)")
    out = {"word": word, "lot": one_line(c.get("lot"), 80), "level": c.get("level") if c.get("level") in LEVELS else "all",
           "mins": _int(c.get("mins"), 0, 240, 0), "ignore": one_line(c.get("ignore"), 500), "confirm": _int(c.get("confirm"), 0, 600, 0),
           "remind": _int(c.get("remind"), 0, 60, 0), "font": polices.ref(c.get("font")),
           "color": c["color"] if COLOR_RE.match(str(c.get("color") or "")) else DEFAULT["color"]}
    for k in ("auto", "wheel", "on_msgs"):
        out[k] = bool(c.get(k, DEFAULT[k]))
    for k in ("msg_open", "msg_remind", "msg_win"):
        out[k] = one_line(c.get(k, DEFAULT[k]), 400)
        if out[k][:1] in ("/", ".", "!"):
            raise ValueError("les messages ne peuvent pas commencer par / . ou !")
    return out


def allowed(level, badges):
    need = LEVELS[level]
    return need is None or bool({b.split("/")[0] for b in str(badges or "").split(",")} & set(need))


class Giveaway:
    def __init__(self, path, config, say, connected, wheels):
        """config() → config.json ; say(message) ; connected() = le chat est lu ; wheels = Wheels (gagnant sur la roue)."""
        self.path, self.config, self.say, self.connected, self.wheels = path, config, say, connected, wheels
        self.lock = threading.RLock()
        self.s = {"open": False, "t0": 0, "ends": 0, "people": {}, "winners": []}
        self.drawing, self.dirty, self.error, self.hello, self.reminded = False, False, None, 0, 0
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d.get("people"), dict) and isinstance(d.get("winners"), list):
                self.s.update({k: d.get(k, v) for k, v in self.s.items()})
                self.reminded = time.time()
        except (OSError, ValueError, AttributeError):
            pass

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def cfg(self):
        try:
            return clean(self.config().get("tirage"))
        except ValueError:
            return clean({})

    def wanted(self):
        """Faut-il lire le chat ?"""
        return bool(self.s["open"] or any(w["state"] == "wait" for w in self.s["winners"]))

    def _say(self, msg, c, who="", n=None):
        if not c["on_msgs"] or not msg:
            return
        msg = msg.replace("{pseudo}", who).replace("{lot}", c["lot"] or "un cadeau").replace("{mot}", c["word"])
        msg = msg.replace("{n}", str(len(self.s["people"]) if n is None else n)).lstrip("/.!")[:500]

        def send():
            try:
                self.say(msg)
                self.error = None
            except Exception as e:  # noqa: BLE001
                self.error = f"message non envoyé : {e}"
                print(f"[tirage] {self.error}")
        threading.Thread(target=send, daemon=True).start()

    # ---- Commandes (boutons, ⚙️) ----
    def act(self, do, uid=None):
        if do == "toggle":
            do = "close" if self.s["open"] else "open"
        with self.lock:
            c, now = self.cfg(), time.time()
            if self.drawing and do != "close":
                raise ValueError("le tirage est en cours, attends le gagnant")
            if do == "open":  # nouveau tirage
                self.s = {"open": True, "t0": now, "ends": now + c["mins"] * 60 if c["mins"] else 0, "people": {}, "winners": []}
                self.hello, self.reminded = now, now  # message d'ouverture quand le chat est vraiment lu
            elif do == "resume":
                self.s.update(open=True, ends=0)
                self.reminded = now
            elif do == "close":
                self.s["open"], self.hello = False, 0
            elif do in ("draw", "redraw"):
                if do == "redraw":  # le dernier gagnant est absent
                    if not self.s["winners"]:
                        raise ValueError("personne n'a encore été tiré")
                    self.s["winners"][-1]["state"] = "absent"
                self._draw(c)
            elif do == "clear":
                self.s = {"open": False, "t0": 0, "ends": 0, "people": {}, "winners": []}
            elif do == "kick":
                self.s["people"].pop(str(uid), None)
            else:
                raise ValueError("action de tirage inconnue")
            self.save()

    def _draw(self, c):
        won = {w["id"] for w in self.s["winners"]}
        left = [u for u in self.s["people"] if u not in won]
        if not left:
            raise ValueError("personne à tirer : aucun participant" if not self.s["people"] else "tous les participants ont déjà été tirés")
        uid = RNG.choice(left)
        name = self.s["people"][uid]
        if not c["wheel"]:
            return self._won(uid, name, c)
        others = RNG.sample([u for u in left if u != uid], min(WHEEL_NAMES - 1, len(left) - 1))
        ids = others + [uid]
        RNG.shuffle(ids)
        self.wheels.names(c["lot"] or "Tirage au sort", [self.s["people"][u] for u in ids], ids.index(uid),
                          lambda: self._stopped(uid, name, c), c["font"])
        self.drawing = True

    def _stopped(self, uid, name, c):
        with self.lock:
            self.drawing = False
            self._won(uid, name, c)
            self.save()

    def _won(self, uid, name, c):
        now = time.time()
        self.s["winners"].append({"id": uid, "name": name, "t": now, "state": "wait" if c["confirm"] else "ok",
                                  "until": now + c["confirm"] if c["confirm"] else 0})
        more = f" Écris un message dans le chat dans les {c['confirm']} secondes." if c["confirm"] else ""
        self._say(c["msg_win"] + more if c["msg_win"] else "", c, name)

    # ---- Chat ----
    def line(self, line):
        if not self.wanted():
            return
        p = commandes.parse(line)
        if not p:
            return
        tags, login, text = p
        if tags.get("source-room-id") and tags["source-room-id"] != tags.get("room-id"):
            return  # chat partagé : message d'une autre chaîne
        uid = tags.get("user-id") or login
        with self.lock:
            for w in self.s["winners"]:
                if w["state"] == "wait" and w["id"] == uid and time.time() < w["until"]:
                    w.update(state="ok", t=time.time())
                    self.dirty = True
            if not self.s["open"] or uid in self.s["people"] or not text.startswith("!"):
                return
            c = self.cfg()
            if (text[1:].split() or [""])[0].lower() != c["word"]:
                return
            badges = tags.get("badges")
            no = {x.strip().lstrip("@").lower() for x in c["ignore"].split(",") if x.strip()} | BOTS
            if "broadcaster/" in str(badges) or login in no or not allowed(c["level"], badges) or len(self.s["people"]) >= MAX_PEOPLE:
                return
            self.s["people"][uid] = one_line((tags.get("display-name") or login).replace("\\s", " "), 40) or login
            self.dirty = True

    # ---- Fil ----
    def _run(self):
        while True:
            time.sleep(1)
            try:
                self.tick()
            except Exception as e:  # noqa: BLE001
                print(f"[tirage] erreur : {e}")

    def tick(self):
        with self.lock:
            now, c = time.time(), self.cfg()
            if self.hello and (self.connected() or now - self.hello > 30):
                self.hello = 0
                self._say(c["msg_open"], c)
            if self.s["open"] and self.s["ends"] and now >= self.s["ends"]:
                self.s["open"], self.dirty = False, True
            if self.s["open"] and c["remind"] and not self.hello and now - self.reminded >= c["remind"] * 60:
                self.reminded = now
                self._say(c["msg_remind"], c)
            for w in self.s["winners"]:
                if w["state"] == "wait" and now >= w["until"]:
                    w["state"], self.dirty = "absent", True
                    if c["auto"] and not self.drawing:
                        try:
                            self._draw(c)
                        except ValueError as e:
                            self.error = str(e)
                    break
            if self.dirty:
                self.save()

    def save(self):
        self.dirty = False
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.s, f, ensure_ascii=False)
        os.replace(tmp, self.path)

    # ---- Affichage ----
    def view(self):
        """Pour la page OBS."""
        with self.lock:
            c, now = self.cfg(), time.time()
            w = next((w for w in reversed(self.s["winners"]) if w["state"] == "wait" or w["state"] == "ok" and now - w["t"] < SHOW), None)
            return {"open": self.s["open"], "word": c["word"], "lot": c["lot"], "count": len(self.s["people"]), "drawing": self.drawing,
                    "left": max(0, round(self.s["ends"] - now)) if self.s["open"] and self.s["ends"] else None, "color": c["color"], "font": c["font"],
                    "winner": {"name": w["name"], "left": max(0, round(w["until"] - now)) if w["state"] == "wait" else None} if w and not self.drawing else None}

    def status(self):
        """Pour ⚙️ et l'en-tête."""
        with self.lock:
            return {**self.view(), "cfg": self.cfg(), "error": self.error, "connected": bool(self.connected()),
                    "people": [{"id": u, "name": n} for u, n in list(self.s["people"].items())[-300:][::-1]],
                    "winners": [{"name": w["name"], "state": w["state"]} for w in self.s["winners"]]}


def clean_action(a):
    if a.get("do") not in DO:
        raise ValueError("action de tirage inconnue")
    return {"type": "giveaway", "do": a["do"]}
