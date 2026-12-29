"""
Derniers évènements dans OBS (page web/derniers.html) : dernier follow, dernier sub, derniers bits, meilleur donneur de bits…

config.json « derniers » : {on, items [{k, on, label ("" = nom proposé), icon}] dans l'ordre, layout row (côte à côte) | col | one (une case à la fois),
  secs (durée d'une case en « one »), period live | month | all (pour les tops), style, color, tcolor, font, upper, detail, hide (case vide cachée), empty}.
data/derniers.json : {last {k: {w, a, n, t}}, top {bits | gift: {live | month | all: {pseudo: {w, n, t}}}}, month, live_at}. Pas de dons : aucun service
de dons n'est lu (demande de l'utilisateur, 29/12/2026). Place et scènes : studio (id « latest »).
"""
import calendar
import json
import re
import threading
import time

import fichiers
import langue
import polices

ITEMS = {"follow": ("💜", "Dernier follow"), "sub": ("⭐", "Dernier sub"), "bits": ("💎", "Derniers bits"), "top_bits": ("👑", "Top bits"), "gift": ("🎁", "Derniers subs offerts"),
         "top_gift": ("🏆", "Top subs offerts"), "raid": ("🚀", "Dernier raid"), "yt_member": ("▶️", "Dernier membre YouTube"), "yt_super": ("▶️", "Dernier Super Chat")}
FIRST = ("follow", "sub", "bits", "top_bits")  # cochés au départ
LAYOUTS, STYLES, PERIODS = ("row", "col", "one"), ("cadre", "carte", "simple", "neon"), ("live", "month", "all")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
KEEP = 3000                                    # personnes gardées par classement
AGAIN = 1800                                   # s : un live relancé avant est le même live
ANON = ("ananonymousgifter", "anonymous", "ananonymouscheerer")
DEMO = {"follow": ("Lunaa", ""), "sub": ("Mathis", "3 mois"), "bits": ("Kiwi_", "500 bits"), "top_bits": ("NoaGaming", "2 500 bits"), "gift": ("Pixel_", "× 5"),
        "top_gift": ("Elsa", "× 20"), "raid": ("Orage", "42"), "yt_member": ("Nova", ""), "yt_super": ("Renard", "5,00 €")}


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return d


def _line(v, n):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def clean(c):
    c = c if isinstance(c, dict) else {}
    out = {}
    for i in c.get("items") if isinstance(c.get("items"), list) else []:
        if isinstance(i, dict) and i.get("k") in ITEMS and i["k"] not in out:
            out[i["k"]] = {"k": i["k"], "on": bool(i.get("on")), "label": _line(i.get("label"), 40), "icon": _line(i.get("icon", ITEMS[i["k"]][0]), 8)}
    for k in ITEMS:  # case ajoutée par une mise à jour : décochée, à la fin
        out.setdefault(k, {"k": k, "on": not c.get("items") and k in FIRST, "label": "", "icon": ITEMS[k][0]})
    pick = lambda k, l: c.get(k) if c.get(k) in l else l[0]  # noqa: E731
    col = lambda k, d: c[k] if COLOR_RE.match(str(c.get(k) or "")) else d  # noqa: E731
    return {"on": bool(c.get("on")), "items": list(out.values()), "layout": pick("layout", LAYOUTS), "secs": _int(c.get("secs"), 2, 120, 8), "period": pick("period", PERIODS),
            "style": pick("style", STYLES), "color": col("color", "#9146ff"), "tcolor": col("tcolor", "#ffffff"), "font": polices.ref(c.get("font")),
            "upper": c.get("upper", True) is not False, "detail": c.get("detail", True) is not False, "hide": bool(c.get("hide")), "empty": _line(c.get("empty", "—"), 40)}


def _num(n):
    return f"{int(n):,}".replace(",", {"en": ",", "it": ".", "es": "."}.get(langue.viewers(), " "))


def _blank():
    return {"last": {}, "top": {k: {p: {} for p in PERIODS} for k in ("bits", "gift")}, "month": "", "live_at": 0.0}


class Latest:
    def __init__(self, path, config, live, follower=None, clock=time.time):
        """config() → config.json ; live() → (True / False / None, début) ; follower() → (pseudo, date ISO) du dernier follow, ou None."""
        self.path, self.config, self.live, self.follower, self.clock = path, config, live, follower, clock
        self.lock, self.dirty, self.asked = threading.RLock(), False, 0.0
        self.s = _blank()
        try:
            with open(path, encoding="utf-8") as f:
                self.restore(json.load(f))
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            pass
        self.dirty = False

    def restore(self, d):
        s = _blank()
        for k, x in (d.get("last") or {}).items():
            if k in ITEMS:
                s["last"][k] = {"w": _line(x.get("w"), 40), "a": _line(x.get("a"), 40), "n": float(x.get("n") or 0), "t": float(x.get("t") or 0)}
        for k in s["top"]:
            for p in PERIODS:
                s["top"][k][p] = {str(i): {"w": _line(x["w"], 40), "n": float(x["n"]), "t": float(x.get("t") or 0)} for i, x in ((d.get("top") or {}).get(k) or {}).get(p, {}).items()}
        s["month"], s["live_at"] = str(d.get("month") or ""), float(d.get("live_at") or 0)
        with self.lock:
            self.s, self.dirty = s, True

    def cfg(self):
        return clean(self.config().get("derniers"))

    def _shown(self):
        c = self.cfg()
        return {i["k"] for i in c["items"] if i["on"]} if c["on"] else set()

    def need(self):
        """(évènements Twitch hors du chat, chat Twitch lu ?, YouTube lu ?)"""
        k = self._shown()
        return {"follow"} & k, bool(k & {"sub", "gift", "top_gift", "bits", "top_bits", "raid"}), bool(k & {"yt_super", "yt_member"})

    def save(self):
        with self.lock:
            txt, self.dirty = json.dumps(self.s, ensure_ascii=False), False
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(txt)
        fichiers.replace(tmp, self.path)

    # ---- évènements ----
    def _month(self):
        m = time.strftime("%Y-%m", time.localtime(self.clock()))
        if self.s["month"] != m:
            self.s["month"], self.dirty = m, True
            for k in self.s["top"]:
                self.s["top"][k]["month"] = {}

    def _set(self, k, who, a="", n=0, t=None):
        self.s["last"][k] = {"w": who, "a": a, "n": n, "t": round(self.clock() if t is None else t, 2)}
        self.dirty = True

    def _add(self, k, who, n):
        for d in self.s["top"][k].values():
            i = who.lower()
            if i not in d and len(d) >= KEEP:
                d.pop(min(d, key=lambda x: d[x]["n"]))
            d[i] = {"w": who, "n": d.get(i, {"n": 0})["n"] + n, "t": self.clock()}

    def count(self, ev):
        """Tout est noté dès que le bandeau est activé, même pour une case pas encore cochée."""
        e, who = ev.get("event"), _line(ev.get("who"), 40).lstrip("@")
        if ev.get("old") or not who or who == "?" or not self.cfg()["on"]:
            return
        n = _int(ev.get("n"), 0, 10 ** 9, 0)
        anon = who.lower() in ANON
        if anon:
            who = langue.tv("Anonyme")
        with self.lock:
            self._month()
            if e == "follow":
                self._set("follow", who)
            elif e == "sub":
                m = _int(ev.get("months"), 0, 1000, 0)
                self._set("sub", who, f"{m} mois" if ev.get("sub") == "resub" and m > 1 else "", m)
            elif e == "bits":
                self._set("bits", who, f"{_num(n)} bits", n)
            elif e == "gift":
                self._set("gift", who, f"× {_num(n or 1)}", n or 1)
            elif e == "raid":
                self._set("raid", who, _num(n) if n else "", n)
            elif e == "yt_super":
                self._set("yt_super", who, _line(ev.get("amount") or ev.get("n"), 40))
            elif e in ("yt_member", "yt_gift"):
                self._set("yt_member", who)
            if e in ("bits", "gift") and not anon:
                self._add(e, who, n or 1)

    # ---- fond ----
    def tick(self):
        c = self.cfg()
        if c["on"]:
            on, start = self.live()
            now = self.clock()
            with self.lock:
                self._month()
                if on:
                    if now - self.s["live_at"] > AGAIN:  # nouveau live : on garde ce qui est arrivé depuis son début
                        for k in self.s["top"]:
                            self.s["top"][k]["live"] = {i: x for i, x in self.s["top"][k]["live"].items() if x["t"] >= start - 5}
                    self.s["live_at"], self.dirty = now, True
            if self.follower and "follow" in self._shown() and now - self.asked > 120:  # follow reçu pendant que le programme était fermé
                self.asked = now
                try:
                    got = self.follower()
                    t = calendar.timegm(time.strptime(got[1][:19], "%Y-%m-%dT%H:%M:%S")) if got else 0
                    with self.lock:
                        old = self.s["last"].get("follow")
                        if got and (not old or t > old["t"] + 5 and got[0].lower() != old["w"].lower()):
                            self._set("follow", _line(got[0], 40), t=t)
                except Exception as e:  # noqa: BLE001  (compte pas connecté, pas modérateur… : on attend le prochain follow)
                    print(f"[derniers] dernier follow : {e}")
        if self.dirty:
            self.save()

    def start(self):
        def loop():
            while True:
                try:
                    self.tick()
                except Exception as e:  # noqa: BLE001
                    print(f"[derniers] erreur : {e}")
                time.sleep(15)
        threading.Thread(target=loop, daemon=True).start()

    # ---- à la main ----
    def act(self, req):
        """op : set {k, who} (corriger ou remplir une case) | clear (tout oublier) | top (remettre les classements à zéro)."""
        op = req.get("op")
        with self.lock:
            if op == "set":
                k, who = req.get("k"), _line(req.get("who"), 40).lstrip("@")
                if k not in ITEMS or k.startswith("top_"):
                    raise ValueError("case inconnue")
                if who:
                    self._set(k, who)
                else:
                    self.s["last"].pop(k, None)
            elif op == "clear":
                self.s = {**_blank(), "live_at": self.s["live_at"]}
            elif op == "top":
                self.s["top"] = _blank()["top"]
            else:
                raise ValueError("opération inconnue")
            self.save()

    # ---- affichage ----
    def value(self, k, period):
        with self.lock:
            if not k.startswith("top_"):
                x = self.s["last"].get(k)
                return (x["w"], x["a"], x["t"]) if x else None
            self._month()
            d = self.s["top"][k[4:]][period]
            x = max(d.values(), key=lambda v: v["n"], default=None)
        return (x["w"], f"{_num(x['n'])} bits" if k == "top_bits" else f"× {_num(x['n'])}", f"{x['w']}{x['n']}") if x else None

    def view(self, font="", demo=False):
        c, cells = self.cfg(), []
        for i in c["items"]:
            if not i["on"]:
                continue
            v = self.value(i["k"], c["period"])
            if not v and demo:
                v = (*DEMO[i["k"]], 0)
            if not v and c["hide"]:
                continue
            cells.append({"k": i["k"], "icon": i["icon"], "title": i["label"] or langue.tv(ITEMS[i["k"]][1]), "who": v[0] if v else c["empty"], "d": langue.tv(v[1]) if v and v[1] and c["detail"] else "",
                          "v": v[2] if v else None})
        return {"on": c["on"] or demo, "cells": cells, "font": c["font"] or font, **{k: c[k] for k in ("layout", "secs", "style", "color", "tcolor", "upper")}}

    def status(self):
        c = self.cfg()
        now = {k: self.value(k, c["period"]) for k in ITEMS}
        return {"cfg": c, "now": {k: {"who": v[0], "d": v[1]} for k, v in now.items() if v}, "names": {k: langue.tv(v[1]) for k, v in ITEMS.items()}, "icons": {k: v[0] for k, v in ITEMS.items()}}
