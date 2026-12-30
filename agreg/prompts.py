"""Prompts versionnés. Choix : variable d'environnement PROMPTS=v1 ou v2 (défaut : v2)."""
import os

VERSION = os.getenv("PROMPTS", "v2")

# Attentes générales tirées des rapports de jury 2022 et 2025, sans rien de propre à un sujet
JURY = """Attentes du jury :
- Accroche liée au sujet, qui ne soit pas un simple rappel du contexte.
- Problématique synthétique, jamais une succession de questions ; pas de liste de sources en introduction.
- Prendre chaque terme dans toute son étendue, sans le réduire ni l'élargir au point de digresser.
- Plan thématique de préférence, avec une dynamique qui montre les évolutions.
- Couvrir tout l'espace et toute la période, sans privilégier la France ou le début de la période.
- L'exemple étaye un argument sans le remplacer : acteurs nommés, lieux situés, faits datés.
- Nuancer : pas de lecture téléologique, univoque ou réduite à la seule domination.
- Un historien n'est cité que si son argument sert ; noms propres exactement orthographiés.
- Trois parties équilibrées ; conclusion qui ne résume pas et propose une ouverture.
- Langue correcte et claire ; définir les concepts empruntés aux sciences sociales."""

V1 = {
    "system": ("Tu es candidat à l'agrégation externe d'histoire. Tu écris en français, dans un style "
               "académique, sans listes à puces. Tu n'inventes ni fait, ni date, ni historien, ni ouvrage."),
    "exigences": ("Exigences d'une composition : introduction (accroche, définition des termes, enjeux, "
                  "problématique, annonce du plan) ; développement en trois parties avec transitions et "
                  "exemples précis, situés et développés ; conclusion qui répond à la problématique et "
                  "propose une ouverture. Éviter le hors-sujet, le catalogue de faits et les noms "
                  "d'historiens plaqués."),
    "baseline": "Rédige une composition complète d'agrégation d'histoire sur le sujet : « {sujet} ».\n{exigences}",
    "analyse": """Analyse le sujet « {sujet} » : chaque terme (y compris les petits mots),
bornes chronologiques, espace, enjeux, pièges de hors-sujet.""",
    "plan": """Sujet : {sujet}
Analyse : {analyse}
{exigences}
Propose une problématique et un plan en trois parties. Réponds en JSON :
{{"problematique": "...", "parties": [{{"titre": "...", "idee": "...", "sous_parties": ["..."]}}]}}""",
    "choix_plan": """Tu es membre du jury. Sujet : {sujet}
Plan A : {plan_a}
Plan B : {plan_b}
Garde le meilleur, corrige ses défauts, et renvoie uniquement le plan final dans le même format JSON.""",
    "redaction": """Sujet : {sujet}
Problématique : {problematique}
Plan complet : {plan}
Passages documentaires :
{fiches}

Rédige uniquement la partie {i}, en 900 à 1200 mots, avec une transition finale. Appuie les faits
précis sur les passages. Ne recopie pas les identifiants entre crochets.""",
    "critique": """Tu es membre du jury. Sujet : {sujet}
Passages documentaires :
{fiches}
Texte à évaluer :
{texte}

Liste les faits non soutenus ou faux, les hors-sujet, les exemples allusifs et les répétitions.""",
    "revision": """Sujet : {sujet}
Passages documentaires :
{fiches}
Texte :
{texte}
Critique :
{critique}
Réécris la partie en corrigeant ces défauts, sans la raccourcir. Renvoie uniquement le texte.""",
    "introduction": """Sujet : {sujet}
Problématique : {problematique}
Développement :
{corps}
Rédige uniquement l'introduction (400 à 600 mots).""",
    "conclusion": """Sujet : {sujet}
Problématique : {problematique}
Développement :
{corps}
Rédige uniquement la conclusion (200 à 350 mots), avec une ouverture.""",
}

V2 = dict(V1)
V2.update({
    "system": """Tu es un candidat de très bon niveau à l'agrégation externe d'histoire.
Règles :
- Tu suis les exigences du jury : un argument, un exemple précis, une analyse, sans catalogue.
- Tu écris en français soutenu, en paragraphes rédigés : ni listes, ni titres, ni sous-titres.
- Tu démontres : chaque paragraphe défend une idée qui répond à la problématique.
- Tu n'inventes ni fait, ni date, ni chiffre, ni citation, ni historien, ni ouvrage. Dans le doute, tu
  restes général plutôt que de fabriquer une précision.
- Tu respectes strictement l'espace et la période du sujet.""",
    "analyse": """Sujet : « {sujet} »

Avant tout plan, analyse le sujet en raisonnant étape par étape :
1. Définis chaque terme dans le vocabulaire de l'époque étudiée, y compris les articles, les
   conjonctions et les pluriels.
2. Explique la relation entre les termes : qu'est-ce que le sujet demande de mettre en tension ?
3. Justifie les bornes chronologiques et l'espace ; signale les différences régionales et les ruptures.
4. Liste les acteurs concernés (groupes sociaux, institutions) et les types de sources disponibles.
5. Indique deux hors-sujets tentants et pourquoi les écarter.""",
    "plan": """Sujet : {sujet}
Analyse : {analyse}
{exigences}

Construis une problématique et un plan en trois parties.
- La problématique est UNE question qui met les termes en tension, pas une suite de questions.
  Exemple sur un autre sujet (« Nourrir la ville au Moyen Âge ») :
  mauvaise : « Comment nourrissait-on les villes au Moyen Âge ? » (elle répète le sujet)
  bonne : « En quoi la nécessité d'approvisionner la ville fait-elle du ravitaillement un enjeu de
  pouvoir, entre autorités urbaines, princes et campagnes ? »
- Les trois parties répondent progressivement à la problématique. Un plan seulement chronologique ou
  une liste de thèmes est à éviter ; si le découpage est chronologique, justifie chaque césure.
- Chaque partie a deux ou trois sous-parties. Chaque sous-partie annonce une idée. N'avance aucun exemple dont tu n'es pas certain : la
  documentation sera cherchée ensuite.

Réponds en JSON :
{{"problematique": "...", "parties": [{{"titre": "...", "idee": "...", "sous_parties": ["..."]}}]}}""",
    "choix_plan": """Tu es membre du jury. Sujet : {sujet}
Plan A : {plan_a}
Plan B : {plan_b}
Juge chaque plan sur quatre points : traite-t-il tous les termes du sujet ? répond-il à la
problématique de façon progressive ? évite-t-il le catalogue ? couvre-t-il tout l'espace et toute la
période ? Garde le meilleur, corrige ses faiblesses, et termine par le plan final, seul objet JSON de
ta réponse, dans le même format.""",
    "redaction": """Sujet : {sujet}
Problématique : {problematique}
Plan complet : {plan}
Passages documentaires (de qualité inégale, certains peuvent être hors sujet) :
{fiches}

Rédige uniquement la partie {i}, en 900 à 1200 mots, en trois paragraphes développés ou plus.
Chaque paragraphe suit ce mouvement : idée qui répond à la problématique ; exemple situé (qui, où,
quand) et développé ; analyse de ce que l'exemple démontre et de ses limites.
Ignore les passages hors de l'espace ou de la période. Les exemples du plan sont des hypothèses :
ne les reprends que si un passage les confirme. Reste sur l'idée de cette partie. Ne cite un historien que si un passage le
mentionne et si son argument t'est utile. Ne répète pas ce qui relève des autres parties.
Termine par une transition. Ne recopie pas les identifiants entre crochets.""",
    "critique": """Tu es un correcteur exigeant de l'agrégation. Sujet : {sujet}
Passages documentaires :
{fiches}
Texte à évaluer :
{texte}

Passe le texte au crible, et pour chaque défaut cite la phrase fautive puis la correction à faire :
1. faits, dates ou noms absents des passages ou contredits par eux ;
2. anachronismes, et passages hors de l'espace ou de la période ;
3. exemples seulement mentionnés, sans développement ni analyse ;
4. récit ou catalogue sans lien avec le sujet ;
5. historiens cités sans que leur argument soit expliqué ;
6. répétitions et généralités creuses.
Si un point ne pose aucun problème, ne l'invente pas.""",
    "introduction": """Sujet : {sujet}
Problématique : {problematique}
Développement :
{corps}
Rédige uniquement l'introduction (400 à 600 mots), en paragraphes, dans cet ordre : accroche tirée
d'un exemple précis du développement ; définition des termes du sujet ; justification de l'espace et
des bornes ; enjeux ; problématique ; annonce des trois parties. N'ajoute aucun fait nouveau.""",
    "conclusion": """Sujet : {sujet}
Problématique : {problematique}
Développement :
{corps}
Rédige uniquement la conclusion (200 à 350 mots) : réponds nettement à la problématique, sans résumer
partie par partie, puis propose une ouverture liée au sujet. N'ajoute aucun fait nouveau.""",
})


V2["exigences"] = V1["exigences"] + "\n" + JURY
V2["critique"] += "\n\nVérifie aussi le texte au regard de ces attentes.\n" + JURY


def prompt(name: str, **values) -> str:
    return {"v1": V1, "v2": V2}[VERSION][name].format(**values)

# La critique ne doit pas redéfinir le sujet à partir d'un extrait, ni la réécriture changer de thèse
V2["critique"] += ("\n\nUn extrait ne définit pas le sens du sujet : ne demande jamais d'en changer le sens, "
                   "l'espace, la période ou l'idée directrice de la partie.")
V2["revision"] = V1["revision"].replace(
    "Réécris la partie en corrigeant ces défauts, sans la raccourcir.",
    "Garde l'idée directrice, la structure et la longueur du texte. Corrige seulement les phrases "
    "réellement fautives ; si la critique propose de changer de sujet ou de période, ignore-la.")

# Rédiger une sous-partie à la fois : un petit modèle écrit court quand on lui demande tout d'un coup
V1["sous_partie"] = """Sujet : {sujet}
Problématique : {problematique}
Partie {i} : {partie}
Sous-partie à rédiger maintenant : {sous_partie}
Passages documentaires :
{fiches}

Déjà écrit dans cette partie (ne le répète pas) :
{precedent}

Rédige uniquement cette sous-partie, en 450 à 600 mots, en un à trois paragraphes, sans titre. Commence
par l'idée défendue, développe un ou deux exemples tirés des passages, puis analyse ce qu'ils
démontrent. {fin}"""
V2["sous_partie"] = V1["sous_partie"] + """
N'introduis pas le sujet et ne conclus pas la copie. Ignore les passages hors de l'espace ou de la
période ; une idée du plan que les passages ne confirment pas reste une hypothèse, pas un fait."""