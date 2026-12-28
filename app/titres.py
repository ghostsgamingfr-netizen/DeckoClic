"""
Titre et jeu (catégorie Twitch) du live : modèles enregistrés et variables du titre.

config.json `titres` = [{name, title, game, game_id}] ; title vide = titre inchangé, game vide = jeu inchangé.
L'appel à Twitch est dans twitch.py (`Twitch.do`, actions title / title_get / categories).
"""
import re
import time

import langue

TITLE_MAX = 140  # limite de Twitch
MODELS_MAX = 30
DAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def _line(v, limit):
    return " ".join(str(v if v is not None else "").split())[:limit]


def clean(d, strict=True):
    """{title, game, game_id} propres ; au moins le titre ou le jeu."""
    d = d if isinstance(d, dict) else {}
    out = {"title": _line(d.get("title"), 200), "game": _line(d.get("game"), 100), "game_id": str(d.get("game_id") or "").strip()}
    if not re.match(r"^\d{1,20}$", out["game_id"]) or not out["game"]:
        out["game_id"] = ""
    if strict and not (out["title"] or out["game"]):
        raise ValueError("écris un titre ou choisis un jeu")
    if strict and "{" not in out["title"] and len(out["title"]) > TITLE_MAX:
        raise ValueError(f"titre trop long ({TITLE_MAX} caractères au maximum)")
    return out


def models(cfg):
    lst = cfg.get("titres")
    out = [{"name": _line(m.get("name"), 40), **clean(m, False)} for m in (lst if isinstance(lst, list) else []) if isinstance(m, dict)]
    return [m for m in out if m["title"] or m["game"]][:MODELS_MAX]


def clean_models(lst):
    if not isinstance(lst, list) or len(lst) > MODELS_MAX:
        raise ValueError(f"{MODELS_MAX} modèles au maximum")
    return [{"name": _line((m if isinstance(m, dict) else {}).get("name"), 40), **clean(m)} for m in lst]


def fill(title, game, now=None):
    """{jeu}, {date} et {jour} dans le titre ({compteur} est remplacé avant), coupé à la limite de Twitch."""
    t = now or time.localtime()
    for k, v in (("{jeu}", game), ("{date}", time.strftime("%d/%m/%Y", t)), ("{jour}", langue.day(t.tm_wday) or DAYS[t.tm_wday])):
        title = re.sub(re.escape(k), lambda _m, v=v: v or "", title, flags=re.I)
    return _line(title, TITLE_MAX)
