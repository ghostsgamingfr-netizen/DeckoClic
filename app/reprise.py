"""
Passage de la version « zip » (Lancer.bat + Python de l'ordinateur) à la version installée (Setup, Python fourni).

L'installateur pose le programme, puis lance  python\\pythonw.exe app\\server.py [--reprise "ancien dossier"].  at_start() :
  1. trouve l'ancienne installation (donnée par --reprise, sinon raccourcis, démarrage automatique, Bureau, Téléchargements…) ;
  2. demande à l'ancien programme de se fermer (refusé pendant un live ou un enregistrement) ;
  3. COPIE tout son dossier data/, vérifie la copie, puis la met en place : même code d'accès, même port, même code d'activation ;
  4. fait pointer les raccourcis et le démarrage automatique vers la nouvelle installation.
L'ancien dossier n'est JAMAIS effacé. En cas d'échec, rien n'est mis en place et l'ancien programme repart.
data/deplace.json (dans l'ancien dossier) dit où est la nouvelle installation : l'ancien programme, relancé par erreur, l'ouvre.
"""
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

import sons

RUN_KEY, RUN_NAME = r"Software\Microsoft\Windows\CurrentVersion\Run", os.environ.get("STREAMDECK_DEMARRAGE") or "StreamDeckMobile"  # tests : autre nom
WINDOW = "StreamDeckMobileTray"
MOVED = "deplace.json"
TRIAL = "essai.txt"  # posé par l'installateur bêta : on copie les réglages, sans détourner les raccourcis ni l'ancien dossier
MARGIN = 100 * 1024 * 1024  # place à laisser libre sur le disque
SKIP = {"node_modules", "appdata", "$recycle.bin", ".git"}


class Failed(Exception):
    pass


# ---- retrouver l'ancienne installation ----
def valid(root, me=""):
    return bool(root) and os.path.isfile(os.path.join(root, "app", "server.py")) and os.path.isfile(os.path.join(root, "data", "config.json")) \
        and _same(root) != _same(me or " ")


def _same(p):
    return os.path.normcase(os.path.realpath(p))


def _root_of(cmd):
    """Dossier du programme dans une ligne de commande « … "C:\\dossier\\app\\server.py" … »."""
    m = re.search(r'"([^"]+)[\\/]app[\\/]server\.py"', str(cmd or ""), re.I)
    return m.group(1) if m else ""


def shortcuts():
    """[(fichier .lnk, dossier du programme visé)] sur le Bureau et dans le menu Démarrer."""
    import raccourci as R
    out = []
    for csidl in (R.CSIDL_DESKTOPDIRECTORY, R.CSIDL_PROGRAMS):
        for name in (R.NAME, R.OLD_NAME):
            try:
                path = os.path.join(R.folder(csidl), name)
                if os.path.isfile(path):
                    out.append((path, _root_of(R.read_args(path))))
            except OSError:
                pass
    return out


def autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return str(winreg.QueryValueEx(k, RUN_NAME)[0])
    except (OSError, ImportError):
        return ""


def _places():
    test = os.environ.get("STREAMDECK_LIEUX")
    if test:  # tests : ne jamais trouver la vraie installation
        return [test]
    import raccourci as R
    home = os.path.expanduser("~")
    out = [os.path.join(home, n) for n in ("Desktop", "Downloads", "Documents")]
    try:
        out.insert(0, R.folder(R.CSIDL_DESKTOPDIRECTORY))
        out.append(R.folder(0x05))  # Mes documents (peut être dans OneDrive)
    except OSError:
        pass
    return out


def _scan(base, depth, end):
    """Dossiers contenant le programme, sous `base`. Court : 3 niveaux, quelques secondes au plus."""
    if time.time() > end:
        return
    try:
        subs = [e.path for e in os.scandir(base) if e.is_dir(follow_symlinks=False) and e.name.lower() not in SKIP]
    except OSError:
        return
    for p in subs:
        if valid(p):
            yield p
        elif depth > 1:
            yield from _scan(p, depth - 1, end)


def find(me, places=None):
    """Anciennes installations, la plus récemment utilisée d'abord : [{root, at}]."""
    roots = [r for _, r in shortcuts()] + [_root_of(autostart())]
    end = time.time() + 6
    for b in _places() if places is None else places:
        roots += [b] + list(_scan(b, 3, end))
    seen, out = set(), []
    for r in roots:
        if valid(r, me) and _same(r) not in seen:
            seen.add(_same(r))
            data = os.path.join(r, "data")
            out.append({"root": os.path.normpath(r), "at": max(os.path.getmtime(os.path.join(data, n)) for n in ("config.json", "journal.log", "affichage.json") if os.path.isfile(os.path.join(data, n)))})
    return sorted(out, key=lambda x: -x["at"])


# ---- programme en cours ----
def _config(data):
    with open(os.path.join(data, "config.json"), encoding="utf-8") as f:
        c = json.load(f)
    return int(c.get("port", 8765)), str(c.get("token") or "")


def _ask(port, token, path):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"X-Token": token})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


def running(data):
    """Le programme qui utilise CE dossier data/ tourne-t-il ? (le code d'accès le prouve) → None, ou son état."""
    try:
        port, token = _config(data)
        if not token:
            return None
        _ask(port, token, "/api/config")  # existe dans toutes les versions
    except (OSError, ValueError):
        return None
    try:
        return _ask(port, token, "/api/state") or {}
    except (OSError, ValueError):
        return {}  # bloqué par la licence, ou occupé : il tourne quand même


def pid_on(port):
    """Numéro du programme qui écoute ce port."""
    size = ctypes.c_ulong(0)
    fn = ctypes.windll.iphlpapi.GetExtendedTcpTable
    fn(None, ctypes.byref(size), False, 2, 3, 0)
    buf = ctypes.create_string_buffer(size.value + 4096)
    size = ctypes.c_ulong(len(buf))
    if fn(buf, ctypes.byref(size), False, 2, 3, 0):  # IPv4, en écoute, avec le programme
        return 0
    n = ctypes.c_uint32.from_buffer(buf).value
    rows = (ctypes.c_uint32 * (6 * n)).from_buffer(buf, 4)
    for i in range(n):
        p = rows[i * 6 + 2]
        if ((p & 0xFF) << 8 | (p >> 8) & 0xFF) == port:
            return rows[i * 6 + 5]
    return 0


def exe_of(pid):
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
        return buf.value if k.QueryFullProcessImageNameW(ctypes.c_void_p(h), 0, buf, ctypes.byref(n)) else ""
    finally:
        k.CloseHandle(ctypes.c_void_p(h))


def _close_window(pid):
    """Demande à l'icône de CE programme de quitter, comme « Quitter » dans son menu."""
    u, prev, done = ctypes.windll.user32, None, False
    u.FindWindowExW.restype = ctypes.c_void_p
    while True:
        prev = u.FindWindowExW(None, ctypes.c_void_p(prev), WINDOW, None)
        if not prev:
            return done
        owner = ctypes.c_ulong()
        u.GetWindowThreadProcessId(ctypes.c_void_p(prev), ctypes.byref(owner))
        if owner.value == pid:
            done = bool(u.PostMessageW(ctypes.c_void_p(prev), 0x0010, 0, 0)) or done


def stop(data):
    """Ferme le programme qui utilise ce dossier data/. Renvoie son exécutable ("" s'il ne tournait pas)."""
    st = running(data)
    if st is None:
        return ""
    if st.get("streaming") or st.get("recording"):
        raise Failed("tu es en live ou en enregistrement : termine-le d'abord, puis recommence")
    port = _config(data)[0]
    pid = pid_on(port)
    exe = exe_of(pid) if pid else ""
    if not pid or not os.path.basename(exe).lower().startswith("python") or not _close_window(pid):
        raise Failed("le programme est ouvert et je n'arrive pas à le fermer : ferme-le toi-même (clic droit sur son icône, « Quitter »), puis recommence")
    end = time.time() + 15
    while time.time() < end:
        if pid_on(port) != pid:
            time.sleep(0.5)  # le temps de finir d'écrire ses fichiers
            return exe
        time.sleep(0.3)
    raise Failed("le programme ne s'est pas fermé : ferme-le toi-même (clic droit sur son icône, « Quitter »), puis recommence")


# ---- copie vérifiée ----
def _files(base):
    for d, _, names in os.walk(base):
        for n in names:
            if not n.endswith(".tmp"):
                yield os.path.relpath(os.path.join(d, n), base)


def _hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def copy(src, dst):
    """Copie data/ entier, vérifie chaque fichier, puis met la copie en place d'un coup. src n'est jamais modifié."""
    names = [n for n in _files(src) if n != MOVED]
    tmp, old = dst + ".copie", ""
    try:
        need = sum(os.path.getsize(os.path.join(src, n)) for n in names) + MARGIN
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if shutil.disk_usage(os.path.dirname(dst)).free < need:
            raise Failed(f"il faut {need // 1048576} Mo libres sur le disque")
        shutil.rmtree(tmp, ignore_errors=True)
        for n in names:
            a, b = os.path.join(src, n), os.path.join(tmp, n)
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.copy2(a, b)
            if _hash(a) != _hash(b):
                raise Failed(f"la copie de {n} est abîmée")
        _config(tmp)  # lisible ?
        if os.path.isdir(dst):
            old = dst + time.strftime(".avant-%Y-%m-%d_%Hh%Mm%S")
            os.rename(dst, old)
        try:
            os.rename(tmp, dst)
        except OSError:
            if old:
                os.rename(old, dst)
            raise
    except (OSError, ValueError) as e:
        raise Failed(f"copie impossible ({e})") from e
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return len(names)


# ---- raccourcis, démarrage automatique ----
def _set_autostart(cmd):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if cmd:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)
        else:
            winreg.DeleteValue(k, RUN_NAME)


def repoint(old, new):
    """Les raccourcis et le démarrage automatique qui lançaient `old` lancent maintenant `new`. Un échec ici n'est pas grave."""
    import raccourci as R
    app = os.path.join(new, "app")
    for path, root in shortcuts():
        try:
            if root and _same(root) == _same(old):
                R.program_link(os.path.join(os.path.dirname(path), R.NAME), app)
                if os.path.basename(path) != R.NAME:
                    os.remove(path)
        except OSError as e:
            print(f"  Reprise : raccourci pas modifié : {e}")
    try:
        root = _root_of(autostart())
        if root and _same(root) == _same(old):
            _set_autostart(f'"{R.pythonw()}" "{os.path.join(app, "server.py")}" --no-browser')
    except OSError as e:
        print(f"  Reprise : démarrage automatique pas modifié : {e}")
    try:
        with open(os.path.join(old, "data", MOVED), "w", encoding="utf-8") as f:
            json.dump({"vers": new}, f, ensure_ascii=False)
    except OSError as e:
        print(f"  Reprise : {e}")


def moved(data):
    """Commande qui lance la nouvelle installation si ce dossier a été repris par elle, sinon None."""
    try:
        with open(os.path.join(data, MOVED), encoding="utf-8") as f:
            new = str(json.load(f).get("vers") or "")
    except (OSError, ValueError, AttributeError):
        return None
    exe, prog = os.path.join(new, "python", "pythonw.exe"), os.path.join(new, "app", "server.py")
    ok = os.path.isfile(exe) and os.path.isfile(prog) and os.path.isfile(os.path.join(new, "data", "config.json"))
    return [exe, prog] if ok and _same(new) != _same(os.path.dirname(data)) else None


def clean(me):
    """Désinstallation : retire le démarrage automatique et les raccourcis qui lancent cette installation."""
    if _root_of(autostart()) and _same(_root_of(autostart())) == _same(me):
        _set_autostart("")
    for path, root in shortcuts():
        if root and _same(root) == _same(me):
            os.remove(path)


# ---- au démarrage de la version installée ----
def at_start(me, data, asked, ui, launch=None):
    """ui : ask(texte) → bool, say(texte). Renvoie « » (rien à reprendre), « repris », ou « stop » (échec : ne pas continuer)."""
    fresh = not os.path.isfile(os.path.join(data, "config.json"))
    if asked:
        if not valid(asked, me):
            ui.say("Je ne retrouve pas tes anciens réglages dans :\n" + asked + "\n\nRien n'a été changé.")
            return "stop" if fresh else ""
        old = asked
        if not fresh and not ui.ask("Cette installation contient déjà des réglages.\n\nLes remplacer par ceux de cet ancien dossier ?\n" + old + "\n\nUne copie des réglages actuels sera gardée."):
            return ""
    else:
        found = find(me) if fresh else []
        if not found:
            return ""
        old = found[0]["root"]
        when = time.strftime("%d/%m/%Y", time.localtime(found[0]["at"]))
        if not ui.ask(f"J'ai trouvé ton installation actuelle :\n{old}\n(utilisée le {when})\n\nReprendre tes réglages : pages, boutons, code d'activation, comptes, alertes, sons… ?\n\n"
                      "Oui : tout est copié, et l'ancien dossier n'est pas effacé.\nNon : tu repars de zéro."):
            return ""
    exe, src = "", os.path.join(old, "data")
    try:
        if not fresh:
            stop(data)
        exe = stop(src)
        n = copy(src, data)
        try:
            sons.rescue(data, [os.path.join(old, "app", "sons")])
        except (OSError, ValueError) as e:
            print(f"  Reprise : sons inclus pas repris : {e}")
    except Failed as e:
        if exe:  # l'ancien programme repart comme avant
            (launch or _launch)([exe, os.path.join(old, "app", "server.py"), "--no-browser"])
        ui.say(f"Tes réglages n'ont pas été repris : {e}.\n\nRien n'est perdu : ton ancien dossier n'a pas été modifié et marche toujours.\n"
               "Pour réessayer, lance le nouveau programme depuis le menu Démarrer.")
        return "stop"
    if not os.path.isfile(os.path.join(me, TRIAL)):
        repoint(old, me)
    print(f"  Réglages repris depuis {old} ({n} fichiers)")
    return "repris"


def _launch(cmd):
    subprocess.Popen(cmd, cwd=os.path.dirname(os.path.dirname(cmd[1])), close_fds=True)


def quit_code(data):
    """--quitter (appelé par l'installateur) : 0 = fermé ou pas lancé, 3 = en live ou en enregistrement, 4 = impossible à fermer."""
    try:
        stop(data)
        return 0
    except Failed as e:
        return 3 if "live" in str(e) else 4
