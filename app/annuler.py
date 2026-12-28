"""« Annuler » : revenir sur la dernière suppression ou modification pendant quelques minutes.

Chaque modification annulable donne un numéro au hasard à la page, qui affiche un bouton « Annuler ». Rien n'est écrit
sur le disque : les retours en arrière sont perdus à la fermeture du programme.
On ne remet que ce que la modification a changé, et seulement si personne n'y a retouché depuis.
"""
import copy
import secrets
import threading
import time

LATER = "impossible d'annuler : un autre changement a été fait depuis"
_NO = object()


def changed(before, after):
    """{clé: (avant, après)} ; _NO = la clé n'existait pas."""
    return {k: (before.get(k, _NO), after.get(k, _NO)) for k in {**before, **after} if before.get(k, _NO) != after.get(k, _NO)}


def restore(data, diff, strict=True):
    """Remet les anciennes valeurs dans data. strict : refuse tout si une valeur a bougé ; sinon la laisse telle quelle."""
    moved = {k for k, (_, new) in diff.items() if data.get(k, _NO) != new}
    if moved and strict:
        raise ValueError(LATER)
    for k, (old, _) in diff.items():
        if k in moved:
            continue
        if old is _NO:
            data.pop(k, None)
        else:
            data[k] = copy.deepcopy(old)


class Undo:
    def __init__(self, keep=20, clock=time.monotonic):
        self.keep, self.clock, self.lock, self.items = keep, clock, threading.Lock(), {}

    def put(self, text, back, secs=120):
        """back() remet tout comme avant (ValueError si ce n'est plus possible). Renvoie ce qui est envoyé à la page."""
        uid = secrets.token_hex(8)
        with self.lock:
            now = self.clock()
            self.items = {k: v for k, v in self.items.items() if v[1] > now}
            while len(self.items) >= self.keep:
                self.items.pop(next(iter(self.items)))
            self.items[uid] = (back, now + secs)
        return {"id": uid, "text": text}

    def go(self, uid):
        with self.lock:
            back, end = self.items.pop(str(uid), (None, 0))
        if not back or end <= self.clock():
            raise ValueError("trop tard pour annuler ce changement")
        back()


def item(undo, store, attr, iid, do, gone, edited):
    """Lance do() (suppression ou modification de l'élément iid de la liste store.attr) et rend le changement annulable."""
    with store.lock:
        lst = getattr(store, attr)
        pos = next((i for i, x in enumerate(lst) if x.get("id") == iid), None)
        old = copy.deepcopy(lst[pos]) if pos is not None else None
    res = do()
    if old is None:
        return res, None
    with store.lock:
        new = copy.deepcopy(next((x for x in getattr(store, attr) if x.get("id") == iid), None))
    diff = changed(old, new) if new else None
    if diff == {}:
        return res, None

    def back():
        with store.lock:
            cur = getattr(store, attr)
            x = next((x for x in cur if x.get("id") == iid), None)
            if new is None:
                if x:
                    raise ValueError(LATER)
                cur.insert(min(pos, len(cur)), copy.deepcopy(old))
            elif not x:
                raise ValueError(LATER)
            else:
                restore(x, diff, strict=False)  # un compteur qui a bougé en live garde sa valeur
            store._save()
    return res, undo.put(edited if new else gone, back)
