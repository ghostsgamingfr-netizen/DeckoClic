# 🎛️ Télécommande de live

Ton téléphone devient une télécommande pour ton PC : lancer des logiciels, piloter ton stream (live, enregistrement, scènes, micro, clips), raccourcis clavier, contrôle média…

Ça marche avec **Streamlabs Desktop** et **OBS Studio**. Il n'y a rien à installer sur le téléphone : c'est une page web servie par ton PC sur ton Wi-Fi.

## 1. Installation (5 minutes)

**Avec l'installateur** (`Telecommande-de-live-Installation-V….exe`, Windows 10 ou 11 en 64 bits) : double-clique dessus et suis les
étapes, il n'y a **rien d'autre à installer**. Si Windows affiche « Windows a protégé votre ordinateur », clique sur *Informations
complémentaires* puis *Exécuter quand même* (autre blocage : « Windows ou l'antivirus bloque », à la fin). Passe ensuite à l'étape 2. Tu as déjà le programme ? Voir « Passer à la version installée ».

**Avec le zip** (tous les Windows) :

1. Double-clique sur **`Lancer.bat`**. Il faut **Python 3.8+** (gratuit, python.org) ; tu n'as besoin d'aucun module en plus.
   **Si Python n'est pas installé**, Lancer.bat le détecte : il ouvre un **guide illustré** dans le navigateur
   (`app/aide/installer-python.html`) et propose de **l'installer tout de suite** avec winget, l'installeur intégré à
   Windows (réponds **O**). Sinon, il ouvre python.org pour une installation à la main (coche « Add python.exe to PATH »).
   Il trouve aussi un Python déjà installé hors du PATH (dossiers habituels, Anaconda, Miniconda).
2. Si Windows demande l'autorisation pour le pare-feu, coche **Réseaux privés** et accepte.
   Pour avoir un raccourci **Télécommande de live** (avec son icône) sur le Bureau et dans le menu Démarrer : bouton
   **🖥️ Créer le raccourci sur le Bureau** à la fin de l'assistant ou dans ⚙️, ou clic droit sur l'icône en bas à droite.
   (Le raccourci est créé directement par le programme, sans fichier .bat : pas d'alerte d'antivirus.)
   Si tu déplaces le dossier du programme, recrée le raccourci de la même façon.
3. L'interface s'ouvre dans le navigateur du PC et, au premier lancement, l'**assistant de configuration** démarre :
   - tu choisis ton logiciel (OBS ou Streamlabs) et s'il tourne sur ce PC ou sur un autre ;
   - un **tuto en images** montre où cliquer dans OBS (*Outils → Paramètres du serveur WebSocket* : activer le serveur,
     l'authentification, copier le mot de passe) ou dans Streamlabs (*Paramètres → Contrôle à distance* → token) ;
   - tu colles le mot de passe et tu **testes la connexion** (en cas d'échec, l'assistant explique quoi vérifier) ;
   - il crée tes boutons à partir de **tes** scènes et sources audio (bouton par scène, micro, son du PC, fin de live,
     curseurs de volume en plus) ;
   - il affiche le **QR code** à scanner avec le téléphone (même Wi-Fi que le PC).
   Tu peux le relancer à tout moment : **⚙️ → 🧭 Assistant de configuration**, ou clic droit sur l'icône.
4. Sur le téléphone, choisis *Ajouter à l'écran d'accueil* : la page s'ouvre alors en plein écran, comme une appli.

Sans l'assistant : **⚙️ → 🔌 Connexions → OBS / Streamlabs** pour l'adresse / le mot de passe, et **📱** pour le QR code.

### 🔽 L'icône en bas à droite

Le serveur tourne **sans fenêtre noire** : une icône apparaît en bas à droite, près de l'horloge.
Sous Windows 11, elle peut être cachée derrière la flèche **^** : fais-la glisser sur la barre des tâches pour la garder visible.
- **Clic gauche** : ouvre le programme.
- **Clic droit** : Ouvrir le programme · Connecter un téléphone (QR code) · Paramètres · Assistant de configuration ·
  **Lancer au démarrage de Windows** (case à cocher) · Créer le raccourci sur le Bureau · Ouvrir le journal · Ouvrir le dossier des données · **Quitter**.

Relancer le raccourci alors que le serveur tourne déjà ouvre simplement l'interface (pas de 2e serveur).
Les messages du serveur vont dans `data/journal.log`. Pour voir la console à la place (dépannage), lance
`app/outils/Lancer-avec-console.bat`.

Le mot de passe n'est jamais renvoyé au navigateur (le champ reste vide : laisse-le vide pour garder l'actuel).
Depuis un autre appareil que le PC du serveur, il faut retaper le mot de passe pour changer l'adresse ou le port.

### 📁 Les dossiers

| Dossier / fichier | Contenu |
|---|---|
| `Lancer.bat` | Lancer le serveur (et aider à installer Python s'il manque) |
| `app/aide/installer-python.html` | Guide illustré pour installer Python |
| `app/` | Le programme. **Remplacé en entier** lors d'une mise à jour. |
| `data/` | **Tes fichiers à toi**, créés au premier lancement : `config.json` (boutons, connexion OBS, code d'accès), `affichage.json` (disposition, apparence), `twitch.json` (connexion à ton compte Twitch), `hue.json` (association avec ton pont Philips Hue), `config.sauvegarde.json`, `sons/` (sons du soundboard), `sauvegardes/`, `journal.log` (messages du serveur). Ne les partage pas. |

### ⚙️ Le menu Réglages

- **🔎 Chercher** : tape un mot (gif, micro, sub, police…), la bonne section s'affiche.
- **🔴 Mon live** : titre et jeu, réactions, sons, compteurs, chiffres des lives, avertissements, mode test.
- **💬 Chat** : affichage du chat, commandes, messages automatiques, fidélité.
- **🖥️ Écran OBS** : ce que voient tes viewers (studio, alertes, chat à l'écran, objectifs, bandeau, générique).
- **🎉 Événement** : songrequest, comptes à rebours et subathon, roues, tirage au sort.
- **🎨 Apparence** : sections de boutons, thème, zoom, colonnes, polices.
- **🔌 Connexions** : logiciel de stream, Twitch, lampes.
- **🛠️ Système** : mise à jour, sauvegarde, code d'activation. **❓ Aide** : visite guidée, assistant, assistance Discord, signaler un bug.
- **Assistance Discord** (la bouée), en bas à gauche de l'écran : ouvre le Discord du programme. La croix ferme ce raccourci sur l'appareil ;
  pour le remettre, coche la case dans ⚙️ › ❓ Aide › Assistance Discord.

Le voyant d'une section : vert = tout va bien, orange = quelque chose manque (touche « Connecter Twitch » pour régler le
problème), rouge = problème, gris = pas utilisé. Le bouton **?** explique à quoi sert la section.

Touche une section pour l'ouvrir.

### 💾 Sauvegarder / restaurer ses réglages

Sur le PC : **⚙️ → 🛠️ Système → Sauvegarder / restaurer**. Le bouton **Sauvegarder** crée un fichier `mes-reglages-….zip`
(boutons, sections, apparence, sons) dans `data/sauvegardes/` et ouvre le dossier. **Restaurer un fichier** le remet en place,
sur ce PC ou sur un autre ; tes réglages actuels sont d'abord sauvegardés.

- **Inclure mes connexions** ajoute le mot de passe OBS et les connexions Twitch et Hue : garde ce fichier pour toi.
- Sans cette case, il n'y a pas de connexions dedans, mais tes boutons y sont (programmes et commandes compris).
- Ne restaure que des fichiers de confiance : des boutons peuvent lancer des programmes. Ils sont listés avant de valider.

### 📦 Passer à la version installée

Tu utilises le zip et `Lancer.bat` ? Tu peux passer à la version installée (Python est fourni) **sans rien reparamétrer** : dans la fenêtre
d'accueil ou **⚙️ → Mise à jour du programme**, clique sur **Voir comment ça se passe**, puis **Télécharger et installer**. Tu peux aussi
lancer l'installateur à la main : au premier démarrage, il retrouve ton ancien dossier et te demande s'il faut reprendre tes réglages.

- Tout est repris : sections, boutons, code d'activation, comptes, alertes, sons, lampes. Le téléphone et OBS gardent la même adresse.
- **Ton ancien dossier n'est jamais effacé.** Si quelque chose se passe mal, rien n'est changé et il marche toujours.
- Fais-le en dehors d'un live : c'est refusé pendant un live ou un enregistrement.
- Windows peut redemander l'autorisation du **pare-feu** : coche **Réseaux privés** et accepte, sinon le téléphone ne pourra plus se connecter.
- Ensuite, les mises à jour se font comme avant, depuis ⚙️. Si tu désinstalles le programme, tes réglages (dossier `data/`) sont gardés.

### 🔄 Mettre à jour (sans rien reparamétrer)

**En ligne** : quand une nouvelle version sort, une notification s'affiche près de l'horloge et une pastille verte apparaît
sur ⚙️. Sur le PC : **⚙️ → Mise à jour du programme → Mettre à jour** (ou clic droit sur l'icône). Rien ne s'installe sans
ton accord. La recherche (au démarrage, puis toutes les 6 heures) interroge GitHub sans envoyer aucune de tes infos ; tu
peux la désactiver au même endroit.

**Avec un fichier** : sur le PC, **⚙️ → Mise à jour du programme → 📦 Choisir le fichier zip**, prends le `StreamDeck-mobile-….zip` reçu
(sans le décompresser), puis **Mettre à jour maintenant**. Le programme vérifie la nouvelle version, remplace le
programme, redémarre tout seul et recharge la page. Tes boutons, ta connexion OBS, ton apparence, Twitch et Hue restent
en place, et les téléphones restent connectés. Impossible depuis un téléphone (sécurité).

- Avant chaque mise à jour, l'ancienne version et tes réglages sont sauvegardés dans `data/sauvegardes/` (les 3 dernières).
  **Revenir en arrière** : choisis le zip `programme-….zip` de ce dossier, de la même façon.
  `reglages-….zip` contient tes mots de passe : ne le partage pas.
- N'installe que des zips reçus d'une personne de confiance : une mise à jour remplace le programme.

**À la main** (si ta version n'a pas encore ce bouton, ou si le programme ne démarre plus) : clic droit sur l'icône ›
**Quitter**, copie le dossier `StreamDeck-mobile` du zip **par-dessus l'ancien** en acceptant de remplacer les fichiers,
puis relance. Ne supprime pas l'ancien dossier : tes réglages sont dans `data/`.

**Donner le programme à quelqu'un** : lance `python app/outils/paquet.py`. Il crée `dist/StreamDeck-mobile-V….zip`
avec le programme et la doc, **sans** ton dossier `data/`, et vérifie qu'aucune de tes infos (mot de passe, code d'accès,
IP, compte Twitch, pont Hue) n'est dedans. La personne aura une configuration de départ neutre à régler dans ⚙️.
Au passage, il met à jour la version de Python que `Lancer.bat` propose d'installer : la **dernière version stable**
(jamais d'alpha, de bêta ou de préversion), lue dans le catalogue officiel de winget.

## 2. Personnaliser (`data/config.json`)

Les modifications sont prises en compte sans redémarrer : il suffit de revenir sur l'appli ou de recharger la page.

```json
"logiciel": "obs",      ← ou "streamlabs"
```

Chaque bouton ressemble à ceci :

```json
{ "label": "Jeu", "icon": "🎮", "color": "#0090ff", "state": "scene:Jeu",
  "action": { "type": "stream", "do": "scene", "scene": "Jeu" } }
```

| Champ | Rôle |
|---|---|
| `label`, `icon`, `color` | Texte, emoji et couleur du bouton |
| `confirm` | `true` = il faut appuyer deux fois (pratique pour le bouton Live) |
| `state` | Allume le bouton selon l'état du stream : `streaming`, `recording`, `scene:NomDeScène`, `muted:NomDeSource` (le bouton est grisé quand la source est coupée) |

### Actions de stream (`"type": "stream"`, identiques pour Streamlabs et OBS)

| `do` | Effet |
|---|---|
| `toggle_stream` / `start_stream` / `stop_stream` | Lancer ou arrêter le live |
| `toggle_record` / `start_record` / `stop_record` | Lancer ou arrêter l'enregistrement |
| `save_replay` / `start_replay` / `stop_replay` | Faire un clip avec le tampon de relecture (le replay buffer doit être démarré) |
| `scene` + `"scene": "Nom"` | Changer de scène |
| `toggle_mute` / `mute` / `unmute` + `"source": "Nom"` | Couper ou rétablir une source audio |
| `toggle_source` / `show_source` / `hide_source` + `"source": "Nom"`, `"scene": "Nom"` | Afficher ou masquer une source (OBS uniquement). Sans `scene` : la scène affichée |

⚠️ Les noms de scènes et de sources doivent être **exactement** ceux de ton logiciel, majuscules comprises. La console, la fenêtre 📱 et l'éditeur de boutons affichent la liste trouvée. En cas d'erreur, le téléphone affiche aussi les noms disponibles.

### 🎚️ Curseurs de volume

Un curseur prend toute la largeur de l'écran :

```json
{ "type": "slider", "label": "Micro", "icon": "🎙️", "color": "#30a46c", "source": "Mic/Aux" }
```

- Fais glisser le curseur pour régler le volume de la piste dans OBS. Il suit la même courbe que le mixeur d'OBS et affiche la valeur en dB.
- Touche l'icône pour couper ou rétablir la piste. Une piste coupée apparaît barrée en rouge.
- Si tu bouges le volume dans OBS, le curseur du téléphone se met à jour tout seul.
- Un curseur grisé veut dire que la source est introuvable : vérifie son nom exact.

### Autres actions

| Type | Exemple |
|---|---|
| `launch` : lancer un programme | `{ "type": "launch", "path": "C:\\Program Files\\...\\app.exe", "args": [] }` (les `.lnk` marchent aussi) |
| `url` : ouvrir un lien ou un protocole | `{ "type": "url", "url": "steam://open/main" }` |
| `hotkey` : raccourci clavier | `{ "type": "hotkey", "keys": "ctrl+shift+f13" }` |
| `cmd` : commande Windows | `{ "type": "cmd", "command": "shutdown /h" }` |
| `hue` : lampes Philips Hue | `{ "type": "hue", "do": "toggle", "target": "group:1" }` (voir plus bas) |
| `multi` : enchaîner plusieurs actions | `{ "type": "multi", "steps": [ {...}, { "type": "wait", "ms": 1000 }, {...} ] }` |
| `later` : minuteur | `{ "type": "later", "id": "fin", "label": "Fin du live", "ms": 120000, "si_scene": "Ending", "steps": [ {...} ] }` |
| `cancel` : annuler un minuteur | `{ "type": "cancel", "id": "fin" }` (sans `id` : tous) |
| *(avancé)* `streamlabs` | `{ "type": "streamlabs", "resource": "StreamingService", "method": "toggleStreaming", "args": [] }` |
| *(avancé)* `obs` | `{ "type": "obs", "request": "SetInputVolume", "data": { "inputName": "Mic/Aux", "inputVolumeDb": -10 } }` |

**Touches disponibles :** `ctrl shift alt win`, lettres et chiffres, `f1`…`f24`, `enter esc tab space`, flèches, `volume_up volume_down volume_mute`, `media_play_pause media_next media_prev`.

### 💡 Astuce F13–F24

Les touches F13 à F24 n'existent pas sur ton clavier, donc elles n'entrent jamais en conflit avec un jeu. Assigne `ctrl+f13`, `ctrl+f14`… comme raccourcis dans Streamlabs (pour une fonction que l'API ne gère pas), Discord, un soundboard, etc., puis crée des boutons `hotkey` qui les déclenchent.

## ✏️ Modifier les boutons sans toucher à config.json

Bouton **✏️** en haut à droite → mode édition :
- **Déplacer** : glisse un bouton ou un curseur de volume (sur téléphone : appui long, puis glisse).
- **Modifier** : touche un bouton → nom, icône, couleur, action, double appui, section.
- **Changer de section** : lâche le bouton sur l'onglet d'une autre section.
- **Dupliquer** : bouton 📄 dans la fenêtre du bouton (choisis la section avant pour le copier ailleurs).
- **Ajouter** : tuile « ＋ Ajouter » à la fin de chaque section. Un **assistant** demande d'abord ce que le bouton doit faire
  (lancer le live, changer de scène, couper le micro, jouer un son, lampes, Multistream, plusieurs actions…), propose les
  scènes et sources d'OBS à toucher, puis ouvre l'éditeur déjà rempli avec un conseil : il ne reste qu'à vérifier et
  enregistrer. « Éditeur complet » (ou la case « Je connais ») pour passer directement à l'éditeur.
- **▶ Essayer** (dans l'éditeur) : lance l'action tout de suite, sans enregistrer, pour vérifier que c'est le bon réglage.
  Pour ce qui agit pour de vrai (live, pub, raid, programme…), une confirmation est demandée avant.
- **Largeur** : en mode ✏️, tire la **poignée ⟷** sur le bord droit d'un curseur ou d'un bouton (ou choisis « Largeur sur
  la grille » dans l'éditeur) : toute la ligne, ou la largeur que tu veux. Deux curseurs d'une demi-ligne l'un après
  l'autre se mettent **côte à côte** ; un bouton de 2 cases fait un gros bouton (pratique pour « Live »). Un curseur garde
  la même part de la ligne sur tous tes écrans.
- **Fenêtres (ordinateur)** : en mode ✏️, chaque fenêtre a une barre : **⠿** pour la glisser dans une autre colonne,
  au-dessus ou en dessous d'une autre (lâchée sur le côté d'une colonne = nouvelle colonne), le choix de ce qu'elle
  affiche (onglets, une section, chat Twitch / YouTube), sa hauteur, les boutons par ligne et ✕ pour la retirer.
  Tire le **bord entre deux colonnes** pour régler leur largeur (double-clic : même largeur), et le **bas d'une fenêtre**
  pour régler sa hauteur (double-clic : hauteur automatique). Boutons et curseurs **rétrécissent tout seuls**
  pour rester tous visibles, sans barre de défilement (réglable : ⚙️ › Affichage et zoom) ; « ＋ Fenêtre » et « ＋ Colonne » pour en ajouter.
- **Icônes** : tape un mot (micro, feu, pause, pizza, cœur…) dans la recherche au-dessus des icônes.
- **📄 Section toute prête** (barre du mode édition, ou ⚙️ › Sections) : crée une section entière remplie avec ce qui est trouvé
  dans OBS et tes appareils : Débutant (live, enregistrement, clip, micro, son du PC, scènes), Mes scènes, Table de
  mixage, Modération Twitch, Ambiance lumières, Soundboard, Multistream. Tout reste modifiable ensuite.
- **Nouvelle scène dans OBS** : le programme le remarque et propose de créer son bouton (« Créer », « Plus tard » ou
  « Ne plus proposer »). Rien n'est ajouté sans ton clic.
- **Quand un bouton échoue**, le message explique quoi faire et propose la réparation : « Modifier ce bouton »,
  « Connexion OBS », compte Twitch, lampes… selon l'erreur.
- **＋ Nouvelle section** : le **＋** à la fin des onglets, ou tout en bas du menu d'une fenêtre (« ＋ Nouvelle section… »). Donne-lui un nom,
  elle s'ouvre tout de suite, prête à remplir. **↩️ Annuler** la retire et remet l'affichage d'avant.
- **Sections** : ajouter / renommer / supprimer dans ⚙️ → 🎨 Apparence.

Actions disponibles dans l'éditeur : live, enregistrement, replay, scène, couper/rétablir une source, **afficher/masquer une source**,
raccourci clavier, lien web, **son**, **minuteur**, **plusieurs actions** (à la suite ou en même temps). **Lancer un programme** et **commande** : uniquement depuis le navigateur du PC du serveur (sécurité).
Lampes Philips Hue (pont associé) : voir « 💡 Lampes Philips Hue ».
Actions Twitch (compte connecté) : marqueur, pub, vider le chat, modes du chat on/off, raid, message, annonce.
Les requêtes OBS ou Streamlabs brutes se font toujours dans config.json ; l'éditeur les conserve, y compris au milieu d'un
bouton à plusieurs actions ou d'un minuteur.

### 🎁 Packs prêts à l'emploi

⚙️ › 🎨 Apparence › Sections de boutons › **🎁 Packs prêts à l'emploi** (ou depuis une section vide). Trois packs : **Je débute**, **Jeu** et
**Discussion**. Chacun ajoute une section de boutons, des réactions au live et des affichages, préparés avec tes scènes et tes sources. Tu vois
tout avant, tu décoches ce que tu ne veux pas, et rien de ce que tu as déjà n'est modifié. **↩️ Tout annuler** à la fin si ça ne te plaît pas.

### 🤝 Partager une section avec un autre streameur

**📤 Envoyer.** ⚙️ › 🎨 Apparence › Sections de boutons › **📤** à côté de la section (ou ✏️ puis **🤝 Partager une section**). Tu coches les boutons à donner,
et tu obtiens un petit fichier « .livesection » à envoyer (mail, messagerie, clé USB). Les compteurs, objectifs, roues et comptes à rebours utilisés par
la section partent avec, remis à zéro ; les sons et les images aussi, si tu laisses la case cochée (partage seulement ce que tu as le droit de donner).

Ne partent **jamais** : tes programmes et commandes, tes mots de passe et codes, les adresses de ton réseau. Un lien qui contient peut-être une clé
personnelle (adresse d'un overlay…) est décoché au départ. Les noms de tes scènes et de tes sources partent, pour que l'autre les relie aux siens.

**📥 Recevoir.** Au même endroit : **📥 Importer la section d'un autre streameur**, et tu choisis le fichier.
1. Tu vois ce que fait chaque bouton, et tu décoches ce que tu ne veux pas.
2. Tu relies ses scènes, ses sources et ses lampes aux tiennes (ce qui se ressemble est déjà prérempli).
3. La section s'ajoute à côté des tiennes, sans rien modifier d'autre. **↩️ Tout annuler** si elle ne te plaît pas.

Les boutons avec une petite clé 🔧 sont **à régler** : ils lançaient un programme, ou utilisaient quelque chose que tu n'as pas. Touche ✏️ puis le bouton.

🛡️ Une section importée ne peut lancer aucun programme ni aucune commande. Les raccourcis clavier avec la touche Windows, ou qui permettraient d'écrire
à ta place, sont refusés aussi : tu les remets toi-même si tu en as besoin. Importe quand même seulement les sections de personnes en qui tu as confiance.

### ↩️ Annuler

Après une suppression ou une modification (bouton, section, réaction, message automatique, commande, compteur, objectif, roue, minuteur, fenêtre),
un bouton **↩️ Annuler** s'affiche pendant 7 secondes. Il refuse si autre chose a changé entre-temps. Les fichiers (GIF, sons, polices), l'historique
des lives et la fidélité ne sont pas concernés : là, une suppression est définitive.

### ⚙️ Plus d'options

Les fenêtres de réglage montrent l'essentiel ; le reste est dans **Plus d'options** (« ● déjà réglé » si tu y as changé quelque chose).
Pour tout voir à chaque fois : ⚙️ › 🎨 Apparence › Affichage et zoom › **Toujours déplier « Plus d'options »**.

### 🧩 Plusieurs actions avec un seul bouton

Dans l'éditeur, choisis **Plusieurs actions**, puis **＋ Ajouter une action** (20 maximum). Exemple « Be back » :
changer de scène, couper le micro, lampes en bleu, message dans le chat. ↑ ↓ changent l'ordre et **⏳ Attendre** ajoute une
pause (60 s maximum). Si une action échoue, les suivantes ne sont pas lancées et le téléphone affiche laquelle a échoué.

En haut de la liste, choisis **⬇️ À la suite** (une action après l'autre) ou **⚡ En même temps** : toutes les actions partent
ensemble (ex. un son + les lampes + une scène, sans attendre que le son soit fini). En même temps, « Attendre » ne décale rien
et une action qui échoue n'empêche pas les autres.

### ⏲️ Minuteurs : faire quelque chose plus tard

Action **⏲️ Faire plus tard (minuteur)** : un nom, une durée (12 h maximum) et ce qu'il faut faire à la fin. Le compte à
rebours s'affiche en haut de l'écran et le bouton reste allumé pendant ce temps. Exemple « Ending » avec **Plusieurs actions** : scène de fin, puis un minuteur de 2 minutes qui arrête le live.
- **Seulement si on est encore sur la scène…** : si tu as changé de scène entre-temps, rien ne se passe.
- **✋ Annuler un minuteur** : un minuteur précis, ou tous ceux en cours.
- Fermer le programme sur le PC annule les minuteurs en cours.

### 👁️ Afficher ou masquer une source d'OBS

Action **👁️ Afficher / masquer une source** : webcam, cadre, image, texte, groupe… Choisis la scène (ou « Celle affichée à ce
moment-là ») puis la source. Le bouton est allumé quand la source est visible. OBS Studio uniquement.

### 🎵 Soundboard (bêta)

Cette partie est encore en test : essaie-la avant ton live, surtout la sortie « Dans OBS ».

Action **Jouer un son** : ajoute un fichier MP3 ou WAV (20 Mo maximum), même depuis le téléphone, et règle son volume.
Aucun son n'est fourni : mets les tiens, que tu as le droit de passer en live. Pour avoir un bouton par son : ⚙️ → 🔴 Mon
live → Sons (soundboard) → **Créer une section « Sons »**. Le bouton reste allumé pendant la lecture ; **Arrêter tous les sons** coupe tout. Pour écouter ou
supprimer des sons : ⚙️ → 🔴 Mon live → Sons (soundboard).

Tu viens d'une version qui avait des sons fournis ? Ceux que tes boutons et tes réactions utilisent sont gardés dans
« Mes sons » au premier lancement.

#### Le début du son est coupé en live ?

⚙️ → 🔴 Mon live → Sons (soundboard) → **Décalage au lancement** (0 à 5 s) : un silence est ajouté avant chaque son, le temps
que tout s'ouvre. Commence par 0,3 s, puis **🔊 Essayer pour de vrai**. Un bouton peut avoir son propre décalage. Le silence
part avec le son : il compte aussi dans l'enregistrement.

#### Où sortent les sons, et comment les garder hors de la VOD

Dans ⚙️ → 🔴 Mon live → Sons (soundboard) :

- **Sur ce PC** (par défaut, Windows) : mélangés au son du PC du programme. OBS ne peut pas les séparer : ils sont aussi
  dans la VOD.
- **Dans OBS** (OBS Studio) : le programme ajoute une source « Soundboard (Stream Deck) » à tes scènes et OBS joue les sons
  lui-même, même s'il est sur un autre PC. Tu choisis leurs **pistes audio** (la 6 au départ).

Pour des sons **dans le live mais pas dans la VOD** : coche la piste de ton live et pas celle de ta VOD. Le programme lit ces
pistes dans OBS et te prévient si quelque chose ne va pas. Dans OBS, il faut une piste à part pour la VOD : Paramètres ›
Sortie (mode avancé) › Streaming › **Piste VOD Twitch**.

À savoir : OBS joue un seul son à la fois. Règle le volume dans le programme plutôt que dans le mixeur d'OBS. Si les sons ne
partent pas, autorise Python dans le pare-feu de ce PC (réseau privé). « Jouer aussi sur ce PC » te permet de t'entendre, mais
si OBS capte le son de ce PC, les sons reviennent dans la VOD. **Retirer d'OBS** enlève la source.

Chaque modification réécrit config.json ; la version précédente est gardée dans **config.sauvegarde.json**
(elle contient aussi le mot de passe OBS : ne la partage pas).

## 🖥️ Sur un PC ou une tablette (affichage personnalisable)

La même adresse fonctionne dans un navigateur d'ordinateur. Au-delà de 900 px de large, l'affichage passe
automatiquement en **mode ordinateur** : des colonnes côte à côte, avec un ou plusieurs panneaux empilés dans chaque
colonne (ex. Stream en haut, Audio en dessous, et le chat dans une 2e colonne).

Bouton **⚙️** (en haut à droite) → **🎨 Apparence** :
- **Disposition** : automatique, téléphone (onglets) ou ordinateur (colonnes).
- **Zoom** de toute la page (50 à 250 %), réglé à part pour le mode téléphone et le mode ordinateur.
  Clavier : `+` / `-`, `0` pour revenir à 100 %.
- **Plein écran** (masque les barres du navigateur) : bouton ⛶ ou touche `F`.
- **Colonnes et panneaux** : largeur de chaque colonne ; pour chaque panneau, le contenu (onglets, une section, chat Twitch),
  la hauteur (selon le contenu ou « remplir ») et le nombre de boutons par ligne. ↑ ↓ pour empiler, ⇐ ⇒ pour changer
  de colonne. Modèles prêts : « Onglets + chat », « Stream / Audio + chat », « Toutes les sections + chat ».
- **Apparence** (marche aussi sur téléphone) :
  - **Thèmes prêts** : Sombre, Noir total (écrans OLED), Clair, Twitch, Néon, Océan, Forêt, Braise.
  - **Couleurs** : fond, panneaux, texte, accent et couleur des boutons sans couleur (le thème devient « Perso »).
  - **Titre** affiché en haut de l'écran et **police** (standard, arrondie, condensée style jeu, Impact…).
  - **Style des boutons** : Relief, Plat, Dégradé, Contour ou Néon ; arrondi des coins, espace entre les boutons,
    taille des icônes et du texte, icônes et/ou noms masquables, noms en MAJUSCULES.
  - **Fond d'écran** : couleur unie, halo de la couleur d'accent ou image (lien http/https, avec réglage pour
    l'assombrir) ; option « panneaux transparents » (effet verre).
  - « Apparence par défaut » remet tout comme au départ.
- **Chat Twitch** : chaîne par défaut, taille du texte, heure des messages, onglet « Chat » sur téléphone.

Tout est **sauvegardé sur le PC** dans `affichage.json` : en rouvrant la page (même depuis un autre navigateur),
tu retrouves ta disposition. Seul le choix « Disposition » reste propre à chaque appareil.

### 📱 Glisser et verrouiller (téléphone)

- **Glisse à gauche ou à droite** pour changer de section.
- **🔓 en bas à droite** : un appui verrouille. Tu vois toujours tout, mais aucun bouton ne réagit (pratique dans la poche ou posé sur le bureau).
  Pour déverrouiller, **reste appuyé** sur 🔒. Il peut aussi se verrouiller tout seul après 1, 5 ou 15 minutes sans appui.
- Tout se règle ou se coupe dans ⚙️ › 🎨 Apparence › **Affichage et zoom**, pour chaque appareil.

### 📱 Chat et boutons ensemble sur le téléphone

**⚙️ → 💬 Chat → Affichage du chat → Chat et boutons sur le même écran** (ou le bouton « 🎛️ + 💬 » de l'onglet Chat). Glisse la
petite barre pour régler la taille du chat. Il se place en bas ou en haut, et à côté des boutons en paysage.

### 📊 Santé du live

Touche **OBS** en haut de l'écran : débit envoyé, images perdues, encodage, processeur et place libre sur le disque du PC de
stream, avec un conseil quand quelque chose ne va pas. Le point devient orange (à surveiller) ou rouge (les spectateurs
le voient). Les mesures s'affichent pendant un live ou un enregistrement, avec OBS Studio uniquement.

### 🔔 Alertes pendant le live

Un bandeau rouge s'affiche et le téléphone vibre (Android) si OBS ou le PC ne répond plus pendant un live ou un
enregistrement, ou si ton micro est coupé depuis plus de 10 secondes en live, ou si le live lague (OBS Studio). Bip en option. Réglages et test :
⚙️ → 🔴 Mon live → M'avertir d'un problème. La page doit rester ouverte, et le micro doit être utilisé par un bouton ou
un curseur.

### 💬 Chat Twitch

Le chat s'affiche en direct dans l'onglet « Chat » du téléphone et dans un panneau en mode ordinateur. Tape le nom
d'une chaîne dans le champ au-dessus du chat (ou mets-la par défaut dans ⚙️). Sans compte, le chat est en lecture seule.
Il faut que l'appareil ait accès à Internet (connexion directe à Twitch).

- **Émotes** : celles de Twitch, et aussi celles de **7TV, BetterTTV et FrankerFaceZ** (globales + celles de la chaîne),
  affichées comme sur Twitch avec l'extension. Passe le doigt ou la souris sur une émote pour voir son nom.
- **Mentions** : les `@pseudo` sont mis en avant. Un message qui **te** mentionne (ton compte connecté ou la chaîne
  du chat), ou qui répond à ton message, est surligné en rouge.
- Les **liens** sont cliquables (ils s'ouvrent dans un nouvel onglet).

#### Écrire et modérer : connecter ton compte Twitch

**⚙️ → Compte Twitch → Se connecter à Twitch** : la page de Twitch s'ouvre toute seule, touche **Autoriser** (le code affiché
doit être le même). Depuis un autre appareil : va sur twitch.tv/activate et tape le code. Ton mot de passe Twitch ne passe jamais par le programme, et le jeton
de connexion reste sur le PC (`data/twitch.json`), jamais envoyé au téléphone.

Ensuite, dans le chat :
- **Écrire** dans la barre en bas du chat (Entrée pour envoyer).
- **Bouton 😀** : emojis, émotes Twitch (globales et de la chaîne ; celles des abonnés seulement si tu es abonné) et
  émotes 7TV / BTTV / FFZ, avec une recherche. Touche-en une pour l'ajouter au message.
- **Tape `@`** : les pseudos des gens qui ont parlé dans le chat sont proposés (Tab ou Entrée pour choisir, ↑ ↓ pour
  changer, ou touche le pseudo).
- **Touche un message** : répondre, mentionner, supprimer le message, timeout (1 min, 10 min, 1 h, 24 h), bannir,
  débannir, shoutout.
- **Bouton 🛡️** : mode lent, followers / abonnés / émotes seulement, messages uniques, annonce, vider le chat.
  Sur **ta** chaîne en plus : **raid** (et l'annuler), **marqueur**, **pub** 30/60/90 s.
- **Commandes** comme sur Twitch : `/ban pseudo raison`, `/unban`, `/timeout pseudo 600`, `/slow 30`, `/slowoff`,
  `/followers`, `/subscribers`, `/emoteonly` (et leurs versions `…off`), `/clear`, `/announce texte`, `/so pseudo`,
  `/raid chaîne`, `/unraid`, `/marker`, `/commercial 60`.

Pendant le live, le nombre de **spectateurs** (👁) s'affiche en haut à côté de la durée du live (mis à jour
environ chaque minute par Twitch), et la durée du live est celle de Twitch. C'est la chaîne du chat (⚙️ › Chat Twitch)
qui compte : tu peux être connecté avec un compte modérateur et suivre le live d'une autre chaîne.

La modération marche sur ta chaîne et sur celles où ton compte est modérateur. Tu peux aussi créer des **boutons
Twitch** avec ✏️ (marqueur, pub, raid vers une chaîne, mode lent on/off, émotes seulement, vider le chat, message, annonce…).

⚠️ Toute personne qui a le code d'accès du programme peut utiliser ces actions avec ton compte : garde ce code pour toi.

La connexion passe par l'appli Twitch officielle du programme : tu n'as rien à créer. Si tu avais mis ton propre *Client ID* dans
une ancienne version, il reste utilisé ; ⚙️ → Compte Twitch → **Utiliser l'appli officielle** pour en changer.

## 💡 Lampes Philips Hue

Il faut un **pont Hue** branché sur la même box que le PC du serveur. Tout reste dans ton réseau, sans compte Philips.

1. **⚙️ → Lampes Philips Hue → 🔍 Chercher le pont** (ou tape son adresse IP : appli Hue › Réglages › ton pont).
2. Clique sur **Associer**, puis appuie sur le **gros bouton rond** du pont dans la minute.
3. Crée tes boutons avec **✏️ → ＋ Ajouter**, en choisissant une lampe, une pièce ou toutes les lampes :
   - **Allumer / éteindre** (le bouton reste allumé tant que la lampe l'est), allumer, éteindre ;
   - **Scène Hue** (celles créées dans l'appli Hue), **couleur**, **blanc** chaud / neutre / froid, **luminosité** précise ;
   - **Clignoter** (alerte, durée au choix de 1 à 60 s ; 15 s par défaut) et **arc-en-ciel** ;
   - **Curseur de lampe** : fais glisser pour la luminosité (0 = éteint), touche l'icône pour allumer / éteindre,
     et la petite **roue colorée** pour ouvrir le cercle chromatique (couleur, luminosité, blancs ; lampes couleur).

Pour changer les lampes en même temps que la scène OBS, choisis **Plusieurs actions** avec ✏️. Dans config.json :

```json
{ "type": "multi", "steps": [
  { "type": "stream", "do": "scene", "scene": "Jeu" },
  { "type": "hue", "do": "color", "target": "group:1", "color": "#9147ff", "bri": 60 } ] }
```

`target` : `light:N` (lampe), `group:N` (pièce ou zone), `group:0` (toutes). Crée d'abord le bouton avec ✏️ pour trouver
le bon numéro ou l'identifiant de scène dans config.json.

La recherche interroge d'abord ton réseau local ; si rien ne répond, elle demande l'adresse au service de découverte de
Philips (discovery.meethue.com). La clé du pont reste dans `data/hue.json`, jamais envoyée au téléphone. Si le pont
change d'adresse IP, le programme le recherche tout seul.

## 🔑 Code d'activation

Le programme a besoin d'un **code d'activation** pour fonctionner. Sans code, ou quand il a expiré, tout est bloqué
(sauf la mise à jour).

- Demande ton code sur Discord (bouton **🛟 Demander un code sur Discord** de l'écran de blocage), puis colle-le. Ne donne
  jamais ton code à quelqu'un d'autre.
- Un code peut durer de 1 mois à toujours, et être réservé à un PC : on te demandera alors l'**identifiant de ce PC**,
  affiché sur l'écran de blocage et dans ⚙️ › Code d'activation.
- Pour prolonger : ⚙️ › **Code d'activation** › colle le nouveau code.

## ▶️ Chat YouTube (live en même temps que Twitch)

Si tu es en live sur YouTube en même temps que sur Twitch :

1. Tape ton `@pseudo` YouTube (ou le lien de ta chaîne) en haut du chat YouTube, comme pour Twitch, ou dans
   ⚙️ › 💬 Chat › **Affichage du chat** › **Chaîne YouTube**. Le ▶ devient rouge quand tu es en live.
2. Le chat YouTube a son propre chat, séparé de Twitch :
   - sur téléphone : onglet **▶ YouTube** en bas (à côté de « 💬 Chat ») ;
   - sur ordinateur : ⚙️ › 🎨 Apparence › **Colonnes et panneaux** › ajoute un panneau **▶ Chat YouTube**.
   Super Chats, nouveaux membres et abonnements offerts apparaissent en encadré. Le bouton ↗ ouvre le chat sur YouTube.
3. Dans ⚙️ › **Réactions au live**, tu peux réagir à un **Super Chat** (à partir d'un montant), un **nouveau membre** ou
   des **abonnements offerts**.

- Aucun compte à connecter : le PC lit le chat public. Le live est recherché chaque minute tant qu'un chat est ouvert ou
  qu'une réaction YouTube est activée.
- Lecture seule : pour écrire ou modérer sur YouTube, passe par YouTube.
- Le montant d'un Super Chat est comparé tel quel, quelle que soit la monnaie (5 = 5 € ou 5 $).
- Ça passe par l'interface interne de YouTube (pas d'API officielle) : si YouTube change son site, il faudra une mise à jour.

## 👁 Nombre de viewers

Pendant ton live, le haut de l'écran montre tes viewers séparés : 💜 Twitch, ▶️ YouTube, 🎵 TikTok. Touche-le pour voir le détail.

- **Twitch** : ton compte Twitch doit être connecté. **YouTube** : ta chaîne doit être indiquée dans ⚙️ › 💬 Chat.
- **TikTok** (essai) : compté tant que son chat est lancé (touche le compteur, puis la ligne TikTok, pour le lancer).
- ⚙️ › 💬 Chat › **Nombre de viewers** : séparé, total, ou caché.

## 🎵 Chat TikTok Live (essai)

1. ⚙️ › 💬 Chat › **Affichage du chat** › **Pseudo TikTok** : tape ton `@pseudo`.
2. Le chat s'affiche à part, comme celui de YouTube :
   - sur téléphone : onglet **🎵 TikTok** en bas ;
   - sur ordinateur : touche **＋ Afficher le chat TikTok ici** au même endroit (ou choisis « 🎵 Chat TikTok » dans une fenêtre, en mode ✏️).
3. En live sur TikTok ? Touche **▶ Lire le chat TikTok** (il faut une trentaine de secondes). **⏹ Arrêter** le referme.

- **Rien n'est chargé tant que tu ne le demandes pas.** Pas de live TikTok trouvé, live terminé, ou chat quitté depuis 3 minutes : TikTok se referme tout seul.
  Tu ne streames pas sur TikTok ? Laisse le pseudo vide.
- Tu es en live sur TikTok à chaque fois ? Coche **Lire TikTok tout seul pendant mes lives** : il se lance avec ton live, et s'arrête après 3 essais s'il ne trouve rien.

- Lecture seule : pour écrire, passe par TikTok (bouton ↗). Les cadeaux et les follows TikTok ne sont pas affichés.
- La page de ton live est ouverte sur ton PC sans fenêtre, sans son et sans compte (environ 500 Mo de mémoire). TikTok ou ton antivirus peuvent bloquer cette lecture : dans ce cas, le programme te le dit et le reste continue.

## ⚡ Réactions au live

Un sub, des subs offerts, des bits, un raid, un **follow**, des **points de chaîne**, un Super Chat YouTube ou l'arrivée de quelqu'un dans le chat lancent une action tout seuls : séquence de couleurs sur tes lampes, son, scène…

1. ⚙️ › 🔴 Mon live › **Réactions au live** › **＋ Ajouter une réaction**.
2. Choisis à quoi réagir (bits, subs, raid, arrivée, YouTube), puis **coche** ce qui t'intéresse : paliers de 100, 500, 1 000,
   5 000, 10 000 bits ; nouvel abonnement, réabonnement, sub Prime, 1 / 5 / 10 / 20 / 50 subs offerts ; raids de 1, 10, 50, 100 personnes…
3. Choisis quoi faire : **💬 remercier dans le chat** (un message tout prêt pour chaque palier, que tu peux changer),
   faire clignoter les lampes, jouer un son. **✨ Créer** fait toutes les réactions d'un coup.
4. ✏️ sur une réaction pour la modifier, **▶ Essayer** la lance tout de suite, sans attendre un vrai sub.
   (« Éditeur complet » dans l'assistant = créer une seule réaction à la main.)

**Hors live, rien ne se déclenche** : un sub ou un raid reçu quand tu n'es pas en live ne lance ni lampe, ni son, ni message. **▶ Essayer** et **🧪 Tester** marchent quand même.
Le programme regarde ton logiciel de stream ; s'il ne répond pas, il demande à Twitch (compte connecté). Pour réagir tout le temps : coche **Réagir aussi quand je ne suis pas en live**.

**💬 Écrire dans le chat (Twitch seulement)** : la réaction peut envoyer un message avec ton compte Twitch connecté
(⚙️ › Compte Twitch), seul ou avec une action. Remplacé tout seul : `{pseudo}`, `{n}` (nombre de bits, de subs offerts, de
personnes du raid) et `{mois}` (mois d'abonnement). Ex. « Merci {pseudo} pour tes {mois} mois d'abonnement ! 💜 ».
Pour les subs, tu peux réagir seulement aux **nouveaux abonnements**, aux **réabonnements** ou aux **subs Prime**.
YouTube : le programme lit le chat mais ne peut pas y écrire.

- Le PC lit ton chat Twitch : aucune connexion de compte, et la page peut être fermée. Le programme doit être lancé sur le PC.
- La chaîne écoutée est celle du chat (⚙️ › 💬 Chat).
- **Séquence de couleurs** : 1 à 8 couleurs, puis la lampe revient comme avant. Elle existe aussi pour les boutons normaux.
- **🚀 Raid** : `{jeu}` dans le message = la catégorie de la personne qui te raid (ex. « Il/elle était sur {jeu} »).
  Coche « 📣 Shoutout automatique » pour faire un /shoutout Twitch vers la chaîne qui te raid (après le merci).
- Plusieurs paliers (100 bits, 1000 bits…) : seul le plus haut atteint se lance. 10 subs offerts d'un coup = une seule réaction.
- **💜 Follows et 🎁 points de chaîne** : demandent ton compte Twitch connecté (⚙️ › Compte Twitch). Les points de chaîne
  demandent le compte **du streameur** (pas un compte modo) et une chaîne Affiliée ou Partenaire. Tu peux réagir à une seule
  récompense (ex. « Lire mon message ») ou à toutes. Si tu étais déjà connecté avant cette version, **déconnecte-toi puis
  reconnecte-toi** une fois pour donner les nouvelles autorisations.
- `{message}` = ce que la personne a écrit avec ses bits, sa récompense de points de chaîne ou son Super Chat.
- **👋 Arrivée dans le chat** (Twitch ou YouTube) : se lance au **premier message** de chaque personne pendant le live.
  Twitch et YouTube ne signalent pas les spectateurs qui ne parlent pas. Toi et les bots connus (Nightbot, StreamElements…)
  ne comptez pas, et tu peux ajouter des pseudos à ignorer. **Seulement ces pseudos** : la réaction ne se lance que pour
  eux (ex. faire clignoter tes lampes quand ton modo arrive, une fois par live). Sur Twitch, tu peux réagir **seulement aux tout nouveaux**
  (leur tout premier message sur ta chaîne). Une **pause** (60 s par défaut) évite que la réaction tourne en boucle au
  début du live. Avec l'action « Twitch › Écrire dans le chat », `{pseudo}` est remplacé par son nom :
  « Bienvenue {pseudo} ! ». La liste des personnes déjà vues repart de zéro à chaque nouveau live.

## 🗣️ Lire un texte à voix haute

Action **🗣️ Lire un texte à voix haute** (boutons et réactions) : la voix de Windows lit ton texte, par exemple
« {pseudo} dit : {message} » sur une récompense de points de chaîne, des bits ou un Super Chat.
- Les liens ne sont pas lus, le texte est raccourci (80, 200 ou 300 lettres) et les répétitions (« aaaaaaa ») coupées.
- Vitesse et volume réglables. La voix se change dans Windows (Paramètres › Heure et langue › Voix).
- Le son sort comme le soundboard : par ce PC ou par OBS (⚙️ › Sons), pour choisir s'il va dans le live et la VOD.

## 🖼️ Studio des affichages OBS

⚙️ › 🖥️ Écran OBS › **Studio des affichages** : place tes alertes, ton chat et tes objectifs sur ton écran, à la souris ou au doigt.

1. **➕ Ajouter dans OBS** : une seule source, « Affichages (Stream Deck) », est mise dans tes scènes. Avec Streamlabs : copie l'adresse dans une
   source **Navigateur** de 1920 × 1080.
2. **🖼️ Ouvrir le studio** : coche ce que tu veux afficher, glisse pour déplacer, tire le coin pour agrandir. OBS suit tout seul.
3. **📷 Ma scène OBS** met l'image de ta scène en fond pour bien placer. **Scènes** : un élément peut n'apparaître que sur certaines scènes.

Tu avais déjà des sources séparées ? Elles continuent de marcher, mais n'utilise pas les deux en même temps : tout s'afficherait en double.
Le bouton **🧹 Retirer les anciennes sources** fait le ménage.

## 🔤 Tes polices

⚙️ › 🎨 Apparence › **Mes polices** : importe des fichiers TTF, OTF, WOFF ou WOFF2 (10 Mo maximum). Elles apparaissent dans tous les choix de
police : alertes, chat, objectifs, police commune du studio, et le programme lui-même. Rien à installer dans Windows, même si OBS est sur un autre PC.
Vérifie la licence : certaines polices gratuites interdisent l'usage commercial.

## 📺 Ma chaîne

⚙️ › 🔌 Connexions › **Ma chaîne et compte Twitch** : indique ta chaîne une fois. Réactions, commandes, messages automatiques, tirage, roues, chat à
l'écran et boutons Twitch l'utilisent toujours, même si tu regardes le chat de quelqu'un d'autre. Sans ce réglage, ils suivent le chat affiché.

## 📝 Titre et jeu du live

⚙️ › 🔴 Mon live › **Titre et jeu du live** (aussi dans le menu 🛡️ du chat) : change le titre et la catégorie de ton live Twitch depuis
ton téléphone. Tape le début du nom du jeu, choisis-le dans la liste, puis **✅ Changer sur Twitch**.

- **Modèles** : garde tes titres habituels avec **💾 Garder comme modèle**, puis remets-les d'un appui sur ▶.
- **En bouton** : ✏️ › ＋ Ajouter › **📝 Titre et jeu**, ou dans « Plusieurs actions » (titre + jeu + scène d'un seul appui).
- Variables du titre : `{jeu}`, `{date}`, `{jour}` et tes compteurs. Un titre vide n'est pas changé, un jeu vide non plus.
- Il faut le compte Twitch **du streameur** (celui d'un modérateur ne suffit pas). Twitch seulement : YouTube est en lecture seule.

## 💡 Un bouton qui s'allume

Dans l'éditeur d'un bouton, **« S'allume quand… »** :

- **Automatique** : d'après l'action. Pour « Plusieurs actions » qui lance le live à plusieurs endroits : éteint = rien en live,
  **allumé** = tout est en live, **orange** = une partie seulement.
- **Au choix…** : coche ce que tu veux suivre (live, enregistrement, scène, micro coupé, source visible, lampe…), un ou plusieurs.
- **Jamais**. Tes boutons déjà créés gardent leur réglage.

## 🎡 Roues

**Le plus simple** : ⚙️ › 🎉 Événement › Roues › **＋ Nouvelle roue**. Un assistant te guide : modèle, cases (une par ligne), qui la lance, puis
essai, OBS et bouton. « Tout régler dans l'éditeur complet » donne accès à tout.

⚙️ › 🎉 Événement › **Roues** : crée une roue (jeux, défis, gages…), avec le texte, la couleur et les chances de chaque case. Tu peux coller une liste d'un coup.

- **Dans OBS** : **🖼️ Afficher la roue dans OBS** ouvre le studio pour la placer. Elle n'apparaît que pendant qu'elle tourne.
- **La lancer** : ▶ dans ⚙️, un bouton du programme, une réaction au live (sub, bits, points de chaîne…) ou une commande du chat (ex. !roue),
  ouverte à tous, aux abonnés, aux VIP, aux modérateurs ou à toi seul.
- **Options** : retirer la case une fois sortie, durée, son, message dans le chat avec le résultat.

## 🆕 Derniers follows, subs et tops

⚙️ › 🖥️ Écran OBS › **Derniers follows, subs et tops** : un bandeau avec ton dernier follow, ton dernier sub, tes derniers bits, ton **top bits**, subs offerts, raid, membres YouTube et Super Chat.

- Coche les cases, change l'ordre, les titres, les icônes, les couleurs et la police. 4 styles ; côte à côte, l'une sous l'autre, ou une à la fois.
- Les tops comptent pour ce live, ce mois-ci ou depuis le début. Les pseudos sont gardés d'un live à l'autre, et tu peux les corriger à la main.
- Les follows demandent ton compte Twitch connecté. Les dons (sites de dons) ne sont pas lus.

## 🖥️ Retour du live, roue et tirage à côté de tes boutons

Sur ordinateur, ✏️ puis **＋ Fenêtre** : dans la liste, choisis **🖥️ Retour du live**, **🎡 Roue** ou **🎁 Tirage au sort**. Sur téléphone, coche l'onglet dans ⚙️
(Écran OBS › Retour du live, Événement › Roues, Événement › Tirage au sort). Tout s'adapte à la taille de la fenêtre.

- **Retour du live** : l'image de la scène en cours dans OBS, et tes scènes dessous pour en changer. C'est une suite de photos (1, 2 ou 5 par seconde), sans le son, avec un
  léger retard. Rien n'est demandé à OBS quand le retour n'est pas à l'écran. Avec OBS seulement.
- **Roue** : choisis une roue déjà créée, fais-la tourner, le gagnant s'affiche en grand. Touche une case pour la sortir ou la remettre, ajoute-en une sans ouvrir les réglages.
- **Tirage** : le lot, le mot-clé, ouvrir, fermer, tirer un gagnant, voir et retirer des participants.

## 🎧 Songrequest (!sr)

⚙️ › 🎉 Événement › **Songrequest** : pendant un évènement, tes viewers écrivent `!sr` suivi d'un lien YouTube dans ton chat Twitch. La chanson entre dans
une file et passe toute seule dans OBS.

1. **Mettre le lecteur dans OBS** : ajoute une source à part, sur la **piste 6** par défaut. Coche les pistes que tu veux, comme pour les sons.
   Par défaut tes viewers entendent seulement la musique ; coche **Montrer aussi la vidéo** pour afficher la vidéo, le titre et le pseudo.
2. **Ouvrir** : le programme l'annonce dans le chat, puis rappelle la commande toutes les 10 minutes (réglable). **Fermer** arrête le songrequest, la file continue.

- **Fenêtre « Songrequest »** : à ajouter à côté de tes boutons (ou onglet sur le téléphone). Pause, suivante, volume, ordre de la file (glisse ⠿), retirer, coller un lien toi-même.
- **Règles** : 10 minutes maximum, 2 demandes en même temps par personne, qui peut demander, validation par toi, mots et pseudos refusés, points de chaîne… tout se change.
- **Autres commandes** : `!musique` (titre en cours), `!file` (prochaines chansons), `!annuler` (retirer sa demande), `!skip` (voter pour passer) ;
  modérateurs : `!suivant`, `!sr on`, `!sr off`. Chacune se renomme ou se désactive.
- **Boutons** : ouvrir / fermer, pause, suivante, volume, tout arrêter.
- Si OBS est sur un autre PC, il doit pouvoir joindre celui-ci par son nom (même réseau, « Réseau privé » dans Windows) : sinon YouTube refuse la plupart des clips.
- ⚠️ La plupart des musiques ne sont pas libres de droits : garde-les hors de ta rediffusion (piste VOD de Twitch), ou demande des musiques libres. Une pub YouTube peut passer.

## 🎁 Tirage au sort dans le chat

**Le plus simple** : ⚙️ › 🎉 Événement › Tirage au sort › **✨ Préparer un tirage pas à pas** : lot et mot-clé, qui participe, durée et
gagnant, messages, puis essai, OBS et boutons.

⚙️ › 🎉 Événement › **Tirage au sort** : choisis un mot-clé et ce qu'il y a à gagner, puis **Ouvrir**. Les viewers écrivent par exemple `!participer` dans ton
chat **Twitch**. **Fermer**, puis **🏆 Tirer un gagnant**.

- Une participation par personne. Toi, les bots connus et les pseudos exclus ne participent pas. Possible : seulement les abonnés et / ou les VIP.
- **🔁 Il est absent** : en tire un autre. Tu peux aussi demander que le gagnant parle dans le chat dans un délai.
- Le gagnant peut être désigné sur la roue. Le nombre de participants s'affiche en haut du programme (🎁), même sur le téléphone.
- Lire le chat ne demande pas de compte ; écrire les messages demande ton compte Twitch connecté.
- **Twitch, YouTube et TikTok** : coche les chats où on peut participer, avec le même mot-clé. Le programme écrit seulement dans le chat Twitch : annonce
  toi-même le mot et le gagnant sur les autres (OBS les affiche aussi).
- **TikTok est un essai** : TikTok ne propose pas d'accès officiel à son chat. Pendant un tirage, ton PC ouvre la page de ton live avec le navigateur de
  Windows, sans fenêtre, sans son et sans compte (environ 500 Mo de mémoire), puis le referme. TikTok peut bloquer cette lecture, et ton antivirus aussi :
  dans ce cas elle s'arrête, le programme te le dit, et tout le reste continue.

## 🌍 Langue (français, anglais)

⚙️ › 🛠️ Système › **Langue** : choisis la langue du programme. Dans « Plus d'options », tu peux en choisir une autre pour ce que voient tes viewers
(affichages OBS et messages du chat). Tes propres textes (boutons, messages, scènes) ne sont jamais traduits ; seuls les messages et mots-clés proposés
par le programme, que tu n'as pas modifiés, changent de langue. À la première installation, le programme suit la langue de Windows.

## ⭐ Tes réglages favoris

Dans ⚙️, touche l'étoile ☆ d'une section : elle apparaît juste sous les catégories. Ouvre une catégorie et tes favoris laissent la place ; touche-la une
deuxième fois et ils reviennent.

## 💬 Personnaliser les messages du chat

Sous chaque message, ouvre **＋ Variables et exemples** : touche une variable (`{pseudo}`, `{n}`, `{temps}`…) pour l'ajouter là où est ton curseur, ou choisis un message tout prêt.
Tu as tout effacé ? Reprends simplement un exemple.

## 🧪 Mode test

⚙️ › 🔴 Mon live › **Mode test** : essaie tout sans être en live. De faux viewers écrivent, s'abonnent, participent au tirage… et tes fonctions réagissent pour de vrai.

- **▶ Simuler un live** : messages et événements au hasard (rythme, nombre de viewers et durée au choix). Ou déclenche un événement précis, ou écris comme un viewer.
- Chaque fonction a aussi son bouton **🧪 Tester** dans sa section. **👁️ Voir l'écran OBS** montre le résultat sans ouvrir OBS.
- Rien ne part sur Twitch et le live ne démarre pas. À la fin, compteurs, objectifs, tirage, roues, minuteurs, générique et fidélité reviennent comme avant.
- Tes scènes, lampes et sons réagissent vraiment. Le mode test est bloqué pendant un vrai live.

## 🎬 Générique de fin

⚙️ › 🖥️ Écran OBS › **Générique de fin** : à la fin du live, un texte défile dans OBS et remercie raids, subs, bits, follows, modérateurs, présents dans le chat…

- Active **Retenir les pseudos pendant mes lives**, puis **🖼️ Afficher dans OBS**. Le programme doit rester lancé pendant le live.
- Rubriques à cocher, renommer et ranger ; textes de début et de fin libres.
- Il démarre avec un bouton, ou tout seul quand ta scène de fin s'affiche. Durée fixe possible, pour finir avant la coupure du live.
- « Présents » = ceux qui ont écrit dans le chat. Les pseudos restent sur ton PC et sont effacés au live suivant.

## 🏅 Fidélité des viewers

⚙️ › 💬 Chat › **Fidélité des viewers** : compte à combien de tes lives chaque viewer Twitch est venu. Dans le chat, **!fidelite** lui répond.

- Une venue = au moins un message pendant le live, comptée une seule fois. Une coupure de moins de 30 minutes reste le même live ; un essai de moins de 2 minutes ne compte pas.
- Commande, réponses, pauses et seuil des habitués sont réglables. `!fidelite @pseudo` donne le chiffre de quelqu'un d'autre (désactivable).
- Le comptage commence quand tu l'actives : les anciens lives ne peuvent pas être retrouvés, mais tu peux corriger un viewer avec ✏️.
- Un changement de pseudo ne remet pas à zéro. Toi, les bots connus et les pseudos de ta liste ne sont pas comptés.
- Les habitués ont leur rubrique dans le générique de fin. Les chiffres restent sur ton PC et dans tes sauvegardes ; tu peux effacer une personne ou tout.

## 📣 Bandeau de tes réseaux sociaux

⚙️ › 🖥️ Écran OBS › **Bandeau des réseaux** : ajoute tes réseaux (pseudo ou lien, couleur, emoji ou ta propre image), puis **🖼️ Afficher dans OBS**.

- Tu règles tous les temps à la seconde : entre deux passages, avant le premier, durée de chaque réseau (commune ou différente pour chacun), pause entre deux réseaux.
- Il passe tout seul, puis disparaît : tous tes réseaux à la suite, ou un seul à tour de rôle.
- Il peut ne passer que pendant tes lives, et il attend la fin d'une alerte.
- Boutons : afficher maintenant, pause / reprendre. Il peut aussi écrire un message dans le chat.
- L'endroit, la taille et les scènes où il s'affiche se règlent dans le studio.

## 🔢 Compteurs (morts, victoires…)

**Le plus simple** : ⚙️ › 🔴 Mon live › Compteurs › **＋ Nouveau compteur**. Un assistant demande ce que tu veux compter, à quoi il ressemble
(avec l'aperçu en direct) et si le chat peut s'en servir, puis propose l'essai, OBS et les boutons +1, −1 et remise à 0.

Tous les réglages (police, pause entre deux réponses…) : le bouton ✏️ du compteur, ou « Tout régler dans l'éditeur complet » dans l'assistant.

- **Boutons** : +1, −1, valeur précise ou remise à zéro. La valeur s'affiche en haut à droite du bouton.
- **Chat** : `!mort` donne la valeur à tout le monde ; `!mort +1`, `-1`, `=5` ou `reset` la change (modérateurs et toi par défaut).
- **Dans tes messages** : écris `{compteur:Morts}` dans une commande, une réaction, un message automatique ou une alerte.
- **Remise à zéro** à chaque nouveau live, si tu le veux. Un live relancé moins de 30 minutes après une coupure compte comme le même.

## ⏳ Comptes à rebours et subathon

**Le plus simple** : ⚙️ › 🎉 Événement › Comptes à rebours et subathon › **＋ Nouveau minuteur** ou **🔥 Préparer un subathon**. Un assistant
demande la durée, ce qui ajoute du temps (subathon) et ce qui se passe à la fin, puis propose l'essai, OBS et les boutons.

Tous les réglages : ⚙️ › 🎉 Événement › **Comptes à rebours et subathon**. Pars d'un exemple (début du live, live à 21 h, pause, subathon), puis **🖼️ Afficher dans OBS** et **▶ Lancer**.

- **Alarmes et fin** : un message dans le chat et / ou une action (son, scène, alerte, lampes…) à un moment choisi. Le live n'est jamais coupé sans que tu l'aies choisi.
- **Subathon** : choisis combien de minutes ajoute chaque sub (niveau 1, 2, 3, Prime), réabonnement, sub offert, tranche de bits, follow, raid, récompense de points
  de chaîne, Super Chat ou membre YouTube. 0 = ne compte pas. Un lot de subs offerts n'est compté qu'une fois.
- **Limites (facultatif)** : maximum par événement, durée totale maximale, temps gagné pendant la pause, et la commande `!subathon` qui répond le temps restant.
- **Rien n'est perdu** si OBS, le programme ou le PC s'arrête. Par défaut, le temps d'arrêt n'est pas décompté. Les subs reçus pendant que le programme
  est fermé ne sont pas comptés : ajoute-les avec +1 min / +5 min.
- **Boutons** : lancer / pause, ajouter ou retirer du temps, arrêter.

## 🎯 Objectifs à l'écran (barre dans OBS)

Une barre « 12 / 20 subs » qui se remplit toute seule pendant le live.
1. ⚙️ › **🎯 Objectifs à l'écran** › **＋ Nouvel objectif** : titre, ce qui compte (subs, bits, follows, Super Chat YouTube
   ou un compteur à toi), objectif, couleur, style (barre épaisse, fine, néon).
2. **🎬 Ajouter dans OBS** : la source « Objectif : … (Stream Deck) » arrive dans la scène affichée, place-la où tu veux.
   (Streamlabs : source Navigateur 900 × 170 avec **📋 Copier l'adresse**.)
3. Corrige à la main avec **＋1** ou ✏️, ou fais des boutons : **🎯 Objectif : ajouter / mettre une valeur / remettre à zéro**.
Décocher un objectif le cache dans OBS sans le supprimer. Les follows demandent ton compte Twitch connecté.

## 📊 Sondages, 🔮 prédictions et 🎬 clips Twitch

Avec ton compte Twitch connecté (compte **du streameur**, chaîne Affiliée ou Partenaire pour les sondages et prédictions) :
- Menu 🛡️ du chat › **📊 Sondage…** / **🔮 Prédiction…** : lancer, suivre les votes en direct, terminer, fermer les votes,
  choisir la réponse gagnante ou annuler (les points sont rendus).
- **🎬 Créer un clip** (menu du chat ou bouton) : clip des 30 dernières secondes du live ; le bouton peut aussi en
  envoyer le lien dans le chat.
- Boutons : action **Twitch › Créer un clip / Lancer un sondage / Lancer une prédiction** (question et réponses enregistrées).

## 🤖 Commandes du chat (!discord, !reseaux…)

⚙️ › 💬 Chat › **Commandes du chat** › **＋ Nouvelle commande** : quand quelqu'un écrit la commande dans ton chat Twitch,
le programme répond tout seul avec ton compte Twitch connecté (le PC lit le chat, même page fermée).
- Idées toutes prêtes : !discord, !reseaux, !planning, !so, !lurk. Autres noms possibles (ex. !disco).
- Réponse : `{pseudo}` = qui a écrit la commande, `{cible}` = le mot qui suit (« !so unami » → unami),
  `{jeu}` = la catégorie Twitch de {cible} (jeu de son live en cours ou de son dernier live).
- **Qui peut l'utiliser** : tout le monde, abonnés, VIP ou modérateurs. **Pause anti-spam** : aucune à 15 min.

## 💬 Chat à l'écran (OBS)

⚙️ › 🖥️ Écran OBS › **Chat à l'écran** : ton chat sur le stream, sur fond transparent. Coche **Twitch, YouTube, TikTok** (essai), un ou plusieurs
(petit carré violet, rouge ou bleu clair devant chaque message), la taille du texte, le nombre de messages, s'ils disparaissent,
le fond (bulle sombre ou texte avec ombre), la couleur des pseudos, les badges, et les pseudos à cacher (bots).
Les commandes (!…) sont cachées si tu veux. **🎬 Ajouter dans OBS** la met dans la scène affichée (500 × 700) ;
les changements de réglages s'appliquent tout seuls dans OBS.

## 📈 Évolution et résumé des lives

⚙️ › 🔴 Mon live › **Évolution et résumé des lives** : coche « Garder les chiffres de chaque live ». Le PC note tout seul la durée, le pic
de viewers, les follows, les subs, les subs offerts, les bits, les raids, le Super Chat et le nombre de personnes qui ont parlé.

- **📈 Évolution** : une courbe par chiffre, sur les 10, 20, 50 derniers lives ou tous. Touche la courbe pour lire un live.
- **⚖️ Comparer** : un live avec le précédent, avec n'importe quel autre ou avec la moyenne.
- **📋 Tous les lives** : la liste complète (300 au plus), où tu peux en effacer un.
- **« inconnu »** = Twitch ou YouTube ne répondait pas, ce n'est donc pas zéro. **« ≥ »** = compté pendant une partie du live seulement
  (programme lancé en cours de live, par exemple). Pour les follows, il faut connecter ton compte Twitch.
- Un live relancé moins de 30 minutes après est compté comme le même. Un essai de moins de 2 minutes est ignoré.

**Résumé sur Discord (facultatif)** : colle l'adresse d'un webhook de ton serveur (Paramètres du salon › Intégrations › Webhooks) ;
le résumé y est posté à la fin de chaque live, avec l'écart par rapport au live précédent si tu coches la case. **🧪 Envoyer un test**
pour vérifier. Les chiffres restent sur ton PC et dans tes sauvegardes.

## 🎞️ Alertes à l'écran (GIF dans OBS)

Un GIF, un texte (« **Pseudo** vient de s'abonner ! ») et une animation (confettis, cœurs, étoiles, diamants, fusées, feu,
pluie de pièces) s'affichent sur ton stream, avec un son si tu veux. **Pas de fond vert** : c'est une source navigateur
transparente, comme les alertes de StreamElements ou Streamlabs.

1. ⚙️ › **🎞️ Alertes à l'écran** › **➕ Ajouter dans OBS** : la source « Alertes (Stream Deck) » est mise en haut de chaque scène.
   (Streamlabs ou autre logiciel : ajoute une source « Navigateur » 1920 × 1080 avec l'adresse donnée, et ne la montre pas en live.)
2. **🎉 Tester une alerte** : elle apparaît dans OBS et dans l'aperçu.
3. Ajoute tes GIF, images ou petites vidéos (GIF, PNG, WEBP, JPG, MP4, WEBM, 20 Mo maximum), ou colle un lien Giphy / Tenor.
4. Utilise-les :
   - **Réactions au live** : coche « 🎞️ Alerte à l'écran » dans l'assistant (un texte et une animation adaptés à chaque palier).
   - **Boutons** : action **🎞️ Afficher une alerte** (ex. un GIF « GG » ou « Pause »).
   - **🔁 Rejouer la dernière alerte** (action de bouton, ou bouton dans ⚙️ › Alertes à l'écran) : remontre la dernière
     alerte avec le même pseudo et le même son, si OBS l'a ratée. Les alertes sont oubliées quand le programme redémarre.

Réglages de chaque alerte : GIF, animation, texte (`{pseudo}` en couleur, `{n}`, `{mois}`, `{message}`), durée, taille, position, entrée
(zoom, glisse, rebond, fondu), couleurs, son. Le son est joué **par OBS** : règle son volume et ses pistes dans le mixeur d'OBS.
Plusieurs alertes d'affilée passent l'une après l'autre. L'adresse de la page ne donne accès qu'aux alertes ; « 🔑 Nouvelle
adresse » la change si elle a été vue par erreur.

## 📅 Messages automatiques dans le chat

Des messages écrits tout seuls dans ton chat Twitch : tes réseaux, un rappel de follow, ou un **partenariat sur une soirée
précise** (code promo toutes les 20 minutes de 20 h à 23 h).

1. Connecte ton compte Twitch (⚙️ › Compte Twitch).
2. ⚙️ › **📅 Messages automatiques** › **＋ Ajouter**, pars d'un exemple (partenariat, réseaux, follow, Discord, chaque semaine).
3. Écris un ou plusieurs messages (un par ligne, envoyés **à tour de rôle**, 10 maximum).
4. **Quand** : 🔴 pendant tes lives · 📅 à une date précise (début, fin facultative) · 🔁 chaque semaine (jours + heures).
   Pour une date ou chaque semaine, coche « seulement si je suis en live » si tu veux.
5. **Fréquence** (toutes les X minutes, ou une seule fois) et **délai** avant le premier message.

Une phrase résume ce qui va se passer. C'est le PC qui envoie : la page peut être fermée, mais le programme doit tourner.
La liste montre le prochain envoi, et **📤 Envoyer** envoie le message suivant tout de suite. Au moins 2 minutes entre deux
messages, et jamais de commande du chat (/…).

## 💡 Lampes LSC / Smart Life (alpha expérimental)

> 🧪 **Alpha expérimental** : testé sur une seule lampe. Ça peut ne pas marcher avec la tienne, ou changer dans une prochaine version.

Lampes **Wi-Fi** LSC Smart Connect (Action) et autres lampes de l'appli Smart Life (système Tuya, protocole 3.5). Le programme
leur parle directement sur le Wi-Fi de la maison ; Internet ne sert qu'à récupérer leur clé, une seule fois.

**Pour utilisateurs avancés** : il faut créer un compte développeur gratuit sur un site en anglais (environ 15 minutes).

1. Sur le PC : **⚙️ → Lampes LSC / Smart Life → 🔎 Ma lampe est-elle compatible ?** (sans compte, même si elle est encore dans l'appli LSC).
2. Si oui, suis le guide (bouton **🖼️ Ouvrir le guide en images**) : lampe dans l'appli **Smart Life**, puis compte sur iot.tuya.com.
3. Colle l'**Access ID** et l'**Access Secret**, puis **🔍 Trouver mes lampes**. Coche « Mémoriser » (par défaut) : ils sont gardés sur ce PC, chiffrés par Windows, et la prochaine lampe s'ajoute sans les retrouver (champs laissés vides). « Les oublier » dans ⚙️ les efface.
4. Crée tes boutons avec **✏️ → ＋ Ajouter** : allumer / éteindre, couleur, blanc, luminosité, clignoter, curseur de lampe
   (luminosité, et cercle chromatique avec la petite roue colorée).

- **Lampadaire en deux parties** (LSC Floor Lamp) : la **tige** et la **base** sont proposées à part, en plus de la lampe entière.
  Le cercle chromatique d'un curseur de la lampe entière permet aussi de choisir **Tout / Tige / Base**.
- Si tu réassocies une lampe, sa clé change : refais l'étape 3 (**＋ Nouvelle lampe / nouvelle clé**). Tes boutons restent valables.
- L'essai gratuit « IoT Core » de Tuya expire : les lampes déjà ajoutées continuent de marcher. Prolonge-le seulement pour en ajouter.
- Pas encore gérés : les lampes plus anciennes (protocoles 3.1 à 3.4), les modèles Zigbee, les scènes de Smart Life et l'arc-en-ciel.
- Dans config.json, la cible s'écrit `lsc:…` (ou `lsc:all` pour toutes, `lsc:…-tige` / `lsc:…-base` pour un lampadaire), avec le même type d'action `hue`.
- Les clés restent dans `data/tuya.json`, jamais envoyées au téléphone.

## ⌨️ Raccourcis d'OBS et de ses plugins

Dans l'éditeur d'un bouton (✏️), action **« Raccourci d'OBS ou d'un plugin »** : la liste vient de ton OBS (OBS connecté),
plugins compris. Ça marche même si OBS est sur un autre PC, et même si aucune touche n'est réglée dans OBS.

- Raccourcis liés à une source (couper le son, afficher un élément…) : indique la source concernée.
- Un plugin qui ne déclare pas ses raccourcis dans OBS (Paramètres › Raccourcis clavier) n'apparaît pas dans la liste.

## 📡 Plugins Aitum (Multistream, Vertical)

**Aitum Stream Suite** (le nouveau plugin qui remplace Multistream) est aussi reconnu pour démarrer / arrêter tes plateformes : le programme essaie d'abord Stream Suite, puis l'ancien Multistream.

Certains plugins ont leurs propres boutons dans OBS, et le bouton « Démarrer le streaming » ne les lance pas.
Le programme sait piloter ces deux plugins (éditeur d'un bouton › groupe **Plugins OBS : Aitum**) :

- **Aitum Multistream** : démarrer, arrêter, ou démarrer / arrêter une plateforme (Twitch, YouTube, TikTok…) ou
  **toutes les plateformes du plugin** d'un coup. La liste vient du plugin. Le bouton s'allume quand la plateforme est en live.
  Le live principal d'OBS reste sur « Live : démarrer / arrêter » : pour tout lancer d'un appui, combine les deux (🧩).
- **Aitum Vertical** : live vertical, enregistrement vertical, clip vertical (backtrack), scène verticale.
- **Aitum Stream Suite** (remplaçant des deux) : les boutons « Vertical » marchent aussi (scène verticale, enregistrement,
  backtrack). Le live vertical se lance avec un bouton Multistream (choisis la plateforme verticale).

Les autres plugins se pilotent par leurs raccourcis (ci-dessus) quand ils en déclarent. obs-websocket ne permet pas de
découvrir tout seul les commandes des plugins : chaque plugin est ajouté à la main. Dis-moi lesquels tu utilises.

## 🎓 Visite guidée

Au premier lancement, après l'assistant de configuration, une visite guidée montre chaque partie de l'écran (boutons,
sections, chat, voyant OBS, ✏️, 📱, plein écran) puis les menus des réglages (recherche et rubriques).
Elle se relance depuis ⚙️ › **❓ Aide** (aussi proposée dans la fenêtre d'accueil d'un nouvel appareil).
Flèches ← → du clavier pour avancer, Échap pour quitter.

## ✨ Nouveautés et mises à jour

**Version installée** : Python est fourni avec le programme. S'il lui faut un jour une mise à jour de sécurité, le programme te le propose dans
⚙️ › Mise à jour : il ouvre le nouvel installateur, et tes réglages sont gardés.

À l'ouverture, une fenêtre montre ta version, ses nouveautés et s'il existe une mise à jour (une fois par session du
navigateur). Coche « Ne plus afficher avant la prochaine version » pour la cacher. Elle se rouvre depuis
⚙️ › Mise à jour du programme › ✨ Nouveautés.

## 📨 Signaler un bug ou proposer une idée

⚙️ › ❓ Aide › **Signaler un bug / une idée** : ouvre le Discord du programme. Pour un bug, recopie la ligne affichée (version et type
d'appareil). Les autres membres voient ton message : n'y mets jamais ton mot de passe OBS, ton code d'activation ni ton code d'accès.

## 🩺 Ton téléphone n'arrive pas à se connecter ?

Sur le PC : **📱 → 🩺 Ça ne marche pas ? Trouver pourquoi** (aussi dans ⚙️ › ❓ Aide). Le programme vérifie l'adresse du PC, le type de réseau
(public ou privé), le pare-feu et les VPN, puis te dit **la cause la plus probable et quoi faire**. Il ne change rien dans Windows à ta place.
Laisse la fenêtre ouverte et essaie avec ton téléphone : elle te dit en direct s'il arrive jusqu'au PC. « Copier le rapport » prépare un texte
pour demander de l'aide, sans ton code d'accès ni tes mots de passe.

## 3. Sécurité

- Le téléphone ne peut déclencher **que les boutons de config.json**. Il ne peut pas envoyer de commande arbitraire au PC.
- Un code d'accès est généré au premier lancement (champ `token` de `data/config.json`). Efface-le pour en générer un nouveau.
- Un appareil qui essaie 20 codes d'accès différents est refusé pendant 5 minutes (le PC lui-même n'est jamais bloqué).
- Le programme ne répond qu'à ses propres adresses : `localhost`, une adresse IP, le nom du PC ou un nom de réseau privé (`.local`, `.lan`, `.ts.net`…).
  Un site piégé ne peut donc pas lui parler à ta place. Tu passes par ton propre nom de domaine ? Ajoute-le dans `data/config.json` :
  `"adresses": ["deck.mon-domaine.fr"]`.
- N'ouvre **pas** le port 8765 sur ta box : le système est fait pour ton réseau local uniquement.

## Problèmes fréquents

| Problème | Solution |
|---|---|
| Le téléphone n'arrive pas à se connecter | Sur le PC : **📱 → 🩺 Ça ne marche pas ?** trouve la cause. Sinon, vérifie que le PC et le téléphone sont sur le même Wi-Fi, puis autorise Python dans le pare-feu Windows (réseau privé) |
| Le voyant Streamlabs/OBS est rouge | Touche le voyant pour voir l'erreur : logiciel fermé, télécommande désactivée, ou token/mot de passe faux |
| Les lampes Hue ne répondent pas | ⚙️ › Lampes Philips Hue affiche l'erreur. Vérifie que le pont est allumé et sur la même box ; au besoin, « Oublier ce pont » puis associe-le à nouveau |
| « scène introuvable » | Corrige le nom dans config.json : le message liste les noms disponibles |
| Je ne vois pas l'icône en bas à droite | Clique sur la flèche **^** près de l'horloge (Windows 11 range les nouvelles icônes là) |
| L'antivirus (Avast, AVG…) a supprimé `Lancer.bat` | Restaure-le depuis la quarantaine et ajoute-le aux exceptions. Ou installe Python (guide `app/aide/installer-python.html`) puis lance une fois `app\outils\Lancer-avec-console.bat` et crée le raccourci depuis l'icône (clic droit › Créer le raccourci sur le Bureau) |
| Windows ou un antivirus bloque l'installateur | N'éteins jamais ton antivirus. Vérifie que le fichier vient du bon lien, puis suis le guide en images : ⚙️ › ❓ Aide › **🛡️ Windows ou l'antivirus bloque** (`app/web/windows-bloque.html`, il s'ouvre aussi par double-clic) |
| « Python n'a pas le module SSL » / « unknown url type: https » | Le programme corrige ça tout seul pour Anaconda. Sinon, installe Python depuis python.org |
| Le serveur ne démarre pas | Lance `app/outils/Lancer-avec-console.bat` pour voir l'erreur, ou ouvre `data/journal.log` |
| Un bouton de lancement ne fait rien | Vérifie le chemin du .exe (clic droit sur le raccourci → *Ouvrir l'emplacement du fichier*) |
