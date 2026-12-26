"""Lance les quatre systèmes sur les sujets et note les copies."""
import argparse, csv, json, pathlib, re

from agreg.llm import LLM, parse_json
from agreg.pipeline import ROOT, Tracer, run

SYSTEMES = [("gpt", "baseline"), ("small", "baseline"), ("small", "rag"), ("small", "agent")]
CRITERES = ["analyse_du_sujet", "problematique", "plan", "exemples", "exactitude",
            "historiographie", "conclusion", "langue"]


def judge(llm, sujet, copie) -> dict:
    prompt = f"""Tu corriges une composition d'agrégation d'histoire. Sujet : {sujet}
Note chaque critère de 0 à 5 (0 absent, 1 très faible, 2 insuffisant, 3 correct, 4 bon, 5 excellent).
La longueur en elle-même ne rapporte aucun point. Sois sévère sur les faits inventés.
Critères : {', '.join(CRITERES)}.
Réponds en JSON : {{"analyse_du_sujet": n, ..., "commentaire": "..."}}

COPIE :
{copie}"""
    for _ in range(2):
        d = parse_json(llm("juge", prompt), {})
        if all(isinstance(d.get(c), (int, float)) and 0 <= d[c] <= 5 for c in CRITERES):
            return d
    raise RuntimeError("Réponse du juge invalide, voir juge/trace.jsonl")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sujets", nargs="*", help="ex. s1 s2 (défaut : tous)")
    a = p.parse_args()
    out = ROOT / "runs" / "resultats.csv"
    jdir = ROOT / "runs" / "juge"
    jdir.mkdir(parents=True, exist_ok=True)
    juge = LLM("gpt", Tracer(jdir))
    done = set()
    if out.exists():
        done = {(r["sujet"], r["model"], r["mode"]) for r in csv.DictReader(out.open(encoding="utf-8"))}
    cols = ["sujet", "model", "mode", "mots", *CRITERES, "moyenne", "tokens", "secondes", "dossier"]
    for s in json.loads((ROOT / "data" / "sujets.json").read_text(encoding="utf-8")):
        if a.sujets and s["id"] not in a.sujets:
            continue
        for model, mode in SYSTEMES:
            if (s["id"], model, mode) in done:
                continue
            print(s["id"], model, mode, flush=True)
            run_dir, copie = run(s["sujet"], model, mode)
            notes = judge(juge, s["sujet"], copie)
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
