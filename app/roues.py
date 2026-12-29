"""Roues de la chance à l'écran (OBS). data/roues.json : {"wheels": [...], "history": [30 derniers résultats]}.

Roue : {id, name, items [{t, w (chances 1-100), c (couleur), out (déjà sortie)}], secs (rotation), show (secondes d'affichage du
résultat), remove (retirer la case sortie), chat (message), cmd (commande du chat), level, pause, sound, font}.
Le résultat est tiré ICI (hasard du système) ; la page web/roue.html ne fait que l'animer à partir de l'âge du lancement :
même résultat partout, même si OBS recharge la source. Un lancement à la fois, les suivants attendent.
"""
import json
import os
import random
import re
import secrets
import threading
import time

import fichiers
import commandes
import langue
import polices

NEED = {**commandes.NEED, "streamer": commandes.RANKS["broadcaster"]}  # « streamer » : lui seul, pas les modérateurs
MAX_WHEELS, MAX_ITEMS, MAX_QUEUE = 20, 60, 10
ID_RE = re.compile(r"^[0-9a-f]{8}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
COLORS = ("#e5484d", "#f76b15", "#ffc53d", "#30a46c", "#12a594", "#0090ff", "#3e63dd", "#8e4ec6", "#d6409f")
_int = commandes._int
RNG = random.SystemRandom()


def one_line(v, n):
    return " ".join(str(v or "").split())[:n]


def color(i, n):
    """Couleur d'une case sans couleur : jamais la même que la voisine, même au raccord."""
    k = i % len(COLORS)
    return COLORS[4] if n > 1 and i == n - 1 and k == 0 else COLORS[k]


def clean(d, old=None):
    if not isinstance(d, dict):
        raise ValueError("roue invalide")
    name = one_line(d.get("name"), 40)
    if not name:
        raise ValueError("donne un nom à la roue (ex. Roue des défis)")
    raw = [i for i in d.get("items") or [] if isinstance(i, dict) and one_line(i.get("t"), 40)] if isinstance(d.get("items"), list) else []
    if not 2 <= len(raw) <= MAX_ITEMS:
        raise ValueError(f"il faut entre 2 et {MAX_ITEMS} cases")
    items = [{"t": one_line(i["t"], 40), "w": _int(i.get("w"), 1, 100, 1),
              "c": i["c"] if COLOR_RE.match(str(i.get("c") or "")) else color(n, len(raw)), "out": bool(i.get("out"))}
             for n, i in enumerate(raw)]
    cmd = str(d.get("cmd") or "").strip().lstrip("!").lower()
    if cmd and not commandes.NAME_RE.match(cmd):
        raise ValueError("commande invalide : un seul mot, sans espace (ex. roue)")
    chat = one_line(d.get("chat"), 400)
    if chat[:1] in ("/", ".", "!"):
        raise ValueError("le message ne peut pas commencer par / . ou !")
    return {"id": (old or {}).get("id") or secrets.token_hex(4), "name": name, "items": items,
            "secs": _int(d.get("secs"), 2, 20, 7), "show": _int(d.get("show"), 2, 60, 8), "remove": bool(d.get("remove")),
            "chat": chat, "cmd": cmd, "level": d.get("level") if d.get("level") in NEED else "mod",
            "pause": _int(d.get("pause"), 0, 3600, 30), "sound": d.get("sound", True) is not False, "font": polices.ref(d.get("font"))}


def pick(items):
    """Numéro de la case tirée, selon les chances."""
    return RNG.choices(range(len(items)), [i["w"] for i in items])[0]


class Wheels:
    def __init__(self, path, say=lambda m: None, streamer=lambda: ""):
        self.path, self.say, self.streamer = path, say, streamer
        self.lock = threading.RLock()
        self.spin, self.n, self.queue, self.cool = None, 0, [], {}
        self.error = None
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        self.wheels, self.history = [], [h for h in d.get("history") or [] if isinstance(h, dict)][-30:]
        for w in (d.get("wheels") or [])[:MAX_WHEELS]:
            try:
                self.wheels.append(clean(w, w))
            except (ValueError, AttributeError):
                pass

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"wheels": self.wheels, "history": self.history}, f, ensure_ascii=False, indent=1)
        fichiers.replace(tmp, self.path)

    def get(self, wid):
        return next((w for w in self.wheels if w["id"] == wid), None)

    def list(self):
        with self.lock:
            return json.loads(json.dumps(self.wheels))

    def words(self, but=None):
        """Commandes du chat déjà prises par les roues."""
        return {w["cmd"] for w in self.wheels if w["cmd"] and w["id"] != but}

    def edit(self, req, taken=()):
        """op : add {wheel} | update {id, wheel} | delete {id} | reset {id} (remet les cases sorties)
        | case {id, i, t, out} (sortir ou remettre une case) | addcase {id, t} | clear (historique)."""
        op = req.get("op")
        with self.lock:
            if op == "clear":
                self.history = []
                self._save()
                return None
            old = self.get(req.get("id"))
            if op != "add" and not old:
                raise ValueError("roue introuvable, recharge la page")
            if op in ("add", "update"):
                if op == "add" and len(self.wheels) >= MAX_WHEELS:
                    raise ValueError(f"{MAX_WHEELS} roues maximum")
                w = clean(req.get("wheel"), old if op == "update" else None)
                if w["cmd"] and w["cmd"] in set(taken) | self.words(w["id"]):
                    raise ValueError(f"!{w['cmd']} est déjà utilisée (commandes du chat, tirage ou autre roue)")
                if op == "add":
                    self.wheels.append(w)
                    old = w
                else:
                    old.update(w)
            elif op == "delete":
                self.wheels.remove(old)
            elif op == "reset":
                for i in old["items"]:
                    i["out"] = False
            elif op == "case":  # une seule case : la roue peut avoir changé entre-temps (case sortie, autre appareil)
                i, items = _int(req.get("i"), 0, MAX_ITEMS, 0), old["items"]
                if i >= len(items) or items[i]["t"] != req.get("t"):
                    raise ValueError("cette case a changé, réessaie")
                if req.get("out") and not any(not x["out"] for n, x in enumerate(items) if n != i):
                    raise ValueError("garde au moins une case")
                items[i]["out"] = bool(req.get("out"))
            elif op == "addcase":
                t = one_line(req.get("t"), 40)
                if not t:
                    raise ValueError("écris le texte de la case")
                if len(old["items"]) >= MAX_ITEMS:
                    raise ValueError(f"{MAX_ITEMS} cases maximum")
                n = len(old["items"])
                old["items"].append({"t": t, "w": 1, "c": COLORS[n % len(COLORS)], "out": False})
            else:
                raise ValueError("opération inconnue")
            self._save()
            return old

    # ---- Lancement ----
    def go(self, wid, who=""):
        """Fait tourner une roue. Bouton : refusé si ça tourne déjà ; viewer (who) : mis dans la file."""
        with self.lock:
            w = self.get(wid)
            if not w:
                raise ValueError("roue introuvable (supprimée ?) : modifie le bouton")
            if self.busy():
                if not who:
                    raise ValueError("une roue tourne déjà, attends le résultat")
                if len(self.queue) >= MAX_QUEUE:
                    raise ValueError("trop de lancements en attente")
                self.queue.append((wid, who))
                return
            if all(i["out"] for i in w["items"]):  # tout est sorti : on recommence
                for i in w["items"]:
                    i["out"] = False
            idx = [n for n, i in enumerate(w["items"]) if not i["out"]]
            items = [dict(w["items"][n]) for n in idx]
            win = pick(items)
            self._start(w["name"], items, win, w, lambda: self._result(wid, idx[win], items[win], who))

    def names(self, title, names, win, done, font="", secs=8, show=8):
        """Tirage au sort sur la roue : le gagnant est déjà choisi. done() est appelé quand la roue s'arrête."""
        with self.lock:
            if self.busy():
                raise ValueError("une roue tourne déjà, attends le résultat")
            self._start(title, [{"t": n, "w": 1, "c": color(i, len(names))} for i, n in enumerate(names)], win,
                        {"secs": secs, "show": show, "sound": True, "font": font}, done)

    def busy(self):
        s = self.spin
        return bool(s and time.monotonic() - s["t0"] < s["secs"] + s["show"])

    def rolling(self):
        """La roue tourne encore (le résultat n'est pas tombé)."""
        s = self.spin
        return bool(s and time.monotonic() - s["t0"] < s["secs"])

    def _start(self, title, items, win, w, done):
        self.n += 1
        self.spin = {"n": self.n, "title": title, "items": [{k: i[k] for k in ("t", "w", "c")} for i in items], "win": win,
                     "frac": RNG.uniform(0.12, 0.88), "turns": 5 + w["secs"] // 2, "secs": w["secs"], "show": w["show"],
                     "sound": w["sound"], "font": w["font"], "t0": time.monotonic()}
        n, end = self.n, done
        done = lambda: end() if self.spin and self.spin["n"] == n else None  # noqa: E731  (roue arrêtée entre-temps)
        for wait, fn in ((w["secs"], done), (w["secs"] + w["show"] + 0.6, self._next)):
            t = threading.Timer(wait, fn)
            t.daemon = True
            t.start()

    def stop(self):
        """Fin du mode test : la roue en cours ne donne pas de résultat."""
        with self.lock:
            self.spin, self.queue = None, []

    def _next(self):
        with self.lock:
            while self.queue and not self.busy():
                wid, who = self.queue.pop(0)
                try:
                    self.go(wid, who)
                except ValueError:
                    pass

    def _result(self, wid, i, item, who):
        with self.lock:
            w = self.get(wid)
            if not w:
                return
            if w["remove"] and i < len(w["items"]) and w["items"][i]["t"] == item["t"]:
                w["items"][i]["out"] = True
            self.history = (self.history + [{"t": int(time.time()), "wheel": w["name"], "result": item["t"], "who": who}])[-30:]
            try:
                self._save()
            except OSError as e:
                print(f"[roue] résultat non enregistré : {e}")
            msg = w["chat"]
        if msg:
            msg = msg.replace("{pseudo}", who or self.streamer() or "?").replace("{roue}", w["name"]).replace("{resultat}", item["t"])
            self.error = None
            try:
                self.say(msg.lstrip("/.!")[:500])
            except Exception as e:  # noqa: BLE001
                self.error = str(e)
                print(f"[roue] message non envoyé : {e}")

    def line(self, line):
        """Commande du chat (!roue), selon le niveau demandé."""
        if not self.words():
            return
        p = commandes.parse(line)
        if not p or not p[2].startswith("!"):
            return
        tags, login, text = p
        if tags.get("source-room-id") and tags["source-room-id"] != tags.get("room-id"):
            return  # chat partagé : message d'une autre chaîne
        word = (text[1:].split() or [""])[0].lower()
        w = next((x for x in self.wheels if x["cmd"] and x["cmd"] == word), None)
        if not w or commandes.rank(tags.get("badges")) < NEED[w["level"]]:
            return
        now = time.monotonic()
        if now - self.cool.get(w["id"], -1e9) < w["pause"]:
            return
        self.cool[w["id"]] = now
        self.go(w["id"], one_line((tags.get("display-name") or login).replace("\\s", " "), 40))

    def view(self, preview=False, wid=""):
        """Ce que la page affiche. preview : une roue immobile quand rien ne tourne."""
        with self.lock:
            s = self.spin
            if s:
                age = time.monotonic() - s["t0"]
                if age < s["secs"] + s["show"]:
                    return {**{k: v for k, v in s.items() if k != "t0"}, "age": round(age, 3)}
            w = (self.get(wid) or (self.wheels[0] if self.wheels else None)) if preview else None
            if not w:
                return {"n": 0, "idle": preview, "title": langue.tv("Roue"), "items": [{"t": langue.tv(t), "w": 1, "c": COLORS[n]} for n, t in
                        enumerate(("Défi", "Gage", "Cadeau", "Question", "Mini-jeu", "Rien"))] if preview else [], "font": ""}
            left = [i for i in w["items"] if not i["out"]] or w["items"]
            return {"n": 0, "idle": True, "title": w["name"], "items": [{k: i[k] for k in ("t", "w", "c")} for i in left], "font": w["font"]}


def clean_action(a):
    if not ID_RE.match(str(a.get("id") or "")):
        raise ValueError("choisis la roue")
    return {"type": "wheel", "id": a["id"]}
