"""
Publie une nouvelle version sur GitHub (pour la personne qui développe le programme, pas dans le paquet distribué).

  python dev/publier.py "Ce qui change"          → prépare et montre ce qui SERAIT publié, n'envoie rien
  python dev/publier.py "Ce qui change" --numero 1.4   → change d'abord le numéro montré aux gens (app/numero.txt)
  python dev/publier.py "Ce qui change" --installateur → fabrique aussi un NOUVEL installateur ; sans ça, le dernier fabriqué est joint
                                                         tel quel (Windows fait plus confiance à un fichier déjà connu)
  python dev/publier.py --tel-quel               → prend le zip et l'installateur DÉJÀ fabriqués, sans rien refabriquer (fichiers signalés aux antivirus,
                                                         analysés…) ; refusé si le programme a changé depuis. Les notes sont celles de app/nouveautes.txt
  python dev/publier.py "Ce qui change" --oui    → envoie le code et crée la version : les gens reçoivent la mise à jour

Il faut git et gh (GitHub CLI) installés et connectés (gh auth login), et REPO rempli dans app/maj.py.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.join(ROOT, "app", "outils"))
import paquet  # noqa: E402  (en premier : il répare le SSL d'Anaconda avant urllib)
import maj  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "dev"))
import installateur  # noqa: E402

FORBIDDEN = re.compile(r"(^|/)(data|dist|sauvegardes|__pycache__)/|\.(log|pyc|tmp|zip|env)$|(^|/)CLAUDE\.md$", re.I)


def tool(name, *places):
    found = shutil.which(name) or next((p for p in map(os.path.expandvars, places) if os.path.isfile(p)), None)
    if not found:
        sys.exit(f"{name} n'est pas installé.")
    return found


GIT = tool("git", r"%ProgramFiles%\Git\cmd\git.exe", r"%LOCALAPPDATA%\Programs\Git\cmd\git.exe")
GH = tool("gh", r"%ProgramFiles%\GitHub CLI\gh.exe", r"%LOCALAPPDATA%\Programs\GitHub CLI\gh.exe")
os.environ["PATH"] = os.path.dirname(GIT) + os.pathsep + os.environ.get("PATH", "")  # gh a besoin de git


def run(*cmd, check=True):
    r = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode("utf-8", "replace").strip()
    if check and r.returncode:
        sys.exit(f"Échec : {os.path.basename(cmd[0])} {' '.join(cmd[1:3])}\n{out}")
    return out


def check_staged():
    """Dernier contrôle avant l'envoi : aucun fichier personnel, aucun secret de data/ dans ce qui part."""
    files = [f for f in run(GIT, "-c", "core.quotepath=off", "ls-files").splitlines() if f]
    bad = [f"{f} ne doit pas être publié" for f in files if FORBIDDEN.search(f)]
    personal = paquet.secrets_to_check() + [os.environ.get("USERPROFILE") or "\0"]
    for f in files:
        content = subprocess.run([GIT, "show", ":" + f], cwd=ROOT, stdout=subprocess.PIPE).stdout.lower()
        bad += [f"{f} contient une info personnelle (« {s[:2]}… »)" for s in personal if s.lower().encode("utf-8") in content]
    if bad:
        sys.exit("RIEN n'a été publié :\n  - " + "\n  - ".join(bad))
    return files


def same_files(zpath):
    """--tel-quel : le zip et le contenu de l'installateur sont-ils exactement le programme actuel ? Renvoie les différences."""
    bad = []
    with zipfile.ZipFile(zpath) as z:
        inside = {n.split("/", 1)[1]: z.read(n) for n in z.namelist() if "/" in n and not n.endswith("/")}
    names = {n for n in run(GIT, "-c", "core.quotepath=off", "ls-files", "app").splitlines() if n in inside or n.startswith("app/langues/")}
    for n in sorted(names | set(inside)):
        path = os.path.join(ROOT, *n.split("/"))
        cur = open(path, "rb").read() if os.path.isfile(path) else None
        if cur != inside.get(n):
            bad.append("zip : " + n)
        stage = os.path.join(installateur.STAGE, *n.split("/"))
        if n.startswith("app/") and (not os.path.isfile(stage) or open(stage, "rb").read() != cur) and not n.startswith("app/aide/"):
            bad.append("installateur : " + n)
    return bad


def main():
    args = sys.argv[1:]
    asis = "--tel-quel" in args
    new = ""
    if "--numero" in args:
        i = args.index("--numero")
        new = maj.number((args[i + 1:i + 2] or [""])[0].lstrip("vV"))
        if not new:
            sys.exit("numéro invalide (ex. --numero 1.4)")
        del args[i:i + 2]
    notes = " ".join(a for a in args if not a.startswith("--")).strip()
    if asis and ("--installateur" in args or new):
        sys.exit("--tel-quel ne refabrique rien : à utiliser seul (avec --oui pour envoyer)")
    if asis:
        with open(os.path.join(ROOT, "app", "nouveautes.txt"), encoding="utf-8") as f:
            notes = f.read().strip()
    if not notes:
        sys.exit(__doc__)
    if not re.match(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$", maj.REPO):
        sys.exit("REPO n'est pas rempli dans app/maj.py (ex. \"compte/depot\").")
    run(GH, "auth", "status")
    if not os.path.isdir(os.path.join(ROOT, ".git")):
        run(GIT, "init", "-b", "main")
        run(GIT, "remote", "add", "origin", f"https://github.com/{maj.REPO}.git")
    # Les commits sont publics : adresse « noreply » de GitHub, jamais la vraie adresse mail
    me = json.loads(run(GH, "api", "user"))
    run(GIT, "config", "user.name", me["login"])
    run(GIT, "config", "user.email", f"{me['id']}+{me['login']}@users.noreply.github.com")
    run(GIT, "config", "credential.https://github.com.helper", f'!"{GH.replace(os.sep, "/")}" auth git-credential')

    if new:
        with open(os.path.join(ROOT, "app", "numero.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(new + "\n")
    num = maj.number()
    if not num:
        sys.exit("app/numero.txt doit contenir le numéro de version (ex. 1.4)")
    title = f"Mise à jour V{num}"
    names = [r["name"] for r in json.loads(run(GH, "release", "list", "--repo", maj.REPO, "--limit", "100", "--json", "name", check=False) or "[]")]
    if any(str(n).endswith(f" V{num}") for n in names):  # l'ancien nom compte aussi
        sys.exit(f"La V{num} est déjà publiée : choisis un nouveau numéro avec --numero")
    # Nouveautés montrées dans la fenêtre d'accueil de cette version (incluses dans le zip)
    with open(os.path.join(ROOT, "app", "nouveautes.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(notes.strip() + "\n")
    if not asis:
        paquet.main()
    ver = maj.version()
    zips = sorted(glob.glob(os.path.join(ROOT, "dist", "*.zip")), key=os.path.getmtime)
    if asis:
        bad = same_files(zips[-1])
        if bad or not installateur.latest():
            sys.exit("Le programme a changé depuis la fabrication (relance sans --tel-quel, avec --installateur) :\n  - " + "\n  - ".join(bad[:15] or ["pas d'installateur"]))
    with open(zips[-1], "rb") as f:
        if maj.check_files(maj.read_zip(f.read())) != ver:
            sys.exit("le zip ne correspond pas à la version")
    if "--installateur" in sys.argv:
        r = subprocess.run([sys.executable, os.path.join(ROOT, "dev", "installateur.py")], cwd=ROOT)
        if r.returncode:
            sys.exit("l'installateur n'a pas pu être fabriqué : rien n'a été publié")
    setup = installateur.latest()
    if setup and installateur.python_of(setup) != installateur.PY_VERSION:  # sinon les programmes installés le proposeraient en boucle
        sys.exit(f"L'installateur {os.path.basename(setup)} ne contient pas Python {installateur.PY_VERSION} (app/python.txt) : ajoute --installateur")
    try:
        new_py = installateur.python_latest()
        if new_py:
            print(f"\n⚠️ Une correction de Python existe ({installateur.PY_VERSION} → {new_py[0]}) : python dev/installateur.py --python, puis publie avec --installateur")
    except (OSError, ValueError, KeyError) as e:
        print(f"\n(Dernière version de Python non vérifiée : {e})")
    # l'installateur est facultatif ; le zip, lui, reste OBLIGATOIRE : les versions installées ne cherchent que lui
    tag = "v" + ver.replace("-", ".").replace(" ", "-").replace(":", "")
    run(GIT, "add", "-A")
    files = check_staged()
    print(f"\nDépôt   : https://github.com/{maj.REPO}\nVersion : V{num} ({tag})\nInstall. : {os.path.basename(setup) if setup else 'AUCUN (ajoute --installateur)'}\nNotes   : {notes}\n{len(files)} fichiers publics. Changements :")
    print(run(GIT, "-c", "core.quotepath=off", "diff", "--cached", "--stat") or "  (aucun)")
    if "--oui" not in sys.argv:
        print("\nRien n'a été envoyé. Pour publier : même commande avec --oui")
        return
    run(GIT, "commit", "--allow-empty", "-m", f"V{num} : {notes}")
    if '"name"' not in run(GH, "repo", "view", maj.REPO, "--json", "name", check=False):
        run(GH, "repo", "create", maj.REPO, "--public", "--description",
            "Transforme ton téléphone en télécommande de live (Windows)")
    run(GIT, "push", "-u", "origin", "main")
    print(run(GH, "release", "create", tag, zips[-1], *([setup] if setup else []), "--repo", maj.REPO, "--target", "main",
              "--title", title, "--notes", notes))
    print("Publié : les programmes installés proposeront cette version dans les 6 heures (ou au prochain démarrage).")


if __name__ == "__main__":
    main()
