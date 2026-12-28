"""
Lecteur du chat TikTok Live : petit programme À PART, lancé par app/tiktok.py seulement quand c'est utile (chat affiché, tirage, compteur de viewers).

Pourquoi à part : il ouvre un navigateur sans fenêtre, ce que certains antivirus (Avast…) surveillent de près. S'ils l'arrêtent, seule la
lecture de TikTok s'arrête ; le programme principal continue. Ne JAMAIS remettre ce code dans server.py ou tiktok.py, ni le déguiser.
  python app/tiktok_lecteur.py pseudo   → une ligne JSON par évènement : {"ev": "on"|"off"|"msg"|"views"|"end"|"absent"|"robot"|"error"}
S'arrête quand son entrée se ferme (« stop » : le programme principal n'en a plus besoin, ou il s'est arrêté).
"""
import base64
import glob
import json
import os
import queue
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zlib

BASE = os.environ.get("STREAMDECK_TIKTOK", "https://www.tiktok.com").rstrip("/")  # tests : fausse page
OPEN_WAIT = float(os.environ.get("STREAMDECK_TIKTOK_ATTENTE", "25"))  # secondes pour voir arriver le chat, sinon : pas en live
MAX_FRAME = 8 * 1024 * 1024
HEAVY = ["*.flv*", "*.m3u8*", "*.mp4*", "*.jpeg*", "*.webp*", "*.png*", "*.image*", "*.avif*", "*.woff2*"]  # inutiles pour lire le chat
LIGHT = "document.querySelectorAll('video').forEach(v=>{v.pause();v.removeAttribute('src');v.load()});" \
        "const s=document.createElement('style');s.textContent='body *{display:none!important;animation:none!important}';document.head.append(s)"
LOOK = "({c:!!document.querySelector('#captcha-verify-container,.captcha_verify_container,[id*=captcha],[class*=captcha]')})"


class TikTokError(Exception):
    pass


# ---- Navigateur ----
def find_browser():
    env = os.environ.get
    for base in (env("ProgramFiles(x86)"), env("ProgramFiles"), env("LOCALAPPDATA")):
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            if base and os.path.isfile(os.path.join(base, rel)):
                return os.path.join(base, rel)
    return None


def _job(proc):
    """Lie le navigateur au programme : si le programme s'arrête d'un coup, Windows ferme aussi le navigateur."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes as w

    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                    ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("m", ctypes.c_size_t * 4)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.CloseHandle.argtypes = [w.HANDLE]
    job = k.CreateJobObjectW(None, None)
    if not job:
        return None
    info = Extended()
    info.basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    k.AssignProcessToJobObject(job, int(proc._handle))
    return lambda: k.CloseHandle(job)


class Browser:
    """Navigateur sans fenêtre, piloté par son interface de développement (WebSocket local)."""

    def __init__(self):
        exe = find_browser()
        if not exe:
            raise TikTokError("Microsoft Edge (ou Chrome) est introuvable sur ce PC")
        self.n, self.q, self.sock, self.dir = 0, queue.Queue(), None, tempfile.mkdtemp(prefix="live-tiktok-")
        self.proc = subprocess.Popen(
            [exe, "--headless=new", "--mute-audio", "--remote-debugging-port=0", "--user-data-dir=" + self.dir, "--no-first-run", "--disable-gpu",
             "--disable-extensions", "--disable-sync", "--disable-features=msEdgeFirstRunExperience", "--window-size=400,300", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
        try:
            self.release = _job(self.proc)
            self._connect()
        except Exception:
            self.close()
            raise

    def _connect(self):
        path, end = os.path.join(self.dir, "DevToolsActivePort"), time.monotonic() + 20
        while True:
            try:
                with open(path, encoding="utf-8") as f:
                    port = int(f.readline())
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/json/list", timeout=3) as r:
                    tab = next(t for t in json.load(r) if t["type"] == "page")
                break
            except (OSError, ValueError, StopIteration):
                if time.monotonic() > end or self.proc.poll() is not None:
                    raise TikTokError("le navigateur de Windows n'a pas démarré")
                time.sleep(0.2)
        self.sock = socket.create_connection(("127.0.0.1", port), 10)
        key = base64.b64encode(os.urandom(16)).decode()
        path = tab["webSocketDebuggerUrl"].split("/", 3)[3]
        self.sock.sendall(f"GET /{path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                          f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        self.f = self.sock.makefile("rb")
        if b" 101 " not in self.f.readline():
            raise TikTokError("le navigateur de Windows refuse la connexion")
        while self.f.readline() not in (b"\r\n", b""):
            pass
        self.sock.settimeout(None)
        threading.Thread(target=self._reader, daemon=True).start()

    def _exact(self, n):
        b = self.f.read(n)
        if b is None or len(b) < n:
            raise OSError("fermé")
        return b

    def _reader(self):
        try:
            data = b""
            while True:
                a, b = self._exact(2)
                n = b & 127
                n = struct.unpack(">H", self._exact(2))[0] if n == 126 else struct.unpack(">Q", self._exact(8))[0] if n == 127 else n
                if n > 4 * MAX_FRAME:
                    raise OSError("message trop gros")
                x = self._exact(n)
                if a & 15 > 2:  # ping, pong, fermeture
                    if a & 15 == 8:
                        break
                    continue
                data += x
                if a & 128:
                    try:
                        self.q.put(json.loads(data))
                    except ValueError:
                        pass
                    data = b""
        except (OSError, ValueError):
            pass
        self.q.put(None)

    def cmd(self, method, **params):
        self.n += 1
        d, m = json.dumps({"id": self.n, "method": method, "params": params}).encode(), os.urandom(4)
        n = len(d)
        head = bytes([0x81]) + (bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n) if n < 65536 else bytes([255]) + struct.pack(">Q", n))
        self.sock.sendall(head + m + bytes(c ^ m[i % 4] for i, c in enumerate(d)))
        return self.n

    def next(self, timeout):
        """Prochain message du navigateur ; {} si rien ; TikTokError s'il s'est fermé."""
        try:
            e = self.q.get(timeout=timeout)
        except queue.Empty:
            return {}
        if e is None:
            raise TikTokError("le navigateur s'est fermé")
        return e

    def close(self):
        try:
            if self.sock:
                self.cmd("Browser.close")
            self.proc.wait(4)
        except (OSError, subprocess.TimeoutExpired):
            pass
        if self.proc.poll() is None:
            self.proc.kill()
        if getattr(self, "release", None):
            self.release()  # ferme aussi ce qui resterait du navigateur
        try:
            self.sock and self.sock.close()
        except OSError:
            pass
        for _ in range(10):  # les fichiers restent bloqués un instant après la fermeture
            shutil.rmtree(self.dir, ignore_errors=True)
            if not os.path.exists(self.dir):
                break
            time.sleep(0.5)


# ---- Messages (protobuf : lecture minimale) ----
def fields(b):
    """{numéro: [valeurs]} ; ValueError si illisible."""
    out, i, size = {}, 0, len(b)

    def varint():
        nonlocal i
        x = s = 0
        while True:
            if i >= size or s > 63:
                raise ValueError("message coupé")
            c = b[i]
            i += 1
            x |= (c & 127) << s
            s += 7
            if c < 128:
                return x
    while i < size:
        k = varint()
        t = k & 7
        if t == 0:
            v = varint()
        elif t in (1, 2, 5):
            n = 8 if t == 1 else 4 if t == 5 else varint()
            if i + n > size:
                raise ValueError("message coupé")
            v = b[i:i + n]
            i += n
        else:
            raise ValueError("champ inconnu")
        out.setdefault(k >> 3, []).append(v)
    return out


def _s(f, n, limit=500):
    v = f.get(n, [b""])[0]
    return v.decode("utf-8", "replace").strip()[:limit] if isinstance(v, bytes) else ""


def _sub(f, n):
    v = f.get(n, [b""])[0]
    return fields(v) if isinstance(v, bytes) else {}


def parse_frame(raw):
    """Paquet reçu par la page → [(type, champs)]."""
    f = fields(raw)
    if _s(f, 7) != "msg":
        return []
    body = f.get(8, [b""])[0]
    if body[:2] == b"\x1f\x8b":
        z = zlib.decompressobj(31)
        body = z.decompress(body, MAX_FRAME)
        if z.unconsumed_tail:
            raise ValueError("paquet trop gros")
    out = []
    for m in fields(body).get(1, []):
        m = fields(m)
        out.append((_s(m, 1), _sub(m, 2)))
    return out


def chat(f):
    """WebcastChatMessage → {mid, uid, login, name, text} ; None si incomplet."""
    u = _sub(f, 2)
    login, text = _s(u, 38, 40), _s(f, 3)
    uid = u.get(1, [0])[0]
    if not text or not (login or uid):
        return None
    return {"mid": _sub(f, 1).get(2, [0])[0], "uid": str(uid or login), "login": login.lower(), "name": _s(u, 3, 60) or login or "?", "text": text}


def say(ev, **k):
    sys.stdout.write(json.dumps({"ev": ev, **k}) + "\n")
    sys.stdout.flush()


def frame(data, seen):
    """Un paquet reçu par la page → messages envoyés au programme ; True si le live est terminé."""
    try:
        got = parse_frame(base64.b64decode(data))
    except (ValueError, zlib.error):
        return False
    for kind, f in got:
        if kind == "WebcastControlMessage" and f.get(2, [0])[0] == 3:
            return True
        if kind == "WebcastRoomUserSeqMessage":  # nombre de spectateurs en ce moment
            n = f.get(3, [None])[0]
            if isinstance(n, int) and 0 <= n < 10 ** 8:
                say("views", n=n)
            continue
        if kind != "WebcastChatMessage":
            continue
        try:
            m = chat(f)
        except ValueError:
            continue
        if not m or m["mid"] and m["mid"] in seen:
            continue
        if len(seen) > 5000:
            seen.clear()
        seen.add(m["mid"])
        say("msg", m=m)
    return False


def read(user, stop):
    b = Browser()
    try:
        for m in ("Network.enable", "Page.enable"):
            b.cmd(m)
        b.cmd("Network.setBlockedURLs", urls=HEAVY)
        b.cmd("Page.navigate", url=f"{BASE}/@{user}/live")
        socks, seen, since, look, on = set(), set(), time.monotonic(), 0, False
        while not stop.is_set():
            e = b.next(0.5)
            kind, p = e.get("method"), e.get("params") or {}
            if look and e.get("id") == look:
                v = ((e.get("result") or {}).get("result") or {}).get("value") or {}
                return say("robot" if v.get("c") else "absent")  # vérification anti-robot : on s'arrête ; sinon pas de chat sur la page = pas en live
            if kind == "Network.webSocketCreated" and "webcast" in str(p.get("url")):
                socks.add(p.get("requestId"))
            elif kind == "Network.webSocketClosed" and p.get("requestId") in socks:
                socks.discard(p["requestId"])
                if not socks and on:
                    on, since = False, time.monotonic()
                    say("off")
            elif kind == "Network.webSocketFrameReceived" and p.get("requestId") in socks and (p.get("response") or {}).get("opcode") == 2:
                if not on:
                    on = True
                    say("on")
                    b.cmd("Runtime.evaluate", expression=LIGHT)
                if frame(p["response"].get("payloadData") or "", seen):
                    return say("end")
            if not on and not look and time.monotonic() - since > OPEN_WAIT:
                look = b.cmd("Runtime.evaluate", expression=LOOK, returnByValue=True)
        say("stop")
    finally:
        b.close()


def clean_old():
    """Profils laissés par un lecteur coupé net (le navigateur, lui, est refermé par Windows) : plus d'un jour = plus utilisés."""
    for d in glob.glob(os.path.join(tempfile.gettempdir(), "live-tiktok-*")):
        try:
            if time.time() - os.path.getmtime(d) > 86400:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def main():
    user, stop = (sys.argv[1:] + [""])[0], threading.Event()
    if not re.match(r"^[a-z0-9_.]{2,24}$", user):
        return 2

    def wait():
        sys.stdin.readline()
        stop.set()
    threading.Thread(target=wait, daemon=True).start()
    try:
        clean_old()
        read(user, stop)
    except TikTokError as e:
        say("error", text=str(e))
    except Exception as e:  # noqa: BLE001
        say("error", text=f"erreur : {e}")
    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)
