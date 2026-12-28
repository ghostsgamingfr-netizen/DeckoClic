"""
Chat TikTok Live en lecture (ESSAI, désactivé par défaut) : affiché dans la page et utilisé par le tirage au sort.

TikTok n'a pas d'accès officiel pour lire le chat d'un live. Le navigateur déjà présent dans Windows (Edge, sinon Chrome)
ouvre la page publique du live, sans fenêtre, sans son et sans aucun compte ; le programme lit les messages que cette page
reçoit. Si TikTok demande une vérification anti-robot, on s'arrête et on le dit : elle n'est JAMAIS contournée.
Le navigateur n'est ouvert que si c'est utile : tirage qui utilise TikTok, vérification demandée dans ⚙️, ou chat TikTok affiché sur une page
(en live dans OBS, ou lecture demandée par la personne), ou viewers à compter pendant le live (config.json "tiktok_viewers"). C'est un petit programme à part qui l'ouvre,
app/tiktok_lecteur.py : si un antivirus l'arrête, la télécommande continue, on le dit et on n'insiste pas.
config.json : "tiktok" = pseudo sans @ (absent = jamais lu).
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

READER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tiktok_lecteur.py")
USER_RE = re.compile(r"^[a-z0-9_.]{2,24}$")
WATCH = 60          # secondes de lecture pour une vérification
FIND_EVERY = 60     # secondes entre deux essais quand la personne n'est pas en live
VIEW = 180          # le chat reste lu 3 min après le dernier affichage (changer d'onglet ne coupe rien)
KEEP = 300          # messages gardés pour la page
GRACE = 60          # secondes de lecture après la fin du live dans OBS (coupure, relance)


class TikTokError(Exception):
    pass


def clean_user(value):
    """@pseudo ou lien du live → pseudo ; "" si vide."""
    v = str(value or "").strip()
    if not v:
        return ""
    m = re.search(r"tiktok\.com/@([^/?#\s]+)", v, re.I)
    v = (m.group(1) if m else v).lstrip("@").lower()
    if not USER_RE.match(v):
        raise ValueError("pseudo TikTok non reconnu : mets ton @pseudo ou le lien de ton live")
    return v


class TikTok:
    def __init__(self, config, wanted, on_chat, on_air=lambda: None):
        """config() → config.json ; wanted() → True si un tirage a besoin du chat ; on_chat(message) ; on_air() → en live dans OBS ? (None = inconnu)."""
        self.config, self.wanted_fn, self.on_chat, self.on_air = config, wanted, on_chat, on_air
        self.lock, self.items, self.seq = threading.Lock(), [], 0
        self.viewed, self.asked, self.misses, self._air, self._last = 0.0, False, 0, (0.0, False), 0.0
        self.counted, self.views = 0.0, None  # nombre de spectateurs (None = inconnu)
        self.watched, self.busy, self.live, self.connected, self.error, self.seen, self.blocked = 0.0, False, False, False, None, 0, False
        self.retry, self.user = 0.0, None

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def name(self):
        try:
            return clean_user(self.config().get("tiktok"))
        except ValueError:
            return ""

    def check(self):
        """Vérification demandée dans ⚙️ : lit le chat pendant une minute."""
        if not self.name():
            raise ValueError("indique d'abord ton @pseudo TikTok")
        self.watched, self.retry, self.blocked, self.error, self.seen = time.monotonic(), 0.0, False, None, 0

    def read(self):
        """« Lire le chat maintenant » : sans attendre qu'OBS soit en live."""
        if not self.name():
            raise ValueError("indique d'abord ton @pseudo TikTok")
        self._sync()
        self.viewed, self.asked, self.misses, self.retry, self.blocked, self.error = time.monotonic(), True, 0, 0.0, False, None

    def messages(self, since):
        """Messages après `since` ; garde la lecture en marche tant qu'une page affiche le chat."""
        now = time.monotonic()
        self._sync()
        if now - self.viewed > VIEW or not self.viewed:
            self.misses = 0
        self.viewed = now
        with self.lock:
            if since > self.seq or since < 0:
                since = 0
            return {**self.status(), "seq": self.seq, "items": [x for x in self.items if x["seq"] > since]}

    def _sync(self):
        """Pseudo changé dans ⚙️ : on oublie les messages et l'état de l'ancien."""
        user = self.name()
        with self.lock:
            if user != self.user:
                self.user, self.error, self.live, self.retry, self.blocked, self.misses, self.asked, self.items = user, None, False, 0.0, False, 0, False, []
        return user

    def count(self):
        """Une page affiche le nombre de spectateurs, et la personne a demandé de compter ceux de TikTok."""
        self.counted = time.monotonic()

    def _viewing(self):
        return self.viewed > 0 and time.monotonic() - self.viewed < VIEW

    def _counting(self):
        return self.counted > 0 and time.monotonic() - self.counted < VIEW

    def _live_now(self):
        t, on = self._air
        if time.monotonic() - t > 10 or not t:
            before, r, now = on, self.on_air(), time.monotonic()
            if r is True:
                self._last = now
            on = r is True or on and now - self._last < (600 if r is None else GRACE)  # None = OBS ne répond pas : on attend un peu
            if on and not before:  # le live commence : on cherche tout de suite
                self.misses, self.retry = 0, 0.0
            self._air = (time.monotonic(), on)
        return on

    def wake(self):
        """Un tirage vient d'ouvrir : nouvel essai tout de suite."""
        self.retry, self.blocked = 0.0, False

    def status(self):
        return {"user": self.name(), "busy": self.busy or self.asked, "checking": time.monotonic() - self.watched < WATCH and self.watched > 0, "live": self.live,
                "connected": self.connected, "error": self.error, "seen": self.seen, "viewers": self.views}

    def _needed(self):
        if not self.user or self.name() != self.user:
            return False
        if self.wanted_fn() or self.watched > 0 and time.monotonic() - self.watched < WATCH:
            return True
        return self._viewing() and self.asked or (self._viewing() or self._counting()) and self._live_now()

    def _loop(self):
        wait = 30
        while True:
            time.sleep(1)
            try:
                user = self._sync()
                if not self._needed() or self.blocked or time.monotonic() < self.retry:
                    continue
                self.busy, self.error = True, None
                self._read(user)
                # chat seulement affiché : on espace les essais (1, 2, 4… 10 min), chacun ouvre un navigateur sur le PC du live
                self.misses = 0 if self.live else self.misses + 1
                every = FIND_EVERY if self.wanted_fn() else min(600, FIND_EVERY * 2 ** min(6, max(0, self.misses - 1)))
                self.retry, wait = time.monotonic() + (5 if self.live else every), 30
            except TikTokError as e:
                self.error, self.retry, wait = str(e), time.monotonic() + wait, min(300, wait * 2)
            except Exception as e:  # noqa: BLE001  (ce fil ne doit jamais s'arrêter)
                self.error, self.retry, wait = f"erreur : {e}", time.monotonic() + wait, min(300, wait * 2)
            finally:
                self.busy = self.connected = False
                self.asked = self.asked and self.live

    def _read(self, user):
        self.live, end = False, None
        if not os.path.isfile(READER):
            return self._stopped()
        try:
            p = subprocess.Popen([sys.executable, READER, user], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 creationflags=0x08000000 if os.name == "nt" else 0)
        except OSError:
            return self._stopped()

        def watch():  # plus besoin : fermer l'entrée arrête le lecteur, qui referme son navigateur
            while p.poll() is None and self._needed():
                time.sleep(0.5)
            try:
                p.stdin.close()
            except OSError:
                pass
        threading.Thread(target=watch, daemon=True).start()
        try:
            for line in p.stdout:
                try:
                    e = json.loads(line.decode("utf-8"))
                except ValueError:
                    continue
                if e["ev"] in ("on", "off"):
                    self.connected = e["ev"] == "on"
                    self.live = self.live or self.connected
                elif e["ev"] == "msg":
                    self._message(e["m"])
                elif e["ev"] == "views":
                    self.views = e["n"]
                else:
                    end = e
                    if e["ev"] == "end":
                        self.live = False
                    self.connected = False
        finally:
            self.connected, self.views = False, None
            p.stdout.close()
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                p.kill()
        if end is None:
            return self._stopped()
        if end["ev"] == "robot":
            self.blocked = True  # plus d'essai tout seul : la personne relance quand elle veut
            raise TikTokError("TikTok demande une vérification anti-robot : lecture arrêtée. Réessaie plus tard")
        if end["ev"] == "error":
            raise TikTokError(str(end.get("text"))[:200])

    def _stopped(self):
        """Lecteur absent ou coupé net : presque toujours un antivirus. On n'insiste pas."""
        self.live, self.blocked = False, True
        raise TikTokError("la lecture de TikTok a été arrêtée, sans doute par ton antivirus. Le reste du programme marche normalement")

    def _message(self, m):
        self.seen += 1
        with self.lock:
            self.seq += 1
            self.items = (self.items + [{"seq": self.seq, "kind": "msg", "ts": int(time.time() * 1000), "uid": m["uid"], "login": m["login"], "who": m["name"],
                                         "badges": ["owner"] if m["login"] == self.user else [], "runs": [{"t": m["text"]}]}])[-KEEP:]
        if m["login"] == self.user:
            return  # le streameur
        try:
            self.on_chat(m)
        except Exception as e:  # noqa: BLE001
            print(f"[tiktok] {e}")
