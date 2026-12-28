"""Envoie un message (et son image) dans un des salons Discord, par webhook.

Utilisation (sans --oui : montre seulement ce qui serait envoyé) :
  python dev/annonce_discord.py 1.9.5 [--oui]                  notes de version    ../annonces/V1.9.5-discord.txt
  python dev/annonce_discord.py 1.9.5 --beta [--oui]           même message, dans le salon des bêta-testeurs
  python dev/annonce_discord.py --tuto NOM [--oui]             tuto                ../tutos/NOM-discord.txt
  python dev/annonce_discord.py --installation NOM [--oui]     tuto d'installation ../tutos/NOM-discord.txt
  python dev/annonce_discord.py --presentation NOM [--oui]     présentation        ../presentation/NOM-discord.txt
Texte ≤ 2000 caractères, image facultative du même nom en .png. Adresses SECRÈTES (jamais affichées ni dans le dépôt) :
../cles-codes/discord-webhook*.txt.
Ne JAMAIS lancer --oui sans l'accord de l'utilisateur pour CETTE annonce.
"""
import json
import os
import sys
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT = os.path.dirname(ROOT)
# option : (dossier des textes, fichier du webhook, salon)
SALONS = {
    "--maj": ("annonces", "discord-webhook-maj.txt", "notes de version"),
    "--beta": ("annonces", "discord-webhook.txt", "bêta-testeurs"),
    "--tuto": ("tutos", "discord-webhook-tutos.txt", "tutos"),
    "--installation": ("tutos", "discord-webhook-installation.txt", "tutos d'installation"),
    "--presentation": ("presentation", "discord-webhook-presentation.txt", "présentation du logiciel"),
}


def main():
    opts = [a for a in sys.argv[1:] if a.startswith("--")]
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rooms = [o for o in opts if o in SALONS]
    if len(args) != 1 or len(rooms) > 1 or set(opts) - set(SALONS) - {"--oui"}:  # option mal écrite : jamais le mauvais salon
        sys.exit(__doc__)
    folder, hook, room = SALONS[rooms[0] if rooms else "--maj"]
    name = "V" + args[0].lstrip("vV") if folder == "annonces" else os.path.basename(args[0])
    txt = os.path.join(PARENT, folder, f"{name}-discord.txt")
    png = os.path.join(PARENT, folder, f"{name}.png")
    with open(txt, encoding="utf-8") as f:
        msg = f.read().strip()
    if len(msg) > 2000:
        sys.exit(f"Message trop long pour Discord : {len(msg)} caractères (2000 max).")
    print(msg, f"\n\n({len(msg)} caractères, image : {'oui' if os.path.isfile(png) else 'non'}, salon : {room})")
    if "--oui" not in sys.argv:
        print("Rien n'a été envoyé. Pour envoyer : même commande avec --oui")
        return
    with open(os.path.join(PARENT, "cles-codes", hook), encoding="utf-8") as f:
        url = f.read().strip()
    b = uuid.uuid4().hex
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n"
            + json.dumps({"content": msg})).encode("utf-8")
    if os.path.isfile(png):
        with open(png, "rb") as f:
            body += (f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"{name}.png\"\r\n"
                     "Content-Type: image/png\r\n\r\n").encode() + f.read()
    body += f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(url + "?wait=true", body, {"Content-Type": f"multipart/form-data; boundary={b}",
                                                            "User-Agent": "StreamDeck-mobile-annonce"})
    with urllib.request.urlopen(req, timeout=60) as r:
        print("Envoyé sur Discord." if r.status in (200, 204) else f"Réponse inattendue : {r.status}")


if __name__ == "__main__":
    main()
