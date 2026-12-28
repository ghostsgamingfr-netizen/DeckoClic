"""
Comptes à rebours et subathon à l'écran (page OBS web/minuteur.html). L'heure est tenue par le PC : recharger la source ne change rien.

- config.json « minuteurs » : [{id, name, kind, secs, hour, text, end_text, show, style, color, font, alarms[], + subathon}]
    kind : "duree" (durée) | "heure" (jusqu'à HH:MM) | "subathon" (les subs, bits… ajoutent du temps)
    alarms : [{id, at (secondes restantes, 0 = la fin), chat, action?}]. Rien ne se passe à la fin sans action choisie ici.
    subathon : add {ce qui rapporte: secondes}, bits_n, reward, max_one, max_total, pause_add, offline ("keep"|"run"), cmd
- data/minuteurs.json : l'état {id: {state, end, left, total, …}} écrit au plus une fois par seconde : un plantage ne perd rien.
"""
import json
import os
import re
import secrets
import threading
import time

import fichiers
import langue
import commandes
import polices

MAX, MAX_ALARMS, DAY = 10, 8, 86400
MAX_SECS = 60 * DAY
KINDS = ("duree", "heure", "subathon")
STYLES = ("simple", "carte", "neon")
DO = ("toggle", "start", "pause", "resume", "add", "sub", "stop")
# Ce qui ajoute du temps : clé → (nom, secondes par défaut)
GAINS = {"sub1": ("Sub", 300), "sub2": ("Sub niveau 2", 600), "sub3": ("Sub niveau 3", 1500), "prime": ("Sub Prime", 300),
         "resub": ("Réabonnement", 300), "gift": ("Sub offert", 300), "bits": ("Bits", 60), "follow": ("Follow", 0), "raid": ("Raid", 0),
         "points": ("Points de chaîne", 0), "yt_super": ("Super Chat", 0), "yt_member": ("Membre YouTube", 0), "yt_gift": ("Membre offert (YouTube)", 0)}
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
ID_RE = re.compile(r"^[0-9a-f]{8}$")
HOUR_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
CMD_MSG = "⏳ {nom} : encore {temps}. {ajouts}"  # réponse de !subathon (modifiable)
LATE = 60  # une alarme dépassée depuis plus longtemps (PC éteint, en veille) n'est pas lancée après coup


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return d


def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def say_time(s):
    """3725 → « 1 h 02 min », 90 → « 1 min 30 s »."""
    s = max(0, int(s))
    d, h, m, x = s // DAY, s // 3600 % 24, s // 60 % 60, s % 60
    if d:
        j = "j" if langue.viewers() == "fr" else "d"
        return f"{d} {j} {h} h" if h else f"{d} {j}"
    if h:
        return f"{h} h {m:02d} min" if m else f"{h} h"
    if m:
        return f"{m} min {x:02d} s" if x else f"{m} min"
    return f"{x} s"


def clean(d, action, old=None):
    """Minuteur envoyé par la page → enregistré. action(a, ancienne) valide une action comme pour un bouton."""
    if not isinstance(d, dict):
        raise ValueError("minuteur invalide")
    name = _line(d.get("name"), 40)
    if not name:
        raise ValueError("donne un nom au minuteur (ex. Début du live)")
    kind = d.get("kind") if d.get("kind") in KINDS else "duree"
    secs = _int(d.get("secs"), 0, MAX_SECS, 0)
    if kind != "heure" and secs < 1:
        raise ValueError("choisis une durée d'au moins 1 seconde")
    out = {"id": (old or {}).get("id") or secrets.token_hex(4), "name": name, "kind": kind, "secs": secs,
           "text": _line(d.get("text"), 60), "end_text": _line(d.get("end_text"), 60), "show": _int(d.get("show"), 0, 3600, 10),
           "style": d.get("style") if d.get("style") in STYLES else "carte",
           "color": d.get("color") if COLOR_RE.match(str(d.get("color") or "")) else "#9146ff", "font": polices.ref(d.get("font"))}
    if kind == "heure":
        m = HOUR_RE.match(str(d.get("hour") or "").strip())
        if not m:
            raise ValueError("indique l'heure de fin, par exemple 21:00")
        out["hour"] = f"{int(m.group(1)):02d}:{m.group(2)}"
    before = {a.get("id"): a for a in (old or {}).get("alarms") or []}
    out["alarms"], ids = [], set()
    alarms = d.get("alarms") if isinstance(d.get("alarms"), list) else []
    if len(alarms) > MAX_ALARMS:
        raise ValueError(f"{MAX_ALARMS} alarmes maximum")
    for a in alarms:
        if not isinstance(a, dict):
            raise ValueError("alarme invalide")
        prev = before.get(a.get("id")) or {}
        al = {"id": a["id"] if prev and a["id"] not in ids else secrets.token_hex(4), "at": _int(a.get("at"), 0, MAX_SECS, 0)}
        ids.add(al["id"])
        chat = _line(a.get("chat"), 450)
        if chat.startswith(("/", ".")):
            raise ValueError("un message du chat ne peut pas commencer par / ou .")
        if chat:
            al["chat"] = chat
        act = a.get("action")
        if isinstance(act, dict) and act.get("type") not in (None, "none"):
            if act.get("type") == "advanced" and not act.get("keep"):  # pas touchée dans l'éditeur
                if prev.get("action"):
                    al["action"] = prev["action"]
            else:
                al["action"] = action(act, prev.get("action"))
        if len(al) == 2:
            raise ValueError("une alarme ne fait rien : ajoute un message ou une action, ou supprime-la")
        out["alarms"].append(al)
    out["alarms"].sort(key=lambda x: -x["at"])
    if kind == "subathon":
        add = d.get("add") if isinstance(d.get("add"), dict) else {}
        out["add"] = {k: _int(add.get(k), 0, DAY, dv) for k, (_, dv) in GAINS.items()}
        out["reward"] = _line(d.get("reward"), 60)
        if out["add"]["points"] and not out["reward"]:
            raise ValueError("écris le nom de la récompense de points de chaîne qui ajoute du temps")
        cmd = _line(d.get("cmd"), 26).lstrip("!").lower()
        if cmd and not re.match(r"^\w{1,25}$", cmd):
            raise ValueError("la commande du chat : un seul mot, sans espace (ex. subathon)")
        out.update(bits_n=_int(d.get("bits_n"), 1, 1000000, 100), max_one=_int(d.get("max_one"), 0, MAX_SECS, 0),
                   max_total=_int(d.get("max_total"), 0, MAX_SECS, 0), pause_add=d.get("pause_add", True) is not False,
                   offline="run" if d.get("offline") == "run" else "keep", cmd=cmd, cmd_msg=_line(d.get("cmd_msg", langue.d(CMD_MSG)), 400))
        if out["cmd_msg"].startswith(("/", ".", "!")):
            raise ValueError("la réponse ne peut pas commencer par / . ou !")
        if cmd and not out["cmd_msg"]:
            raise ValueError("écris la réponse de la commande, ou retire la commande")
        if out["max_total"] and out["max_total"] < secs:
            raise ValueError("la durée totale maximale est plus courte que la durée de départ")
    return out


def clean_action(a):
    if a.get("do") not in DO:
        raise ValueError("action de minuteur inconnue")
    if not ID_RE.match(str(a.get("id") or "")):
        raise ValueError("choisis le minuteur")
    out = {"type": "countdown", "id": a["id"], "do": a["do"]}
    if a["do"] in ("add", "sub"):
        out["n"] = _int(a.get("n"), 1, DAY, 60)
    return out


def next_hour(hour, now):
    """Prochaine fois qu'il sera HH:MM (heure du PC, changement d'heure compris)."""
    h, m = map(int, hour.split(":"))
    t = time.localtime(now)
    for day in (0, 1):
        end = time.mktime((t.tm_year, t.tm_mon, t.tm_mday + day, h, m, 0, 0, 0, -1))
        if end > now:
            return end
    return now + DAY


def sub_kind(ev):
    if ev.get("sub") in ("resub", "prime"):
        return ev["sub"]
    return {"2000": "sub2", "3000": "sub3"}.get(str(ev.get("tier")), "sub1")


def gain(t, ev):
    """Secondes gagnées avec cet événement, sans les limites."""
    e, n, add = ev.get("event"), max(0, ev.get("n") or 0), t.get("add") or {}
    if e == "sub":
        return add.get(sub_kind(ev), 0)
    if e == "bits":
        return n // max(1, t.get("bits_n") or 100) * add.get("bits", 0)
    if e in ("gift", "yt_gift", "yt_super"):
        return int(n) * add.get(e, 0)
    if e == "points":
        same = str(t.get("reward") or "").strip().casefold() == str(ev.get("reward") or "").strip().casefold()
        return add.get("points", 0) if same and t.get("reward") else 0
    return add.get(e, 0) if e in ("follow", "raid", "yt_member") else 0


class Timers:
    def __init__(self, path, config, run, say, clock=time.time):
        """config() → réglages ; run(action) ; say(message) dans le chat ; clock : remplaçable pour les tests."""
        self.path, self.config, self.run, self.say, self.clock = path, config, run, say, clock
        self.lock = threading.RLock()
        self.dirty, self.saved, self.warned, self.pop, self.cool = False, 0, 0, 0, {}
        self.s = {}
        try:
            with open(path, encoding="utf-8") as f:
                self.s = {k: v for k, v in json.load(f).items() if ID_RE.match(k) and isinstance(v, dict) and v.get("state") in ("run", "pause", "done")}
        except (OSError, ValueError, AttributeError):
            pass
        now = self.clock()
        for t in self.list():
            self._gap(t, now, 0)  # le programme était fermé
        self.pop = max([p.get("id", 0) for v in self.s.values() for p in v.get("pops") or []] + [0])

    # ---- réglages ----
    def list(self):
        lst = self.config().get("minuteurs")
        return [t for t in lst if isinstance(t, dict) and ID_RE.match(str(t.get("id") or "")) and t.get("kind") in KINDS] if isinstance(lst, list) else []

    def get(self, tid):
        return next((t for t in self.list() if t["id"] == tid), None)

    def words(self, but=""):
        return {t["cmd"] for t in self.list() if t.get("cmd") and t["kind"] == "subathon" and t["id"] != but}

    def _subathons(self):
        return [t for t in self.list() if t["kind"] == "subathon" and (self.s.get(t["id"]) or {}).get("state") in ("run", "pause")]

    def need(self):
        """Ce que les subathons lancés doivent recevoir : (EventSub, chat Twitch, YouTube)."""
        run = self._subathons()
        on = {k for t in run for k, v in (t.get("add") or {}).items() if v}
        return on & {"follow", "points"}, bool(run), any(k.startswith("yt_") for k in on)

    # ---- temps ----
    def left(self, tid):
        s = self.s.get(tid)
        if not s:
            return None
        return max(0.0, s["end"] - self.clock()) if s["state"] == "run" else float(s.get("left") or 0) if s["state"] == "pause" else 0.0

    def _gap(self, t, now, limit):
        """Programme fermé ou PC en veille : au choix, ce temps n'est pas décompté."""
        s = self.s.get(t["id"])
        if s and s["state"] == "run":
            gap = now - (s.get("seen") or now)
            if gap > limit and t.get("offline") == "keep" and t["kind"] == "subathon":
                s["end"] += gap
                self.dirty = True
            s["seen"] = now
            self.dirty = self.dirty or now - self.saved >= 5  # « vu pour la dernière fois », toutes les 5 s

    def _log(self, s, who, txt, secs, pop=True):
        s["log"] = (s.get("log") or [])[-49:] + [{"t": int(self.clock()), "who": who, "txt": txt, "secs": int(secs)}]
        if pop and secs:
            self.pop += 1
            s["pops"] = (s.get("pops") or [])[-19:] + [{"id": self.pop, "who": who, "secs": int(secs)}]
        self.dirty = True

    def _start(self, t):
        now = self.clock()
        end = next_hour(t["hour"], now) if t["kind"] == "heure" else now + t["secs"]
        left = end - now
        self.s[t["id"]] = {"state": "run", "end": end, "total": left, "seen": now, "log": [], "pops": [],
                           "fired": [a["id"] for a in t.get("alarms") or [] if a["at"] >= left]}
        self.dirty = True

    def _shift(self, t, s, secs):
        """Ajoute (ou retire) du temps ; relance un minuteur terminé."""
        now = self.clock()
        if s["state"] == "pause":
            s["left"] = max(1, s["left"] + secs)
        else:
            s["end"] = max(now, (s["end"] if s["state"] == "run" else now) + secs)
            s["state"], s["seen"] = "run", now
        s["total"] = max(0, (s.get("total") or 0) + secs)
        left = self.left(t["id"])  # une alarme repassée au-dessus d'au moins 1 min pourra sonner à nouveau
        at = {a["id"]: a["at"] for a in t.get("alarms") or []}
        s["fired"] = [i for i in s.get("fired") or [] if left <= at.get(i, 0) + 60 and at.get(i)]
        self.dirty = True

    def act(self, tid, do, n=60):
        t = self.get(tid)
        if not t:
            raise ValueError("minuteur introuvable (supprimé ?) : modifie le bouton")
        with self.lock:
            s = self.s.get(tid)
            st = s["state"] if s else "idle"
            if do == "toggle":
                do = {"run": "pause", "pause": "resume"}.get(st, "start")
                if do == "pause" and t["kind"] == "heure":
                    do = "stop"
            if do == "start":
                if st in ("run", "pause"):
                    raise ValueError(f"« {t['name']} » est déjà lancé : arrête-le d'abord pour repartir de zéro")
                self._start(t)
            elif do == "stop":
                self.s.pop(tid, None)
            elif st == "idle":
                raise ValueError(f"« {t['name']} » n'est pas lancé")
            elif do == "pause":
                if t["kind"] == "heure":
                    raise ValueError("un compte à rebours jusqu'à une heure précise ne se met pas en pause")
                if st == "run":
                    s.update(left=max(1.0, s["end"] - self.clock()), state="pause")
            elif do == "resume":
                if st == "pause":
                    s.update(end=self.clock() + s["left"], state="run", seen=self.clock())
            elif do in ("add", "sub"):
                if do == "sub" and st == "done":
                    raise ValueError(f"« {t['name']} » est terminé")
                n = _int(n, 1, DAY, 60) * (1 if do == "add" else -1)
                self._shift(t, s, n)
                self._log(s, "", "À la main", n)
            else:
                raise ValueError("action de minuteur inconnue")
            self.dirty = True
            self._save()

    def near(self, tid, secs=8):
        """Mode test : saute à quelques secondes de la prochaine alarme (ou de la fin), en le lançant si besoin."""
        with self.lock:
            t, s = self.get(tid), self.s.get(tid)
            if not s or s["state"] == "done":
                self._start(t)
            elif s["state"] == "pause":
                self.act(tid, "resume")
            s = self.s[tid]
            left = self.left(tid)
            at = max([a["at"] for a in t.get("alarms") or [] if a["id"] not in s["fired"] and a["at"] < left] + [0])
            if left > at + secs:
                s["end"] = self.clock() + at + secs
            self.dirty = True

    def count(self, ev):
        """Un événement du live ajoute du temps aux subathons lancés."""
        with self.lock:
            for t in self._subathons():
                s, secs = self.s[t["id"]], gain(t, ev)
                if not secs or s["state"] == "pause" and not t.get("pause_add", True):
                    continue
                if s["state"] == "run" and s["end"] <= self.clock():
                    continue  # terminé à l'instant
                if t.get("max_one"):
                    secs = min(secs, t["max_one"])
                if t.get("max_total"):
                    secs = max(0, min(secs, int(t["max_total"] - (s.get("total") or 0))))
                key = sub_kind(ev) if ev["event"] == "sub" else ev["event"]
                n = f" × {ev['n']}" if ev["event"] in ("gift", "yt_gift") and ev.get("n", 1) > 1 else f" ({ev['n']})" if ev["event"] == "bits" else ""
                who = _line(ev.get("who"), 40)
                if secs:
                    self._shift(t, s, secs)
                self._log(s, who, GAINS[key][0] + n + ("" if secs else " : durée maximale atteinte"), secs)

    def tick(self):
        now, todo = self.clock(), []
        with self.lock:
            for t in self.list():
                self._gap(t, now, 30)
                s = self.s.get(t["id"])
                if not s or s["state"] != "run":
                    continue
                left = s["end"] - now
                for a in t.get("alarms") or []:
                    if a["at"] and a["id"] not in s["fired"] and left <= a["at"]:
                        s["fired"].append(a["id"])
                        self.dirty = True
                        if a["at"] - left < LATE and left > 0:
                            todo.append((t, a))
                if left <= 0:
                    s.update(state="done", done=now, left=0)
                    if left > -LATE:
                        todo += [(t, a) for a in t.get("alarms") or [] if not a["at"]]
                    self.dirty = True
            ids = {t["id"] for t in self.list()}
            for k in [k for k in self.s if k not in ids]:
                del self.s[k]
                self.dirty = True
            self._save()
        for t, a in todo:
            threading.Thread(target=self._fire, args=(t, a), daemon=True).start()

    def _fire(self, t, a):
        for what, fn in (("message", lambda: self.say(self.words_in(t, a["chat"]))), ("action", lambda: self.run(self.fill(t, a["action"])))):
            if not a.get("chat" if what == "message" else "action"):
                continue
            try:
                fn()
            except Exception as e:  # noqa: BLE001  (le message raté n'empêche pas l'action)
                print(f"[minuteurs] « {t['name']} » : {what} : {e}")
                with self.lock:
                    if t["id"] in self.s:
                        self._log(self.s[t["id"]], "", f"⚠️ alarme, {what} : {e}", 0, False)

    def fill(self, t, a):
        """{temps} et {nom} aussi dans l'action d'une alarme : message Twitch, voix, texte d'une alerte."""
        if isinstance(a, dict):
            return {k: self.words_in(t, v) if k in ("message", "text") and isinstance(v, str) else self.fill(t, v) for k, v in a.items()}
        return [self.fill(t, x) for x in a] if isinstance(a, list) else a

    def words_in(self, t, msg):
        return msg.replace("{temps}", say_time(round(self.left(t["id"]) or 0))).replace("{nom}", t["name"]).lstrip("/.")[:500]

    def _save(self):
        if not self.dirty:
            return
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.s, f, ensure_ascii=False)
            fichiers.replace(tmp, self.path)
            self.dirty, self.saved = False, self.clock()
        except OSError as e:  # antivirus, disque plein : nouvel essai au prochain passage
            if self.clock() - self.warned > 60:
                self.warned = self.clock()
                print(f"[minuteurs] enregistrement impossible : {e}")

    def start(self):
        def loop():
            while True:
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001
                    print(f"[minuteurs] erreur : {e}")
                time.sleep(0.5 if self.s else 1)
        threading.Thread(target=loop, daemon=True).start()

    # ---- commande du chat (!subathon) ----
    def info(self, t):
        g, out = t.get("add") or {}, []
        for k, (label, _) in GAINS.items():
            if g.get(k):
                out.append(f"{t.get('bits_n', 100)} bits" if k == "bits" else f"{t.get('reward')}" if k == "points" else langue.tv(label))
                out[-1] += f" +{say_time(g[k])}"
        pause = " " + langue.tv("(en pause)") if self.s[t["id"]]["state"] == "pause" else ""
        msg = t.get("cmd_msg") or langue.d(CMD_MSG)
        return msg.replace("{nom}", t["name"]).replace("{temps}", say_time(round(self.left(t["id"]))) + pause).replace("{ajouts}", " · ".join(out)).lstrip("/.!")

    def line(self, line):
        run = [t for t in self._subathons() if t.get("cmd")]
        p = commandes.parse(line) if run else None
        if not p or not p[2].startswith("!"):
            return
        tags, _, text = p
        if tags.get("source-room-id") and tags["source-room-id"] != tags.get("room-id"):
            return
        t = next((x for x in run if x["cmd"] == (text[1:].split() or [""])[0].lower()), None)
        now = time.monotonic()
        if not t or now - self.cool.get(t["id"], -1e9) < 15:
            return
        self.cool[t["id"]] = now
        msg = self.info(t)[:450]
        threading.Thread(target=self._say, args=(msg,), daemon=True).start()

    def _say(self, msg):
        try:
            self.say(msg)
        except Exception as e:  # noqa: BLE001
            print(f"[minuteurs] réponse impossible : {e}")

    # ---- affichage ----
    def state(self):
        """Pour les boutons et l'en-tête du programme."""
        with self.lock:
            return [{"id": t["id"], "name": t["name"], "state": self.s[t["id"]]["state"], "left": round(self.left(t["id"]), 1)}
                    for t in self.list() if t["id"] in self.s]

    def status(self):
        with self.lock:
            return {t["id"]: {"state": s["state"], "left": round(self.left(t["id"]), 1), "total": int(s.get("total") or 0), "log": (s.get("log") or [])[-15:][::-1]}
                    for t in self.list() for s in [self.s.get(t["id"])] if s}

    def view(self, tid):
        """Page OBS."""
        t = self.get(tid)
        if not t:
            return None
        with self.lock:
            s = self.s.get(tid) or {}
            st = s.get("state", "idle")
            ago = self.clock() - s.get("done", 0) if st == "done" else 0
            return {**{k: t.get(k, "") for k in ("text", "end_text", "style", "color", "font")},
                "state": st, "left": round(self.left(tid), 2) if s else t["secs"] if t["kind"] != "heure" else round(next_hour(t["hour"], self.clock()) - self.clock()),
                "on": st in ("run", "pause") or st == "done" and (not t["show"] or ago < t["show"]), "pops": (s.get("pops") or [])[-10:]}
