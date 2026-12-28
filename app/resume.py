"""Résumé de fin de live et évolution des lives : durée, pic de spectateurs, subs, bits, follows, raids, Super Chat, personnes qui ont parlé.

data/resumes.json = {"current": live en cours | null, "list": [KEEP derniers lives]}. Envoi sur Discord en option (webhook
de l'utilisateur, dans config.json « resume » {on, discord, diff}) : l'adresse n'est jamais renvoyée au navigateur.
Chaque live garde `seen` = secondes pendant lesquelles chaque source répondait (chat, follow, viewers, yt) : un chiffre jamais
reçu est « inconnu » (None), pas 0 ; reçu seulement une partie du live, c'est un minimum (« partial »).
"""
import json
import os
import re
import threading
import time
import urllib.request

import fichiers
import langue
import marque

KEEP = 300          # lives gardés (plusieurs mois)
SAME_LIVE = 1800    # relancé moins de 30 min après : le même live
WEBHOOK_RE = re.compile(r"^https://(discord\.com|discordapp\.com|ptb\.discord\.com|canary\.discord\.com)/api/webhooks/\d+/[\w-]+$")
MIN_SECS = 120  # plus court = un essai, pas de résumé
SRC = {"peak": "viewers", "subs": "chat", "gifts": "chat", "bits": "chat", "raids": "chat", "raiders": "chat", "chatters": "chat",
       "follows": "follow", "super": "yt", "members": "yt"}


def clean(r):
    r = r if isinstance(r, dict) else {}
    url = str(r.get("discord") or "").strip()
    if url and not WEBHOOK_RE.match(url):
        raise ValueError("adresse de webhook Discord invalide (https://discord.com/api/webhooks/…)")
    return {"on": bool(r.get("on")), "discord": url, "diff": bool(r.get("diff"))}


def _fmt_secs(s):
    h, m = divmod(int(s) // 60, 60)
    return f"{h} h {m:02d}" if h else f"{m} min"


def _n(v):
    return f"{int(v):,}".replace(",", " ")


def values(s):
    """({chiffre: valeur ou None si inconnue}, [chiffres reçus seulement une partie du live])."""
    secs = max(0, s["end"] - s["start"])
    out, partial, seen = {"secs": secs}, [], s.get("seen")
    if not isinstance(seen, dict):  # lives d'avant la 2.0 : on ne sait pas ce qui était écouté, un 0 n'est sûr que si le chat a bougé
        chat = any(s[k] for k, src in SRC.items() if src == "chat")
        return {**out, **{k: s[k] if s[k] or src == "chat" and chat else None for k, src in SRC.items()}}, []
    for k, src in SRC.items():
        n = seen.get(src) or 0
        out[k] = s[k] if n or s[k] else None
        if out[k] is not None and n < secs * 0.9 - 60:
            partial.append(k)
    return out, partial


def delta(s, prev):
    """Écart avec le live précédent, seulement pour les chiffres sûrs des deux côtés."""
    (a, pa), (b, pb) = values(s), values(prev)
    out = []
    for k, one, many in (("peak", "spectateur au pic", "spectateurs au pic"), ("follows", "follow", "follows"), ("subs", "sub", "subs"), ("gifts", "sub offert", "subs offerts"),
                         ("bits", "bit", "bits"), ("raids", "raid", "raids")):
        if a[k] is None or b[k] is None or k in pa or k in pb or a[k] == b[k]:
            continue
        d = a[k] - b[k]
        out.append(f"{'+' if d > 0 else '−'}{_n(abs(d))} {one if abs(d) == 1 else many}")
    return out


def text(s, prev=None):
    """Le résumé en quelques lignes (Discord et ⚙️) ; prev = live précédent, pour ajouter l'écart."""
    d = time.strftime("%d/%m/%Y", time.localtime(s["start"]))
    lines = [f"📊 **Résumé du live du {d}** · {_fmt_secs(s['end'] - s['start'])}" + (" (complété)" if s.get("again") else "")]
    if s.get("peak"):
        lines.append(f"👀 Pic : {_n(s['peak'])} spectateurs")
    bits = []
    if s["subs"] or s["gifts"]:
        bits.append(f"⭐ {_n(s['subs'])} sub{'s' if s['subs'] > 1 else ''}" + (f" + {_n(s['gifts'])} offerts" if s["gifts"] else ""))
    if s["bits"]:
        bits.append(f"💎 {_n(s['bits'])} bits")
    if s["follows"]:
        bits.append(f"💜 {_n(s['follows'])} follow{'s' if s['follows'] > 1 else ''}")
    if s["raids"]:
        bits.append(f"🚀 {s['raids']} raid{'s' if s['raids'] > 1 else ''} ({_n(s['raiders'])} personnes)")
    if s["points"]:
        bits.append(f"🎁 {_n(s['points'])} récompense{'s' if s['points'] > 1 else ''} de points")
    if s["super"]:
        bits.append(f"▶️ {s['supers']} Super Chat ({s['super']:.2f})".replace(".", ","))
    if s["members"]:
        bits.append(f"▶️ {_n(s['members'])} membres")
    if bits:
        lines.append(" · ".join(bits))
    if s["chatters"]:
        lines.append(f"💬 {_n(s['chatters'])} personnes ont parlé dans le chat" if s["chatters"] > 1 else "💬 1 personne a parlé dans le chat")
    if s.get("raiders_list"):
        lines.append("🙏 Merci aux raids de " + ", ".join(s["raiders_list"][:10]))
    d = delta(s, prev) if prev else []
    if d:
        lines.append("📈 Par rapport au live précédent : " + ", ".join(d))
    return langue.tv("\n".join(lines))


def new(now=None):
    return {"start": int(now or time.time()), "end": int(now or time.time()), "peak": 0, "subs": 0, "gifts": 0, "bits": 0,
            "follows": 0, "raids": 0, "raiders": 0, "raiders_list": [], "points": 0, "super": 0.0, "supers": 0, "members": 0,
            "chatters": 0, "seen": {}}


def _live(d):
    """Un live lu dans le fichier (ou une sauvegarde) ; None s'il est illisible."""
    if not isinstance(d, dict) or not d.get("start"):
        return None
    base = new(1)
    try:
        out = {k: type(v)(d.get(k, v)) for k, v in base.items() if k not in ("seen", "raiders_list")}
    except (TypeError, ValueError, OverflowError):
        return None
    if out["start"] <= 0 or out["end"] < out["start"]:
        return None
    out["raiders_list"] = [str(x)[:40] for x in d.get("raiders_list") or [] if isinstance(x, str)][:20] if isinstance(d.get("raiders_list"), list) else []
    if isinstance(d.get("seen"), dict):  # absent = live d'avant la 2.0
        out["seen"] = {k: int(v) for k, v in d["seen"].items() if k in ("chat", "follow", "viewers", "yt") and isinstance(v, (int, float))}
    if d.get("again"):
        out["again"] = True
    if isinstance(d.get("ids"), list):
        out["ids"] = [str(x) for x in d["ids"]]
    return out


class Summary:
    def __init__(self, path, config, live, viewers, sources=lambda: set(), clock=time.time):
        """live() → (True / False / None = OBS injoignable, heure de début) ; viewers() → spectateurs Twitch ou None ;
        sources() → ce qui répond en ce moment parmi chat, follow, yt."""
        self.path, self.config, self.live_fn, self.viewers_fn, self.sources, self.clock = path, config, live, viewers, sources, clock
        self.lock = threading.Lock()
        self.data = self._load()
        self.people = set((self.data["current"] or {}).get("ids") or ())
        self.off, self.dirty, self.error, self.last, self.real = 0, False, None, 0, None

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("list"), list):
                return {"current": _live(d.get("current")), "list": sorted(filter(None, map(_live, d["list"])), key=lambda x: x["start"])[-KEEP:]}
        except (OSError, ValueError):
            pass
        return {"current": None, "list": []}

    def _save(self):
        if self.real:  # mode test : rien sur le disque
            return
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False)
        fichiers.replace(tmp, self.path)
        self.dirty = False

    def on(self):
        return clean(self.config().get("resume")).get("on")

    def need_chat(self):
        return self.on()

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def view(self):
        c = clean(self.config().get("resume"))

        def one(s, prev=None):
            v, partial = values(s)
            return {"start": s["start"], "end": s["end"], "v": v, "partial": partial, "text": text(s, prev if c["diff"] else None)}
        with self.lock:
            cur, lst = self.data["current"], self.data["list"]
            return {"on": c["on"], "discord": bool(c["discord"]), "diff": c["diff"], "error": self.error, "test": bool(self.real),
                    "current": one({**cur, "end": max(cur["end"], int(self.clock()))}) if cur else None,
                    "list": [one(s, lst[i - 1] if i else None) for i, s in enumerate(lst)][::-1]}

    def edit(self, req):
        """op : delete {id = début du live} | clear."""
        with self.lock:
            if self.real:
                raise ValueError("arrête d'abord le mode test")
            if req.get("op") == "clear":
                self.data["list"] = []
            elif req.get("op") == "delete":
                lst = [s for s in self.data["list"] if s["start"] != req.get("id")]
                if len(lst) == len(self.data["list"]):
                    raise ValueError("ce live n'existe plus")
                self.data["list"] = lst
            else:
                raise ValueError("opération inconnue")
            self._save()

    # ---- mode test : de faux lives, les vrais sont mis de côté ----
    def begin(self):
        with self.lock:
            if self.real:
                return
            now, lst = int(self.clock()), []
            for i in range(10):
                t = now - (10 - i) * 3 * 86400
                s = {**new(t), "end": t + 5400 + (i * 2711) % 9000, "peak": 18 + i * 3 + (i * 7) % 11, "subs": 1 + (i * 5) % 7, "gifts": (i * 3) % 6, "bits": (i * 370) % 1500,
                     "follows": 4 + (i * 11) % 13, "raids": (i * 2) % 3, "chatters": 20 + i * 4 + (i * 13) % 17}
                s["raiders"] = s["raids"] * 14
                s["seen"] = {k: s["end"] - t for k in ("chat", "follow", "viewers") if not (i == 4 and k == "follow")}
                if i == 4:
                    s["follows"] = 0  # un live « inconnu », pour montrer ce que ça donne
                lst.append(s)
            cur = {**new(now - 1800), "peak": 21, "seen": {"chat": 1800, "follow": 1800, "viewers": 1800}}
            self.real = (self.data, self.people, self.dirty)
            self.data, self.people = {"current": cur, "list": lst}, set()

    def end(self):
        with self.lock:
            if self.real:
                self.data, self.people, self.dirty = self.real
                self.real = None

    def count(self, ev):
        with self.lock:
            s = self.data["current"]
            if not s:
                return
            e, n = ev.get("event"), ev.get("n") or 1
            if e == "sub":
                s["subs"] += 1
            elif e == "gift":
                s["gifts"] += int(n)
            elif e == "bits":
                s["bits"] += int(n)
            elif e == "follow":
                s["follows"] += 1
            elif e == "raid":
                s["raids"] += 1
                s["raiders"] += int(n)
                if ev.get("who") and ev["who"] not in s["raiders_list"]:
                    s["raiders_list"] = (s["raiders_list"] + [ev["who"]])[-20:]
            elif e == "points":
                s["points"] += 1
            elif e == "yt_super":
                s["supers"] += 1
                try:
                    s["super"] = round(s["super"] + float(n), 2)
                except (TypeError, ValueError):
                    pass
            elif e in ("yt_member", "yt_gift"):
                s["members"] += int(n)
            elif e in ("hello", "yt_hello"):
                uid = str(ev.get("id") or ev.get("who") or "").lower()
                if not uid or uid in self.people:
                    return
                self.people.add(uid)
                s["chatters"] = max(s["chatters"], len(self.people))
            else:
                return
            self.dirty = True

    def _loop(self):
        while True:
            try:
                self._tick()
            except Exception as e:  # noqa: BLE001 — ce fil ne doit jamais s'arrêter
                self.error = str(e)[:200]
            time.sleep(20)

    def _tick(self):
        if not self.on():
            with self.lock:
                if self.data["current"]:
                    self.data["current"] = None
                    self._save()
            return
        if self.real:
            return
        live, since = self.live_fn()
        now = self.clock()
        if live is None:  # OBS injoignable : on ne décide rien
            self.last = 0
            return
        since = min(now, since or now)
        viewers, on = (self.viewers_fn(), set(self.sources())) if live else (None, set())
        finished = []
        with self.lock:
            cur, lst = self.data["current"], self.data["list"]
            if live:
                self.off = 0
                if cur and since > cur["end"] + SAME_LIVE:  # le programme était fermé à la fin du live d'avant
                    finished += self._finish()
                    cur = None
                if not cur:
                    if lst and since <= lst[-1]["end"] + SAME_LIVE:  # live relancé : on continue le même
                        cur = lst.pop()
                        cur["again"] = True
                    else:
                        cur = new(since)
                        self.people = set()
                    self.data["current"], self.last = cur, 0
                if isinstance(viewers, int):
                    on.add("viewers")
                    cur["peak"] = max(cur["peak"], viewers)
                dt = round(min(now - self.last, 60)) if self.last else 20
                seen = cur.setdefault("seen", {})
                for k in on:
                    seen[k] = seen.get(k, 0) + dt
                cur["end"], self.last, self.dirty = int(now), now, True
            elif cur:
                self.off += 1
                self.last = 0
                if self.off >= 3:  # une minute hors ligne : le live est fini (une coupure de quelques secondes ne compte pas)
                    finished += self._finish()
            if self.dirty:
                if self.data["current"]:
                    self.data["current"]["ids"] = sorted(self.people)
                self._save()
        for s, prev in finished:
            self.send(s, prev)

    def _finish(self):
        cur, lst = self.data["current"], self.data["list"]
        self.data["current"], self.dirty = None, True
        cur.pop("ids", None)
        if cur["end"] - cur["start"] < MIN_SECS:
            return []
        prev = lst[-1] if lst else None
        self.data["list"] = (lst + [cur])[-KEEP:]
        return [(cur, prev)]

    def send(self, s, prev=None, test=False):
        """Envoie le résumé sur Discord (si une adresse est réglée). Renvoie True si envoyé."""
        c = clean(self.config().get("resume"))
        url = c["discord"]
        if not url:
            return False
        body = json.dumps({"content": ("🧪 Test : " if test else "") + text(s, prev if c["diff"] else None), "allowed_mentions": {"parse": []}}).encode()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json", "User-Agent": marque.FICHIER})
        try:
            urllib.request.urlopen(req, timeout=15).read()
            self.error = None
            return True
        except Exception as e:  # noqa: BLE001
            self.error = f"Discord : {e}"[:200]
            raise ValueError(self.error) from None
