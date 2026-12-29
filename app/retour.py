"""Retour du live : l'image de la scène en cours d'OBS, montrée dans le programme (fenêtre « Retour du live », onglet du téléphone).

OBS donne une photo de la scène à chaque demande (GetSourceScreenshot) : ce n'est pas une vidéo, il n'y a pas de son.
Connexion à part : une photo qui tarde ne fait jamais attendre un bouton. La même photo sert à tous les écrans ouverts,
et plus rien n'est demandé à OBS quand personne ne regarde.
"""
import threading
import time

FPS = (1, 2, 5)              # images par seconde proposées
WIDTHS = (480, 640, 960)     # largeur de l'image
IDLE = 15                    # s sans personne : la connexion est refermée


class Preview:
    def __init__(self, client):
        """client : une connexion OBS rien que pour les photos."""
        self.client, self.lock = client, threading.Lock()
        self.last, self.seen, self.closing = {}, 0.0, False

    def shot(self, width=640, fps=2):
        """{image, scene, scenes} : au plus fps photos par seconde, quel que soit le nombre d'écrans."""
        width = width if width in WIDTHS else 640
        fps = fps if fps in FPS else 2
        self.seen = time.monotonic()
        with self.lock:
            old = self.last.get(width)
            if old and time.monotonic() - old[0] < 0.8 / fps:
                return old[1]
            start = time.monotonic()
            r = self.client.request("GetSceneList")
            scenes = [s["sceneName"] for s in r.get("scenes", []) if s.get("sceneName")][::-1]
            scene = r.get("currentProgramSceneName") or self.client.request("GetCurrentProgramScene").get("currentProgramSceneName")
            img = self.client.request("GetSourceScreenshot", {"sourceName": scene, "imageFormat": "jpg", "imageWidth": width,
                                                              "imageCompressionQuality": 65}).get("imageData") or ""
            if not img.startswith("data:image/"):
                raise ValueError("OBS n'a pas donné d'image de la scène")
            out = {"image": img, "scene": scene, "scenes": scenes}
            self.last = {width: (start, out)}
            if not self.closing:
                self.closing = True
                threading.Thread(target=self._close_later, daemon=True).start()
            return out

    def _close_later(self):
        while time.monotonic() - self.seen < IDLE:
            time.sleep(1)
        with self.lock:
            self.last, self.closing = {}, False
            with self.client.lock:
                self.client._close()

    def go(self, name):
        """Passe sur une scène d'OBS (seulement une scène qui existe)."""
        with self.lock:
            names = [s.get("sceneName") for s in self.client.request("GetSceneList").get("scenes", [])]
            if not isinstance(name, str) or name not in names:
                raise ValueError("scène introuvable dans OBS")
            self.client.request("SetCurrentProgramScene", {"sceneName": name})
            self.last = {}
