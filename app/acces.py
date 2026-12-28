"""
Qui a le droit de parler au programme ?

known() : l'adresse écrite dans le navigateur est-elle bien celle du programme ? Un site piégé ouvert sur le PC peut faire pointer
son propre nom vers 127.0.0.1 (« DNS rebinding ») : pour le navigateur, sa page et le programme sont alors le même site, et elle
pourrait lire le code d'accès. Son nom reste écrit dans la demande (en-tête Host) : on refuse tout nom de site d'internet.

Tries : un appareil qui essaie trop de codes d'accès différents est refusé pendant quelques minutes.
"""
import hashlib
import ipaddress
import threading
import time

# Noms qui n'existent que dans un réseau privé : un site d'internet ne peut pas en avoir un.
PRIVATE = (".localhost", ".local", ".lan", ".home", ".home.arpa", ".localdomain", ".internal", ".fritz.box", ".ts.net")


def name(host):
    """« mon-pc.local:8765 » → « mon-pc.local », « [::1]:8765 » → « ::1 »."""
    h = str(host or "").strip().lower()
    if h.startswith("["):
        return h[1:].split("]")[0]
    return (h.rsplit(":", 1)[0] if h.count(":") == 1 else h).rstrip(".")


def known(host, more=()):
    """Vrai si l'adresse est une adresse IP, un nom sans point (localhost, nom du PC), un nom de réseau privé, ou un nom ajouté dans
    config.json (« adresses »). Sans en-tête Host, ce n'est pas un navigateur : accepté."""
    h = name(host)
    if not h or "." not in h and ":" not in h:
        return True
    try:
        ipaddress.ip_address(h.split("%")[0])
        return True
    except ValueError:
        pass
    return h.endswith(PRIVATE) or h in {name(x) for x in (more if isinstance(more, (list, tuple)) else [more]) if x}


class Tries:
    """Mauvais codes d'accès, par appareil. Le même code répété (téléphone resté sur un ancien code) ne compte qu'une fois."""

    def __init__(self, most=20, during=600, pause=300, clock=time.monotonic):
        self.most, self.during, self.pause, self.clock = most, during, pause, clock
        self.lock, self.seen = threading.Lock(), {}  # ip : {"since", "codes", "until"}

    def blocked(self, ip):
        with self.lock:
            v = self.seen.get(ip)
            return bool(v and v["until"] > self.clock())

    def wrong(self, ip, code):
        """Note un mauvais code. Vrai quand l'appareil vient d'être bloqué."""
        now = self.clock()
        with self.lock:
            v = self.seen.get(ip)
            if not v or now - v["since"] > self.during or 0 < v["until"] <= now:
                v = self.seen[ip] = {"since": now, "codes": set(), "until": 0}
            v["codes"].add(hashlib.sha256(str(code).encode("utf-8", "replace")).digest()[:8])
            if len(self.seen) > 200:
                del self.seen[min(self.seen, key=lambda k: self.seen[k]["since"])]
            if len(v["codes"]) >= self.most and not v["until"]:
                v["until"] = now + self.pause
                return True
        return False
