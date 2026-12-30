"""Recherche de notices d'histoire avec résumé sur HAL (sans clé)."""
import json, re, sys, urllib.parse, urllib.request

API = "https://api.archives-ouvertes.fr/search/"
CHAMPS = "halId_s,title_s,authFullName_s,producedDateY_i,docType_s,abstract_s,fr_abstract_s,uri_s"
VIDES = {"les", "des", "une", "aux", "dans", "pour", "par", "sur", "avec", "entre",
         "est", "son", "ses", "leur", "leurs", "qui", "que", "and", "the"}


def _mots(requete: str, maximum: int = 8) -> list[str]:
    mots = [m for m in re.findall(r"\w+", requete.lower()) if len(m) > 2 and m not in VIDES]
    return list(dict.fromkeys(mots))[:maximum]


def _un(valeur) -> str:
    """HAL renvoie tantôt une chaîne, tantôt une liste ; on aplatit sur une ligne."""
    if isinstance(valeur, list):
        valeur = valeur[0] if valeur else ""
    return " ".join(str(valeur or "").split())


def search_hal(query: str, k: int = 3, max_car: int = 1200, timeout: int = 20) -> str:
    """Renvoie jusqu'à k notices avec résumé, une par paragraphe ; "" si rien ou si HAL échoue."""
    mots = _mots(query)
    if not mots:
        return ""
    # du plus strict au plus large : on s'arrête au premier filtre qui donne des notices
    docs = []
    for nom, filtres in (("histoire", ["domain_s:1.shs.hist"]), ("sciences humaines", ["level0_domain_s:shs"]),
                         ("sans filtre de discipline", [])):
        params = [("q", " OR ".join(mots)), ("fl", CHAMPS), ("rows", 5 * k), ("wt", "json"),
                  ("fq", "docType_s:(ART OR COUV OR THESE)")] + [("fq", f) for f in filtres]
        try:
            with urllib.request.urlopen(API + "?" + urllib.parse.urlencode(params), timeout=timeout) as r:
                data = json.load(r)
            docs = [d for d in data["response"]["docs"] if d.get("fr_abstract_s") or d.get("abstract_s")]
        except Exception as e:  # stderr : stdout est réservé au protocole MCP
            print(f"HAL indisponible : {e}", file=sys.stderr)
            return ""
        print(f"HAL ({nom}) : {data['response'].get('numFound')} notices, {len(docs)} avec résumé lues",
              file=sys.stderr)
        if docs:
            break
    notices = []
    for d in docs:
        resume = _un(d.get("fr_abstract_s") or d.get("abstract_s"))
        if not resume:
            continue
        auteurs = ", ".join(d.get("authFullName_s", [])[:3]) or "auteur inconnu"
        notices.append(f"[HAL:{d.get('halId_s')}] {auteurs}, « {_un(d.get('title_s'))} », "
                       f"{d.get('producedDateY_i', 's. d.')}. Résumé : {resume[:max_car]} <{d.get('uri_s', '')}>")
        if len(notices) == k:
            break
    return "\n\n".join(notices)


if __name__ == "__main__":
    print(search_hal(" ".join(sys.argv[1:]) or "travail artisans Grèce classique") or "Aucun résultat.")