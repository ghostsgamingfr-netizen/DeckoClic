# 🎛️ Télécommande de live

Transforme ton téléphone en télécommande de live : une page web servie par ton PC sur ton Wi-Fi, avec de gros boutons pour piloter
**ton logiciel de stream**. Rien à installer sur le téléphone.

- Live, enregistrement, scènes, clips, micro et curseurs de volume, sources à afficher ou masquer
- Santé du live (débit, images perdues, encodage) avec alerte si ça lague
- Minuteurs (ex. couper le live 2 min après la scène de fin)
- Chat Twitch (avec les émotes), écriture et modération
- Lampes connectées (lampes Wi-Fi en alpha expérimental), raccourcis clavier, lancement de logiciels
- Nécessite un code d'activation (à demander sur notre serveur Discord)
- Raccourcis de ton logiciel de stream et de ses plugins (même s'il est sur un autre PC)
- Chat YouTube à part, en plus du chat Twitch (live sur les deux), avec réactions aux Super Chats et nouveaux membres
- Réactions au live : un sub, des bits ou un raid lancent une séquence de couleurs, un son, une scène…
- Boutons à plusieurs actions, soundboard en bêta (tes MP3 / WAV, décalage au lancement, piste audio à part), alertes pendant le live
- Chat et boutons sur le même écran du téléphone
- Sauvegarde et restauration des réglages
- Boutons, thèmes et disposition modifiables depuis la page
- Nombre de viewers séparé : Twitch, YouTube, TikTok (essai)
- Chat TikTok Live à part (essai, lecture seule), tirage au sort sur Twitch, YouTube et TikTok
- En français et en anglais
- Pour Windows

## Installer

1. Télécharge le fichier `…-Installation-….exe` de la **[dernière version](../../releases/latest)** (Windows 10 ou 11). Sur un Windows plus ancien : le `.zip`,
   à décompresser, puis `Lancer.bat`.
2. Double-clique dessus et suis les étapes. Il n'y a rien d'autre à installer.
3. Suis l'assistant, puis scanne le QR code avec ton téléphone.

### Windows affiche un avertissement ?

L'installateur n'est pas signé (c'est payant), donc Windows peut afficher « Windows a protégé votre ordinateur ». Vérifie que le fichier vient bien de cette page,
puis clique sur *Informations complémentaires* › *Exécuter quand même*. N'éteins jamais ton antivirus.

Pour vérifier ton fichier : `Get-FileHash "$HOME\Downloads\*Installation*.exe" | Format-List` dans PowerShell, à comparer avec le `sha256` affiché à côté du fichier.

## Mettre à jour

**⚙️ → Mise à jour du programme → Mettre à jour**, depuis le PC. Tous tes réglages sont conservés.

Mode d'emploi complet : [LISEZMOI.md](LISEZMOI.md)
