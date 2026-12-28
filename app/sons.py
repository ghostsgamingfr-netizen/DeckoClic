"""
Soundboard : sons MP3 / WAV rangés dans data/sons/ et joués par le PC du serveur (Windows, API MCI de winmm, en ctypes).
MCI exige que tous les ordres viennent du même fil d'exécution : un seul fil s'occupe de tous les sons.
"""
import hashlib
import json
import os
import queue
import re
import shutil
import struct
import tempfile
import threading
import time
import zipfile

import fichiers

EXT = (".mp3", ".wav")
MAX_FILE = 20 * 1024 * 1024
MAX_TOTAL = 300 * 1024 * 1024
MAX_PLAYING = 8
MAX_LEAD = 5000        # décalage au lancement, en ms
NAME_RE = re.compile(r"^[\w\-()'&!+, .]{1,70}\.(mp3|wav)$", re.I | re.U)


def valid_name(name):
    name = str(name or "")
    return bool(NAME_RE.match(name)) and not name.startswith(".") and name == os.path.basename(name)


def clean_name(name):
    """Nom de fichier sûr à partir de celui envoyé par le navigateur."""
    base, ext = os.path.splitext(os.path.basename(str(name or "").replace("\\", "/")))
    if ext.lower() not in EXT:
        raise ValueError("format non géré : choisis un fichier MP3 ou WAV")
    base = re.sub(r"[^\w\-()'&!+, .]", " ", base, flags=re.U)
    base = re.sub(r"\s+", " ", base).strip(" .")[:60].strip(" .") or "son"
    return base + ext.lower()


def looks_like_audio(data, name):
    if name.lower().endswith(".wav"):
        return data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    return data[:3] == b"ID3" or (len(data) > 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0)


def clean(a, folder):
    """Vérifie une action de bouton."""
    if a.get("do") == "stop":
        return {"type": "sound", "do": "stop"}
    name = str(a.get("file") or "")
    if not valid_name(name) or not os.path.isfile(os.path.join(folder, name)):
        raise ValueError("choisis un son (ou ajoute-le d'abord)")
    try:
        vol = int(float(a.get("volume") if a.get("volume") not in (None, "") else 100))
    except (TypeError, ValueError, OverflowError):
        vol = 100
    out = {"type": "sound", "do": "play", "file": name, "volume": max(1, min(100, vol))}
    if a.get("delay") not in (None, ""):  # absent = décalage commun (⚙️ › Sons)
        out["delay"] = lead_ms(a["delay"])
    return out


# ---- Décalage au lancement : du silence AJOUTÉ AU DÉBUT du son. La carte son ou OBS a le temps de s'ouvrir, le début n'est pas coupé ----
def lead_ms(v):
    try:
        return max(0, min(MAX_LEAD, int(float(v))))
    except (TypeError, ValueError, OverflowError):
        return 0


def _wav_lead(data, ms):
    pos, fmt = 12, None
    while pos + 8 <= len(data):
        kind, size = data[pos:pos + 4], struct.unpack_from("<I", data, pos + 4)[0]
        if kind == b"fmt ":
            fmt = struct.unpack_from("<HHIIHH", data, pos + 8)
        elif kind == b"data" and fmt:
            code, _, _, rate, align, bits = fmt
            if code not in (1, 3, 0xFFFE) or not align:
                return None  # WAV compressé
            size = min(size, len(data) - pos - 8)
            extra = rate * ms // 1000 // align * align
            body = data[pos + 8:pos + 8 + size]
            out = data[12:pos] + b"data" + struct.pack("<I", size + extra) + (b"\x80" if bits == 8 else b"\0") * extra + body + (b"\0" if (size + extra) % 2 else b"")
            return b"RIFF" + struct.pack("<I", len(out) + 4) + b"WAVE" + out
        pos += 8 + size + size % 2
    return None


_RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
_KBPS = {True: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320), False: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)}


def _mp3_frame(data, pos):
    """(longueur, fréquence, échantillons) de la trame MPEG couche III à cette position, ou None."""
    if pos + 4 > len(data) or data[pos] != 0xFF or data[pos + 1] & 0xE0 != 0xE0:
        return None
    ver, layer, br, sr = data[pos + 1] >> 3 & 3, data[pos + 1] >> 1 & 3, data[pos + 2] >> 4, data[pos + 2] >> 2 & 3
    if ver == 1 or layer != 1 or br in (0, 15) or sr == 3:
        return None
    rate, n = _RATES[ver][sr], 1152 if ver == 3 else 576
    return n // 8 * _KBPS[ver == 3][br] * 1000 // rate + (data[pos + 2] >> 1 & 1), rate, n


def _mp3_lead(data, ms):
    pos = 0
    while data[pos:pos + 3] == b"ID3" and pos + 10 <= len(data):
        pos += 10 + (data[pos + 6] << 21 | data[pos + 7] << 14 | data[pos + 8] << 7 | data[pos + 9]) + (10 if data[pos + 5] & 16 else 0)
    for pos in range(pos, min(pos + 8192, len(data) - 4)):
        f = _mp3_frame(data, pos)
        if f and _mp3_frame(data, pos + f[0]):
            break
    else:
        return None
    # trame vide : même format, sans somme de contrôle ni octet de remplissage, tout à zéro = silence
    head = bytes((0xFF, data[pos + 1] | 1, data[pos + 2] & ~2, data[pos + 3]))
    blank = head + b"\0" * (_mp3_frame(head, 0)[0] - 4)
    # étiquettes (ID3 « iTunSMPB », Xing, Info, VBRI) retirées : elles donnent la durée d'origine, des lecteurs couperaient la fin
    if any(t in data[pos:pos + min(f[0], 200)] for t in (b"Xing", b"Info", b"VBRI")):
        pos += f[0]
    return blank * -(-ms * f[1] // (1000 * f[2])) + data[pos:]


def with_lead(data, name, ms):
    """Le son précédé de `ms` de silence, ou None si ce format ne le permet pas."""
    try:
        return data if ms <= 0 else (_wav_lead if name.lower().endswith(".wav") else _mp3_lead)(data, ms)
    except (struct.error, IndexError):
        return None


def rescue(data_dir, places=()):
    """Jusqu'à la V1.9.9, des sons étaient inclus dans le programme. Ils ont été retirés ; ceux dont un bouton ou une réaction se sert
    deviennent des sons de la personne (repris de l'ancien dossier, ou de la copie faite avant la mise à jour)."""
    folder = os.path.join(data_dir, "sons")
    with open(os.path.join(data_dir, "config.json"), encoding="utf-8") as f:
        text = json.dumps(json.load(f), ensure_ascii=False)
    want = {n for n in re.findall(r'"([^"\\/]+\.wav)"', text) if valid_name(n) and not os.path.exists(os.path.join(folder, n))}
    done = []
    for n in sorted(want):
        for p in places:
            src = os.path.join(p, n)
            if os.path.isdir(p) and os.path.isfile(src):
                os.makedirs(folder, exist_ok=True)
                shutil.copyfile(src, os.path.join(folder, n))
                done.append(n)
                break
            if p.endswith(".zip") and os.path.isfile(p):
                with zipfile.ZipFile(p) as z:
                    hit = next((x for x in z.namelist() if x.endswith("app/sons/" + n)), None)
                    raw = z.read(hit) if hit and z.getinfo(hit).file_size <= MAX_FILE else b""
                if looks_like_audio(raw, n):
                    os.makedirs(folder, exist_ok=True)
                    with open(os.path.join(folder, n), "wb") as f:
                        f.write(raw)
                    done.append(n)
                    break
    return done


def rescue_once(data_dir):
    """Au lancement, une seule fois : un son supprimé ensuite par la personne ne revient pas."""
    mark, saves = os.path.join(data_dir, "sons", ".repris"), os.path.join(data_dir, "sauvegardes")
    if os.path.exists(mark):
        return []
    zips = sorted((os.path.join(saves, n) for n in os.listdir(saves) if n.startswith("programme-") and n.endswith(".zip")), reverse=True) if os.path.isdir(saves) else []
    done = rescue(data_dir, zips)
    os.makedirs(os.path.dirname(mark), exist_ok=True)
    with open(mark, "w") as f:
        f.write("1")
    return done


class Sounds:
    def __init__(self, folder):
        self.folder = folder
        self.q = queue.Queue()
        self.playing = {}      # nom du fichier -> alias MCI (lu par /api/state)
        self.extra = None      # dossier des fichiers « voix-… » (lecture à voix haute, voix.py)
        self.thread = None
        self.lock = threading.Lock()

    # ---- Fichiers ----
    def list(self, folder=None):
        """Sons ajoutés par la personne (dans data/sons)."""
        try:
            return sorted((n for n in os.listdir(folder or self.folder) if valid_name(n)), key=str.lower)
        except OSError:
            return []

    def path(self, name):
        for d in (self.folder,) + ((self.extra,) if self.extra and str(name).startswith("voix-") else ()):
            if valid_name(name) and os.path.isfile(os.path.join(d, name)):
                return os.path.join(d, name)
        raise ValueError(f"son introuvable : {name}")

    def add(self, name, data):
        name = clean_name(name)
        if not valid_name(name):
            raise ValueError("nom de fichier invalide")
        if not data or len(data) > MAX_FILE:
            raise ValueError("fichier vide ou trop gros (20 Mo maximum)")
        if not looks_like_audio(data, name):
            raise ValueError("ce fichier n'est pas un vrai MP3 ou WAV")
        os.makedirs(self.folder, exist_ok=True)
        if sum(os.path.getsize(os.path.join(self.folder, n)) for n in self.list()) + len(data) > MAX_TOTAL:
            raise ValueError("il y a déjà trop de sons : supprimes-en (300 Mo maximum)")
        base, ext = os.path.splitext(name)
        n = 2
        while os.path.exists(os.path.join(self.folder, name)):  # ne remplace jamais un son existant
            name = f"{base} ({n}){ext}"
            n += 1
        tmp = os.path.join(self.folder, name + ".tmp")
        with open(tmp, "wb") as f:
            f.write(data)
        fichiers.replace(tmp, os.path.join(self.folder, name))
        return name

    def delete(self, name):
        p = self.path(name)
        if os.path.dirname(p) != self.folder:
            raise ValueError("ce son ne peut pas être supprimé")
        if name in self.playing:
            self._order("stop")
        os.remove(p)

    # ---- Lecture ----
    def read(self, name, lead=0):
        """Contenu du son, précédé du silence demandé (sans silence si le format ne le permet pas)."""
        with open(self.path(name), "rb") as f:
            data = f.read()
        return with_lead(data, name, lead) or data

    def _shifted(self, name, lead):
        """Fichier temporaire du son décalé (gardé : le même son est souvent rejoué)."""
        src = self.path(name)
        st, folder = os.stat(src), os.path.join(tempfile.gettempdir(), "telecommande-sons")
        key = hashlib.sha1(f"{src}|{st.st_mtime_ns}|{st.st_size}|{lead}".encode("utf-8")).hexdigest()[:20]
        dst = os.path.join(folder, key + name[-4:].lower())
        if os.path.isfile(dst):
            os.utime(dst)
            return dst
        with open(src, "rb") as f:
            data = with_lead(f.read(), name, lead)
        if data is None:  # WAV compressé, MP3 inhabituel : on attend, tout simplement
            time.sleep(lead / 1000)
            return src
        os.makedirs(folder, exist_ok=True)
        olds = sorted((os.path.join(folder, n) for n in os.listdir(folder)), key=os.path.getmtime)
        for p in olds[:-20]:
            try:
                os.remove(p)
            except OSError:
                pass  # en cours de lecture
        with open(dst + ".tmp", "wb") as f:
            f.write(data)
        fichiers.replace(dst + ".tmp", dst)
        return dst

    def do(self, a):
        if a.get("do") == "stop":
            return self._order("stop")
        vol, lead = a.get("volume"), lead_ms(a.get("delay") or 0)
        path = self._shifted(a.get("file"), lead) if lead else self.path(a.get("file"))
        return self._order("play", a.get("file"), path, 100 if vol is None else vol)

    def _order(self, *cmd):
        if os.name != "nt":
            raise OSError("les sons sont gérés sous Windows uniquement")
        with self.lock:
            if not self.thread:
                self.thread = threading.Thread(target=self._loop, daemon=True)
                self.thread.start()
        done, res = threading.Event(), []
        self.q.put((cmd, done, res))
        if done.wait(8) and res:
            raise ValueError(res[0])

    def _loop(self):
        import ctypes
        from ctypes import wintypes
        send = ctypes.windll.winmm.mciSendStringW
        error = ctypes.windll.winmm.mciGetErrorStringW
        user32, msg = ctypes.windll.user32, wintypes.MSG()
        ctypes.windll.ole32.CoInitialize(None)
        count = 0

        def mci(text):
            buf = ctypes.create_unicode_buffer(260)
            code = send(text, buf, 260, None)
            if code:
                err = ctypes.create_unicode_buffer(260)
                error(code, err, 260)
                raise ValueError(f"lecture du son impossible : {err.value or code}")
            return buf.value

        def close(name):
            alias = self.playing.pop(name, None)
            if alias:
                try:
                    mci(f"close {alias}")
                except ValueError:
                    pass

        while True:
            try:
                cmd, done, res = self.q.get(timeout=0.1 if self.playing else None)
            except queue.Empty:
                cmd = None
            if cmd:
                try:
                    if cmd[0] == "stop":
                        for n in list(self.playing):
                            close(n)
                    else:
                        _, name, path, vol = cmd
                        close(name)  # déjà en cours : on le reprend au début
                        while len(self.playing) >= MAX_PLAYING:
                            close(next(iter(self.playing)))
                        count += 1
                        alias = f"streamdeck{count}"
                        mci(f'open "{path}" type mpegvideo alias {alias}')
                        self.playing[name] = alias
                        try:
                            mci(f"setaudio {alias} volume to {int(max(0, min(100, float(vol))) * 10)}")
                            mci(f"play {alias}")
                        except ValueError:
                            close(name)
                            raise
                except Exception as e:
                    res.append(str(e))
                finally:
                    done.set()
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):  # MCI communique par messages Windows
                user32.DispatchMessageW(ctypes.byref(msg))
            for n, alias in list(self.playing.items()):
                try:
                    if mci(f"status {alias} mode") != self._playing_word(mci, alias):
                        close(n)
                except ValueError:
                    close(n)

    @staticmethod
    def _playing_word(mci, alias):
        """Le mot « playing » est traduit selon la langue de Windows : on compare plutôt position et durée."""
        pos, length = int(mci(f"status {alias} position") or 0), int(mci(f"status {alias} length") or 0)
        return mci(f"status {alias} mode") if length and pos < length else None
