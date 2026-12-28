"""
Chat TikTok Live en lecture (ESSAI, désactivé par défaut) : affiché dans la page et utilisé par le tirage au sort.

TikTok n'a pas d'accès officiel pour lire le chat d'un live. Le navigateur déjà présent dans Windows (Edge, sinon Chrome)
ouvre la page publique du live, sans fenêtre, sans son et sans aucun compte ; le programme lit les messages que cette page
reçoit. Si TikTok demande une vérification anti-robot, on s'arrête et on le dit : elle n'est JAMAIS contournée.
Le navigateur n'est ouvert que si la personne le demande : bouton « Lire le chat TikTok », tirage qui utilise TikTok, vérification dans ⚙️, ou lecture
automatique pendant ses lives si elle l'a cochée (config.json "tiktok_auto"). Pas de live trouvé = 3 essais au plus, puis plus rien. C'est un petit programme à part qui l'ouvre,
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
FIND_EVERY = 60     # secondes avant le 2e essai quand la personne n'est pas en live (le double avant le 3e)
TRIES = 3           # essais sans trouver de live ; ensuite, on attend qu'elle relance (ou son prochain live)
ASK_KEEP = 1800     # chat plus affiché depuis 30 min : la lecture lancée à la main est oubliée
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
        self.aired, self.halted, self.turn = False, False, 0  # live OBS vu pendant la lecture ; arrêté à la main ; n° de la demande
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
        self.turn += 1
        self.watched, self.retry, self.misses, self.blocked, self.error, self.seen = time.monotonic(), 0.0, 0, False, None, 0

    def read(self):
        """« Lire le chat TikTok » : un seul essai, sans attendre qu'OBS soit en live."""
        if not self.name():
            raise ValueError("indique d'abord ton @pseudo TikTok")
        self._sync()
        self.turn += 1
        self.aired = self.halted = False
        self.viewed, self.asked, self.misses, self.retry, self.blocked, self.error = time.monotonic(), True, 0, 0.0, False, None

    def stop(self):
        """« Arrêter » : referme TikTok (un tirage ouvert qui l'utilise continue) ; la lecture automatique reprendra au prochain live."""
        self.turn += 1
        self.asked, self.halted, self.watched, self.misses, self.error = False, True, 0.0, 0, None

    def messages(self, since):
        """Messages après `since` ; garde la lecture en marche tant qu'une page affiche le chat."""
        self._sync()
        self.viewed = time.monotonic()
        with self.lock:
            if since > self.seq or since < 0:
                since = 0
            return {**self.status(), "seq": self.seq, "items": [x for x in self.items if x["seq"] > since]}

    def _sync(self):
        """Pseudo changé dans ⚙️ : on oublie les messages et l'état de l'ancien."""
        user = self.name()
        with self.lock:
            if user != self.user:
                self.user, self.error, self.live, self.retry, self.blocked, self.misses, self.asked, self.halted, self.items = user, None, False, 0.0, False, 0, False, False, []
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
                self.misses, self.retry, self.halted = 0, 0.0, False
            self._air = (time.monotonic(), on)
        return on

    def wake(self):
        """Un tirage vient d'ouvrir : nouvel essai tout de suite."""
        self.retry, self.misses, self.blocked = 0.0, 0, False

    def status(self):
        return {"user": self.name(), "busy": self.busy or self.asked and self._viewing(), "auto": self.auto(), "draw": bool(self.wanted_fn()),
                "absent": self.misses > 0 and not self.live and not self.error, "checking": time.monotonic() - self.watched < WATCH and self.watched > 0, "live": self.live,
                "connected": self.connected, "error": self.error, "seen": self.seen, "viewers": self.views}

    def auto(self):
        return self.config().get("tiktok_auto") is True

    def _asking(self):
        """Lecture lancée par la personne : jusqu'à l'arrêt, la fin du live, ou 30 min sans afficher le chat."""
        if self.asked:
            if self._live_now():
                self.aired = True
            elif self.aired:
                self.asked = False
            if time.monotonic() - self.viewed > ASK_KEEP:
                self.asked = False
        return self.asked

    def _needed(self):
        if not self.user or self.name() != self.user:
            return False
        if self.wanted_fn() or self.watched > 0 and time.monotonic() - self.watched < WATCH:
            return True
        if self._asking() and self._viewing():
            return True
        return self.auto() and not self.halted and (self._viewing() or self._counting()) and self._live_now()

    def _loop(self):
        wait = 30
        while True:
            time.sleep(1)
            n, error, how = self.turn, None, None
            try:
                user = self._sync()
                if not self._needed() or self.blocked or self.misses >= TRIES or time.monotonic() < self.retry:
                    continue
                n, self.busy, self.error = self.turn, True, None
                how = self._read(user)
            except TikTokError as e:
                error = str(e)
            except Exception as e:  # noqa: BLE001  (ce fil ne doit jamais s'arrêter)
                error = f"erreur : {e}"
            finally:
                self.busy = self.connected = False
            if how == "stop" or error and n != self.turn:  # plus affiché, ou arrêté (puis peut-être relancé) : ce n'est pas un essai raté
                continue
            # pas de live trouvé : 3 essais au plus (chacun ouvre un navigateur sur le PC du live), puis on attend qu'elle relance
            self.error, self.misses, self.asked = error, 0 if self.live and not error else self.misses + 1, self.asked and self.live and not error
            wait = min(300, wait * 2) if error else 30
            self.retry = time.monotonic() + (wait if error else 5 if self.live else FIND_EVERY * self.misses)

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
            while p.poll() is None and self.name() == user and self._needed():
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
        return end["ev"]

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
