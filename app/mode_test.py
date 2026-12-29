"""
Mode test : de faux viewers passent dans les VRAIES fonctions (réactions, tirage, roues, subathon, compteurs, objectifs, générique…).

- Rien ne part sur Twitch : les messages et actions du chat sont juste notés (`log`), le live et l'enregistrement ne démarrent pas.
- À l'arrêt, les valeurs reviennent comme avant. data/test.json garde ces valeurs pendant le test : si le PC plante, elles sont remises
  au prochain lancement. Les RÉGLAGES changés pendant le test sont gardés (goals, counters, roues : seules les valeurs sont remises).
- Refusé pendant un live ; s'arrête tout seul quand un live démarre ou après `mins` minutes.
"""
import copy
import json
import os
import queue
import random
import re
import threading
import time

import fichiers
import langue
import evenements

NAMES = ("Lina Tofu Comete Pixel Orage Kiwi Hibou Mango Nova Renard Citron Panda Luna Biscuit Vega Cactus Loutre Moka Astro Prune Robin Noisette Tempo Gaufre "
         "Koala Saphir Zeste Pistache Turbo Myrtille").split()
SAYS = ("Salut tout le monde !", "gg", "Trop bien ce live", "Mdr", "Bonsoir 👋", "Tu joues à quoi après ?", "Let's go !", "😂😂", "C'était chaud", "Le son est nickel", "Hello le chat",
        "Première fois ici, c'est cool", "Bien joué !", "On est ensemble 💜", "Aïe…", "Encore une !", "Quel skill", "Je reste jusqu'à la fin")
COLORS = ("#ff6b81", "#7bed9f", "#70a1ff", "#eccc68", "#c9a6ff", "#ff9f43")
BADGES = {"viewer": "", "sub": "subscriber/3", "vip": "vip/1", "mod": "moderator/1", "streamer": "broadcaster/1"}
FIRE = {"hello": 1, "sub": 1, "resub": 1, "gift": 5, "bits": 100, "raid": 25, "follow": 1, "points": 1, "yt_super": 5, "yt_member": 1, "yt_gift": 5}
AUTO = ("sub", "resub", "gift", "bits", "raid", "follow", "yt_super", "yt_member")
PACE = {"calme": 5.0, "normal": 2.5, "rapide": 1.0}
DEMOS = ("events", "giveaway", "songs", "wheel", "countdown", "counter", "goal", "social", "latest", "credits", "alerts", "chat", "commands", "loyalty", "lives", "title")
LIVE = re.compile(r"^(Start|Stop|Toggle|Pause|Resume)(Stream|Record|RecordPause|Output|VirtualCam)$", re.I)
KEYS = re.compile(r"(start|stop|pause|unpause)(streaming|recording)", re.I)


def _int(v, lo, hi, d):
    try:
        return max(lo, min(hi, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return d


def clean(o):
    o = o if isinstance(o, dict) else {}
    kinds = [k for k in AUTO if k in o["kinds"]] if isinstance(o.get("kinds"), list) else list(AUTO)
    return {"auto": bool(o.get("auto")), "pace": o.get("pace") if o.get("pace") in PACE else "normal", "viewers": _int(o.get("viewers"), 1, 300, 20),
            "mins": _int(o.get("mins"), 1, 120, 10), "kinds": kinds}


def starts_live(a):
    """Ce bouton lance-t-il tout de suite un vrai live ?"""
    if not isinstance(a, dict):
        return False
    return a.get("type") == "stream" and a.get("do") in ("start_stream", "toggle_stream") or a.get("type") == "multistream" and a.get("do") in ("start", "toggle") or \
        a.get("type") == "multi" and any(starts_live(s) for s in a.get("steps") or [])


def simulated(a):
    """Ce que l'action aurait fait, si elle ne doit pas être faite en mode test ; None = elle est vraiment faite."""
    t, do = a.get("type"), str(a.get("do") or "")
    if t == "stream" and do.endswith(("_stream", "_record")):
        return {"start": "démarrer", "stop": "arrêter", "toggle": "démarrer / arrêter"}.get(do.split("_")[0], do) + (" le live" if do.endswith("stream") else " l'enregistrement")
    if t == "multistream":
        return "multistream : " + do
    if t == "vertical" and do != "scene":
        return "live vertical : " + do
    if t == "obs" and LIVE.match(str(a.get("request") or "")):
        return "OBS : " + a["request"]
    if t == "obshotkey" and KEYS.search(str(a.get("name") or "")):
        return "raccourci OBS : " + a["name"]
    if t == "streamlabs" and re.search("stream|record", str(a.get("method") or ""), re.I):
        return "Streamlabs : " + a["method"]
    return None


class Mode:
    def __init__(self, path, live, channel, mods, cancel=lambda ids: None):
        """live() → True / False / None ; mods : {goals, counters, timers, wheels, giveaway, credits, events, commands, socials, alerts, auto} ; cancel(ids) : minuteurs."""
        self.path, self.live, self.channel, self.m, self.cancel = path, live, channel, mods, cancel
        self.lock, self.llock, self.tl = threading.RLock(), threading.Lock(), threading.local()
        self.on, self.run, self.ends, self.grace, self.opts = False, 0, 0, 0, clean({})
        self.logs, self.n, self.uid, self.timers, self.mem, self.busy = [], 0, 0, set(), {}, set()
        self.why = ""

    # ---- « cette action vient-elle du test ? » (même si elle finit après l'arrêt) ----
    def active(self):
        return self.on or getattr(self.tl, "on", False) or time.monotonic() < self.grace

    def carry(self, fn):
        """fn gardera le mode test dans un autre fil, même après l'arrêt."""
        if not self.active():
            return fn

        def go(*a, **k):
            old, self.tl.on = getattr(self.tl, "on", False), True
            try:
                return fn(*a, **k)
            finally:
                self.tl.on = old
        return go

    def log(self, kind, text, who="", **more):
        """kind : chat (faux viewer) | bot (message qui serait parti) | event | sim (action non faite)."""
        with self.llock:
            self.n += 1
            self.logs = self.logs[-79:] + [{"i": self.n, "t": int(time.time()), "kind": kind, "who": who, "text": str(text)[:500], **more}]

    # ---- valeurs à remettre ----
    def _take(self):
        m = self.m
        with m["timers"].lock, m["giveaway"].lock, m["credits"].lock, m["wheels"].lock, m["songs"].lock:
            return copy.deepcopy({"goals": {g["id"]: g.get("count", 0) for g in m["goals"].goals}, "counters": m["counters"].values(), "timers": m["timers"].s,
                                  "wheels": {w["id"]: [i["t"] for i in w["items"] if i["out"]] for w in m["wheels"].wheels}, "history": m["wheels"].history,
                                  "giveaway": m["giveaway"].s, "people": m["credits"].people, "live_at": m["credits"].live_at, "songs": m["songs"].s, "latest": m["latest"].s})

    def _put(self, d, crash=False):
        m, now = self.m, time.time()
        w = m["wheels"]
        with w.lock:  # d'abord la roue : un tirage en cours ne doit plus donner de résultat
            w.stop()
            for x in w.wheels:
                if x["id"] in d["wheels"]:
                    for i in x["items"]:
                        i["out"] = i["t"] in d["wheels"][x["id"]]
            w.history = d["history"]
            w._save()
        g = m["giveaway"]
        with g.lock:
            g.s, g.drawing, g.hello, g.error = d["giveaway"], False, 0, None
            g.reminded = now
            g.save()
        if d.get("songs"):
            m["songs"].restore(d["songs"])
        if d.get("latest"):
            m["latest"].restore(d["latest"])
            m["latest"].save()
        g = m["goals"]
        with g.lock:
            for x in g.goals:
                x["count"] = d["goals"].get(x["id"], x.get("count", 0))
            g._save()
        c = m["counters"]
        with c.lock:
            for x in c.items:
                x["value"] = d["counters"].get(x["id"], x["value"])
            c._save()
        t = m["timers"]
        with t.lock:
            t.s = d["timers"]
            for x in t.list():
                if crash:
                    t._gap(x, now, 0)
                elif x["id"] in t.s:
                    t.s[x["id"]]["seen"] = now
            t.dirty = True
            t._save()
        c = m["credits"]
        with c.lock:
            c.cur, c.people, c.live_at = None, d["people"], d["live_at"]
        c._save()

    def recover(self):
        """Au lancement : le programme a été fermé pendant un test."""
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
        except OSError:
            return
        except ValueError:
            d = None
        try:
            if d:
                self._put(d, crash=True)
                print("[mode test] valeurs d'avant le test remises")
        except (KeyError, TypeError, AttributeError, OSError) as e:
            print(f"[mode test] valeurs non remises : {e}")
        self._forget()

    def _forget(self):
        try:
            os.remove(self.path)
        except OSError:
            pass

    # ---- marche / arrêt ----
    def start(self, opts=None):
        if self.live() is True:
            raise ValueError("tu es en live : le mode test est bloqué pour ne rien montrer à tes viewers")
        with self.lock:
            if opts is not None:
                self.opts = clean(opts)
            self.ends = time.time() + self.opts["mins"] * 60
            if self.on:
                return
            d, m = self._take(), self.m
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            fichiers.replace(tmp, self.path)
            ev = m["events"]
            with ev.lock:
                self.mem = {"seen": ev.seen, "cool": ev.cool, "last": ev.last, "auto": copy.deepcopy(m["auto"].st)}
                ev.seen, ev.cool, ev.last = {}, {}, []
            for k in ("commands", "wheels", "timers", "counters"):
                self.mem[k], m[k].cool = m[k].cool, {}
            m["credits"].people = {}
            m["loyal"].begin()
            m["resume"].begin()
            self.logs, self.timers, self.why, self.grace, self.busy = [], set(), "", 0, set()
            self.on, self.run = True, self.run + 1
        self.log("sim", "Mode test lancé : rien ne part sur Twitch")
        threading.Thread(target=self._loop, args=(self.run,), daemon=True).start()

    def stop(self, why="", grace=True):
        with self.lock:
            if not self.on:
                return
            self.on, self.why = False, why
            self.grace = time.monotonic() + 2 if grace else 0  # réponses du chat déjà en route
            m = self.m
            try:
                while True:
                    m["events"].todo.get_nowait()
            except queue.Empty:
                pass
            self.cancel(self.timers)
            with open(self.path, encoding="utf-8") as f:
                self._put(json.load(f))
            m["loyal"].end()
            m["resume"].end()
            ev = m["events"]
            with ev.lock:
                ev.seen, ev.cool, ev.last = self.mem["seen"], self.mem["cool"], self.mem["last"]
            with m["auto"].lock:
                m["auto"].st = self.mem["auto"]
            for k in ("commands", "wheels", "timers", "counters"):
                m[k].cool = self.mem[k]
            self._forget()
        self.log("sim", "Mode test arrêté" + (f" ({why})" if why else "") + " : tout est remis comme avant")

    def status(self, since=0):
        with self.llock:
            logs = [x for x in self.logs if x["i"] > since]
        return {"on": self.on, "left": max(0, round(self.ends - time.time())) if self.on else 0, "opts": self.opts, "log": logs, "why": self.why, "busy": sorted(self.busy)}

    # ---- faux viewers ----
    def viewer(self, i=None):
        i = random.randrange(self.opts["viewers"]) if i is None else i
        name = NAMES[i % len(NAMES)] + (str(i // len(NAMES) + 1) if i >= len(NAMES) else "") + "_test"
        return {"name": name, "id": f"test-{i}", "role": "mod" if i % 10 == 3 else "vip" if i % 10 == 6 else "sub" if i % 3 == 0 else "viewer", "color": COLORS[i % len(COLORS)]}

    def new(self):
        """Quelqu'un que le chat n'a jamais vu."""
        self.uid += 1
        return {**self.viewer(self.uid - 1), "id": f"test-n{self.uid}"}

    def _check(self, run=None):
        if not self.on or run is not None and run != self.run:
            raise ValueError("le mode test est arrêté")

    def say(self, v, text, run=None):
        text = re.sub(r"[\r\n]+", " ", str(text)).strip()[:300]
        if not text:
            raise ValueError("écris un message")
        with self.lock:
            self._check(run)
            ev = self.m["events"]
            line = f"@badge-info=;badges={BADGES[v['role']]};color={v['color']};display-name={v['name']};first-msg=1;room-id=1;user-id={v['id']} " \
                   f":{v['name'].lower()}!x@x PRIVMSG #{self.channel() or 'test'} :{text}"
            self.log("chat", text, v["name"], role=v["role"], color=v["color"])
            if ev.on_chat:
                ev.on_chat(line)
            hello = evenements.Reader().event(line, True)
            if hello:
                ev.handle(hello)

    def fire(self, kind, n=None, who=None, text="", reward="", run=None):
        if kind not in FIRE:
            raise ValueError("événement inconnu")
        v = self.new()
        name = re.sub(r"\s+", " ", str(who or "")).strip()[:40] or v["name"]
        if kind == "hello":
            return self.say({**v, "name": name.replace(" ", "_")}, text or "Salut ! 👋", run)
        n = _int(n, 1, 1_000_000, FIRE[kind])
        ev = {"event": "sub" if kind == "resub" else kind, "n": n, "who": name, "id": v["id"], "message": str(text or ("Ceci est un message de test" if kind in ("bits", "points", "yt_super") else ""))[:500]}
        if kind in ("sub", "resub"):
            ev.update(n=1, sub="resub" if kind == "resub" else "new", months=max(2, n) if kind == "resub" else 1, tier="1000")
        if kind == "raid":
            ev["login"] = re.sub(r"\W", "", name).lower()[:25]  # shoutout et {jeu} : simulés
        if kind == "points":
            ev.update(n=1, reward=reward or self._reward())
        with self.lock:
            self._check(run)
            self.log("event", evenements.text(ev), name)
            self.m["events"].handle(ev)

    def _reward(self):
        rules = [r.get("reward") for r in evenements.active(self.m["events"].config()) if r["event"] == "points"] + [t.get("reward") for t in self.m["timers"].list()]
        return next((r for r in rules if r), "Récompense de test")

    # ---- live simulé ----
    def _loop(self, run):
        after, checked = time.monotonic() + 1, time.monotonic()
        while self.on and run == self.run:
            time.sleep(0.5)
            try:
                now = time.monotonic()
                if time.time() > self.ends:
                    return self.stop("temps écoulé")
                if now - checked > 4:
                    checked = now
                    if self.live() is True:
                        return self.stop("un vrai live a démarré")
                self._winner(run)
                if self.opts["auto"] and now >= after:
                    after = now + PACE[self.opts["pace"]] * random.uniform(0.6, 1.4)
                    self._something(run)
            except ValueError:
                pass
            except Exception as e:  # noqa: BLE001
                print(f"[mode test] erreur : {e}")

    def _winner(self, run):
        """Le gagnant d'un tirage doit écrire : le faux viewer répond au bout de quelques secondes."""
        with self.lock:
            g = self.m["giveaway"]
            w = next((w for w in g.s["winners"] if w["state"] == "wait" and str(w["id"]).startswith("test-") and time.time() - w["t"] > 4), None)
            if w:
                self.say({"name": w["name"], "id": w["id"], "role": "viewer", "color": COLORS[0]}, "Oui je suis là !! 🎉", run)

    def _something(self, run):
        if self.opts["kinds"] and random.random() < 0.25:
            k = random.choice(self.opts["kinds"])
            return self.fire(k, {"gift": random.choice((1, 1, 5, 10)), "bits": random.choice((50, 100, 250, 1000)), "raid": random.randint(3, 80), "resub": random.randint(2, 30),
                                 "yt_super": random.choice((2, 5, 10))}.get(k), run=run)
        v = self.viewer()
        g = self.m["giveaway"]
        if g.s["open"] and random.random() < 0.6:
            return self.say(v, "!" + g.cfg()["word"], run)
        words = self._words()
        self.say(v, "!" + random.choice(words) if words and random.random() < 0.15 else langue.tv(random.choice(SAYS)), run)

    def _words(self):
        m = self.m
        return [c["cmd"] for c in m["commands"].list() if c["on"]] + sorted(m["counters"].words()) + sorted(m["timers"].words()) + [w for w in [m["loyal"].cfg()["cmd"]] if w and m["loyal"].words()]

    # ---- « Tester » une fonction ----
    def items(self):
        m = self.m
        return {"wheel": [{"id": w["id"], "name": w["name"]} for w in m["wheels"].wheels], "countdown": [{"id": t["id"], "name": t["name"]} for t in m["timers"].list()],
                "counter": [{"id": c["id"], "name": c["name"]} for c in m["counters"].items], "goal": [{"id": g["id"], "name": g["title"]} for g in m["goals"].goals if g.get("on", True)]}

    def demo(self, kind, item=None):
        if kind not in DEMOS:
            raise ValueError("test inconnu")
        m, x = self.m, None
        lst = self.items().get(kind)
        if lst is not None:
            x = next((i for i in lst if i["id"] == item), None) if item else lst[0] if lst else None
            if not x:
                raise ValueError("rien à tester : crée d'abord " + {"wheel": "une roue", "countdown": "un minuteur", "counter": "un compteur", "goal": "un objectif affiché"}[kind])
        rules = evenements.active(m["events"].config())
        cmds = [c for c in m["commands"].list() if c["on"]]
        if kind == "events" and not rules:
            raise ValueError("aucune réaction activée : crée-en une d'abord")
        if kind == "commands" and not cmds:
            raise ValueError("aucune commande activée : crée-en une d'abord")
        if kind == "credits" and not m["credits"].cfg()["on"]:
            raise ValueError("active d'abord le générique")
        if kind == "loyalty" and not m["loyal"].cfg()["on"]:
            raise ValueError("active d'abord la fidélité")
        if kind == "lives" and not m["resume"].on():
            raise ValueError("coche d'abord « Garder les chiffres de chaque live »")
        if kind == "latest" and not m["latest"].cfg()["on"]:
            raise ValueError("active d'abord les derniers évènements")
        if kind == "social" and not any(i["on"] for i in m["socials"].cfg()["items"]):
            raise ValueError("ajoute d'abord un réseau")
        self.start()
        with self.lock:
            if kind in self.busy:
                raise ValueError("ce test est déjà en cours")
            self.busy.add(kind)
            run = self.run

        def go():
            try:
                getattr(self, "_d_" + kind)(run, x, rules if kind == "events" else cmds)
            except Exception as e:  # noqa: BLE001
                if self.on and run == self.run:
                    self.log("sim", f"⚠️ {e}")
            finally:
                if run == self.run:
                    self.busy.discard(kind)
        threading.Thread(target=self.carry(go), daemon=True).start()

    def _do(self, run, fn):
        with self.lock:
            self._check(run)
            fn()

    def _d_events(self, run, x, rules):
        done = set()
        for r in rules:
            kind = "resub" if r["event"] == "sub" and r.get("subs") and "new" not in r["subs"] and "resub" in r["subs"] else r["event"]
            for k in ("sub", "gift") if kind == "allsub" else (kind,):
                n = max(FIRE[k] if not r.get("min") else 1, _int(r.get("min"), 0, 1_000_000, 0))
                if (k, n) not in done:
                    done.add((k, n))
                    self.fire(k, n, reward=r.get("reward") or "", run=run)
                    time.sleep(2)

    def _d_giveaway(self, run, x, _):
        g = self.m["giveaway"]
        if g.drawing:
            raise ValueError("un tirage est déjà en cours")
        if not g.s["open"]:
            self._do(run, lambda: g.act("open"))
        word, level = g.cfg()["word"], g.cfg()["level"]
        role = {"sub": "sub", "vip": "vip", "subvip": "sub"}.get(level)
        for i in range(self.opts["viewers"]):
            v = self.viewer(i)
            self.say({**v, "role": role or v["role"]}, "!" + word, run)
            time.sleep(min(0.4, 8 / self.opts["viewers"]))
        time.sleep(1.5)
        self._do(run, lambda: g.act("draw"))

    def _d_songs(self, run, x, _):
        """Des vidéos connues et libres ou très courtes ; la vérification et la lecture sont les vraies."""
        g = self.m["songs"]
        if not g.s["open"]:
            self._do(run, self.m["songs_open"])
        c = g.cfg()
        role = {"sub": "sub", "vip": "vip", "mod": "mod"}.get(c["level"])
        for i, link in enumerate(("https://youtu.be/jNQXAC9IVRw", "https://youtu.be/YE7VzlLtp-4", "ma chanson préférée", "https://youtu.be/YE7VzlLtp-4")):
            v = self.viewer(i)
            if c["reward"]:
                self.log("event", f"« {c['reward']} » : {link}", v["name"])
                self._do(run, lambda v=v, link=link: g.reward({"event": "points", "who": v["name"], "reward": c["reward"], "text": link}))
            else:
                self.say({**v, "role": role or "viewer"}, f"!{c['cmd']} {link}", run)
            time.sleep(1.5)
        for k in ("cmd_song", "cmd_queue"):
            if c[k]:
                self.say(self.viewer(4), "!" + c[k], run)

    def _d_wheel(self, run, x, _):
        self._do(run, lambda: self.m["wheels"].go(x["id"], self.viewer()["name"]))

    def _d_countdown(self, run, x, _):
        t = self.m["timers"]
        c = t.get(x["id"])
        self._do(run, lambda: t.near(x["id"]))
        self.log("sim", f"« {x['name']} » : 8 secondes avant la prochaine alarme (ou la fin)")
        if c["kind"] == "subathon":
            time.sleep(1.5)
            for k in ("sub", "resub", "bits", "gift", "follow", "points", "raid", "yt_super", "yt_member"):
                if (c.get("add") or {}).get("sub1" if k == "sub" else k):
                    return self.fire(k, max(FIRE[k], c.get("bits_n") or 100) if k == "bits" else 1 if k == "gift" else None, reward=c.get("reward") or "", run=run)

    def _d_counter(self, run, x, _):
        c = self.m["counters"].get(x["id"])
        if not c["cmd"]:
            return self._do(run, lambda: self.m["counters"].act({"id": x["id"], "do": "add", "n": 1}))
        v = {**self.viewer(3), "role": "mod"}
        self.say(v if c.get("level") != "streamer" else {**v, "role": "streamer"}, f"!{c['cmd']} +1", run)
        time.sleep(2)
        self.say(self.viewer(1), "!" + c["cmd"], run)

    def _d_goal(self, run, x, _):
        g = self.m["goals"].get(x["id"])
        k = {"subs": "gift", "bits": "bits", "follows": "follow", "yt_super": "yt_super"}.get(g["kind"])
        if k:
            return self.fire(k, run=run)
        self._do(run, lambda: self.m["goals"].act({"id": x["id"], "do": "add", "n": 1}))

    def _d_social(self, run, x, _):
        self._do(run, lambda: self.m["socials"].act("show"))

    def _d_latest(self, run, x, _):
        for k, n in (("follow", 1), ("sub", 1), ("bits", 500), ("gift", 5), ("raid", 42), ("bits", 100), ("resub", 12), ("follow", 1)):
            self.fire(k, n, run=run)
            time.sleep(1.2)

    def _d_alerts(self, run, x, _):
        self._do(run, lambda: self.m["alerts"].push({"type": "alert", "gif": "", "fx": "confettis", "text": "Merci {pseudo} ! 🎉", "ms": 6000, "pos": "center", "anim": "zoom", "size": 40, "tcolor": "#ffffff",
                                                     "hl": "#ffd166", "who": self.viewer()["name"], "n": 5}))

    def _d_credits(self, run, x, _):
        for k, n in (("raid", 42), ("sub", 1), ("resub", 12), ("gift", 5), ("bits", 500), ("bits", 100), ("follow", 1), ("yt_super", 10), ("yt_member", 1)):
            self.fire(k, n, run=run)
        for i in range(self.opts["viewers"]):
            self.say(self.viewer(i), langue.tv(SAYS[i % len(SAYS)]), run)
        self._do(run, self.m["credits"].start_show)

    def _d_loyalty(self, run, x, _):
        for i in range(6):
            self.say(self.viewer(i), langue.tv(SAYS[i]), run)
        c = self.m["loyal"].cfg()
        if not c["cmd"]:
            return self.log("sim", "Présences comptées. Aucune commande du chat : regarde la liste dans la partie Fidélité")
        self.m["loyal"].cool = {}
        time.sleep(1)
        self.say(self.viewer(1), "!" + c["cmd"], run)
        if c["other"]:
            time.sleep(min(c["pause"], 15) + 1)
            self.say(self.viewer(2), f"!{c['cmd']} @{self.viewer(4)['name']}", run)

    def _d_lives(self, run, x, _):
        self.log("sim", "10 faux lives dans l'évolution, et un live en cours qui se remplit")
        for k, n in (("hello", 1), ("follow", 1), ("sub", 1), ("bits", 250), ("follow", 1), ("gift", 5), ("raid", 32), ("hello", 1)):
            self.fire(k, n, run=run)
            time.sleep(2)

    def _d_title(self, run, x, _):
        self.m["title"]()

    def _d_chat(self, run, x, _):
        for i in range(12):
            self.say(self.viewer(i), langue.tv(random.choice(SAYS)), run)
            time.sleep(0.8)

    def _d_commands(self, run, x, cmds):
        for c in cmds[:20]:
            self.say({**self.viewer(3), "role": "mod"}, "!" + c["cmd"], run)
            time.sleep(1.2)
