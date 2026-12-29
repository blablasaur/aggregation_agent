import asyncio, datetime, json, pathlib, sys, time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agreg.llm import LLM, parse_json

ROOT = pathlib.Path(__file__).resolve().parent.parent

SYSTEM = ("Tu es candidat à l'agrégation externe d'histoire. Tu écris en français, dans un style "
          "académique, sans listes à puces. Tu n'inventes ni fait, ni date, ni historien, ni ouvrage.")

EXIGENCES = ("Exigences d'une composition : introduction (accroche, définition des termes, enjeux, "
             "problématique, annonce du plan) ; développement en trois parties avec transitions et "
             "exemples précis, situés et développés ; conclusion qui répond à la problématique et "
             "propose une ouverture. Éviter le hors-sujet, le catalogue de faits et les noms "
             "d'historiens plaqués.")


class Tracer:
    def __init__(self, run_dir: pathlib.Path, on_step=None):
        self.path, self.on_step = run_dir / "trace.jsonl", on_step

    def __call__(self, kind, **data):
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, **data}, ensure_ascii=False) + "\n")
        if self.on_step:
            self.on_step(f"{kind} : {data.get('step') or data.get('query')}")


async def research(llm, search, trace, sujet, partie, max_steps=3) -> str:
    """Petite boucle ReAct : le modèle choisit ses requêtes, puis s'arrête."""
    notes, query = [], f"{partie['titre']} {partie.get('idee', '')}"
    for _ in range(max_steps):
        obs = await search(query)
        trace("tool", step="search_corpus", query=query, output=obs)
        notes.append(obs)
        reply = parse_json(llm("react", f"""Sujet : {sujet}
Partie à documenter : {json.dumps(partie, ensure_ascii=False)}
Passages déjà trouvés :
{chr(10).join(notes)}

Manque-t-il un exemple important ? Réponds en JSON :
{{"raisonnement": "...", "action": "chercher" ou "terminer", "requete": "..."}}"""), {})
        if reply.get("action") != "chercher" or not reply.get("requete"):
            break
        query = str(reply["requete"])
    unique = dict.fromkeys(p for n in notes for p in n.split("\n\n"))
    return "\n\n".join(list(unique)[:10])


async def agent(llm, search, trace, sujet, run_dir) -> str:
    def save(name, text):
        (run_dir / name).write_text(text, encoding="utf-8")

    analyse = llm("analyse", f"""Analyse le sujet « {sujet} » : chaque terme (y compris les petits mots),
bornes chronologiques, espace, enjeux, pièges de hors-sujet.""", SYSTEM)
    save("1_analyse.md", analyse)

    consigne = f"""Sujet : {sujet}
Analyse : {analyse}
{EXIGENCES}
Propose une problématique et un plan en trois parties. Réponds en JSON :
{{"problematique": "...", "parties": [{{"titre": "...", "idee": "...", "sous_parties": ["..."]}}]}}"""
    candidats = [llm(f"plan_{i}", consigne, SYSTEM) for i in (1, 2)]
    choix = llm("choix_plan", f"""Tu es membre du jury. Sujet : {sujet}
Plan A : {candidats[0]}
Plan B : {candidats[1]}
Garde le meilleur, corrige ses défauts, et renvoie uniquement le plan final dans le même format JSON.""")
    plan = next((p for p in (parse_json(t, {}) for t in (choix, *candidats))
                 if isinstance(p.get("parties"), list) and p["parties"]), None)
    if plan is None:
        raise RuntimeError("Aucun plan JSON valide : voir trace.jsonl")
    save("2_plan.json", json.dumps(plan, ensure_ascii=False, indent=2))

    parties, fiches_all = [], []
    for i, partie in enumerate(plan["parties"][:3], 1):
        fiches = await research(llm, search, trace, sujet, partie)
        fiches_all.append(fiches)
        save(f"3_fiches_{i}.md", fiches)
        texte = llm(f"redaction_{i}", f"""Sujet : {sujet}
Problématique : {plan.get('problematique')}
Plan complet : {json.dumps(plan['parties'], ensure_ascii=False)}
Passages documentaires :
{fiches}

Rédige uniquement la partie {i}, en 900 à 1200 mots, avec une transition finale. Appuie les faits
précis sur les passages. Ne recopie pas les identifiants entre crochets.""", SYSTEM)
        critique = llm(f"critique_{i}", f"""Tu es membre du jury. Sujet : {sujet}
Passages documentaires :
{fiches}
Texte à évaluer :
{texte}

Liste les faits non soutenus ou faux, les hors-sujet, les exemples allusifs et les répétitions.""")
        texte = llm(f"revision_{i}", f"""Sujet : {sujet}
Passages documentaires :
{fiches}
Texte :
{texte}
Critique :
{critique}
Réécris la partie en corrigeant ces défauts, sans la raccourcir. Renvoie uniquement le texte.""", SYSTEM)
        save(f"4_partie_{i}.md", texte)
        parties.append(texte)

    corps = "\n\n".join(parties)
    intro = llm("introduction", f"""Sujet : {sujet}
Problématique : {plan.get('problematique')}
Développement :
{corps}
Rédige uniquement l'introduction (400 à 600 mots).""", SYSTEM)
    concl = llm("conclusion", f"""Sujet : {sujet}
Problématique : {plan.get('problematique')}
Développement :
{corps}
Rédige uniquement la conclusion (200 à 350 mots), avec une ouverture.""", SYSTEM)
    return f"{intro}\n\n{corps}\n\n{concl}"


async def _run(sujet, model, mode, on_step):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    run_dir = ROOT / "runs" / f"{stamp}_{model}_{mode}"
    run_dir.mkdir(parents=True)
    trace = Tracer(run_dir, on_step)
    llm = LLM(model, trace)
    prompt = f"Rédige une composition complète d'agrégation d'histoire sur le sujet : « {sujet} ».\n{EXIGENCES}"
    if mode == "baseline":
        copie = llm("baseline", prompt)
    else:
        server = StdioServerParameters(command=sys.executable, args=["-m", "agreg.mcp_server"], cwd=str(ROOT))
        async with stdio_client(server) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()

                async def search(query, k=4):
                    res = await session.call_tool("search_corpus", {"query": query, "k": k})
                    text = "\n".join(c.text for c in res.content if c.type == "text")
                    if res.isError:
                        raise RuntimeError(text)
                    return text

                if mode == "rag":
                    docs = await search(sujet, 10)
                    trace("tool", step="search_corpus", query=sujet, output=docs)
                    copie = llm("rag", f"{prompt}\n\nPassages documentaires :\n{docs}", SYSTEM)
                else:
                    copie = await agent(llm, search, trace, sujet, run_dir)
    (run_dir / "copie.md").write_text(copie, encoding="utf-8")
    (run_dir / "meta.json").write_text(json.dumps(
        {"sujet": sujet, "model": model, "mode": mode}, ensure_ascii=False), encoding="utf-8")
    return run_dir, copie


def run(sujet, model="small", mode="agent", on_step=None):
    return asyncio.run(_run(sujet, model, mode, on_step))


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("sujet")
    p.add_argument("--model", choices=["gpt", "small"], default="small")
    p.add_argument("--mode", choices=["baseline", "rag", "agent"], default="agent")
    a = p.parse_args()
    print(run(a.sujet, a.model, a.mode, print)[0])
