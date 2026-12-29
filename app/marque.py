"""Nom du programme : le SEUL endroit où il est écrit pour le code Python. Pour en changer partout (pages, docs, installateur
compris) : python dev/renommer.py "Nouveau nom". Ne jamais y mettre les repères techniques (préfixe de licence.py, ENTROPY de
tuya.py, clé Run, AppId de l'installateur, classe de fenêtre) : ils doivent rester les mêmes pour toujours.
"""
NOM = "Télécommande de live"        # montré partout
FICHIER = "Telecommande-de-live"     # le même, sans accent ni espace (installateur, en-têtes)
OBS = "Stream Deck"                  # entre parenthèses dans le nom des sources d'OBS : « Alertes (Stream Deck) »
# Noms d'avant : raccourcis renommés, programme déjà ouvert reconnu, sources d'OBS renommées (jamais en double)
ANCIENS = ("Stream Deck mobile",)
ANCIENS_OBS = ()
BASES = ("Affichages", "Alertes", "Chat à l'écran", "Soundboard", "Demandes de chansons", "Objectif : ")  # nos sources d'OBS


def source(base):
    return f"{base} ({OBS})"


def running(manifest):
    """Le manifest.json lu sur le port est-il celui de notre programme (même une version d'avant) ?"""
    return any(n in manifest for n in (NOM, "Stream Deck") + ANCIENS)


def old_sources(names):
    """{ancien nom: nouveau nom} pour nos sources d'OBS créées sous un nom d'avant."""
    out = {}
    for n in names:
        for o in ANCIENS_OBS:
            end = f" ({o})"
            if str(n).endswith(end) and any(n[:-len(end)] == b or b.endswith(" ") and n.startswith(b) for b in BASES):
                new = source(n[:-len(end)])[:100]
                if new != n and new not in names:
                    out[n] = new
    return out


def replace_source(v, pairs):
    """Remplace ces noms dans des réglages (boutons, réactions…) : valeur entière, ou morceau d'un état « visible:Scène⇥Source »."""
    if isinstance(v, dict):
        return {k: replace_source(x, pairs) for k, x in v.items()}
    if isinstance(v, list):
        return [replace_source(x, pairs) for x in v]
    if isinstance(v, str) and any(o in v for o in pairs):
        return "\n".join("\t".join(pairs.get(p, p) for p in line.split("\t")) for line in v.split("\n"))
    return v
