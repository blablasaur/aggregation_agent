"""Lance les quatre systèmes sur les sujets et note les copies."""
import argparse, csv, json, pathlib, re

from agreg.llm import LLM, parse_json
from agreg.prompts import JURY, VERSION
from agreg.pipeline import ROOT, Tracer, run

SYSTEMES = [("gpt", "baseline"), ("small", "baseline"), ("small", "rag"), ("small", "agent"), ("small", "agent_web")]
CRITERES = ["analyse_du_sujet", "problematique", "plan", "exemples", "exactitude",
            "historiographie", "conclusion", "langue"]


def judge(llm, sujet, copie, remarques="") -> dict:
    prompt = f"""Tu corriges une composition d'agrégation d'histoire. Sujet : {sujet}
Note chaque critère de 0 à 5 (0 absent, 1 très faible, 2 insuffisant, 3 correct, 4 bon, 5 excellent).
La longueur en elle-même ne rapporte aucun point. Sois sévère sur les faits inventés.
Critères : {', '.join(CRITERES)}.
{JURY}
{remarques}
Réponds en JSON : {{"analyse_du_sujet": n, ..., "commentaire": "..."}}

COPIE :
{copie}"""
    for _ in range(2):
        d = parse_json(llm("juge", prompt), {})
        if all(isinstance(d.get(c), (int, float)) and 0 <= d[c] <= 5 for c in CRITERES):
            return d
    raise RuntimeError("Réponse du juge invalide, voir juge/trace.jsonl")


def enonce(s) -> str:
    if not s.get("programme"):
        return s["sujet"]
    return (f"{s['sujet']} [cadre fixé par la question au programme « {s['programme']} » : "
            "il donne l'espace et la période, mais seul le sujet doit être traité]")


def remarques_jury(sid) -> str:
    fiche = ROOT / "data" / "jury" / f"{sid}.md"  # lu par le juge seulement
    return "Remarques du jury sur ce sujet précis :\n" + fiche.read_text(encoding="utf-8") if fiche.exists() else ""


def noter_dossier(juge, dossier, ids):
    """Note une copie existante et écrit notes.json à côté d'elle."""
    sujets = json.loads((ROOT / "data" / "sujets.json").read_text(encoding="utf-8"))
    if not ids or len(ids) != 1:
        raise SystemExit("Avec --noter, indiquer un seul sujet : --sujets s1")
    s = next(x for x in sujets if x["id"] == ids[0])
    notes = judge(juge, enonce(s), (dossier / "copie.md").read_text(encoding="utf-8"), remarques_jury(s["id"]))
    texte = json.dumps(notes, ensure_ascii=False, indent=2)
    (dossier / f"notes_juge_{juge.model.replace(':', '_')}.json").write_text(texte, encoding="utf-8")
    print(texte)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sujets", nargs="*", help="ex. s1 s2 (défaut : tous)")
    p.add_argument("--systemes", nargs="*", help="ex. small:agent (défaut : les cinq)")
    p.add_argument("--juge", choices=["gpt", "small"], default="gpt", help="small : pour un essai sans GPT")
    p.add_argument("--noter", help="dossier runs/... déjà généré : le noter sans réécrire la copie")
    a = p.parse_args()
    systemes = [tuple(x.split(":")) for x in a.systemes] if a.systemes else SYSTEMES
    suffixe = "" if a.juge == "gpt" else f"_juge_{a.juge}"  # ne pas mélanger les juges
    out = ROOT / "runs" / f"resultats_{VERSION}{suffixe}.csv"
    jdir = ROOT / "runs" / "juge"
    jdir.mkdir(parents=True, exist_ok=True)
    juge = LLM(a.juge, Tracer(jdir))
    if a.noter:
        noter_dossier(juge, pathlib.Path(a.noter), a.sujets)
        return
    done = set()
    if out.exists():
        done = {(r["sujet"], r["model"], r["mode"]) for r in csv.DictReader(out.open(encoding="utf-8"))}
    cols = ["sujet", "model", "mode", "mots", *CRITERES, "moyenne", "tokens", "secondes", "dossier"]
    for s in json.loads((ROOT / "data" / "sujets.json").read_text(encoding="utf-8")):
        if a.sujets and s["id"] not in a.sujets:
            continue
        for model, mode in systemes:
            if (s["id"], model, mode) in done:
                continue
            print(s["id"], model, mode, flush=True)
            run_dir, copie = run(enonce(s), model, mode)
            remarques = remarques_jury(s["id"])
            notes = judge(juge, enonce(s), copie, remarques)
            print(json.dumps(notes, ensure_ascii=False, indent=2))
            calls = [json.loads(l) for l in (run_dir / "trace.jsonl").read_text(encoding="utf-8").split("\n") if l]
            calls = [c for c in calls if c["kind"] == "llm"]
            new = not out.exists()
            with out.open("a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, cols)
                if new:
                    w.writeheader()
                w.writerow({"sujet": s["id"], "model": model, "mode": mode,
                            "mots": len(re.findall(r"\w+", copie)),
                            **{c: notes[c] for c in CRITERES},
                            "moyenne": round(sum(notes[c] for c in CRITERES) / len(CRITERES), 2),
                            "tokens": sum((c["tokens_in"] or 0) + (c["tokens_out"] or 0) for c in calls),
                            "secondes": round(sum(c["seconds"] for c in calls)),
                            "dossier": run_dir.name})


if __name__ == "__main__":
    main()