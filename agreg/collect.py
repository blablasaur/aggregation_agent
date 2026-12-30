
import argparse, json, os, random, re, time
import requests
from dotenv import load_dotenv
from agreg.corpus import DIR

load_dotenv()
API = "https://fr.wikipedia.org/w/api.php"
CATEGORIES = [
    "Guerre Froide", "Première Révolution anglaise", "Ancien Régime", "Révolution française", "Nouvelle-France",
    "Saint-Domingue", "Moyen Âge central", "Haut Moyen Âge", "Bas Moyen Âge", "Histoire de la Flandre",
    "Guerre de Cent Ans", "Rome antique", "Grèce antique",
     "Révolution américaine", "France au XIXe siècle", "Empire ottoman", 
    "Histoire de la Chine impériale", 
]
# Pages écartées d'après leur titre : listes, fictions, outils de navigation
EXCLUS = re.compile(r"^(Liste|Chronologie|Bibliographie|Portail)\b|\((film|roman|série|jeu|album|chanson|bande dessinée)", re.I)

session = requests.Session()
session.headers["User-Agent"] = f"agreg-agent/1.0 (projet universitaire; {os.getenv('WIKI_CONTACT', 'sans contact')})"
DELAI = 1.0  # secondes entre deux requêtes
LISTES = DIR.parent / "collect_listes.json"  # catégories déjà parcourues
COURTES = DIR.parent / "collect_ignorees.txt"  # ébauches à ne pas redemander


def get(**params):
    for attempt in range(8):
        time.sleep(DELAI)
        try:
            r = session.get(API, params={"action": "query", "format": "json", "maxlag": 5, **params}, timeout=60)
            if r.status_code == 200 and "error" not in r.json():
                return r.json()
            attente = int(r.headers.get("Retry-After", 0))
        except (requests.RequestException, ValueError):
            attente = 0
        attente = max(attente, 10 * (attempt + 1))
        print(f"  Wikipédia demande de patienter : {attente} s", flush=True)
        time.sleep(attente)
    raise SystemExit("Toujours bloqué. Attendre un quart d'heure puis relancer : rien n'est perdu.")


def members(category):
    params = {"list": "categorymembers", "cmtitle": f"Catégorie:{category}", "cmlimit": 500,
              "cmtype": "page|subcat"}
    while True:
        data = get(**params)
        yield from data["query"]["categorymembers"]
        if "continue" not in data:
            return
        params.update(data["continue"])


def titles_of(category, depth, enough):
    """Titres d'une catégorie et de ses sous-catégories, sans télécharger les pages."""
    queue, found, visited = [(category, 0)], {}, {category}
    while queue and len(found) < enough:
        name, level = queue.pop(0)
        for m in members(name):
            if m["ns"] == 14:
                sub = m["title"].split(":", 1)[1]
                if level < depth and sub not in visited:
                    visited.add(sub)
                    queue.append((sub, level + 1))
            elif m["ns"] == 0 and not EXCLUS.search(m["title"]):
                found[m["title"]] = None
    return list(found)


def file_of(title):
    return DIR / (re.sub(r"[^\w -]", "_", title)[:120] + ".txt")


def collect(category, maximum, depth, seen):
    listes = json.loads(LISTES.read_text(encoding="utf-8")) if LISTES.exists() else {}
    key = f"{category}|{depth}|{maximum}"
    if key not in listes:
        listes[key] = titles_of(category, depth, 5 * maximum)
        if listes[key]:
            LISTES.write_text(json.dumps(listes, ensure_ascii=False), encoding="utf-8")
    titles = [t for t in listes[key] if t not in seen]
    random.Random(category).shuffle(titles)  # tirage réparti sur l'alphabet, identique à chaque relance
    courtes = set(COURTES.read_text(encoding="utf-8").splitlines()) if COURTES.exists() else set()
    kept = new = 0
    for title in titles:
        if kept >= maximum:
            break
        if title in courtes:
            continue
        seen.add(title)
        path = file_of(title)
        if not path.exists():
            page = next(iter(get(prop="extracts", explaintext=1, titles=title)["query"]["pages"].values()))
            text = page.get("extract", "")
            if len(text.split()) < 300:
                with COURTES.open("a", encoding="utf-8") as f:
                    f.write(title + "\n")
                continue
            path.write_text(text, encoding="utf-8")
            new += 1
            if new % 20 == 0:
                print(f"  {category} : {new} nouvelles pages", flush=True)
        kept += 1
    alerte = "  <- vérifier le nom de la catégorie" if not listes[key] else ""
    print(f"{category} : {kept} pages dont {new} nouvelles{alerte}", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--max", type=int, default=150, help="pages par catégorie")
    p.add_argument("--profondeur", type=int, default=2)
    a = p.parse_args()
    DIR.mkdir(parents=True, exist_ok=True)
    seen = set()
    for c in CATEGORIES:
        collect(c, a.max, a.profondeur, seen)
    print("Total dans le corpus :", len(list(DIR.glob("*.txt"))), "fichiers")
