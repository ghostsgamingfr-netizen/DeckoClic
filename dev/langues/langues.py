"""Traductions du programme (français dans le code, dictionnaire app/langues/<langue>.json : texte français → traduction).

  python dev/langues/langues.py                 → état : textes à traduire, textes devenus inutiles
  python dev/langues/langues.py liste [fichier] → écrit les textes qui manquent, numérotés (« 12|texte »)
  python dev/langues/langues.py ajoute fichier  → ajoute les traductions (« 12|text », mêmes numéros que la dernière liste)
  python dev/langues/langues.py menage          → retire du dictionnaire les textes qui n'existent plus dans le code

« {0} », « {1} »… = parties variables (à garder). « {pseudo} », « {lot} »… = variables du programme : ne JAMAIS les traduire.
Un texte sans traduction s'affiche en français : rien ne casse. Options : --langue en
"""
import ast
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LANG = sys.argv[sys.argv.index("--langue") + 1] if "--langue" in sys.argv else "en"
DICT = os.path.join(ROOT, "app", "langues", LANG + ".json")
LIST = os.path.join(HERE, "a-traduire.json")   # dernière liste numérotée (pas publiée)
SAME = os.path.join(HERE, "identiques-" + LANG + ".txt")  # textes volontairement identiques dans les deux langues
# app/aide/installer-python.html reste en français : la page s'ouvre sans serveur, avant Python (l'installateur, lui, n'en a pas besoin)
PAGES = ["index.html", "pair.html", "lampes-lsc.html", "windows-bloque.html", "tirage.html", "chansons.html", "minuteur.html", "roue.html", "compteur.html", "generique.html",
         "reseaux.html", "derniers.html", "objectif.html", "alertes.html", "chat-ecran.html", "affichages.html"]
EXTRA = ["(essai)", "ACTIF", "(ou", "Roue", "Défi", "Gage", "Cadeau", "Question", "Mini-jeu", "Rien",
         "Dernier follow", "Dernier sub", "Derniers bits", "Top bits", "Derniers subs offerts", "Top subs offerts", "Dernier raid", "Dernier membre YouTube", "Dernier Super Chat", "{0} mois", "Anonyme", "avec", "Placer le compteur"]  # affichés autrement que par le code lu par extraire.cjs
SKIP_PY = {"outils", "polices"}
FR = re.compile(r"[à-ÿÀ-ß«»’…]|\b(le|la|les|un|une|des|du|de|et|ou|est|pas|pour|sur|dans|avec|ton|ta|tes|ce|cette|au|aux|en|qui|que|se|ne)\b", re.I)


def keep_py(s):
    s = s.strip()
    return bool(re.search(r"[^\W\d_]{2}", re.sub(r"\{\d+\}", "", s))) and bool(FR.search(s)) and " " in s and not s.startswith(("http", "/api")) and "\\" not in s and "(?" not in s


def python_texts():
    """Textes montrés aux gens dans le code Python : tout sauf la documentation, les print() et le journal."""
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "app", "*.py"))):
        if path.endswith("marque.py"):  # noms du programme, anciens compris
            continue
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}

        def text(n):
            """Une chaîne, une f-string ou « a + b » → texte avec {0}, {1}… ; None sinon."""
            if isinstance(n, ast.Constant):
                return n.value if isinstance(n.value, str) else None
            if isinstance(n, ast.JoinedStr):
                return "".join(v.value if isinstance(v, ast.Constant) else "\1" for v in n.values)
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                a, b = text(n.left), text(n.right)
                return None if a is None and b is None else ("\1" if a is None else a) + ("\1" if b is None else b)
            return None

        def walk(n):
            if isinstance(n, ast.Call):
                f = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                if f in ("print", "log_message", "compile", "getenv"):
                    return
            t = text(n)
            if t is not None:
                if id(n) not in docs:
                    for line in t.split("\n"):  # fenêtres et notifications : une ligne à la fois (langue.t)
                        i = -1

                        def num(_):
                            nonlocal i
                            i += 1
                            return "{%d}" % i
                        line = re.sub("\1+", num, re.sub(r"[ \t\r]+", " ", line).strip())
                        if keep_py(line):
                            out.append(line)
                return
            for c in ast.iter_child_nodes(n):
                walk(c)
        walk(tree)
    return out


CSS = re.compile(r"color-mix|gradient\(|system-ui|serif\b|monospace|cursive|rgb\(|var\(--|^CAP REQ|^PASS |^NICK |^\(pointer|^SD |^SDM-|localhost|\bpx$|\?k=|^p=1|^/[a-z]|^\d+ \{0\}px|^https?:|^(noopener|input|click|change|smooth)$|^#work |\bvh\)|^scale\(|^translate|rotate\(| scale\(|^dl[A-Z]|^NFD$|^PONG :|^cr\{")
DECO = r"[^\w{«(@!#+/…\"'-]+"


def junk(s):
    return bool(re.match(r"^[a-z]+\d*[A-Z]\w*$", s) or re.search(r'^\w+="|^\[data-', s) or CSS.search(s))


def cut(s):
    """Un texte affiché → les morceaux à traduire (MÊME découpage que app/web/langue.js et app/langue.py) :
    séparés par « · », sans les emojis et flèches autour, sans le « : » de la fin."""
    out = []
    for p in s.split(" · "):
        p = re.sub(r"^" + DECO, "", p.strip())
        p = re.sub(r"(\s*[✓→←✕↗›▾]+|\s*:)+$", "", p).strip()
        i = -1

        def num(_):
            nonlocal i
            i += 1
            return "{%d}" % i
        p = re.sub(r"\{\d+\}", num, p)
        if re.search(r"[^\W\d_]{2}", re.sub(r"\{[^{}]*\}", "", p)):
            out.append(p)
    return out


def texts():
    r = subprocess.run(["node", "--expose-internals", os.path.join(HERE, "extraire.cjs")] + [os.path.join(ROOT, "app", "web", p) for p in PAGES],
                       stdout=subprocess.PIPE, check=True)
    out = list(EXTRA)
    for lst in json.loads(r.stdout.decode("utf-8")).values():
        out += [s for s in lst if not junk(s)]
    for p in PAGES[:4]:  # petits mots en gras dans une phrase (« <b>jamais</b> ») : extraire.cjs les prend pour du code
        with open(os.path.join(ROOT, "app", "web", p), encoding="utf-8") as f:
            out += [m for m in re.findall(r"<(?:b|i|small|em|span)(?: [^<>]*)?>([a-zà-ÿ-]{4,})</", f.read()) if m not in ("subathon", "reset", "source", "sha256", "orange")]
    for p in PAGES:  # LG.t("…") écrit dans un modèle imbriqué : pas vu par extraire.cjs
        with open(os.path.join(ROOT, "app", "web", p), encoding="utf-8") as f:
            out += re.findall(r'LG\.t\("([^"]+)"\)', f.read())
    with open(os.path.join(ROOT, "app", "config.exemple.json"), encoding="utf-8") as f:
        out += re.findall(r'"(?:label|name|title|titre)": "([^"]+)"', f.read())
    return list(dict.fromkeys(p for s in out + python_texts() if "|⏺️ " not in s for p in cut(s) if not junk(p)))


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f) if path.endswith(".json") else [x for x in f.read().split("\n") if x]
    except OSError:
        return default


def save(d):
    os.makedirs(os.path.dirname(DICT), exist_ok=True)
    with open(DICT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=0, sort_keys=True)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--") and a != LANG]
    op = args[0] if args else ""
    d, same = load(DICT, {}), set(load(SAME, []))
    if op == "ajoute":
        lst, n, nums = load(LIST, []), 0, set()
        with open(args[1], encoding="utf-8") as f:
            for line in f.read().split("\n"):
                m = re.match(r"^(\d+)\|(.*)$", line)
                if not m:
                    continue
                nums.add(int(m.group(1)))
                src, tr = lst[int(m.group(1))], m.group(2).strip()
                holes = lambda s: sorted(re.findall(r"\{[^{}]*\}", s))  # noqa: E731
                if not tr or tr == "=":
                    same.add(src)
                elif not set(holes(tr)) <= set(holes(src)) or [h for h in holes(src) if h[1:-1].isdigit() and h not in tr and tr.count("{") == 0]:
                    print(f"⚠️ {m.group(1)} : variables différentes\n   {src}\n   {tr}")
                else:
                    d[src], n = tr, n + 1
        for i in range(min(nums), max(nums)):  # numéros sautés = pareil dans les deux langues (affichés pour vérifier)
            if i not in nums and lst[i] not in d:
                same.add(lst[i])
                print(f"  pareil : {i}|{lst[i][:90]}")
        save(d)
        with open(SAME, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(sorted(same)) + "\n")
        print(f"{n} traductions ajoutées, {len(d)} en tout")
        return
    every = texts()
    left = [s for s in every if s not in d and s not in same]
    if op == "liste":
        with open(LIST, "w", encoding="utf-8") as f:
            json.dump(left, f, ensure_ascii=False)
        with open(args[1] if len(args) > 1 else os.path.join(HERE, "a-traduire.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(f"{i}|{s}\n" for i, s in enumerate(left)))
    old = [k for k in d if k.split("§")[0] not in set(every)]  # « texte§label » : traduction à part quand c'est le nom d'un bouton
    if op == "menage":
        for k in old:
            del d[k]
        save(d)
    print(f"{len(every)} textes, {len(left)} à traduire, {len(old)} {'retirés' if op == 'menage' else 'inutilisés'}")


if __name__ == "__main__":
    main()
