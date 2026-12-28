"""
Diagnostic « Mon téléphone ne se connecte pas » (📱, ⚙️ › Aide, assistant). LECTURE SEULE : rien n'est modifié dans Windows.

  adapters()   cartes réseau actives (Wi-Fi, câble, VPN, cartes virtuelles) avec leur adresse IPv4   (GetAdaptersAddresses)
  categories() réseau public ou privé, par carte                                                     (INetworkListManager)
  firewall()   règles du pare-feu Windows pour ce programme                                          (registre)
  judge()      tout ça → liste de vérifications et cause la plus probable (fonction pure, facile à tester)
  Visits       appareils arrivés jusqu'au programme : c'est la preuve que le réseau et le pare-feu laissent passer
"""
import ctypes
import json
import os
import re
import socket
import sys
import threading
import time

import fichiers

IS_WIN = sys.platform == "win32"
VPN_RE = re.compile(r"vpn|wireguard|wintun|\btap\b|tap-windows|\btun\b|nordlynx|tailscale|zerotier|hamachi|radmin|openvpn|proton|mullvad|warp|fortinet|anyconnect|expressvpn|surfshark|cyberghost", re.I)
VIRT_RE = re.compile(r"virtual|hyper-v|vethernet|vmware|virtualbox|\bwsl\b|docker|loopback|bluetooth|wi-fi direct|npcap", re.I)
PRIVATE_RE = re.compile(r"^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)")
FW_KEY = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
FW_PROFILE = {"private": "StandardProfile", "public": "PublicProfile", "domain": "DomainProfile"}
PHONE_RE = re.compile(r"Mobi|Android|iPhone|iPad", re.I)


# ---- cartes réseau ----
class _Sock(ctypes.Structure):
    _fields_ = [("addr", ctypes.c_void_p), ("len", ctypes.c_int)]


class _Addr(ctypes.Structure):  # adresse d'une carte ou passerelle : même début
    pass


_Addr._fields_ = [("head", ctypes.c_uint64), ("next", ctypes.POINTER(_Addr)), ("sock", _Sock)]


class _Adapter(ctypes.Structure):
    pass


_Adapter._fields_ = [("length", ctypes.c_uint32), ("index", ctypes.c_uint32), ("next", ctypes.POINTER(_Adapter)), ("guid", ctypes.c_char_p),
                     ("unicast", ctypes.POINTER(_Addr)), ("anycast", ctypes.c_void_p), ("multicast", ctypes.c_void_p), ("dns", ctypes.c_void_p),
                     ("suffix", ctypes.c_wchar_p), ("desc", ctypes.c_wchar_p), ("name", ctypes.c_wchar_p), ("mac", ctypes.c_ubyte * 8), ("maclen", ctypes.c_uint32),
                     ("flags", ctypes.c_uint32), ("mtu", ctypes.c_uint32), ("type", ctypes.c_uint32), ("status", ctypes.c_int), ("index6", ctypes.c_uint32),
                     ("zones", ctypes.c_uint32 * 16), ("prefix", ctypes.c_void_p), ("tx", ctypes.c_uint64), ("rx", ctypes.c_uint64), ("wins", ctypes.c_void_p),
                     ("gateway", ctypes.POINTER(_Addr))]


def _ipv4(p):
    """Première adresse IPv4 d'une liste d'adresses Windows."""
    while p:
        raw = p.contents.sock
        if raw.addr and raw.len >= 8 and ctypes.cast(raw.addr, ctypes.POINTER(ctypes.c_uint16))[0] == 2:
            return ".".join(str(b) for b in (ctypes.c_ubyte * 8).from_address(raw.addr)[4:8])
        p = p.contents.next
    return ""


def kind_of(iftype, text):
    if iftype in (23, 131) or VPN_RE.search(text):  # PPP, tunnel
        return "vpn"
    if VIRT_RE.search(text):
        return "virtuel"
    return "wifi" if iftype == 71 else "cable" if iftype == 6 else "autre"


def adapters():
    """[{guid, name, kind, ip, gateway}] des cartes actives avec une adresse IPv4 ; [] si Windows ne répond pas."""
    if not IS_WIN:
        return []
    try:
        fn, size = ctypes.windll.iphlpapi.GetAdaptersAddresses, ctypes.c_ulong(32768)
        for _ in range(4):
            buf = ctypes.create_string_buffer(size.value)
            r = fn(2, 0x80 | 0x02 | 0x04 | 0x08, None, buf, ctypes.byref(size))  # IPv4, avec les passerelles
            if r != 111:  # ERROR_BUFFER_OVERFLOW
                break
        if r:
            return []
        out, p = [], ctypes.cast(buf, ctypes.POINTER(_Adapter))
        while p:
            a = p.contents
            ip = _ipv4(a.unicast)
            if a.status == 1 and a.type != 24 and ip and not ip.startswith("169.254."):
                out.append({"guid": (a.guid or b"").decode("ascii", "replace").upper(), "name": a.name or "", "kind": kind_of(a.type, f"{a.name} {a.desc}"),
                            "ip": ip, "gateway": bool(_ipv4(a.gateway))})
            p = a.next
        return out
    except (OSError, AttributeError, ValueError):
        return []


def best_ip(default, cards):
    """Adresse à donner au téléphone : celle de la vraie carte si Windows passe par un VPN ou une carte virtuelle."""
    cur = next((c for c in cards if c["ip"] == default), None)
    if cur and cur["kind"] not in ("vpn", "virtuel") or not cards:
        return default
    real = [c for c in cards if c["kind"] not in ("vpn", "virtuel") and c["gateway"] and PRIVATE_RE.match(c["ip"])]
    return real[0]["ip"] if real else default


# ---- réseau public / privé ----
def categories():
    """{identifiant de carte: "public"|"private"|"domain"} ; {} si inconnu."""
    if not IS_WIN:
        return {}
    import raccourci as R
    ole32, P, out = ctypes.windll.ole32, ctypes.c_void_p, {}
    ptr = lambda t: ctypes.POINTER(t)  # noqa: E731
    free = lambda o: R._call(o, 2, restype=ctypes.c_ulong)  # noqa: E731
    init = ole32.CoInitializeEx(None, 0)
    mgr = P()
    try:
        ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(R._guid("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}")), None, 0x17,
                                             ctypes.byref(R._guid("{DCB00000-570F-4A9B-8D69-199FDBA5723B}")), ctypes.byref(mgr))
        enum = P()
        R._call(mgr, 9, ctypes.byref(enum), argtypes=(ptr(P),))  # GetNetworkConnections
        try:
            while True:
                con, n = P(), ctypes.c_ulong()
                if R._call(enum, 8, 1, ctypes.byref(con), ctypes.byref(n), argtypes=(ctypes.c_ulong, ptr(P), ptr(ctypes.c_ulong)), restype=ctypes.c_long) or not n.value:
                    break
                net = P()
                try:
                    g, cat = R.GUID(), ctypes.c_int()
                    R._call(con, 12, ctypes.byref(g), argtypes=(ptr(R.GUID),))   # GetAdapterId
                    R._call(con, 7, ctypes.byref(net), argtypes=(ptr(P),))       # GetNetwork
                    R._call(net, 18, ctypes.byref(cat), argtypes=(ptr(ctypes.c_int),))  # GetCategory
                    t = "%08X-%04X-%04X-%s-%s" % (g.d1, g.d2, g.d3, bytes(g.d4[:2]).hex().upper(), bytes(g.d4[2:]).hex().upper())
                    out["{" + t + "}"] = {0: "public", 1: "private", 2: "domain"}.get(cat.value, "public")
                finally:
                    if net:
                        free(net)
                    free(con)
        finally:
            free(enum)
    except (OSError, AttributeError):
        pass
    finally:
        if mgr:
            free(mgr)
        if init in (0, 1):
            ole32.CoUninitialize()
    return out


# ---- pare-feu Windows ----
def _fw_read():
    """(profils, règles) lus dans le registre, sans droits particuliers. None = illisible."""
    import winreg
    H, prof, rules = winreg.HKEY_LOCAL_MACHINE, {}, []

    def val(k, name):
        try:
            return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None
    try:
        for p, sub in FW_PROFILE.items():
            with winreg.OpenKey(H, FW_KEY + "\\" + sub) as k:
                prof[p] = {"on": val(k, "EnableFirewall") != 0, "all": val(k, "DoNotAllowExceptions") == 1, "open": val(k, "DefaultInboundAction") == 0}
        with winreg.OpenKey(H, FW_KEY + r"\FirewallRules") as k:
            for i in range(winreg.QueryInfoKey(k)[1]):
                rules.append(str(winreg.EnumValue(k, i)[1]))
    except OSError:
        return None
    return prof, rules


def _path(p):
    return os.path.normcase(os.path.normpath(os.path.expandvars(p)))


def _port_in(spec, port):
    for s in spec.split(","):
        a, _, b = s.strip().partition("-")
        if a.isdigit() and int(a) <= port <= (int(b) if b.isdigit() else int(a)):
            return True
    return False


def fw_state(prof, rules, profile, exe, port):
    """« ok » | « off » (pare-feu éteint) | « all » (tout est bloqué) | « block » (règle qui bloque) | « none » (aucune autorisation)."""
    p = prof.get(profile) or {"on": True, "all": False, "open": False}
    if not p["on"]:
        return "off"
    if p["all"]:
        return "all"
    allow, name = p["open"], {"private": "Private", "public": "Public", "domain": "Domain"}[profile]
    for r in rules:
        f = {}
        for part in r.split("|"):
            k, eq, v = part.partition("=")
            if eq:
                f.setdefault(k, []).append(v)
        one = lambda k: (f.get(k) or [""])[0]  # noqa: E731
        if one("Dir") != "In" or one("Active").upper() != "TRUE" or one("Protocol") not in ("", "6") or f.get("Profile") and name not in f["Profile"]:
            continue
        if any(k in f for k in ("Svc", "AppPkgId", "LUOwn", "PFN")) or not (f.get("App") or f.get("LPort")):
            continue
        if f.get("App") and _path(one("App")) != _path(exe) or f.get("LPort") and not any(_port_in(x, port) for x in f["LPort"]):
            continue
        if one("Action") == "Block":
            return "block"  # une règle qui bloque gagne toujours
        allow = allow or one("Action") == "Allow"
    return "ok" if allow else "none"


def firewall(exe, port):
    """{"private"|"public"|"domain": état} ; {} si illisible."""
    r = _fw_read() if IS_WIN else None
    return {p: fw_state(r[0], r[1], p, exe, port) for p in FW_PROFILE} if r else {}


def other_firewall():
    """Nom du pare-feu d'un antivirus s'il remplace celui de Windows (dont les règles ne comptent alors plus), sinon ""."""
    if not IS_WIN:
        return ""
    import raccourci as R
    ole32, P, name = ctypes.windll.ole32, ctypes.c_void_p, ""
    init, lst = ole32.CoInitializeEx(None, 0), P()
    free = lambda o: R._call(o, 2, restype=ctypes.c_ulong)  # noqa: E731
    try:
        ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(R._guid("{17072F7B-9ABE-4A74-A261-1EB76B55107A}")), None, 1,
                                             ctypes.byref(R._guid("{722A338C-6E8E-4E72-AC27-1417FB0C81C2}")), ctypes.byref(lst))  # IWSCProductList
        n = ctypes.c_long()
        R._call(lst, 7, 1, argtypes=(ctypes.c_uint,))  # Initialize(pare-feu)
        R._call(lst, 8, ctypes.byref(n), argtypes=(ctypes.POINTER(ctypes.c_long),))
        for i in range(n.value):
            prod, text, state = P(), P(), ctypes.c_int(1)
            R._call(lst, 9, i, ctypes.byref(prod), argtypes=(ctypes.c_ulong, ctypes.POINTER(P)))
            try:
                R._call(prod, 8, ctypes.byref(state), argtypes=(ctypes.POINTER(ctypes.c_int),))
                R._call(prod, 7, ctypes.byref(text), argtypes=(ctypes.POINTER(P),))
                if text:
                    label = ctypes.wstring_at(text)
                    ctypes.windll.oleaut32.SysFreeString(text)
                    if state.value == 0 and not re.search(r"^windows |^microsoft |defender", label, re.I):  # 0 = allumé
                        name = name or label[:60]
            finally:
                free(prod)
    except (OSError, AttributeError):
        pass
    finally:
        if lst:
            free(lst)
        if init in (0, 1):
            ole32.CoUninitialize()
    return name


# ---- appareils arrivés jusqu'ici ----
class Visits:
    """Appareils du réseau qui ont joint le programme (en mémoire), et dernière adresse du PC qui a marché (data/reseau.json)."""

    def __init__(self, path, clock=time.time):
        self.path, self.clock, self.lock, self.seen = path, clock, threading.Lock(), {}
        try:
            with open(path, encoding="utf-8") as f:
                self.last = str(json.load(f).get("ip") or "")
        except (OSError, ValueError, AttributeError):
            self.last = ""

    def note(self, ip, agent, host, ok=None):
        """ok : code d'accès accepté (True), refusé (False), page sans code (None)."""
        agent = str(agent or "")
        if "OBS/" in agent:
            return  # la source d'OBS n'est pas un téléphone
        with self.lock:
            v = self.seen.setdefault(ip, {"ip": ip, "phone": False, "ok": None, "at": 0.0})
            v["at"], v["phone"] = self.clock(), bool(PHONE_RE.search(agent)) or v["phone"]
            if ok is not None:
                v["ok"] = ok
            if len(self.seen) > 50:
                del self.seen[min(self.seen, key=lambda k: self.seen[k]["at"])]
            here = str(host or "").split(":")[0]
            if ok and PRIVATE_RE.match(here) and here != self.last:
                self.last = here
                try:
                    with open(self.path + ".tmp", "w", encoding="utf-8") as f:
                        json.dump({"ip": here}, f)
                    fichiers.replace(self.path + ".tmp", self.path)
                except OSError:
                    pass

    def list(self):
        now = self.clock()
        with self.lock:
            return [{"ip": v["ip"], "phone": v["phone"], "ok": v["ok"], "ago": max(0, int(now - v["at"]))} for v in sorted(self.seen.values(), key=lambda v: -v["at"])][:10]


# ---- verdict ----
ALLOW_STEPS = ["Clique sur « Ouvrir le pare-feu » ci-dessous.", "À gauche : « Autoriser une application ou une fonctionnalité… ».", "Clique sur « Modifier les paramètres », puis cherche « Python » (ou « pythonw ») dans la liste.",
               "Coche la ligne et la case « Privé », puis OK.", "S'il n'y est pas : « Autoriser une autre application », « Parcourir », et choisis le fichier indiqué dans « Ce que j'ai vérifié »."]


def judge(f):
    """f : {ip, port, answers, cards, cats, fw, last, visits, exe} → {checks: [{k, level ok|warn|bad|info, t, x}], cause: {k, level, t, x, steps, open}}."""
    checks, causes, ip = [], [], f["ip"]
    add = lambda k, level, t, x="": checks.append({"k": k, "level": level, "t": t, "x": x})  # noqa: E731
    why = lambda k, level, t, x, steps, link="": causes.append({"k": k, "level": level, "t": t, "x": x, "steps": steps, "open": link})  # noqa: E731
    card = next((c for c in f["cards"] if c["ip"] == ip), None)
    came = [v for v in f["visits"] if v["ago"] < 900]
    phone = [v for v in came if v["phone"]] or came

    if f["answers"]:
        add("serveur", "ok", "Le programme répond", f"Port {f['port']}")
    else:
        add("serveur", "bad", "Le programme ne répond pas sur l'adresse du PC", f"{ip}:{f['port']}")
        why("serveur", "bad", "Le programme ne répond pas sur le réseau", "Il est ouvert, mais son adresse sur le réseau ne répond pas, même depuis ce PC.",
            ["Quitte le programme (clic droit sur son icône en bas à droite, « Quitter »), puis relance-le.", "Si ça recommence, redémarre le PC."])

    if ip.startswith("127.") or not PRIVATE_RE.match(ip):
        add("adresse", "bad", "Ce PC n'est pas connecté à un réseau local")
        why("horsligne", "bad", "Ce PC n'est pas sur ton réseau", "Je ne trouve pas d'adresse de réseau local sur ce PC : le téléphone n'a rien à joindre.",
            ["Connecte le PC à ta box, en câble ou en Wi-Fi.", "Connecte le téléphone à la même box, puis revérifie."], "reseau")
    else:
        add("adresse", "ok", "Adresse du PC", ip + ({"wifi": " (Wi-Fi)", "cable": " (câble)"}.get(card["kind"], "") if card else ""))
        if f["last"] and f["last"] != ip and f["last"] not in [c["ip"] for c in f["cards"]]:
            add("change", "warn", "L'adresse du PC a changé", f"Avant : {f['last']}. Maintenant : {ip}.")
            why("change", "warn", "L'adresse de ton PC a changé", f"Ton téléphone cherche encore {f['last']}, alors que le PC est maintenant à {ip}. Ça arrive quand la box redémarre.",
                ["Scanne le nouveau QR code ci-dessous avec le téléphone.", "Sur le téléphone, supprime l'ancienne icône de l'écran d'accueil et ajoute la nouvelle.",
                 "Pour que ça n'arrive plus : dans les réglages de ta box, réserve toujours la même adresse à ce PC (« bail DHCP statique »)."])

    vpn = [c for c in f["cards"] if c["kind"] == "vpn"]
    if vpn:
        add("vpn", "warn", "Un VPN est actif sur ce PC", ", ".join(c["name"] for c in vpn))
    else:
        add("vpn", "ok", "Pas de VPN actif sur ce PC")

    cat = f["cats"].get(card["guid"]) if card else None
    if cat:
        add("reseau", "ok" if cat != "public" else "warn", {"public": "Réseau réglé sur « Public »", "private": "Réseau réglé sur « Privé »", "domain": "Réseau d'entreprise"}[cat],
            "Windows y bloque plus de choses." if cat == "public" else "")
    else:
        add("reseau", "info", "Type de réseau inconnu")
    other = f.get("other") or ""
    st = f["fw"].get(cat or "private")
    exe = f["exe"]
    if other:  # les règles de Windows ne comptent plus
        add("parefeu", "info", f"Le pare-feu est géré par {other}", exe)
        why("antivirus", "warn", f"{other} bloque peut-être ton téléphone", f"Sur ce PC, c'est {other} qui gère le pare-feu, pas Windows. Je ne peux pas lire ses réglages.",
            [f"Ouvre {other}, puis la partie « Pare-feu ».", "Vérifie que ton réseau est réglé sur « Privé », « Fiable » ou « Domicile », pas « Public ».",
             "Dans la liste des applications, cherche « Python » (ou « pythonw ») et autorise-le à recevoir des connexions.", "Reviens ici et réessaie avec le téléphone."])
    elif st == "ok":
        add("parefeu", "ok", "Le pare-feu de Windows autorise le programme")
    elif st == "off":
        add("parefeu", "info", "Le pare-feu de Windows est éteint", "Ton antivirus a peut-être le sien.")
    elif st in ("block", "none", "all"):
        add("parefeu", "bad", {"block": "Le pare-feu de Windows bloque le programme", "none": "Le pare-feu de Windows n'a pas encore autorisé le programme",
                               "all": "Le pare-feu de Windows bloque toutes les connexions"}[st], exe)
        if st == "all":
            why("tout", "bad", "Windows bloque toutes les connexions", "Dans le pare-feu, « Bloquer toutes les connexions entrantes » est coché : aucun appareil ne peut joindre ce PC.",
                ["Clique sur « Ouvrir le pare-feu » ci-dessous.", "À gauche : « Modifier les paramètres de notification ».", "Décoche « Bloquer toutes les connexions entrantes », puis OK."], "parefeu")
        elif cat == "public" and f["fw"].get("private") in ("ok", "off"):
            why("public", "bad", "Ton réseau est réglé sur « Public »", "Le programme est autorisé sur les réseaux privés, mais Windows croit que tu es dans un lieu public.",
                ["Clique sur « Ouvrir les réglages réseau » ci-dessous.", "Ouvre les propriétés de ta connexion (Wi-Fi ou Ethernet).", "Choisis « Réseau privé ». Seulement si tu es chez toi !"], "reseau")
        else:
            why("parefeu", "bad", "Le pare-feu de Windows bloque ton téléphone",
                "Windows n'a pas l'autorisation de laisser entrer ton téléphone. Ça arrive si la question a été fermée ou refusée au premier lancement.", ALLOW_STEPS, "parefeu")
    else:
        add("parefeu", "info", "Pare-feu : impossible à lire")

    if phone:
        v = phone[0]
        if v["ok"] is False:
            add("visite", "warn", "Un appareil arrive jusqu'ici, mais avec un mauvais code", v["ip"])
            causes.insert(0, {"k": "code", "level": "warn", "t": "Ton téléphone arrive, mais avec un ancien code", "x": "Le réseau marche. C'est seulement le code d'accès enregistré dans le téléphone qui n'est plus bon.",
                              "steps": ["Scanne le QR code ci-dessous : il contient le bon code.", "Si tu avais une icône sur l'écran d'accueil, remplace-la."], "open": ""})
        else:
            add("visite", "ok", "Un appareil est arrivé jusqu'ici", v["ip"])
            causes = [{"k": "ok", "level": "ok", "t": "Tout marche", "x": "Un appareil de ton réseau arrive bien jusqu'à ce PC. S'il en manque un autre, scanne le QR code avec lui.", "steps": [], "open": ""}]
    else:
        add("visite", "info", "Aucun appareil n'est arrivé jusqu'ici depuis 15 minutes")
    if vpn and all(c["k"] == "antivirus" for c in causes):
        why("vpn", "warn", "Ton VPN gêne peut-être", "Beaucoup de VPN empêchent les appareils de la maison de se voir.",
            ["Coupe le VPN sur ce PC, puis réessaie avec le téléphone.", "Si ça marche : cherche dans ton VPN une option « Autoriser le réseau local », et active-la."])
    if not causes:
        why("telephone", "info", "Côté PC, tout a l'air bon", "Le problème vient sans doute du téléphone ou de la box.",
            ["Sur le téléphone, coupe les données mobiles (4G / 5G) et vérifie qu'il est sur le Wi-Fi de la même box que ce PC.", "N'utilise pas le Wi-Fi « invité » : il empêche les appareils de se voir.",
             "Coupe le VPN du téléphone, s'il y en a un.", "Si ton antivirus a son propre pare-feu, autorise Python dedans.",
             "Dans les réglages de la box, cherche « isolation des clients » (ou « isolation AP ») et désactive-la."])
    order = {"code": 0, "ok": 0, "serveur": 1, "horsligne": 2, "tout": 3, "public": 3, "parefeu": 3, "change": 4, "antivirus": 5, "vpn": 6}
    causes.sort(key=lambda c: order.get(c["k"], 9))
    return {"checks": checks, "cause": causes[0], "more": causes[1:3]}


def answers(ip, port):
    try:
        socket.create_connection((ip, port), timeout=1.5).close()
        return True
    except OSError:
        return False


def report(f, r, version, where):
    """Texte à copier pour demander de l'aide : ni code d'accès, ni mot de passe, ni nom d'utilisateur."""
    mark = {"ok": "[ok]", "warn": "[!]", "bad": "[X]", "info": "[?]"}
    lines = [f"Diagnostic du téléphone, {version}", f"Windows : {_windows()} · Python : {sys.version.split()[0]} ({where})", f"Cause probable : {r['cause']['t']}"]
    lines += [f"{mark[c['level']]} {c['t']}" + (f" : {c['x']}" if c["x"] and c["k"] != "parefeu" else "") for c in r["checks"]]
    lines += ["Cartes : " + (", ".join(f"{c['kind']} {c['ip']}{'' if c['gateway'] else ' (sans box)'}" for c in f["cards"]) or "inconnues"),
              "Pare-feu : " + (f["other"] + " · " if f.get("other") else "") + (", ".join(f"{k} {v}" for k, v in f["fw"].items()) or "illisible")]
    return "\n".join(lines)


def _windows():
    try:
        v = sys.getwindowsversion()
        return f"{'11' if v.build >= 22000 else v.major} ({v.build})"
    except AttributeError:
        return sys.platform
