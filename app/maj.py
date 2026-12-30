"""
Mise à jour du programme à partir d'un zip créé par app/outils/paquet.py (⚙️ › Mise à jour, depuis le PC uniquement).
Le dossier data/ (réglages de la personne) n'est JAMAIS modifié par le zip ; avant de remplacer quoi que ce soit,
l'ancienne version et les réglages sont sauvegardés dans data/sauvegardes/.

  check(contenu du zip) → vérifie tout et garde la version en attente
  apply()               → sauvegarde, remplace les fichiers (tout ou rien) ; le serveur redémarre ensuite

Online : regarde si une version plus récente est publiée sur GitHub (Releases de REPO) et la télécharge. Elle passe
ensuite par les mêmes vérifications. Rien n'est installé sans un clic de la personne.
"""
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile

import certificats
import fichiers
import marque

APP = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP)
TOP_RE = re.compile(r"^([A-Za-z0-9][\w .-]{0,60})/app/server\.py$")  # dossier du zip : son nom peut changer (V1.x : « StreamDeck-mobile/ » obligatoire)
ZIP_RE = re.compile(r"^[A-Za-z0-9][\w.-]*\.zip$")
MAX_ZIP = 50 * 1024 * 1024        # taille du zip
MAX_SETUP = 150 * 1024 * 1024     # taille de l'installateur
MAX_TOTAL = 200 * 1024 * 1024     # taille une fois décompressé
NEEDED = ("app/server.py", "app/maj.py", "app/version.txt", "app/web/index.html", "app/config.exemple.json")
VERSION_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
NUMBER_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){1,2}$")
PART_RE = re.compile(r"^[^\\/:*?\"<>|\x00-\x1f]+(?<![. ])$")
KEEP = 3                          # nombre de sauvegardes gardées
REPO = "ghostsgamingfr-netizen/DeckoClic"                                  # dépôt GitHub des mises à jour, « compte/depot » ("" = pas de mise à jour en ligne)
GH_API = os.environ.get("STREAMDECK_GITHUB_API", "https://api.github.com")  # remplaçables pour les tests
GH_WEB = os.environ.get("STREAMDECK_GITHUB_WEB", "https://github.com")
TAG_RE = re.compile(r"^v(\d{4})\.(\d{2})\.(\d{2})-(\d{2})(\d{2})$")
EVERY = 6 * 3600                  # s entre deux recherches automatiques


class UpdateError(Exception):
    pass


def installed_mode():
    """Vrai si le programme a été posé par l'installateur (Python fourni à côté de app/)."""
    return os.path.isfile(os.path.join(ROOT, "python", "pythonw.exe"))


def can_install():
    """L'installateur est-il utile et possible ici ? Windows 10 ou plus, 64 bits, version « zip »."""
    if sys.platform != "win32" or installed_mode():
        return False
    return sys.getwindowsversion().major >= 10 and (os.environ.get("PROCESSOR_ARCHITEW6432") or os.environ.get("PROCESSOR_ARCHITECTURE", "")).upper() in ("AMD64", "ARM64")


def python_old():
    """Le Python fourni par l'installateur est-il plus ancien que celui prévu pour cette version (app/python.txt) ?
    → (actuel, prévu) ou None. Le zip ne remplace jamais Python : c'est l'installateur qui le fait, en gardant le reste."""
    if sys.platform != "win32" or not installed_mode() or os.path.isfile(os.path.join(ROOT, "essai.txt")):
        return None
    try:
        with open(os.path.join(APP, "python.txt"), encoding="utf-8") as f:
            want = f.read().strip()
        if not re.match(r"^3\.\d{1,2}\.\d{1,2}$", want):
            return None
        return (platform.python_version(), want) if sys.version_info[:3] < tuple(map(int, want.split("."))) else None
    except (OSError, ValueError):
        return None


def version():
    """Version du programme (date de création du paquet), "" si inconnue."""
    try:
        with open(os.path.join(APP, "version.txt"), encoding="utf-8") as f:
            v = f.read().strip()
        return v if VERSION_RE.match(v) else ""
    except (OSError, ValueError):
        return ""


def number(text=None):
    """Numéro montré aux gens (« 1.3 », dans app/numero.txt), "" si absent. La date de version.txt reste le repère technique :
    c'est elle que comparent toutes les versions déjà installées."""
    try:
        if text is None:
            with open(os.path.join(APP, "numero.txt"), encoding="utf-8") as f:
                text = f.read()
        return text.strip() if NUMBER_RE.match(text.strip()) else ""
    except (OSError, ValueError):
        return ""


def read_zip(data):
    """Contenu du paquet {chemin relatif: octets}. Refuse tout ce qui sortirait du programme ou toucherait à data/."""
    if len(data) > MAX_ZIP:
        raise UpdateError("fichier trop gros pour être une mise à jour du programme")
    files, total = {}, 0
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = [i for i in z.infolist() if not i.is_dir()]
            tops = [m.group(1) + "/" for m in (TOP_RE.match(i.filename) for i in infos) if m]
            if len(tops) != 1:
                raise UpdateError("ce zip n'est pas une version du programme : prends celui de la page de téléchargement, sans le décompresser")
            top = tops[0]
            for i in infos:
                rel = i.filename[len(top):] if i.filename.startswith(top) else ""
                parts = rel.split("/")
                if not all(PART_RE.match(p) for p in parts) or (len(parts) > 1 and parts[0] != "app"):
                    raise UpdateError(f"zip refusé : fichier inattendu ({i.filename[:80]})")
                total += i.file_size
                if total > MAX_TOTAL:
                    raise UpdateError("zip refusé : contenu trop gros")
                files[rel] = z.read(i)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError, NotImplementedError, EOFError, ValueError, OSError) as e:
        raise UpdateError("ce fichier est abîmé ou n'est pas un zip : télécharge-le à nouveau") from e
    except Exception as e:
        if isinstance(e, UpdateError):
            raise
        raise UpdateError("ce zip est illisible : télécharge-le à nouveau") from e
    if any(n not in files for n in NEEDED):
        raise UpdateError("cette version est trop ancienne pour être installée d'ici (ou le zip est incomplet)")
    return files


def check_files(files):
    """La nouvelle version est-elle utilisable avec le Python de ce PC ? Renvoie son numéro."""
    ver = files["app/version.txt"].decode("utf-8", "replace").strip()
    if not VERSION_RE.match(ver):
        raise UpdateError("numéro de version illisible dans le zip")
    try:
        json.loads(files["app/config.exemple.json"].decode("utf-8"))
        for name, content in files.items():
            if name.endswith(".py"):
                compile(content, name, "exec")
    except (SyntaxError, ValueError) as e:
        raise UpdateError(f"cette version ne marche pas avec le Python de ce PC ({sys.version.split()[0]}) ou est abîmée : {e}")
    # Démarrage à blanc, dans un dossier temporaire : charge les modules puis s'arrête
    tmp = tempfile.mkdtemp(prefix="streamdeck-maj-")
    try:
        for name, content in files.items():
            if name.startswith("app/"):
                _write(os.path.join(tmp, *name.split("/")), content)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        r = subprocess.run([sys.executable, os.path.join(tmp, "app", "server.py"), "--verifier"], cwd=tmp, timeout=30,
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=flags)
        if r.returncode != 0:
            print("  Mise à jour refusée, la nouvelle version ne démarre pas :\n" + r.stdout.decode("utf-8", "replace")[-2000:])
            raise UpdateError("la nouvelle version ne démarre pas sur ce PC : rien n'a été changé (détails dans le journal)")
    except subprocess.TimeoutExpired:
        raise UpdateError("la nouvelle version ne répond pas : rien n'a été changé")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ver


def _write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".maj.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(content)
        fichiers.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _read(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def installed():
    """Fichiers du programme installé (chemins relatifs, comme dans le zip)."""
    out = [n for n in ("Lancer.bat", "LISEZMOI.md") if os.path.isfile(os.path.join(ROOT, n))]
    for base, dirs, names in os.walk(APP):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        out += [os.path.relpath(os.path.join(base, n), ROOT).replace(os.sep, "/") for n in names if not n.endswith((".pyc", ".tmp"))]
    return out


def backup(data_dir):
    """Sauvegarde le programme (zip réinstallable depuis ⚙️) et les réglages. Garde les dernières seulement."""
    folder = os.path.join(data_dir, "sauvegardes")
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d_%Hh%Mm%S")
    with zipfile.ZipFile(os.path.join(folder, f"programme-{stamp}.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for rel in installed():
            z.write(os.path.join(ROOT, *rel.split("/")), TOP + rel)
    with zipfile.ZipFile(os.path.join(folder, f"reglages-{stamp}.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for n in os.listdir(data_dir):
            if n.endswith(".json"):
                z.write(os.path.join(data_dir, n), n)
    for kind in ("programme-", "reglages-"):
        for old in sorted(n for n in os.listdir(folder) if n.startswith(kind) and n.endswith(".zip"))[:-KEEP]:
            try:
                os.remove(os.path.join(folder, old))
            except OSError:
                pass


def install(files):
    """Remplace les fichiers du programme. En cas d'échec, remet tout comme avant."""
    done = []  # (chemin, ancien contenu ou None)
    path = lambda rel: os.path.join(ROOT, *rel.split("/"))
    try:
        for rel in sorted(files):
            if rel == "Lancer.bat" and installed_mode():
                continue  # inutile : Python est fourni
            old = _read(path(rel))
            if old == files[rel]:
                continue
            try:
                _write(path(rel), files[rel])
            except OSError:
                if "/" in rel:
                    raise
                print(f"  Mise à jour : {rel} n'a pas pu être remplacé, l'ancien est gardé (antivirus ?)")
                continue
            done.append((rel, old))
        for rel in installed():  # fichiers qui n'existent plus dans la nouvelle version
            if rel.startswith("app/") and rel not in files:
                old = _read(path(rel))
                os.remove(path(rel))
                done.append((rel, old))
    except OSError as e:
        for rel, old in reversed(done):
            try:
                if old is None:
                    os.remove(path(rel))
                else:
                    _write(path(rel), old)
            except OSError as e2:
                print(f"  Mise à jour : impossible de remettre {rel} : {e2}")
        raise UpdateError(f"impossible de remplacer les fichiers, l'ancienne version a été remise : {e}")


def tag_to_version(tag):
    """« v2026.12.12-2104 » → « 2026-12-12 21:04 », "" si ce n'est pas une de nos versions."""
    m = TAG_RE.match(str(tag or ""))
    return "{}-{}-{} {}:{}".format(*m.groups()) if m else ""


def _get(url, limit, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": marque.FICHIER, "Accept": "application/vnd.github+json, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise UpdateError("réponse trop grosse")
    return data


class Online:
    def __init__(self, current, enabled, repo=None):
        self.current = current
        self.enabled = enabled    # fonction : recherche automatique activée ?
        self.repo = os.environ.get("STREAMDECK_GITHUB_REPO", REPO) if repo is None else repo
        self.latest = None        # {"version", "notes", "url", "sha256"} si une version plus récente existe
        self.setup = None         # {"number", "url", "sha256", "size"} : installateur joint à la dernière version

    def check(self):
        """Demande à GitHub la dernière version publiée. Renvoie self.latest (None = déjà à jour)."""
        if not self.repo:
            raise UpdateError("les mises à jour en ligne ne sont pas configurées dans cette version")
        try:
            d = json.loads(_get(f"{GH_API}/repos/{self.repo}/releases/latest", 2_000_000).decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                self.latest = None  # rien de publié pour l'instant
                return None
            raise UpdateError("GitHub est très sollicité, réessaie dans une heure" if e.code in (403, 429)
                              else f"GitHub a répondu une erreur ({e.code}), réessaie plus tard") from e
        except (OSError, ValueError) as e:
            print(f"  Mise à jour, cause exacte : {e!r}")  # journal : le message affiché est volontairement simple
            raise UpdateError("Windows n'a pas pu vérifier l'identité de GitHub : vérifie la date et l'heure du PC, puis réessaie" if certificats.refused(e)
                              else "impossible de joindre GitHub : vérifie la connexion Internet du PC") from e
        ver = tag_to_version(d.get("tag_name"))
        # GitHub donne toujours le nom ACTUEL du dépôt (il a déjà changé et changera encore) : on vérifie le compte, pas le nom
        base = re.compile(re.escape(f"{GH_WEB}/{self.repo.split('/')[0]}/") + r"[A-Za-z0-9._-]+/releases/download/")
        exe = next((a for a in d.get("assets") or [] if re.match(r"^[\w.-]*Installation[\w.-]*\.exe$", str(a.get("name", "")))
                    and base.match(str(a.get("browser_download_url", "")))), None)
        s = re.match(r"^sha256:([0-9a-f]{64})$", str((exe or {}).get("digest") or ""))
        v = re.search(r"V(\d{1,3}(?:\.\d{1,3}){1,2})", str((exe or {}).get("name") or ""))
        self.setup = {"number": v.group(1) if v else "", "url": exe["browser_download_url"], "sha256": s.group(1), "size": int(exe.get("size") or 0)} if exe and s else None
        asset = next((a for a in d.get("assets") or [] if ZIP_RE.match(str(a.get("name", "")))
                      and base.match(str(a.get("browser_download_url", "")))), None)  # quel que soit son nom : le contenu est vérifié ensuite
        m = re.match(r"^sha256:([0-9a-f]{64})$", str((asset or {}).get("digest") or ""))
        if ver and asset and m and ver > self.current:
            n = re.search(r"\bV(\d{1,3}(?:\.\d{1,3}){1,2})\b", str(d.get("name") or ""))
            self.latest = {"version": ver, "number": n.group(1) if n else "", "notes": str(d.get("body") or "").strip()[:2000],
                           "url": asset["browser_download_url"], "sha256": m.group(1)}
        else:
            self.latest = None
        return self.latest

    def download(self):
        new = self.latest or self.check()
        if not new:
            raise UpdateError("tu as déjà la dernière version")
        try:
            data = _get(new["url"], MAX_ZIP, timeout=30)
        except OSError as e:
            raise UpdateError("téléchargement impossible : vérifie la connexion Internet du PC") from e
        if hashlib.sha256(data).hexdigest() != new["sha256"]:
            raise UpdateError("fichier téléchargé incomplet ou modifié : rien n'a été changé, réessaie")
        return new["version"], data

    def download_setup(self):
        """Télécharge l'installateur dans un dossier temporaire à lui, vérifie son empreinte, renvoie son chemin."""
        if not self.setup:
            self.check()
        if not self.setup:
            raise UpdateError("l'installateur n'est pas disponible pour l'instant")
        for old in os.listdir(tempfile.gettempdir()):  # installateurs téléchargés avant
            if old.startswith("telecommande-installation-"):
                shutil.rmtree(os.path.join(tempfile.gettempdir(), old), ignore_errors=True)
        folder = tempfile.mkdtemp(prefix="telecommande-installation-")
        path = os.path.join(folder, "Installation.exe")
        try:
            data = _get(self.setup["url"], MAX_SETUP, timeout=60)
            if hashlib.sha256(data).hexdigest() != self.setup["sha256"]:
                raise UpdateError("fichier téléchargé incomplet ou modifié : rien n'a été lancé, réessaie")
            with open(path, "wb") as f:
                f.write(data)
        except (OSError, UpdateError) as e:
            shutil.rmtree(folder, ignore_errors=True)
            if isinstance(e, UpdateError):
                raise
            raise UpdateError("téléchargement impossible : vérifie la connexion Internet du PC") from e
        return path

    def view(self):
        n, py = self.latest, python_old() if self.setup else None
        return {"online": bool(self.repo), "auto": bool(self.enabled()),
                "version": n["version"] if n else None, "number": n["number"] if n else "", "notes": n["notes"] if n else "",
                "setup": {"number": self.setup["number"], "size": self.setup["size"]} if self.setup and can_install() else None,
                "python": {"now": py[0], "new": py[1], "size": self.setup["size"]} if py else None, "installed": installed_mode()}

    def watch(self, on_new):
        """Recherche automatique en arrière-plan ; on_new(version) une seule fois par version."""
        def loop():
            seen = None
            time.sleep(15)
            while True:
                if self.repo and self.enabled():
                    try:
                        n = self.check()
                        if n and n["version"] != seen:
                            seen = n["version"]
                            on_new(seen)
                    except Exception as e:  # pas d'Internet, etc. : on réessaiera, sans déranger
                        print(f"  Recherche de mise à jour : {e}")
                time.sleep(EVERY)

        threading.Thread(target=loop, daemon=True).start()


class Updater:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.lock = threading.Lock()
        self.pending = None

    def check(self, data, current):
        files = read_zip(data)
        ver = check_files(files)
        with self.lock:
            self.pending = (ver, files)
        return {"version": ver, "number": number(files.get("app/numero.txt", b"").decode("utf-8", "replace")), "current": current,
                "kind": "new" if not current or ver > current else "same" if ver == current else "old"}

    def apply(self, ver):
        with self.lock:
            if not self.pending or self.pending[0] != ver:
                raise UpdateError("choisis d'abord le fichier de mise à jour")
            try:
                backup(self.data_dir)
            except OSError as e:
                raise UpdateError(f"sauvegarde impossible, rien n'a été changé : {e}")
            install(self.pending[1])
            self.pending = None
