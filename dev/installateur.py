"""Fabrique l'installateur Windows : dist/<FICHIER>-Installation-V<numéro>.exe

Contenu : Python « embarqué » officiel de python.org (signé par la Python Software Foundation) + app/ + LISEZMOI.md,
empaquetés par Inno Setup 6 (gratuit, https://jrsoftware.org). Installation SANS droits administrateur dans
%LOCALAPPDATA%\\Programs, raccourcis, désinstallation propre ; data/ (réglages) est gardé à la désinstallation.
Les réglages d'une version zip sont repris par app/reprise.py au premier lancement (/REPRISE="dossier" donné par le programme,
sinon il cherche et demande). Un programme installé plus récent (mis à jour par zip) n'est jamais remplacé par un plus ancien :
dans ce cas, seul Python est remplacé.

Pourquoi pas PyInstaller / Nuitka : leurs .exe font partie des plus souvent bloqués à tort par les antivirus.
Ici, tout ce qui s'exécute est signé (python.exe / pythonw.exe de la PSF) ou est un installateur Inno Setup classique.

Utilisation :  python dev/installateur.py [--beta] [--compression lzma2|zip|none] [--python]
  --python : passe d'abord à la dernière correction de Python (3.15.3 → 3.15.4) : app/python.txt et l'empreinte. Un vrai changement
             de version (3.15 → 3.16) se fait à la main, après les tests.
  --beta : nom et dossier séparés (« … (bêta) »), pour tester sans toucher à une installation existante.
  --compression : zip (défaut), lzma2 (le plus petit) ou none (sans). Sert à comparer les avis des antivirus : certains se méfient
                  d'un fichier très compressé. Le nom du fichier le dit (« -zip », « -none »).
Il faut Inno Setup 6 (winget install --id JRSoftware.InnoSetup --exact --source winget).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app", "outils"))
sys.path.insert(0, os.path.join(ROOT, "app"))
import marque  # noqa: E402
import paquet  # noqa: E402  (liste des fichiers + recherche des infos personnelles)

NOM, FICHIER = marque.NOM, marque.FICHIER   # changés par dev/renommer.py (AppId : ne jamais changer ; le fichier doit contenir « Installation » : maj.py)
with open(os.path.join(ROOT, "app", "python.txt"), encoding="utf-8") as _f:
    PY_VERSION = _f.read().strip()  # Python embarqué livré dans l'installateur. Les programmes installés avec un plus ancien proposent l'installateur (maj.python_old)
PY_SHA256 = "7a81e95e5d28752c0a22b3eb6511738ce22749c78d58785bcd41678477b1be50"  # empreinte du zip officiel (« --python » met les deux à jour)
PY_URL = f"https://www.python.org/ftp/python/{PY_VERSION}/python-{PY_VERSION}-embed-amd64.zip"
COMPRESSION = "zip"  # réglage de l'installateur publié : 2 alertes VirusTotal sur 70, contre 3 avec lzma2 (28/12/2026)
DIST = os.path.join(ROOT, "dist")
CACHE = os.path.join(DIST, "cache")
STAGE = os.path.join(DIST, "installateur")
ISCC = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Inno Setup 6", "ISCC.exe"),
        os.path.join(os.environ.get("ProgramFiles", ""), "Inno Setup 6", "ISCC.exe")]


def python_latest():
    """Dernière correction publiée de la même version de Python : (« 3.15.4 », empreinte) ; None si on l'a déjà. Source : python.org."""
    ours = tuple(map(int, PY_VERSION.split(".")))
    base = "https://www.python.org/ftp/python/"
    with urllib.request.urlopen(base, timeout=20) as r:
        found = {tuple(map(int, v.split("."))) for v in re.findall(r'href="(\d+\.\d+\.\d+)/"', r.read().decode("utf-8", "replace"))}
    for v in sorted((v for v in found if v[:2] == ours[:2] and v > ours), reverse=True):
        num = ".".join(map(str, v))
        try:  # le dossier existe parfois avant la version finale : il faut le zip et sa fiche officielle
            with urllib.request.urlopen(f"{base}{num}/python-{num}-embed-amd64.zip.spdx.json", timeout=20) as r:
                d = json.load(r)
        except urllib.error.HTTPError:
            continue
        sha = next((c["checksumValue"] for p in d["packages"] if p["name"] == "CPython" and p.get("versionInfo") == num
                    for c in p["checksums"] if c["algorithm"] == "SHA256"), "")
        if re.match(r"^[0-9a-f]{64}$", sha):
            return num, sha
    return None


def python_update():
    """--python : écrit la nouvelle version dans app/python.txt et l'empreinte dans ce fichier."""
    global PY_VERSION, PY_SHA256, PY_URL
    new = python_latest()
    if not new:
        return print(f"Python {PY_VERSION} est déjà la dernière correction.")
    old, old_sha = PY_VERSION, PY_SHA256
    PY_VERSION, PY_SHA256 = new
    PY_URL = PY_URL.replace(old, PY_VERSION)
    python_zip()  # téléchargé et vérifié AVANT d'écrire quoi que ce soit
    me = os.path.abspath(__file__)
    with open(me, encoding="utf-8", newline="") as f:
        src = f.read()
    with open(me, "w", encoding="utf-8", newline="") as f:
        f.write(src.replace(old_sha, PY_SHA256))
    with open(os.path.join(ROOT, "app", "python.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(PY_VERSION + "\n")
    print(f"Python {old} → {PY_VERSION}")


def python_zip():
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, os.path.basename(PY_URL))
    if not os.path.isfile(path):
        print(f"Téléchargement de Python {PY_VERSION} embarqué (python.org)…")
        with urllib.request.urlopen(PY_URL, timeout=120) as r, open(path + ".tmp", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(path + ".tmp", path)
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    if digest != PY_SHA256:
        os.remove(path)
        sys.exit(f"Empreinte inattendue pour {os.path.basename(path)} : fichier supprimé, rien n'est fabriqué.")
    return path


def stage(beta=False):
    """Prépare dist/installateur/ : python/, app/, LISEZMOI.md (sans data/, sans __pycache__)."""
    bad = paquet.secrets_to_check()
    shutil.rmtree(STAGE, ignore_errors=True)
    with zipfile.ZipFile(python_zip()) as z:
        z.extractall(os.path.join(STAGE, "python"))
    problems = []
    for full, rel in paquet.files():
        if rel == "Lancer.bat":         # inutile : Python est fourni
            continue
        with open(full, "rb") as f:
            content = f.read()
        problems += [f"{rel} contient une info personnelle (« {s[:2]}… »)" for s in bad if s.encode("utf-8") in content]
        dst = os.path.join(STAGE, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(content)
    if problems:
        sys.exit("Installateur NON fabriqué :\n  - " + "\n  - ".join(problems))
    # Vérification : le programme démarre « à blanc » avec le Python embarqué
    r = subprocess.run([os.path.join(STAGE, "python", "python.exe"), os.path.join(STAGE, "app", "server.py"), "--verifier"],
                       cwd=STAGE, capture_output=True, text=True, timeout=60)
    if r.returncode:
        sys.exit("Le programme ne démarre pas avec le Python embarqué :\n" + (r.stdout + r.stderr)[-2000:])
    shutil.rmtree(os.path.join(STAGE, "data"), ignore_errors=True)   # créé par --verifier
    if beta:  # reprise.TRIAL : l'essai ne change ni les raccourcis, ni le démarrage automatique, ni l'ancien dossier
        with open(os.path.join(STAGE, "essai.txt"), "w", encoding="utf-8") as f:
            f.write("Version d'essai : désinstalle-la pour revenir à ton installation habituelle.\n")
    for base, dirs, _ in os.walk(STAGE):
        for d in dirs:
            if d == "__pycache__":
                shutil.rmtree(os.path.join(base, d), ignore_errors=True)


def compression():
    c = sys.argv[sys.argv.index("--compression") + 1] if "--compression" in sys.argv[:-1] else COMPRESSION
    if c not in ("lzma2", "zip", "none"):
        sys.exit("--compression : lzma2, zip ou none")
    return c


def iss(beta):
    num = paquet.number() or "0"
    with open(os.path.join(ROOT, "app", "version.txt"), encoding="utf-8") as f:
        tech = f.read().strip()
    comp = compression()
    name = NOM + (" (bêta)" if beta else "")
    folder = FICHIER + ("-beta" if beta else "")
    out = f"{FICHIER}-Installation-V{num}" + ("-beta" if beta else "") + (f"-{comp}" if comp != COMPRESSION else "")
    app_id = "{{8F3C6B2A-5D41-4E7A-9B0C-2E6D1F4A7C93}" if beta else "{{4B9E2C71-0A6F-4D38-8E15-7C2B9F3D6A40}"
    return f'''; Fichier généré par dev/installateur.py, ne pas modifier à la main
[Setup]
AppId={app_id}
AppName={name}
AppVersion={num}
AppVerName={name} V{num}
VersionInfoVersion={num}.0.0
VersionInfoDescription=Installation de {name}
VersionInfoProductName={name}
VersionInfoTextVersion=V{num} ({tech})
AppPublisher={NOM}
DefaultDirName={{localappdata}}\\Programs\\{folder}
DefaultGroupName={name}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={DIST}
OutputBaseFilename={out}
SetupIconFile={os.path.join(ROOT, "app", "icone.ico")}
UninstallDisplayIcon={{app}}\\app\\icone.ico
UninstallDisplayName={name}
Compression={comp}
SolidCompression={'yes' if comp == 'lzma2' else 'no'}
WizardStyle=modern
CloseApplications=no
RestartApplications=no
SetupLogging=yes
ShowLanguageDialog=auto

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "it"; MessagesFile: "compiler:Languages\\Italian.isl"
Name: "es"; MessagesFile: "compiler:Languages\\Spanish.isl"

[CustomMessages]
fr.Bureau=Créer un raccourci sur le Bureau
en.Bureau=Create a shortcut on the Desktop
it.Bureau=Crea un collegamento sul desktop
es.Bureau=Crear un acceso directo en el escritorio
fr.Raccourcis=Raccourcis :
en.Raccourcis=Shortcuts:
it.Raccourcis=Collegamenti:
es.Raccourcis=Accesos directos:
fr.Bulle=Lance la télécommande de live (icône en bas à droite)
en.Bulle=Starts the stream remote (icon at the bottom right)
it.Bulle=Avvia il telecomando per live (icona in basso a destra)
es.Bulle=Abre el mando de directos (icono abajo a la derecha)
fr.Lancer=Lancer {name} maintenant
en.Lancer=Start {name} now
it.Lancer=Avvia {name} adesso
es.Lancer=Abrir {name} ahora
fr.EnLive=Tu es en live ou en enregistrement. Termine-le, puis recommence.
en.EnLive=You are streaming or recording. Finish it, then try again.
it.EnLive=Sei in live o stai registrando. Prima termina, poi ricomincia.
es.EnLive=Estás en directo o grabando. Termínalo primero y vuelve a empezar.
fr.Ouvert=Le programme est ouvert et ne se ferme pas. Ferme-le (clic droit sur son icône, « Quitter »), puis recommence.
en.Ouvert=The program is open and won't close. Close it (right-click its icon, “Exit”), then try again.
it.Ouvert=Il programma è aperto e non si chiude. Chiudilo (clic destro sulla sua icona, «Esci»), poi ricomincia.
es.Ouvert=El programa está abierto y no se cierra. Ciérralo (clic derecho en su icono, «Salir») y vuelve a empezar.

[Tasks]
Name: "bureau"; Description: "{{cm:Bureau}}"; GroupDescription: "{{cm:Raccourcis}}"

[InstallDelete]
Type: filesandordirs; Name: "{{app}}\\python"
Type: filesandordirs; Name: "{{app}}\\app"; Check: Remplacer

[Files]
Source: "{STAGE}\\python\\*"; DestDir: "{{app}}\\python"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{STAGE}\\app\\*"; DestDir: "{{app}}\\app"; Flags: recursesubdirs createallsubdirs ignoreversion; Check: Remplacer
Source: "{STAGE}\\LISEZMOI.md"; DestDir: "{{app}}"; Flags: ignoreversion; Check: Remplacer
Source: "{STAGE}\\essai.txt"; DestDir: "{{app}}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{{userprograms}}\\{name}"; Filename: "{{app}}\\python\\pythonw.exe"; Parameters: """{{app}}\\app\\server.py"""; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\app\\icone.ico"; Comment: "{{cm:Bulle}}"
Name: "{{userdesktop}}\\{name}"; Filename: "{{app}}\\python\\pythonw.exe"; Parameters: """{{app}}\\app\\server.py"""; WorkingDir: "{{app}}"; IconFilename: "{{app}}\\app\\icone.ico"; Comment: "{{cm:Bulle}}"; Tasks: bureau

[Run]
Filename: "{{app}}\\python\\pythonw.exe"; Parameters: """{{app}}\\app\\server.py""{{code:Reprise}}"; WorkingDir: "{{app}}"; Description: "{{cm:Lancer}}"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{{app}}\\app"
Type: filesandordirs; Name: "{{app}}\\python"

[Code]
var
  Vieux: Boolean;

function Reprise(Param: String): String;
begin
  Result := ExpandConstant('{{param:REPRISE|}}');
  if Result <> '' then
    Result := ' --reprise "' + RemoveBackslash(Result) + '"';
end;

{{ La version déjà installée est-elle plus récente (mise à jour depuis) ? Alors on garde son programme. }}
function Remplacer(): Boolean;
begin
  Result := not Vieux;
end;

{{ Ferme le programme s'il tourne. 3 = en live ou en enregistrement, 4 = impossible à fermer. }}
function Fermer(Options: String): Integer;
var
  Prog: String;
begin
  Result := 0;
  Prog := ExpandConstant('{{app}}\\app\\server.py');
  if FileExists(ExpandConstant('{{app}}\\app\\reprise.py')) and FileExists(ExpandConstant('{{app}}\\python\\pythonw.exe')) then
    if not Exec(ExpandConstant('{{app}}\\python\\pythonw.exe'), '"' + Prog + '" --quitter' + Options, ExpandConstant('{{app}}'), SW_HIDE, ewWaitUntilTerminated, Result) then
      Result := 0;
end;

function Raison(Code: Integer): String;
begin
  Result := '';
  if Code = 3 then
    Result := CustomMessage('EnLive');
  if Code = 4 then
    Result := CustomMessage('Ouvert');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  V: AnsiString;
begin
  Result := Raison(Fermer(''));
  Vieux := False;
  if LoadStringFromFile(ExpandConstant('{{app}}\\app\\version.txt'), V) then
    Vieux := CompareStr(Trim(String(V)), '{tech}') > 0;
end;

function InitializeUninstall(): Boolean;
var
  R: String;
begin
  R := Raison(Fermer(' --nettoyer'));
  Result := R = '';
  if not Result then
    SuppressibleMsgBox(R, mbError, MB_OK, IDOK);
end;
'''


def latest():
    """Dernier installateur fabriqué (hors bêta), ou None."""
    exe = [os.path.join(DIST, n) for n in os.listdir(DIST) if n.startswith(FICHIER + "-Installation-V") and n.endswith(".exe") and "beta" not in n and not n.endswith(("-lzma2.exe", "-zip.exe", "-none.exe"))] if os.path.isdir(DIST) else []
    return max(exe, key=os.path.getmtime) if exe else None


def python_of(exe):
    """Python contenu dans un installateur (noté à sa fabrication), "" si inconnu."""
    try:
        with open(exe + ".python", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def main():
    beta = "--beta" in sys.argv
    if "--python" in sys.argv:
        python_update()
    iscc = next((p for p in ISCC if os.path.isfile(p)), None)
    if not iscc:
        sys.exit("Inno Setup 6 introuvable : winget install --id JRSoftware.InnoSetup --exact --source winget")
    stage(beta)
    script = os.path.join(DIST, "installateur.iss")
    with open(script, "w", encoding="utf-8-sig") as f:
        f.write(iss(beta))
    r = subprocess.run([iscc, "/Q", script])
    if r.returncode:
        sys.exit("Inno Setup a échoué.")
    exe = [n for n in os.listdir(DIST) if n.startswith(FICHIER + "-Installation-V") and n.endswith(".exe")]
    exe.sort(key=lambda n: os.path.getmtime(os.path.join(DIST, n)))
    path = os.path.join(DIST, exe[-1])
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(path + ".python", "w", encoding="utf-8") as f:
        f.write(PY_VERSION)
    print(f"Installateur créé : {path} ({os.path.getsize(path) / 1e6:.1f} Mo)\n  sha256 : {digest}")


if __name__ == "__main__":
    main()
