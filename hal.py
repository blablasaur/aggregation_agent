"""Recherche de résumés (abstracts) dans l'archive ouverte HAL."""
import json, re, urllib.parse, urllib.request

API = "https://api.archives-ouvertes.fr/search/"
# Histoire, Antiquité, archéologie
DOMAINES = "domain_s:(shs.hist OR shs.class OR shs.archeo)"
CHAMPS = ("halId_s,title_s,authFullName_s,producedDateY_i,docType_s,"
          "abstract_s,fr_abstract_s,uri_s")
VIDES = {"les", "des", "une", "aux", "dans", "pour", "par", "sur", "avec", "entre",
         "est", "son", "ses", "leur", "leurs", "qui", "que", "and", "the"}


def _mots(requete: str, maximum: int = 12) -> list[str]:
    mots = [m for m in re.findall(r"\w+", requete.lower()) if len(m) > 2 and m not in VIDES]
    return list(dict.fromkeys(mots))[:maximum]


def _un(valeur) -> str:
    """HAL renvoie tantôt une chaîne, tantôt une liste ; on aplatit sur une ligne."""
    if isinstance(valeur, list):
        valeur = valeur[0] if valeur else ""
    return " ".join(str(valeur or "").split())


def search_hal(query: str, k: int = 4, max_car: int = 1500, timeout: int = 20) -> str:
    """Renvoie jusqu'à k notices avec résumé, une par paragraphe."""
    mots = _mots(query)
    if not mots:
        return ""
    params = [("q", " OR ".join(mots)), ("fl", CHAMPS),
              ("rows", k), ("wt", "json")]
    url = API + "?" + urllib.parse.urlencode(params)
    print(f"url! {url}")
    with urllib.request.urlopen(url, timeout=timeout) as r:
        data = json.load(r)
    if "error" in data:
        raise RuntimeError(f"HAL : {data['error']}")

    notices = []
    print(data)
    print(f"data : {data}")
    
    for d in data["response"]["docs"]:
        resume = _un(d.get("fr_abstract_s") or d.get("abstract_s"))
        if not resume:
            continue
        auteurs = ", ".join(d.get("authFullName_s", [])[:3]) or "auteur inconnu"
        notices.append(
            f"[HAL:{d.get('halId_s')}] {auteurs}, « {_un(d.get('title_s'))} », "
            f"{d.get('producedDateY_i', 's. d.')} ({d.get('docType_s', '?')}). "
            f"Résumé : {resume[:max_car]} <{d.get('uri_s', '')}>")
    return "\n\n".join(notices)


if __name__ == "__main__":
    import sys
    print(search_hal(" ".join(sys.argv[1:]) or "travail artisans Grèce classique"))
