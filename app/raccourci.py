"""
Raccourcis Windows (.lnk) au nom du programme, sur le Bureau et dans le menu Démarrer.

Créés en Python pur, directement par l'interface Windows IShellLinkW (ctypes) : pas de fichier .bat ni de
PowerShell, que les antivirus (Avast…) prennent souvent pour un virus et mettent en quarantaine.
"""
import ctypes
import os
import re
import sys

import marque

NAME = marque.NOM + ".lnk"
NAMES = (NAME,) + tuple(n + ".lnk" for n in marque.ANCIENS)  # avec ceux d'avant
CSIDL_PROGRAMS, CSIDL_DESKTOPDIRECTORY = 0x02, 0x10
W = ctypes.c_wchar_p


class GUID(ctypes.Structure):
    _fields_ = [("d1", ctypes.c_uint32), ("d2", ctypes.c_uint16), ("d3", ctypes.c_uint16), ("d4", ctypes.c_ubyte * 8)]


def _guid(s):
    g = GUID()
    ctypes.oledll.ole32.CLSIDFromString(W(s), ctypes.byref(g))
    return g


def _call(obj, index, *args, argtypes=(), restype=ctypes.HRESULT):
    """Appelle la méthode n° index de l'objet COM (HRESULT en échec -> OSError)."""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtbl[index])(obj, *args)


def read_args(lnk_path):
    """Arguments d'un raccourci existant (ce qu'il lance)."""
    ole32 = ctypes.oledll.ole32
    try:
        ole32.CoInitializeEx(None, 2)
    except OSError:
        pass
    link, pf, buf = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.create_unicode_buffer(2048)
    ole32.CoCreateInstance(ctypes.byref(_guid("{00021401-0000-0000-C000-000000000046}")), None, 1,
                           ctypes.byref(_guid("{000214F9-0000-0000-C000-000000000046}")), ctypes.byref(link))
    try:
        _call(link, 0, ctypes.byref(_guid("{0000010B-0000-0000-C000-000000000046}")), ctypes.byref(pf),
              argtypes=(ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)))
        try:
            _call(pf, 5, lnk_path, 0, argtypes=(W, ctypes.c_uint32))  # Load, lecture seule
        finally:
            _call(pf, 2, restype=ctypes.c_ulong)
        _call(link, 10, buf, len(buf), argtypes=(W, ctypes.c_int))  # GetArguments
    finally:
        _call(link, 2, restype=ctypes.c_ulong)
    return buf.value


def folder(csidl):
    """Bureau, menu Démarrer… (tests : STREAMDECK_RACCOURCIS = un dossier, pour ne pas toucher aux vrais)."""
    test = os.environ.get("STREAMDECK_RACCOURCIS")
    if test:
        return os.path.join(test, str(csidl))
    return _folder(csidl)


def _folder(csidl):
    buf = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf) != 0:
        raise OSError("dossier Windows introuvable")
    return buf.value


def create_link(lnk_path, target, args="", workdir="", icon="", description=""):
    ole32 = ctypes.oledll.ole32
    try:
        ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    except OSError:
        pass  # déjà initialisé dans ce fil
    link = ctypes.c_void_p()
    ole32.CoCreateInstance(ctypes.byref(_guid("{00021401-0000-0000-C000-000000000046}")), None, 1,  # CLSID_ShellLink
                           ctypes.byref(_guid("{000214F9-0000-0000-C000-000000000046}")), ctypes.byref(link))  # IShellLinkW
    try:
        _call(link, 20, target, argtypes=(W,))              # SetPath
        _call(link, 11, args, argtypes=(W,))                # SetArguments
        _call(link, 9, workdir, argtypes=(W,))              # SetWorkingDirectory
        _call(link, 7, description, argtypes=(W,))          # SetDescription
        if icon:
            _call(link, 17, icon, 0, argtypes=(W, ctypes.c_int))  # SetIconLocation
        pf = ctypes.c_void_p()
        _call(link, 0, ctypes.byref(_guid("{0000010B-0000-0000-C000-000000000046}")), ctypes.byref(pf),  # IPersistFile
              argtypes=(ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)))
        try:
            _call(pf, 6, lnk_path, True, argtypes=(W, ctypes.c_int))  # Save
        finally:
            _call(pf, 2, restype=ctypes.c_ulong)  # Release
    finally:
        _call(link, 2, restype=ctypes.c_ulong)


def pythonw():
    """pythonw.exe (sans console) du Python qui fait tourner le programme."""
    exe = sys.executable
    alt = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return alt if os.path.basename(exe).lower() == "python.exe" and os.path.isfile(alt) else exe


def program_link(path, app_dir):
    create_link(path, pythonw(), '"%s"' % os.path.join(app_dir, "server.py"), os.path.dirname(app_dir),
                os.path.join(app_dir, "icone.ico"), "Lance la télécommande de live (icône en bas à droite)")


def create_shortcuts(app_dir):
    """Crée (ou remplace) les raccourcis du Bureau et du menu Démarrer. Renvoie la liste des fichiers créés."""
    made = []
    for csidl in (CSIDL_DESKTOPDIRECTORY, CSIDL_PROGRAMS):
        path = os.path.join(folder(csidl), NAME)
        program_link(path, app_dir)
        made.append(path)
    return made


def rename_old(app_dir):
    """Le programme a changé de nom : les raccourcis qui le lancent (lui, pas une autre copie) prennent le nouveau. Jamais bloquant."""
    for csidl in (CSIDL_DESKTOPDIRECTORY, CSIDL_PROGRAMS):
        for name in NAMES[1:]:
            try:
                old, new = os.path.join(folder(csidl), name), os.path.join(folder(csidl), NAME)
                if not os.path.isfile(old):
                    continue
                m = re.search(r'"([^"]+)[\\/]server\.py"', read_args(old))
                if not m or os.path.normcase(os.path.realpath(m.group(1))) != os.path.normcase(os.path.realpath(app_dir)):
                    continue
                if os.path.exists(new):
                    os.remove(old)
                else:
                    os.rename(old, new)
            except OSError as e:
                print(f"  Raccourci pas renommé : {e}")


def desktop_shortcut_exists():
    try:
        return any(os.path.isfile(os.path.join(folder(CSIDL_DESKTOPDIRECTORY), n)) for n in NAMES)
    except OSError:
        return False
