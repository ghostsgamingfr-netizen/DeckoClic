"""Envoie un message (et son image) dans un des salons Discord, par webhook.

Utilisation (sans --oui : montre seulement ce qui serait envoyé) :
  python dev/annonce_discord.py 2.0 [--en] [--oui]                  notes de version    ../annonces/V2.0-discord.txt
  python dev/annonce_discord.py --tuto NOM [--en] [--oui]           tuto                ../tutos/NOM-discord.txt
  python dev/annonce_discord.py --installation NOM [--en] [--oui]   tuto d'installation ../tutos/NOM-discord.txt
  python dev/annonce_discord.py --presentation NOM [--en] [--oui]   présentation        ../presentation/NOM-discord.txt
  python dev/annonce_discord.py --salon demande-cle|support [--oui] mode d'emploi du salon (FR + EN dans le même message) ../salons/NOM-discord.txt
  python dev/annonce_discord.py --serie tuto|installation [--en] [--oui]   tous les tutos du salon, dans l'ordre de SERIES
--en = version anglaise (sous-dossier en/ et salon anglais). --beta = notes de version dans l'ancien salon des bêta-testeurs.
Texte ≤ 2000 caractères, image facultative du même nom en .png. Personne n'est notifié (mentions coupées). Adresses SECRÈTES
(jamais affichées ni dans le dépôt) : ../cles-codes/discord-webhook*.txt.
Ne JAMAIS lancer --oui sans l'accord de l'utilisateur pour CETTE annonce.
"""
import json
import os
import sys
import time
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT = os.path.dirname(ROOT)
# option : (dossier des textes, fichier du webhook [%s = langue], salon)
SALONS = {
    "--maj": ("annonces", "discord-webhook-%s-patch-note.txt", "notes de version"),
    "--beta": ("annonces", "discord-webhook.txt", "bêta-testeurs"),
    "--tuto": ("tutos", "discord-webhook-%s-tutoriel.txt", "tutos"),
    "--installation": ("tutos", "discord-webhook-%s-installation.txt", "tutos d'installation"),
    "--presentation": ("presentation", "discord-webhook-%s-presentation.txt", "présentation du logiciel"),
    "--salon": ("salons", "discord-webhook-{nom}.txt", "mode d'emploi du salon"),
}
SERIES = {
    ("installation", "fr"): "installation passer-a-la-2-0 windows-bloque telephone-connexion",
    ("installation", "en"): "installation moving-to-2-0 windows-blocks-it phone-connection",
    ("tuto", "fr"): "prise-en-main aller-plus-vite studio alertes chat-commandes chat-messages-auto titre-et-suivi sons compteurs minuteurs-subathon roue tirage-au-sort songrequest "
                    "derniers-evenements bandeau-reseaux generique-fidelite mode-test partager-une-section",
    ("tuto", "en"): "getting-started going-faster studio alerts chat-commands automatic-messages title-and-stats sounds counters countdowns-subathon wheel giveaway songrequest "
                    "latest-events socials-banner credits-loyalty test-mode share-a-section",
}


def send(option, arg, lang, go):
    folder, hook, room = SALONS[option]
    hook = hook.replace("{nom}", arg) if option == "--salon" else hook.replace("%s", lang)
    name = "V" + arg.lstrip("vV") if folder == "annonces" else os.path.basename(arg)
    base = os.path.join(PARENT, folder, "en" if lang == "en" and option != "--salon" else "", name)
    png = base + ".png"
    with open(base + "-discord.txt", encoding="utf-8") as f:
        msg = f.read().strip()
    if len(msg) > 2000:
        sys.exit(f"Message trop long pour Discord : {len(msg)} caractères (2000 max).")
    with open(os.path.join(PARENT, "cles-codes", hook), encoding="utf-8") as f:
        url = f.read().strip()
    print(msg, f"\n\n({len(msg)} caractères, image : {'oui' if os.path.isfile(png) else 'non'}, salon : {room}, {lang})\n")
    if not go:
        return
    b = uuid.uuid4().hex
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n"
            + json.dumps({"content": msg, "allowed_mentions": {"parse": []}})).encode("utf-8")
    if os.path.isfile(png):
        with open(png, "rb") as f:
            body += (f"\r\n--{b}\r\nContent-Disposition: form-data; name=\"files[0]\"; filename=\"{name}.png\"\r\n"
                     "Content-Type: image/png\r\n\r\n").encode() + f.read()
    body += f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(url + "?wait=true", body, {"Content-Type": f"multipart/form-data; boundary={b}",
                                                            "User-Agent": "annonce-telecommande"})
    with urllib.request.urlopen(req, timeout=60) as r:
        print(f"Envoyé : {name} ({room}, {lang})" if r.status in (200, 204) else f"Réponse inattendue : {r.status}")


def main():
    opts = [a for a in sys.argv[1:] if a.startswith("--")]
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    rooms = [o for o in opts if o in SALONS]
    lang, go = "en" if "--en" in opts else "fr", "--oui" in opts
    if len(args) != 1 or len(rooms) > 1 or set(opts) - set(SALONS) - {"--oui", "--en", "--serie"} or ("--serie" in opts and (rooms or (args[0], "fr") not in SERIES)):  # option mal écrite : jamais le mauvais salon
        sys.exit(__doc__)
    if "--serie" in opts:
        for n in SERIES[args[0], lang].split():
            send("--" + args[0], "tuto-" + n, lang, go)
            time.sleep(1.5 if go else 0)
    else:
        send(rooms[0] if rooms else "--maj", args[0], lang, go)
    if not go:
        print("Rien n'a été envoyé. Pour envoyer : même commande avec --oui")


if __name__ == "__main__":
    main()
