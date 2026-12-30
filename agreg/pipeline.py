"""Les trois systèmes comparés : baseline, rag, agent."""
import asyncio, datetime, json, pathlib, re, sys, time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agreg.llm import LLM, parse_json
from agreg.prompts import VERSION, prompt as P

ROOT = pathlib.Path(__file__).resolve().parent.parent

class Tracer:
    def __init__(self, run_dir: pathlib.Path, on_step=None):
        self.path, self.on_step = run_dir / "trace.jsonl", on_step

    def __call__(self, kind, **data):
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, **data}, ensure_ascii=False) + "\n")
        if self.on_step:
            self.on_step(f"{kind} : {data.get('step') or data.get('query')}")


async def research(llm, search, trace, sujet, partie, web=False, max_steps=3) -> str:
    """Petite boucle ReAct : le modèle choisit ses requêtes, puis s'arrête."""
    query = f"{partie['titre']} {partie.get('idee', '')}"
    # des mots-clés courts : un titre entier ramène des pages sans rapport
    query = llm("requete", f"""Sujet : {sujet}
Partie : {query}
Donne une requête de 3 à 6 mots-clés pour un moteur de recherche, avec le lieu et l'époque.
Réponds seulement par la requête.""").strip(' "\n')
    vus, gardes = set(), []
    for _ in range(max_steps):
        obs = await search(query)
        trace("tool", step="search_online" if web else "search_corpus", query=query, output=obs)
        nouveaux = [x for x in obs.split("\n\n") if x.startswith("[") and x not in vus]
        vus.update(nouveaux)
        liste = "\n\n".join(f"{n}. {x}" for n, x in enumerate(nouveaux, 1)) or "(aucun nouvel extrait)"
        reply = parse_json(llm("tri", f"""Sujet : {sujet}
Partie à documenter : {json.dumps(partie, ensure_ascii=False)}
Extraits déjà retenus : {len(gardes)}
Nouveaux extraits :
{liste}

1. Trie : ne garde un extrait que s'il porte sur l'espace ET la période du sujet et peut servir
   d'argument ou d'exemple à cette partie. Un extrait qui partage seulement un mot avec le sujet est
   à rejeter. Il vaut mieux peu d'extraits que des extraits hors sujet.
2. Décide s'il faut chercher encore, avec une requête DIFFÉRENTE de « {query} ».
Réponds en JSON :
{{"gardes": [numéros], "action": "chercher" ou "terminer", "requete": "3 à 6 mots-clés"}}"""), {})
        choix = reply.get("gardes")
        if not isinstance(choix, list):  # réponse illisible : on garde tout, et on le note
            trace("garde", step="tri illisible")
            choix = range(1, len(nouveaux) + 1)
        choix = {int(n) for n in choix if str(n).isdigit()}
        gardes += [x for n, x in enumerate(nouveaux, 1) if n in choix]
        trace("garde", step=f"tri : {len(choix & set(range(1, len(nouveaux) + 1)))}/{len(nouveaux)} extraits gardés")
        # sans rien de retenu, on relance même si le modèle voulait s'arrêter
        if not reply.get("requete") or (gardes and reply.get("action") != "chercher"):
            break
        query = str(reply["requete"])
    if not gardes:
        return "Aucun extrait pertinent : reste général et n'avance aucun fait précis incertain."
    # sans les numéros d'extrait, que le modèle recopiait dans la copie
    return re.sub(r"#\d+\]", "]", "\n\n".join(gardes[:12]))


def defauts(texte: str, minimum: int = 1000) -> list[str]:
    """Contrôle par le code des règles de forme : plus fiable qu'une consigne."""
    d = []
    if re.search(r"(?m)^\s*(#+ |\*\*[^\n]*\*\*\s*$)", texte):
        d.append("Supprime tous les titres et sous-titres.")
    if re.search(r"(?m)^\s*([-*•]|\d+[.)])\s+", texte):
        d.append("Remplace les listes par des paragraphes rédigés.")
    if re.search(r"(?i)\b(passages?|extraits?|documents?)\s*(#|n°|\[|\d)|passages? documentaires?", texte):
        d.append("Ne mentionne jamais les passages ou extraits documentaires.")
    if len(texte.split()) < minimum:
        d.append(f"Le texte est trop court ({len(texte.split())} mots) : développe l'analyse des exemples "
                 f"jusqu'à au moins {minimum} mots, sans ajouter de fait absent des extraits.")
    return d


def sans_titres(texte: str) -> str:
    """Retire les titres et étiquettes interdits dans une composition."""
    texte = re.sub(r"(?m)^\s*(#+ .*|\*\*[^\n]*\*\*\s*|---+\s*)$", "", texte)
    texte = re.sub(r"\*\*Ouverture\s*:\*\*\s*", "", texte)
    return re.sub(r"\n{3,}", "\n\n", texte).strip()


async def agent(llm, search, trace, sujet, run_dir, web=False) -> str:
    def save(name, text):
        (run_dir / name).write_text(text, encoding="utf-8")

    system, exigences = P("system"), P("exigences")

    analyse = llm("analyse", P("analyse", sujet=sujet), system)
    save("1_analyse.md", analyse)

    consigne = P("plan", sujet=sujet, analyse=analyse, exigences=exigences)
    candidats = [llm(f"plan_{i}", consigne, system) for i in (1, 2)]
    choix = llm("choix_plan", P("choix_plan", sujet=sujet, plan_a=candidats[0], plan_b=candidats[1]))
    plan = next((p for p in (parse_json(t, {}) for t in (choix, *candidats))
                 if isinstance(p.get("parties"), list) and p["parties"]), None)
    if plan is None:
        raise RuntimeError("Aucun plan JSON valide : voir trace.jsonl")
    save("2_plan.json", json.dumps(plan, ensure_ascii=False, indent=2))

    parties, fiches_all = [], []
    for i, partie in enumerate(plan["parties"][:3], 1):
        fiches = await research(llm, search, trace, sujet, partie, web)
        fiches_all.append(fiches)
        save(f"3_fiches_{i}.md", fiches)
        sous = [s for s in (partie.get("sous_parties") or []) if s][:3] or [partie.get("idee", partie["titre"])]
        blocs = []
        for n, sp in enumerate(sous, 1):
            blocs.append(llm(f"redaction_{i}_{n}", P(
                "sous_partie", sujet=sujet, problematique=plan.get("problematique"), i=i,
                partie=f"{partie['titre']}. {partie.get('idee', '')}", sous_partie=sp, fiches=fiches,
                precedent="\n\n".join(blocs) or "(rien)",
                fin="Termine par une transition vers la suite." if n == len(sous) else ""), system))
        texte = "\n\n".join(blocs)
        critique = llm(f"critique_{i}", P("critique", sujet=sujet, fiches=fiches, texte=texte))
        revision = llm(f"revision_{i}", P("revision", sujet=sujet, fiches=fiches, texte=texte,
                                       critique=critique), system)
        # une réécriture qui ampute le texte est rejetée
        if len(revision.split()) >= 0.85 * len(texte.split()):
            texte = revision
        else:
            trace("garde", step=f"revision_{i} rejetée", mots_avant=len(texte.split()),
                  mots_apres=len(revision.split()))
        problemes = defauts(texte)
        if problemes:
            corrige = llm(f"controle_{i}", f"""Sujet : {sujet}
Extraits :
{fiches}
Texte :
{texte}
Corrige uniquement ceci, sans rien changer d'autre :
- """ + "\n- ".join(problemes) + "\nRenvoie uniquement le texte.", system)
            if len(defauts(corrige)) <= len(problemes) and len(corrige.split()) >= 0.85 * len(texte.split()):
                if corrige != texte:
                    texte = corrige
            trace("garde", step=f"partie {i} : défauts restants {len(defauts(texte))}", defauts=defauts(texte))
        save(f"4_partie_{i}.md", texte)
        parties.append(texte)

    corps = "\n\n".join(parties)
    values = {"sujet": sujet, "problematique": plan.get("problematique"), "corps": corps}
    intro = llm("introduction", P("introduction", **values), system)
    concl = llm("conclusion", P("conclusion", **values), system)
    return sans_titres(f"{intro}\n\n{corps}\n\n{concl}")


async def _run(sujet, model, mode, on_step):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    run_dir = ROOT / "runs" / f"{stamp}_{model}_{mode}_{VERSION}"
    run_dir.mkdir(parents=True)
    trace = Tracer(run_dir, on_step)
    llm = LLM(model, trace)
    consigne = P("baseline", sujet=sujet, exigences=P("exigences"))
    if mode == "baseline":
        copie = llm("baseline", consigne)
    else:
        server = StdioServerParameters(command=sys.executable, args=["-m", "agreg.mcp_server"], cwd=str(ROOT))
        async with stdio_client(server) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()

                async def call(tool, query, k):
                    res = await session.call_tool(tool, {"query": query, "k": k})
                    text = "\n".join(c.text for c in res.content if c.type == "text")
                    if res.isError:
                        raise RuntimeError(text)
                    return text

                async def search(query, k=6):
                    text = await call("search_corpus", query, k)
                    if mode == "agent_hal":
                        text += "\n\n" + await call("search_web", query, 3)
                    return text

                if mode == "rag":
                    docs = await search(sujet, 10)
                    trace("tool", step="search_corpus", query=sujet, output=docs)
                    copie = llm("rag", f"{consigne}\n\nPassages documentaires :\n{docs}", P("system"))
                else:
                    copie = await agent(llm, search, trace, sujet, run_dir)
    (run_dir / "copie.md").write_text(copie, encoding="utf-8")
    (run_dir / "meta.json").write_text(json.dumps(
        {"sujet": sujet, "model": model, "mode": mode, "prompts": VERSION}, ensure_ascii=False), encoding="utf-8")
    return run_dir, copie


def run(sujet, model="small", mode="agent", on_step=None):
    return asyncio.run(_run(sujet, model, mode, on_step))


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("sujet")
    p.add_argument("--model", choices=["gpt", "small"], default="small")
    p.add_argument("--mode", choices=["baseline", "rag", "agent", "agent_hal"], default="agent")
    a = p.parse_args()
    print(run(a.sujet, a.model, a.mode, print)[0])