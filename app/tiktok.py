"""
Chat TikTok Live en lecture (ESSAI, désactivé par défaut), pour le tirage au sort.

TikTok n'a pas d'accès officiel pour lire le chat d'un live. Le navigateur déjà présent dans Windows (Edge, sinon Chrome)
ouvre la page publique du live, sans fenêtre, sans son et sans aucun compte ; le programme lit les messages que cette page
reçoit. Si TikTok demande une vérification anti-robot, on s'arrête et on le dit : elle n'est JAMAIS contournée.
Le navigateur n'est ouvert que pendant un tirage qui utilise TikTok (ou une vérification demandée dans ⚙️), par un petit programme à part,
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
    def __init__(self, config, wanted, on_chat):
        """config() → config.json ; wanted() → True si un tirage a besoin du chat ; on_chat(message)."""
        self.config, self.wanted_fn, self.on_chat = config, wanted, on_chat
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

    def wake(self):
        """Un tirage vient d'ouvrir : nouvel essai tout de suite."""
        self.retry, self.blocked = 0.0, False

    def status(self):
        return {"user": self.name(), "busy": self.busy, "checking": time.monotonic() - self.watched < WATCH and self.watched > 0, "live": self.live,
                "connected": self.connected, "error": self.error, "seen": self.seen}

    def _needed(self):
        return bool(self.user) and self.name() == self.user and (self.wanted_fn() or self.watched > 0 and time.monotonic() - self.watched < WATCH)

    def _loop(self):
        wait = 30
        while True:
            time.sleep(1)
            try:
                user = self.name()
                if user != self.user:
                    self.user, self.error, self.live, self.retry, self.blocked = user, None, False, 0.0, False
                if not self._needed() or self.blocked or time.monotonic() < self.retry:
                    continue
                self.busy, self.error = True, None
                self._read(user)
                self.retry, wait = time.monotonic() + (FIND_EVERY if not self.live else 5), 30
            except TikTokError as e:
                self.error, self.retry, wait = str(e), time.monotonic() + wait, min(300, wait * 2)
            except Exception as e:  # noqa: BLE001  (ce fil ne doit jamais s'arrêter)
                self.error, self.retry, wait = f"erreur : {e}", time.monotonic() + wait, min(300, wait * 2)
            finally:
                self.busy = self.connected = False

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
                else:
                    end = e
                    if e["ev"] == "end":
                        self.live = False
                    self.connected = False
        finally:
            self.connected = False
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
        if m["login"] == self.user:
            return  # le streameur
        try:
            self.on_chat(m)
        except Exception as e:  # noqa: BLE001
            print(f"[tiktok] {e}")
