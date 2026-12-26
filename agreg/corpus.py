"""Téléchargement des pages Wikipédia et recherche BM25."""
import pathlib, re, unicodedata
import requests
from rank_bm25 import BM25Okapi

DIR = pathlib.Path(__file__).resolve().parent.parent / "data" / "corpus"


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return [w[:7] for w in re.findall(r"[a-z0-9]+", text) if len(w) > 2]


def fetch(titles: list[str]) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    for title in titles:
        r = requests.get("https://fr.wikipedia.org/w/api.php", timeout=60,
                         headers={"User-Agent": "agreg-agent (projet universitaire M2)"},
                         params={"action": "query", "prop": "extracts", "explaintext": 1,
                                 "redirects": 1, "titles": title, "format": "json"})
        r.raise_for_status()
        page = next(iter(r.json()["query"]["pages"].values()))
        if not page.get("extract"):
            print("ABSENT :", title)
            continue
        name = re.sub(r"[^\w -]", "_", page["title"])
        (DIR / f"{name}.txt").write_text(page["extract"], encoding="utf-8")
        print("ok :", page["title"], len(page["extract"].split()), "mots")


class Index:
    def __init__(self, size: int = 180):
        self.chunks = []
        for f in sorted(DIR.glob("*.txt")):
            words = f.read_text(encoding="utf-8").split()
            for i in range(0, len(words), size - 30):
                self.chunks.append({"id": f"{f.stem}#{i}", "source": f.stem,
                                    "text": " ".join(words[i:i + size])})
        if not self.chunks:
            raise SystemExit("Corpus vide : lancez d'abord  python -m agreg.corpus")
        self.bm25 = BM25Okapi([tokens(c["source"] + " " + c["text"]) for c in self.chunks])

    def search(self, query: str, k: int = 4) -> list[dict]:
        scores = self.bm25.get_scores(tokens(query))
        best = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return [self.chunks[i] for i in best if scores[i] > 0]


if __name__ == "__main__":
    fetch([l.strip() for l in (DIR.parent / "pages.txt").read_text(encoding="utf-8").splitlines() if l.strip()])
