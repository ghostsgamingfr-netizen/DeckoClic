"""
Fidélité : à combien de lives chaque viewer Twitch est venu. Une venue = au moins un message pendant le live, comptée une fois par live.

config.json « fidelite » : {on, cmd (vide = pas de commande), other (!fidelite @quelquun), pause (s, pour tous), each (s, par personne), msg, msg0, reg, ignore}
  msg / msg0 : réponses ({pseudo}, {lives} = « 12 lives », {n}, {total}, {depuis}) ; msg0 = personne jamais comptée ; vide = pas de réponse.
  reg : à partir de combien de lives on est un « habitué » (rubrique du générique de fin).
data/fidelite.json : {"live_at": dernière fois vu en live, "live": numéro du live, "since": début du comptage,
  "people": {identifiant Twitch: {w: pseudo, n: lives, l: dernier live compté, f: 1re fois, t: dernière fois}}}. Seulement sur ce PC.
"""
import json
import os
import re
import threading
import time
import unicodedata

import fichiers
import langue
import commandes
import evenements

KEEP = 30000       # personnes retenues ; au-delà, on oublie celles venues une seule fois, les plus anciennes d'abord
SAME_LIVE = 1800   # live relancé moins de 30 min après : le même
MIN_LIVE = 120     # un essai de moins de 2 min n'est pas un live
MSG = "{pseudo}, déjà {lives} avec nous ! 💜"
MSG0 = "{pseudo}, aucun live compté pour l'instant : écris dans le chat pendant un live !"


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return d


def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def plain(w):
    """« Fidélité » → « fidelite » : la commande marche avec ou sans accents."""
    return "".join(c for c in unicodedata.normalize("NFD", str(w).lower()) if not unicodedata.combining(c))


def clean(c, strict=False):
    c = c if isinstance(c, dict) else {}
    cmd = _line(c.get("cmd", langue.d("fidelite")), 26).lstrip("!").lower()
    if cmd and not re.match(r"^\w{1,25}$", cmd):
        if strict:
            raise ValueError("la commande du chat : un seul mot, sans espace (ex. fidelite)")
        cmd = "fidelite"
    msgs = {}
    for k, d in (("msg", MSG), ("msg0", MSG0)):
        msgs[k] = _line(c.get(k, langue.d(d)), 400)
        if msgs[k].startswith(("/", ".", "!")):
            if strict:
                raise ValueError("la réponse ne peut pas commencer par / . ou !")
            msgs[k] = d
    return {"on": bool(c.get("on")), "cmd": cmd, "other": c.get("other", True) is not False, "pause": _int(c.get("pause"), 0, 3600, 5),
            "each": _int(c.get("each"), 0, 86400, 60), **msgs, "reg": _int(c.get("reg"), 2, 1000, 5), "ignore": _line(c.get("ignore"), 500)}


class Loyalty:
    def __init__(self, path, config, live, channel, say, clock=time.time):
        """live() → (True / False / None si OBS ne répond pas, début du live) ; channel() = le streamer ; say(message) dans le chat."""
        self.path, self.config, self.live_fn, self.channel, self.say, self.clock = path, config, live, channel, say, clock
        self.lock, self.real = threading.RLock(), None
        self.load()

    def load(self):
        with self.lock:
            self.on, self.wait, self.dirty, self.saved, self.cool = False, {}, False, 0, {}
            try:
                with open(self.path, encoding="utf-8") as f:
                    d = json.load(f)
                self.live_at, self.live, self.since = float(d["live_at"]), int(d["live"]), float(d["since"])
                self.people = {str(i): {"w": _line(x["w"], 40), "n": _int(x["n"], 1, 99999, 1), "l": int(x["l"]), "f": int(x["f"]), "t": int(x["t"])} for i, x in d["people"].items()}
            except FileNotFoundError:
                self.live_at, self.live, self.since, self.people = 0.0, 0, 0.0, {}
            except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:
                print(f"[fidélité] fichier illisible, gardé à côté (.abime) : {e}")
                try:
                    fichiers.replace(self.path, self.path + ".abime")
                except OSError:
                    pass
                self.live_at, self.live, self.since, self.people = 0.0, 0, 0.0, {}

    def cfg(self):
        return clean(self.config().get("fidelite"))

    def words(self):
        c = self.cfg()
        return {c["cmd"], plain(c["cmd"])} if c["on"] and c["cmd"] else set()

    def _save(self):
        with self.lock:
            if self.real:
                return  # mode test : rien n'est écrit
            if len(self.people) > KEEP:
                old = sorted(self.people, key=lambda i: (self.people[i]["n"] > 1, self.people[i]["t"]))
                for i in old[:len(self.people) - KEEP]:
                    del self.people[i]
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"live_at": self.live_at, "live": self.live, "since": self.since, "people": self.people}, f, ensure_ascii=False, separators=(",", ":"))
            fichiers.replace(tmp, self.path)
            self.dirty, self.saved = False, self.clock()

    # ---- venues ----
    def _no(self, c):
        return {x.strip().lstrip("@").lower() for x in c["ignore"].split(",") if x.strip()} | evenements.BOTS | {str(self.channel() or "").lower()}

    def _seen(self, uid, who, t):
        x = self.people.get(uid)
        if not x:
            n = 0
            if self.real:  # mode test : les vrais gardent leur nombre, les faux viewers en reçoivent un au hasard
                n = self.real[0].get(uid, {}).get("n") or (sum(map(ord, uid)) * 7 % 24 if uid.startswith("test-") else 0)
            x = self.people[uid] = {"w": who, "n": n, "l": 0, "f": int(t), "t": int(t)}
        x["w"], x["t"] = who, int(t)
        if x["l"] != self.live:
            x["n"], x["l"] = x["n"] + 1, self.live
        self.dirty = True

    def line(self, line):
        """Chaque message du chat Twitch."""
        if " PRIVMSG #" not in line:
            return
        c = self.cfg()
        p = commandes.parse(line) if c["on"] else None
        if not p:
            return
        tags, login, text = p
        if tags.get("source-room-id") and tags["source-room-id"] != tags.get("room-id"):
            return
        who = _line((tags.get("display-name") or login).replace("\\s", " "), 40)
        uid = tags.get("user-id")
        if uid and "broadcaster/" not in (tags.get("badges") or "") and login not in self._no(c):
            with self.lock:
                if self.on:
                    self._seen(uid, who, self.clock())
                elif len(self.wait) < 5000:  # pas encore sûr d'être en live : décidé dans tick()
                    self.wait[uid] = (who, self.clock())
        m = re.match(r"^!(\w+)(?:\s+@?(\w{1,40}))?", text.strip())
        if m and c["cmd"] and plain(m.group(1)) == plain(c["cmd"]):
            self._answer(c, uid, who, m.group(2) if c["other"] else None)

    def _answer(self, c, uid, who, target):
        now = time.monotonic()
        with self.lock:
            if now - self.cool.get("", -1e9) < c["pause"] or now - self.cool.get(uid, -1e9) < c["each"]:
                return
            x = self.people.get(uid)
            if target and target.lower() != who.lower():
                x, who = next((v for v in self.people.values() if v["w"].lower() == target.lower()), None), target
            msg = self.text(c, x, who)
            if not msg:
                return
            self.cool = {k: t for k, t in self.cool.items() if now - t < c["each"]}
            self.cool[""] = self.cool[uid] = now
        threading.Thread(target=self._say, args=(msg,), daemon=True).start()

    def text(self, c, x, who):
        n = x["n"] if x else 0
        day = lambda t: time.strftime("%d/%m/%Y", time.localtime(t))  # noqa: E731
        v = {"pseudo": x["w"] if x else who, "lives": langue.tv(f"{n} live" + ("s" if n > 1 else "")), "n": str(n), "total": str(max(self.live, n)),
             "depuis": day(x["f"] if x else self.since or self.clock())}
        return re.sub(r"\{(pseudo|lives|n|total|depuis)\}", lambda m: v[m.group(1)], c["msg"] if n else c["msg0"]).lstrip("/.!")[:500]

    def _say(self, msg):
        try:
            self.say(msg)
        except Exception as e:  # noqa: BLE001
            print(f"[fidélité] réponse impossible : {e}")

    def tick(self):
        """Toutes les 20 s : est-on en live, est-ce un nouveau live ?"""
        if self.real:
            return
        if not self.cfg()["on"]:
            with self.lock:
                self.on, self.wait = False, {}
            return
        on, start = self.live_fn()
        with self.lock:
            now = self.clock()
            if self.real:
                return  # un test vient de commencer
            if not self.since:
                self.since, self.dirty = now, True
            if on:
                new = not self.live or start - self.live_at > SAME_LIVE
                if new and now - start < MIN_LIVE:
                    return  # peut-être un simple essai : les messages attendent
                if new:
                    self.live += 1
                    print(f"[fidélité] nouveau live (n° {self.live})")
                self.on, self.live_at, self.dirty = True, now, True
                for uid, (who, t) in self.wait.items():
                    if t >= start - 5:
                        self._seen(uid, who, t)
                self.wait = {}
            elif on is False:
                self.on, self.wait = False, {}
            else:  # OBS ne répond pas : on attend de savoir
                self.on = False
            if self.dirty and now - self.saved >= 15:
                self._save()

    # ---- mode test : une copie à part, le fichier n'est jamais touché ----
    def begin(self):
        with self.lock:
            if not self.real:
                self.real = (self.people, self.live, self.live_at, self.since, self.on, self.wait, self.dirty, self.cool)
                self.people, self.live, self.on, self.wait, self.cool = {}, self.live + 1, True, {}, {}

    def end(self):
        with self.lock:
            if self.real:
                self.people, self.live, self.live_at, self.since, self.on, self.wait, self.dirty, self.cool = self.real
                self.real = None

    # ---- interface ----
    def regulars(self):
        """Habitués présents pendant ce live (ou le dernier), pour le générique de fin."""
        c = self.cfg()
        if not c["on"]:
            return {}
        with self.lock:
            return {i: {"w": x["w"], "n": x["n"], "t": x["t"]} for i, x in self.people.items() if x["l"] == self.live and x["n"] >= c["reg"]}

    def edit(self, req):
        """op : set {id, n} | delete {id} | clear."""
        op, uid = req.get("op"), str(req.get("id") or "")
        with self.lock:
            if self.real:
                raise ValueError("arrête d'abord le mode test")
            if op == "clear":
                self.people, self.live, self.live_at, self.on, self.wait, self.since = {}, 0, 0.0, False, {}, self.clock()
            elif uid not in self.people:
                raise ValueError("personne introuvable, recharge la page")
            elif op == "delete":
                del self.people[uid]
            elif op == "set":
                self.people[uid]["n"] = _int(req.get("n"), 1, 99999, self.people[uid]["n"])
            else:
                raise ValueError("opération inconnue")
            self._save()

    def status(self, q=""):
        c, q = self.cfg(), _line(q, 40).lstrip("@").lower()
        no = self._no(c)
        with self.lock:
            lst = [{"id": i, "w": x["w"], "n": x["n"], "t": x["t"]} for i, x in self.people.items() if x["w"].lower() not in no]
            out = {"cfg": c, "people": len(lst), "lives": self.live, "since": self.since, "now": sum(1 for x in self.people.values() if x["l"] == self.live) if self.on else None,
                   "regulars": sum(1 for x in lst if x["n"] >= c["reg"]), "test": bool(self.real)}
        if q:
            lst = [x for x in lst if q in x["w"].lower()]
        lst.sort(key=lambda x: (-x["n"], -x["t"]))
        return {**out, "top": lst[:20], "found": len(lst)}

    def start(self):
        def loop():
            while True:
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001
                    print(f"[fidélité] erreur : {e}")
                time.sleep(20)
        threading.Thread(target=loop, daemon=True).start()
