"""
Remplacer (ou lire) un fichier de data/ sans échec. Sous Windows, os.replace() est refusé (« Accès refusé ») si le fichier est lu au même instant,
par le programme lui-même ou par l'antivirus : on réessaie pendant environ 2 secondes. À utiliser À LA PLACE de os.replace() partout.
"""
import json
import os
import time


def replace(src, dst):
    for n in range(20):
        try:
            return os.replace(src, dst)
        except PermissionError:
            if n == 19:
                raise
            time.sleep(0.01 * (n + 1))


def load(path):
    """json.load() d'un fichier de data/ : pendant qu'il est remplacé, l'ouverture est refusée une fraction de seconde."""
    for n in range(10):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:
            if n == 9:
                raise
            time.sleep(0.01 * (n + 1))
