"""Polices de la personne (data/polices/) pour les affichages OBS et l'interface du programme.

Une police se note partout par une référence : "" = police commune (studio), une clé de BUILTIN (polices de Windows, voir
web/polices.js) ou « f:Nom.ttf » (fichier importé). Les fichiers sont envoyés par ce serveur : rien à installer dans Windows,
et ça marche aussi quand OBS est sur un autre PC.
"""
import os
import re

import fichiers

MIME = {".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}
MAGIC = {".ttf": (b"\x00\x01\x00\x00", b"true"), ".otf": (b"OTTO", b"\x00\x01\x00\x00"), ".woff": (b"wOFF",), ".woff2": (b"wOF2",)}
BUILTIN = ("sys", "round", "cond", "impact", "mono", "serif", "comic")
MAX_FILE = 10 * 1024 * 1024
MAX_FONTS = 40
NAME_RE = re.compile(r"^[\w\-()&!+, .]{1,70}\.(ttf|otf|woff2?)$", re.I | re.U)


def valid_name(name):
    name = str(name or "")
    return bool(NAME_RE.match(name)) and not name.startswith(".") and name == os.path.basename(name)


def ref(v):
    """Référence de police vérifiée ("" si elle n'est pas valable)."""
    v = str(v or "")
    return v if v in BUILTIN or (v.startswith("f:") and valid_name(v[2:])) else ""


def looks_like(data, name):
    return data[:4] in MAGIC.get(os.path.splitext(name)[1].lower(), ())


def clean_name(name):
    base, ext = os.path.splitext(os.path.basename(str(name or "").replace("\\", "/")))
    if ext.lower() not in MIME:
        raise ValueError("format non géré : TTF, OTF, WOFF ou WOFF2 (si c'est un zip, extrais-le d'abord)")
    base = re.sub(r"\s+", " ", re.sub(r"[^\w\-()&!+, .]", " ", base, flags=re.U)).strip(" .")[:60].strip(" .") or "police"
    return base + ext.lower()


class Fonts:
    def __init__(self, folder):
        self.folder = folder

    def list(self):
        try:
            return sorted((n for n in os.listdir(self.folder) if valid_name(n)), key=str.lower)
        except OSError:
            return []

    def path(self, name):
        if valid_name(name) and os.path.isfile(os.path.join(self.folder, name)):
            return os.path.join(self.folder, name)
        raise ValueError(f"police introuvable : {name}")

    def read(self, name):
        with open(self.path(name), "rb") as f:
            return f.read(), MIME[os.path.splitext(name)[1].lower()]

    def add(self, name, data):
        name = clean_name(name)
        if not data or len(data) > MAX_FILE:
            raise ValueError("police vide ou trop grosse (10 Mo maximum)")
        if not looks_like(data, name):
            raise ValueError("ce fichier n'est pas une vraie police de ce format")
        have = self.list()
        if name in have and self.read(name)[0] == data:
            return name  # déjà importée
        if len(have) >= MAX_FONTS:
            raise ValueError(f"{MAX_FONTS} polices maximum : supprimes-en une")
        os.makedirs(self.folder, exist_ok=True)
        base, ext = os.path.splitext(name)
        n = 2
        while os.path.exists(os.path.join(self.folder, name)):  # ne remplace jamais un fichier existant
            name = f"{base} ({n}){ext}"
            n += 1
        tmp = os.path.join(self.folder, name + ".tmp")
        with open(tmp, "wb") as f:
            f.write(data)
        fichiers.replace(tmp, os.path.join(self.folder, name))
        return name

    def delete(self, name):
        os.remove(self.path(name))
