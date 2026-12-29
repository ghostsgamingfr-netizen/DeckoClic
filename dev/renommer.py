"""Change le nom du programme PARTOUT, d'un coup (le jour où le nom définitif est choisi).

  python dev/renommer.py "Nouveau nom"            → montre ce qui changerait, n'écrit rien
  python dev/renommer.py "Nouveau nom" --oui      → l'applique
  --fichier Nouveau-nom : nom sans accent ni espace (installateur) ; sinon il est fabriqué à partir du nom
  --court Nom           : nom court sous l'icône du téléphone (12 lettres au plus ; sinon le nom s'il est assez court)
  --obs "Nom"           : ce qui est écrit entre parenthèses dans les sources d'OBS (sinon le nouveau nom)

Ce que ça change : app/marque.py (tout le code), les pages, les aides, Lancer.bat, LISEZMOI, README. Chez les gens, au lancement suivant :
raccourcis renommés, sources d'OBS renommées (pas de doublon), boutons qui les utilisent corrigés.
Ce que ça ne change JAMAIS : préfixe de licence.py, ENTROPY de tuya.py, clé Run, AppId, classe de fenêtre, étiquettes des versions,
et le dossier à l'intérieur du zip (« StreamDeck-mobile/ » : une version 1.x refuse un zip qui ne le contient pas).
"""
import json
import os
import re
import subprocess
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
import marque  # noqa: E402

SKIP = ("dev/renommer.py", "app/marque.py")
TEXT = (".py", ".html", ".js", ".json", ".md", ".bat", ".txt", ".yml")
NAME_RE = re.compile(r"^[^\\/:*?\"<>|\x00-\x1f'`$&]{2,40}$")  # sert aussi de nom de raccourci et de texte dans les pages


def option(name):
    if name not in sys.argv:
        return ""
    i = sys.argv.index(name)
    v = "".join(sys.argv[i + 1:i + 2])
    del sys.argv[i:i + 2]
    return v


def slug(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")


def files():
    out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
    return [f for f in out.splitlines() if f.endswith(TEXT) and f not in SKIP and os.path.isfile(os.path.join(ROOT, f))]


def new_marque(name, file, obs):
    with open(os.path.join(ROOT, "app", "marque.py"), encoding="utf-8", newline="") as f:
        t = f.read()
    olds = tuple(dict.fromkeys(n for n in marque.ANCIENS + (marque.NOM,) if n != name))
    olds_obs = tuple(dict.fromkeys(n for n in marque.ANCIENS_OBS + (marque.OBS,) if n != obs))
    q = lambda v: '"' + v + '"'  # noqa: E731
    tup = lambda v: "(" + ", ".join(map(q, v)) + ("," if len(v) == 1 else "") + ")"  # noqa: E731
    for key, val in (("NOM", q(name)), ("FICHIER", q(file)), ("OBS", q(obs)), ("ANCIENS", tup(olds)), ("ANCIENS_OBS", tup(olds_obs))):
        t, n = re.subn(rf'(?m)^{key} = ("[^"]*"|\([^)]*\))', lambda m, k=key, v=val: f"{k} = {v}", t)
        if n != 1:
            sys.exit(f"app/marque.py : ligne {key} introuvable")
    return t


def main():
    file, short, obs = option("--fichier"), option("--court"), option("--obs")
    go = "--oui" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    name = args[0].strip()
    file, obs = file or slug(name), obs or name
    short = short or (name if len(name) <= 12 else "")
    if not NAME_RE.match(name) or not NAME_RE.match(obs) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9-]{1,40}$", file) or len(short) > 12:
        sys.exit("nom refusé : 2 à 40 caractères, sans \\ / : * ? \" < > | ' ` $ & ; --court : 12 lettres au plus")
    if any(c not in ".-" and not c.isalnum() and c != " " for c in name):
        print(f"⚠️ « {name} » contient des caractères spéciaux : vérifie bien les raccourcis et l'installateur.\n")
    pairs = [(marque.NOM, name), (marque.FICHIER, file), (f"({marque.OBS})", f"({obs})")]
    changes, total = {}, 0
    for f in files():
        with open(os.path.join(ROOT, f), encoding="utf-8", newline="") as h:
            try:
                old = h.read()
            except UnicodeDecodeError:
                continue
        t = old
        for a, b in pairs:
            t = t.replace(a, b)
        if f == "app/web/manifest.json" and short:
            t = re.sub(r'"short_name": "[^"]*"', f'"short_name": "{short}"', t)
        if f.startswith("app/langues/"):  # dans les autres langues, le nom ne se traduit plus
            d = json.loads(old)
            was = d.get(marque.NOM, marque.NOM)
            d = {k.replace(marque.NOM, name): v.replace(was, name).replace(marque.NOM, name) if marque.NOM in k else v for k, v in d.items()}
            t = json.dumps({k: v for k, v in d.items() if k != v or name not in k}, ensure_ascii=False, indent=0, sort_keys=True)
        if t != old:
            n = sum(old.count(a) for a, _ in pairs)
            changes[f], total = t, total + n
            print(f"  {f} : {n} fois")
    changes["app/marque.py"] = new_marque(name, file, obs)
    print(f"  app/marque.py : NOM = « {name} », FICHIER = « {file} », sources d'OBS « … ({obs}) »\n{total + 1} remplacements dans {len(changes)} fichiers.")
    if go:
        for f, t in changes.items():
            with open(os.path.join(ROOT, f), "w", encoding="utf-8", newline="") as h:
                h.write(t)
        left = [f for f in files() if marque.NOM in open(os.path.join(ROOT, f), encoding="utf-8", errors="ignore").read()]
        print("Fait." + (f" Il reste l'ancien nom dans : {', '.join(left)}" if left else " L'ancien nom n'apparaît plus nulle part."))
    else:
        print("Rien n'a été écrit. Pour l'appliquer : même commande avec --oui")
    print("""
Ensuite, à la main (rien de tout ça n'est fait par ce script) :
  - l'icône : app/outils/icone.py, si elle change aussi ;
  - relancer les tests, puis dev/installateur.py --beta pour essayer l'installation ;
  - hors du dépôt : tutos (../tutos/generateur), notes de version (../annonces), présentation, site, CLAUDE.md et MEMO ;
  - en ligne, avec l'accord de la personne : page du dépôt GitHub (nom, description), application Twitch, Discord, domaine.""")


if __name__ == "__main__":
    main()
