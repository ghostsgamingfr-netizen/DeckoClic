"""Connexions sécurisées (https) sous Windows : ignore les certificats PÉRIMÉS rangés dans Windows.

Windows garde d'anciens certificats intermédiaires. Quand un site en utilise un renouvelé (même nom, nouvelle date), OpenSSL prend
parfois l'ancien et refuse un site valable : « certificate has expired ». Vu le 30/12/2026 avec GitHub et « ISRG Root X2 » (périmé le 15/09/2025).
La vérification reste ENTIÈRE (certificat, date, nom du site) : on enlève des certificats de la liste de confiance, on n'en ajoute jamais.
"""
import os
import sys
import threading
import time

try:
    import ssl
except ImportError:  # Python sans https : twitch.py explique quoi faire
    ssl = None

_lock = threading.Lock()
_valid = {"at": 0.0, "der": b""}  # certificats de Windows encore valables, relus toutes les 6 h


def _default(**k):
    try:
        return ssl.create_default_context(**k)
    except OSError:  # SSLKEYLOGFILE vers un fichier impossible à ouvrir (ajouté par certains antivirus) : https ne marcherait plus du tout
        if not os.environ.pop("SSLKEYLOGFILE", None):
            raise
        return ssl.create_default_context(**k)


def _still_valid():
    with _lock:
        if _valid["der"] and 0 <= time.time() - _valid["at"] < 6 * 3600:
            return _valid["der"]
        ctx, now = _default(), time.time()
        ders = [der for info, der in zip(ctx.get_ca_certs(), ctx.get_ca_certs(binary_form=True)) if ssl.cert_time_to_seconds(info["notAfter"]) > now]
        _valid.update(at=now, der=b"".join(ders))
        return _valid["der"]


def context():
    """Comme ssl.create_default_context(), sans les certificats périmés de Windows."""
    if ssl is None:
        raise OSError("ce Python n'a pas le module ssl")
    if sys.platform != "win32":
        return _default()
    try:
        ders = _still_valid()
        if ders:
            ctx = _default(cadata=ders)
            ctx.set_default_verify_paths()
            return ctx
    except (ssl.SSLError, ValueError, KeyError):
        pass
    return _default()


def install():
    """Toutes les connexions https d'urllib passent par context()."""
    if ssl is not None:
        ssl._create_default_https_context = context


def refused(e):
    """L'erreur vient-elle d'un certificat refusé ? (urllib la range dans .reason)"""
    return ssl is not None and isinstance(getattr(e, "reason", e), ssl.SSLCertVerificationError)
