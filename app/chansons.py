"""
Demandes de chansons : un évènement que le streamer ouvre et ferme. Les viewers écrivent « !sr <lien YouTube> » dans le chat Twitch,
la chanson entre dans une file et joue dans OBS (page web/chansons.html, source à part : elle a ses propres pistes audio).

config.json « chansons » : clean(). État : data/chansons.json (file, lecture en cours), jamais dans les sauvegardes.
La vidéo est lue par le lecteur intégré officiel de YouTube : rien n'est téléchargé, les pubs ne sont ni bloquées ni sautées.
Par défaut (choix de l'utilisateur, 29/12/2026) la source est posée hors de l'image d'OBS : les viewers n'ont que le son. « show » la montre.
Titre et durée viennent de la page publique de la vidéo (sans compte ; si YouTube la change, le lecteur donne la durée lui-même).

⚠️ YouTube refuse la plupart des clips quand la page du lecteur est ouverte par une adresse IP (erreur 150) : il faut un nom
(« localhost », nom du PC). La page cherche elle-même le nom du PC qui marche (hosts(), /chansons/ici).
"""
import json
import os
import re
import secrets
import socket
import threading
import time
import urllib.parse

import commandes
import fichiers
import langue
import marque
import polices
import youtube
from evenements import BOTS

_int = commandes._int
SOURCE = marque.source("Demandes de chansons")
LINK_RE = re.compile(r"(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?(?:[^\s#]*&)?v=|shorts/|live/|embed/))([\w-]{11})(?![\w-])", re.I)
ID_RE = re.compile(r"^[\w-]{11}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
DO = ("toggle", "open", "close", "pause", "next", "stop", "louder", "quieter")
CMDS = {"cmd": "sr", "cmd_song": "musique", "cmd_queue": "file", "cmd_cancel": "annuler", "cmd_skip": "skip", "cmd_next": "suivant"}
MSGS = {
    "msg_open": "🎧 Les demandes de chansons sont ouvertes ! Écris !{commande} suivi d'un lien YouTube ({max} maximum).",
    "msg_remind": "🎧 Envie d'une chanson ? Écris !{commande} suivi d'un lien YouTube ({max} maximum). {n} dans la file.",
    "msg_close": "🎧 Les demandes de chansons sont fermées, merci à tous !",
    "msg_ok": "@{pseudo} « {titre} » est ajoutée ({duree}), place {place} dans la file.",
    "msg_wait": "@{pseudo} « {titre} » est bien reçue, elle attend d'être validée.",
    "msg_no": "@{pseudo} demande refusée : {raison}.",
    "msg_play": "",
    "msg_song": "🎵 En ce moment : {titre}, demandée par {pseudo}.",
}
DEFAULT = {**CMDS, **MSGS, "max": 600, "size": 30, "each": 2, "wait": 0, "again": 60, "level": "all", "approve": False, "votes": 5, "reward": "",
           "words": "", "ignore": "", "remind": 10, "on_msgs": True, "volume": 50, "tracks": [6], "show": False, "card": True, "light": True, "color": "#9146ff", "font": ""}
HIDDEN = (356, 200)  # « show » non coché (par défaut) : son seulement ; petite source posée hors de l'image d'OBS, le lecteur y reste entier
FPS = {True: 15, False: 30}  # « light » : images par seconde de la source OBS (la vidéo, elle, suit la taille du lecteur : voir chansons.html)
SPOT = {"x": 1380, "y": 620, "w": 510, "h": 380}  # place de départ : en bas à droite
LEASE = 5          # secondes : une seule page joue à la fois (OBS), les autres attendent
STALE = 1800       # programme fermé plus longtemps : on ne relance pas la musique tout seul
HISTORY = 50


class Refused(Exception):
    """Demande refusée ; le texte (français) est la raison donnée au viewer."""


def one_line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def clock(s):
    s = max(0, int(s or 0))
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


def words_of(c):
    return [c[k] for k in CMDS if c[k]]


def clean(c):
    c = c if isinstance(c, dict) else {}
    out = {}
    for k, d in CMDS.items():
        w = str(c.get(k, langue.d(d)) or "").strip().lstrip("!").lower()
        if (w or k == "cmd") and not commandes.NAME_RE.match(w):
            raise ValueError("commande invalide : un seul mot, sans espace (ex. sr)")
        out[k] = w
    if len(set(words_of(out))) < len(words_of(out)):
        raise ValueError("deux commandes ont le même nom")
    for k, d in MSGS.items():
        out[k] = one_line(c.get(k, langue.d(d) if d else ""), 400)
        if out[k][:1] in ("/", ".", "!"):
            raise ValueError("les messages ne peuvent pas commencer par / . ou !")
    for k, lo, hi in (("max", 30, 7200), ("size", 1, 200), ("each", 0, 50), ("wait", 0, 3600), ("again", 0, 1440), ("votes", 0, 500), ("remind", 0, 240), ("volume", 0, 100)):
        out[k] = _int(c.get(k), lo, hi, DEFAULT[k])
    out["level"] = c.get("level") if c.get("level") in commandes.LEVELS else "all"
    for k in ("approve", "on_msgs", "show", "card", "light"):
        out[k] = bool(c.get(k, DEFAULT[k]))
    out["reward"], out["words"], out["ignore"] = one_line(c.get("reward"), 60), one_line(c.get("words"), 1000), one_line(c.get("ignore"), 500)
    tracks = c.get("tracks")
    out["tracks"] = sorted({t for t in tracks if type(t) is int and 1 <= t <= 6}) if isinstance(tracks, list) else []
    out["tracks"] = out["tracks"] or list(DEFAULT["tracks"])
    out["color"] = c["color"] if COLOR_RE.match(str(c.get("color") or "")) else DEFAULT["color"]
    out["font"] = polices.ref(c.get("font"))
    return out


def video_id(text):
    """Vidéo d'un message : lien YouTube, ou identifiant seul (utile si Twitch bloque les liens). None = rien de reconnu."""
    m = LINK_RE.search(str(text or ""))
    if m:
        return m.group(1)
    first = (str(text or "").split() or [""])[0]
    return first if ID_RE.match(first) else None


def look(vid):
    """{id, title, author, secs} d'une vidéo, d'après sa page publique. Refused si elle ne peut pas jouer hors de YouTube."""
    try:
        html = youtube._get(f"{youtube.BASE}/watch?v={vid}&hl=fr")[1]
    except youtube.YouTubeError as e:
        raise Refused("vidéo introuvable" if "introuvable" in str(e) else "YouTube ne répond pas, réessaie") from e
    m = re.search(r"ytInitialPlayerResponse\s*=\s*(?=\{)", html)
    try:
        d = json.JSONDecoder().raw_decode(html, m.end())[0] if m else {}
    except ValueError:
        d = {}
    v, p = d.get("videoDetails") or {}, d.get("playabilityStatus") or {}
    if not v and not p:  # YouTube a changé sa page : titre seul, le lecteur donnera la durée
        try:
            o = json.loads(youtube._get(f"{youtube.BASE}/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}", safe=""))[1])
            return {"id": vid, "title": one_line(o.get("title"), 120) or vid, "author": one_line(o.get("author_name"), 80), "secs": 0}
        except (youtube.YouTubeError, ValueError, AttributeError) as e:
            raise Refused("vidéo introuvable") from e
    if v.get("isLive"):
        raise Refused("les lives ne sont pas acceptés")
    if p.get("status") == "LOGIN_REQUIRED" or p.get("status") == "AGE_CHECK_REQUIRED":
        raise Refused("vidéo privée ou réservée aux adultes")
    if p.get("status") != "OK":
        raise Refused("vidéo introuvable")
    if p.get("playableInEmbed") is False:
        raise Refused("cette vidéo ne peut être lue que sur YouTube")
    try:
        secs = int(v.get("lengthSeconds") or 0)
    except (TypeError, ValueError):
        secs = 0
    return {"id": vid, "title": one_line(v.get("title"), 120) or vid, "author": one_line(v.get("author"), 80), "secs": max(0, secs)}


def hosts(ip):
    """Noms à essayer pour ouvrir le lecteur autrement que par une adresse IP. ip = appareil qui demande."""
    n = socket.gethostname().strip().lower()
    n = n if re.match(r"^[a-z0-9-]{1,63}$", n) else ""
    return (["localhost"] if ip in ("127.0.0.1", "::1") else []) + ([n, n + ".local"] if n else [])


class Songs:
    def __init__(self, path, config, say, live=lambda: None, connected=lambda: False, find=look):
        """config() → config.json ; say(message) écrit dans le chat ; live() → True / False / None ; connected() = chat Twitch lu ; find(id) → vidéo."""
        self.path, self.config, self.say, self.live, self.connected, self.find = path, config, say, live, connected, find
        self.lock, self.carry = threading.RLock(), lambda fn: fn  # carry : une demande faite pendant le mode test reste un essai
        self.s = self._blank()
        self.on_play = None      # une chanson commence (server.py : la source est-elle bien dans la scène ?)
        self.visible = lambda: True  # lecteur affiché dans la scène en cours ? (studio)
        self.hello = self.reminded = self.was_live = self.live_at = self.off = 0
        self.jobs, self.out, self.busy, self.sent, self.mute = [], [], 0, 0, {}
        self.player = {"c": "", "at": 0, "t": 0, "d": 0, "err": "", "ip": False}
        self.error, self.dirty = None, False
        self._load()

    @staticmethod
    def _blank():
        return {"open": False, "paused": False, "cur": None, "queue": [], "wait": [], "hist": [], "votes": [], "last": {}, "n": 0}

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            old = time.time() - os.stat(self.path).st_mtime > STALE
            if not all(isinstance(d.get(k), list) for k in ("queue", "wait", "hist")):
                return
            self.s.update({k: d.get(k, v) for k, v in self.s.items()})
            if self.s["cur"]:  # le programme a été fermé pendant une chanson : elle reprend du début
                self.s["queue"].insert(0, self.s["cur"])
                self.s["cur"] = None
            if old:
                self.s.update(open=False, paused=True)
            self.reminded = time.time()
        except (OSError, ValueError, AttributeError, TypeError):
            pass

    def save(self):
        self.dirty = False
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.s, f, ensure_ascii=False)
        fichiers.replace(tmp, self.path)

    _save = save  # annuler.item()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        threading.Thread(target=self._work, daemon=True).start()
        threading.Thread(target=self._send, daemon=True).start()

    def restore(self, s):
        """Fin du mode test : remet la file d'avant. Le numéro de lecture avance toujours, sinon la page garderait la vidéo du test."""
        with self.lock:
            s["n"] = max(s.get("n", 0), self.s["n"]) + 1
            if s["cur"]:
                s["cur"]["n"] = s["n"]
            self.s, self.hello, self.error, self.reminded = s, 0, None, time.time()
            self.jobs.clear()
            self.out.clear()
            self.player.update(t=0, d=0, err="")
            self.save()

    # ---- Réglages ----
    def cfg(self):
        try:
            return clean(self.config().get("chansons"))
        except ValueError:
            return clean({})

    def used(self):
        return isinstance(self.config().get("chansons"), dict)

    def words(self):
        """Mots du chat réservés, seulement quand la fonction a déjà servi (sinon « !musique » resterait pris pour rien)."""
        return set(words_of(self.cfg())) if self.used() else set()

    def active(self):
        return bool(self.s["open"] or self.s["cur"] or self.s["queue"] or self.s["wait"])

    def wanted(self):
        """Faut-il lire le chat ?"""
        return self.active() or self.used()  # même fermé : un modérateur peut écrire « !sr on »

    def points(self):
        return bool(self.s["open"] and self.cfg()["reward"])

    # ---- Messages dans le chat (un toutes les 1,2 s, 10 en attente : Twitch bloque un compte trop bavard) ----
    def tell(self, key, c, **v):
        text = c.get(key) or ""
        if not text or not c["on_msgs"]:
            return
        for k, x in {"commande": c["cmd"], "max": clock(c["max"]), "n": len(self.s["queue"]), **v}.items():
            text = text.replace("{" + k + "}", str(x))
        with self.lock:
            if len(self.out) < 10:
                self.out.append(self.carry(lambda m=text.lstrip("/.! ")[:500]: self.say(m)))

    def _send(self):
        while True:
            time.sleep(0.2)
            if not self.out or time.monotonic() - self.sent < 1.2:
                continue
            fn = self.out.pop(0)
            try:
                fn()
                self.error = None
            except Exception as e:  # noqa: BLE001
                self.error = f"message non envoyé : {e}"
                print(f"[chansons] {self.error}")
            self.sent = time.monotonic()

    # ---- Commandes du streamer (boutons, fenêtre, ⚙️) ----
    def act(self, do):
        c = self.cfg()
        with self.lock:
            s, now = self.s, time.time()
            if do == "toggle":
                do = "close" if s["open"] else "open"
            if do == "open":
                if not s["open"]:
                    s.update(open=True, paused=False)
                    self.hello, self.reminded = now, now  # annoncé quand le chat est vraiment lu
            elif do == "close":  # la file continue
                if s["open"]:
                    s["open"] = False
                    if not self.hello:
                        self.tell("msg_close", c)
                    self.hello = 0
            elif do == "pause":
                s["paused"] = not s["paused"]
            elif do == "next":
                if not s["cur"] and not s["queue"]:
                    raise ValueError("aucune chanson dans la file")
                self._next()
                s["paused"] = False
            elif do == "stop":  # tout arrêter : plus de demandes, plus de musique, file vidée
                self.hello = 0
                s.update(open=False, paused=False, cur=None, queue=[], wait=[], votes=[])
                self.jobs.clear()
            else:
                raise ValueError("action de demande de chanson inconnue")
            self.save()

    def edit(self, req, undo=None):
        """Fenêtre : remove | first | move | ok | no | add | clear | stop. Renvoie de quoi annuler, si besoin."""
        op, iid = req.get("op"), str(req.get("id") or "")
        c = self.cfg()
        if op == "add":  # lien collé par le streamer : passe toutes les règles sauf « vidéo lisible »
            vid = video_id(req.get("link"))
            if not vid:
                raise ValueError("colle un lien YouTube")
            try:
                v = self.find(vid)
            except Refused as e:
                raise ValueError(str(e)) from e
            with self.lock:
                if len(self.s["queue"]) >= 200:
                    raise ValueError("la file est pleine")
                self._put(v, "", "", c)
                self.save()
            return None
        with self.lock:
            before = {k: list(self.s[k]) for k in ("queue", "wait")}
            it = next((x for x in self.s["queue"] + self.s["wait"] if x["i"] == iid), None)
            if op not in ("clear", "stop") and not it:
                raise ValueError("cette chanson n'est plus dans la file")
            text = ""
            if op == "first":
                self.s["queue"].remove(it) if it in self.s["queue"] else self.s["wait"].remove(it)
                self.s["queue"].insert(0, it)
            elif op == "move":  # glissée à une autre place de la file
                if it not in self.s["queue"]:
                    raise ValueError("cette chanson n'est plus dans la file")
                self.s["queue"].remove(it)
                self.s["queue"].insert(_int(req.get("to"), 0, len(self.s["queue"]), 0), it)
            elif op == "ok":
                self.s["wait"].remove(it)
                self.s["queue"].append(it)
                self.tell("msg_ok", c, pseudo=it["who"], titre=it["title"], duree=clock(it["secs"]), place=self._place())
            elif op == "no":
                self.s["wait"].remove(it)
                self.tell("msg_no", c, pseudo=it["who"], raison=langue.tv("pas cette fois"))
                text = "Demande refusée"
            elif op == "remove":
                (self.s["queue"] if it in self.s["queue"] else self.s["wait"]).remove(it)
                text = "Chanson retirée"
            elif op == "clear":
                self.s.update(queue=[], wait=[])
                text = "File vidée"
            elif op == "stop":
                if self.s["cur"]:
                    before["queue"].insert(0, self.s["cur"])
                text = "Demandes arrêtées" if before["queue"] or before["wait"] else ""
                self.act("stop")
            else:
                raise ValueError("opération inconnue")
            self.save()
            if not undo or not text:
                return None

            def back():
                with self.lock:
                    have = {x["i"] for x in self.s["queue"] + self.s["wait"]} | {(self.s["cur"] or {}).get("i")}
                    for k in ("queue", "wait"):
                        for n, x in enumerate(before[k]):
                            if x["i"] not in have:
                                self.s[k].insert(min(n, len(self.s[k])), x)
                    self.save()
            return undo.put(text, back)

    def _place(self):
        return len(self.s["queue"]) + (1 if self.s["cur"] else 0)

    def _put(self, v, uid, who, c, wait=False):
        it = {"i": secrets.token_hex(4), **{k: v[k] for k in ("id", "title", "author", "secs")}, "uid": uid, "who": who, "t": time.time()}
        self.s["wait" if wait else "queue"].append(it)
        return it

    def _next(self):
        """Chanson suivante (ou plus rien)."""
        s = self.s
        if s["cur"]:
            s["hist"] = (s["hist"] + [{**{k: s["cur"][k] for k in ("id", "title", "who", "secs")}, "t": time.time()}])[-HISTORY:]
        s["cur"], s["votes"] = (s["queue"].pop(0) if s["queue"] else None), []
        self.player.update(t=0, d=0)
        if s["cur"]:
            s["n"] += 1
            s["cur"]["n"] = s["n"]
            c = self.cfg()
            self.tell("msg_play", c, pseudo=s["cur"]["who"] or langue.tv("le streamer"), titre=s["cur"]["title"], duree=clock(s["cur"]["secs"]))
            if self.on_play:
                threading.Thread(target=self.carry(self.on_play), daemon=True).start()
        self.dirty = True

    # ---- Chat ----
    def line(self, line):
        p = commandes.parse(line) if self.used() or self.s["open"] else None
        if not p or not p[2].startswith("!"):
            return
        tags, login, text = p
        if tags.get("source-room-id") and tags["source-room-id"] != tags.get("room-id"):
            return  # chat partagé : message d'une autre chaîne
        word, _, rest = text[1:].strip().partition(" ")
        c = self.cfg()
        key = next((k for k in CMDS if c[k] and c[k] == word.lower()), None)
        if not key or login in BOTS:
            return
        uid, who = str(tags.get("user-id") or login), one_line((tags.get("display-name") or login).replace("\\s", " "), 40)
        rank = commandes.rank(tags.get("badges"))
        getattr(self, "_c_" + (key[4:] or "sr"))(c, uid, login, who, rank, rest.strip())

    def _once(self, key, secs):
        """Une réponse à la même question toutes les `secs` secondes."""
        now = time.monotonic()
        if now - self.mute.get(key, -1e9) < secs:
            return False
        self.mute[key] = now
        return True

    def _c_sr(self, c, uid, login, who, rank, rest):
        if rank >= 2 and rest.lower() in ("on", "off"):
            return self.act("open" if rest.lower() == "on" else "close")
        if not self.s["open"]:
            return
        if not rest:
            if self._once("help", 15):
                self.tell("msg_remind", c)
            return
        if c["reward"] and rank < 2:
            if self._once("reward", 15):
                self.tell("msg_no", c, pseudo=who, raison=langue.tv("les demandes passent par les points de chaîne"))
            return
        self.ask(uid, login, who, rank, rest)

    def reward(self, ev):
        """Récompense de points de chaîne avec un lien dans le message (eventsub.py)."""
        c = self.cfg()
        if ev.get("event") == "points" and self.s["open"] and c["reward"] and str(ev.get("reward") or "").strip().casefold() == c["reward"].casefold():
            who = one_line(ev.get("who"), 40)
            self.ask("pt:" + who.lower(), who.lower(), who, 3, ev.get("text") or "")

    def ask(self, uid, login, who, rank, text):
        """Demande d'un viewer : vérifiée dans un autre fil (la page YouTube met une seconde à répondre)."""
        with self.lock:
            if len(self.jobs) + self.busy >= 20 or any(j[1][0] == uid for j in self.jobs):
                return
            self.jobs.append((self.carry(self._ask), (uid, login, who, rank, text)))

    def _work(self):
        while True:
            if not self.jobs:
                time.sleep(0.2)
                continue
            with self.lock:
                if not self.jobs:
                    continue
                fn, a = self.jobs.pop(0)
                self.busy = 1
            try:
                fn(*a)
            except Exception as e:  # noqa: BLE001
                print(f"[chansons] erreur : {e}")
            self.busy = 0

    def _check(self, c, uid, login, rank, vid):
        """Règles connues avant d'ouvrir la page YouTube."""
        s, now = self.s, time.time()
        if login in {x.strip().lstrip("@").lower() for x in c["ignore"].split(",") if x.strip()}:
            raise Refused("")  # en silence
        if rank < commandes.NEED[c["level"]]:
            raise Refused({"sub": "réservé aux abonnés", "vip": "réservé aux VIP", "mod": "réservé aux modérateurs"}[c["level"]])
        if not vid:
            raise Refused("mets un lien YouTube après la commande")
        everyone = s["queue"] + s["wait"] + ([s["cur"]] if s["cur"] else [])
        if any(x["id"] == vid for x in everyone):
            raise Refused("elle est déjà dans la file")
        if c["again"] and any(x["id"] == vid and now - x["t"] < c["again"] * 60 for x in s["hist"]):
            raise Refused("elle est déjà passée il n'y a pas longtemps")
        if len(s["queue"]) + len(s["wait"]) >= c["size"]:
            raise Refused("la file est pleine")
        if rank >= 2:
            return  # modérateurs et streamer : pas de limite par personne
        if c["each"] and sum(x["uid"] == uid for x in s["queue"] + s["wait"]) >= c["each"]:
            raise Refused(f"{c['each']} demande{'s' if c['each'] > 1 else ''} maximum en même temps")
        left = c["wait"] - (now - s["last"].get(uid, 0))
        if left > 0:
            raise Refused(f"attends encore {clock(left)}")

    def _ask(self, uid, login, who, rank, text):
        c, vid = self.cfg(), video_id(text)
        try:
            with self.lock:
                if not self.s["open"]:
                    return
                self._check(c, uid, login, rank, vid)
            v = self.find(vid)
            if v["secs"] > c["max"]:
                raise Refused(f"trop longue ({clock(v['secs'])}, maximum {clock(c['max'])})")
            low = f"{v['title']} {v['author']}".casefold()
            if any(w.strip().casefold() in low for w in c["words"].split(",") if w.strip()):
                raise Refused("cette vidéo n'est pas acceptée ici")
            with self.lock:
                if not self.s["open"]:
                    return
                self._check(c, uid, login, rank, vid)  # la file a pu bouger pendant la lecture de la page
                it = self._put(v, uid, who, c, c["approve"] and rank < 2)
                self.s["last"] = {**{k: t for k, t in self.s["last"].items() if time.time() - t < 3600}, uid: time.time()}
                wait = it in self.s["wait"]
                self.tell("msg_wait" if wait else "msg_ok", c, pseudo=who, titre=v["title"], duree=clock(v["secs"]), place=self._place())
                self.dirty = True
        except Refused as e:
            if str(e):
                self.tell("msg_no", c, pseudo=who, raison=langue.tv(str(e)))

    def _c_song(self, c, uid, login, who, rank, rest):
        cur = self.s["cur"]
        if cur and self._once("song", 10):
            self.tell("msg_song", c, pseudo=cur["who"] or langue.tv("le streamer"), titre=cur["title"], duree=clock(cur["secs"]))

    def _c_queue(self, c, uid, login, who, rank, rest):
        if not self.active() or not self._once("queue", 10):
            return
        q = self.s["queue"]
        text = langue.tv("La file est vide.") if not q else " · ".join(f"{n}. {x['title'][:60]}" for n, x in enumerate(q[:3], 1)) + (f" (+{len(q) - 3})" if len(q) > 3 else "")
        self.tell("x", {**c, "x": "🎧 " + text.replace("{", "(").replace("}", ")")})

    def _c_cancel(self, c, uid, login, who, rank, rest):
        with self.lock:
            mine = next((x for k in ("queue", "wait") for x in reversed(self.s[k]) if x["uid"] == uid), None)
            if not mine:
                return
            (self.s["queue"] if mine in self.s["queue"] else self.s["wait"]).remove(mine)
            self.dirty = True
        self.tell("x", {**c, "x": "@{pseudo} " + langue.tv("demande retirée.")}, pseudo=who)

    def _c_skip(self, c, uid, login, who, rank, rest):
        with self.lock:
            cur = self.s["cur"]
            if not cur or not c["votes"] or uid in self.s["votes"]:
                return
            self.s["votes"].append(uid)
            n = len(self.s["votes"])
            if n >= c["votes"]:
                self.tell("x", {**c, "x": "⏭ " + langue.tv("Le chat a voté : chanson suivante !")})
                self._next()
            elif self._once("skip", 5):
                self.tell("x", {**c, "x": "⏭ " + langue.tv(f"{n} votes sur {c['votes']} pour passer.")})

    def _c_next(self, c, uid, login, who, rank, rest):
        if rank >= 2 and (self.s["cur"] or self.s["queue"]):
            self.act("next")

    # ---- Lecteur (page ouverte dans OBS) ----
    def report(self, client, n, t, d, state, err, ip):
        """Nouvelles du lecteur. Renvoie True si cette page est bien celle qui joue (une seule à la fois)."""
        with self.lock:
            p, now = self.player, time.time()
            if p["c"] != client and now - p["at"] < LEASE:
                return False
            p.update(c=client, at=now, ip=ip)
            cur = self.s["cur"]
            if not cur or cur.get("n") != n:
                return True
            p.update(t=t, d=d)
            c = self.cfg()
            if err:
                hard = err in ("2", "5", "100", "101", "150", "153", "stuck")
                p["err"] = err
                if hard:
                    print(f"[chansons] vidéo {cur['id']} refusée par YouTube (erreur {err}{', adresse IP' if ip else ''})")
                    self.tell("msg_no", c, pseudo=cur["who"] or langue.tv("le streamer"), raison=langue.tv("cette vidéo ne peut être lue que sur YouTube"))
                    self._next()
            elif state == "ended":
                self._next()
            elif t > 0:
                p["err"] = ""
                if not cur["secs"] and d > 0:  # durée inconnue au moment de la demande
                    cur["secs"], self.dirty = int(d), True
                    if cur["uid"] and d > c["max"] + 1:
                        self.tell("msg_no", c, pseudo=cur["who"], raison=langue.tv(f"trop longue ({clock(d)}, maximum {clock(c['max'])})"))
                        self._next()
            return True

    def view(self, preview=False):
        """Pour la page OBS."""
        with self.lock:
            c, cur = self.cfg(), self.s["cur"]
            v = {"color": c["color"], "font": c["font"], "card": c["card"], "light": c["light"] or not c["show"], "full": not c["show"], "volume": c["volume"], "word": c["cmd"], "open": self.s["open"], "cur": None}
            if preview:
                return {**v, "full": False, "cur": {"n": 0, "id": "", "title": langue.tv("Titre de la chanson"), "who": langue.tv("Pseudo"), "secs": 245}, "paused": True, "show": True}
            if cur:
                v["cur"] = {**{k: cur.get(k) for k in ("n", "id", "title", "who", "secs")}, "at": int(self.player["t"])}  # page rechargée : reprend où elle en était
            v["paused"], v["show"] = self.s["paused"], True
        if cur and not self.visible():  # lecteur caché dans cette scène : la musique attend aussi
            v["show"] = False
        return v

    # ---- Fil ----
    def _run(self):
        while True:
            time.sleep(1)
            try:
                self.tick()
            except Exception as e:  # noqa: BLE001
                print(f"[chansons] erreur : {e}")

    def tick(self):
        now = time.time()
        if self.active() and now - self.live_at > 20:  # fin du live : l'évènement se ferme tout seul
            self.live_at, on = now, self.live()
            if on is False and self.was_live:
                self.off += 1
                if self.off >= 3:
                    self.off = self.was_live = 0
                    with self.lock:
                        self.s.update(open=False, paused=True)
                        self.hello, self.dirty = 0, True
            elif on is not None:
                self.was_live, self.off = bool(on) or self.was_live, 0
        with self.lock:
            c = self.cfg()
            if self.hello and (self.connected() or now - self.hello > 25):
                self.hello = 0
                self.tell("msg_open", c)
            if self.s["open"] and c["remind"] and not self.hello and now - self.reminded >= c["remind"] * 60:
                self.reminded = now
                self.tell("msg_remind", c)
            if not self.s["cur"] and self.s["queue"] and not self.s["paused"]:
                self._next()
            if self.dirty:
                self.save()

    # ---- Interface ----
    def playing(self):
        return bool(self.s["cur"] and not self.s["paused"])

    def ready(self):
        return time.time() - self.player["at"] < LEASE

    def brief(self):
        """Pour l'en-tête et les boutons (/api/state)."""
        cur = self.s["cur"]
        return {"open": self.s["open"], "playing": self.playing(), "n": len(self.s["queue"]), "wait": len(self.s["wait"]), "title": cur["title"] if cur else ""}

    def status(self):
        with self.lock:
            show = ("i", "id", "title", "author", "who", "secs")
            row = lambda x: {k: x.get(k) for k in show}  # noqa: E731
            p, cur = self.player, self.s["cur"]
            return {"cfg": self.cfg(), "used": self.used(), "open": self.s["open"], "paused": self.s["paused"], "cur": {**row(cur), "t": p["t"], "votes": len(self.s["votes"])} if cur else None,
                    "queue": [row(x) for x in self.s["queue"]], "wait": [row(x) for x in self.s["wait"]], "hist": self.s["hist"][-10:][::-1], "checking": len(self.jobs) + self.busy,
                    "player": self.ready(), "err": p["err"], "ip": bool(self.ready() and p["ip"]), "error": self.error}


def clean_action(a):
    if a.get("do") not in DO:
        raise ValueError("action de demande de chanson inconnue")
    return {"type": "songs", "do": a["do"]}

