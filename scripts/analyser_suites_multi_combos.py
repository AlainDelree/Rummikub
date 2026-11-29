#!/usr/bin/env python3
"""Vérifie par simulation si l'IA (Avancé ou Expert) touche trop de
combinaisons pour poser une suite — issue #288.

Contexte
--------
Pendant une partie jouée sur un autre PC (journal non activé, aucune trace),
Alain a eu l'impression que l'IA avait modifié plusieurs combinaisons déjà
posées pour réussir à poser les tuiles rouges 3, 4 et 5. On ne sait pas quel
niveau était joué : ce script fait donc jouer Avancé contre lui-même ET
Expert contre lui-même, séparément, pour vérifier l'impression par simulation
plutôt que de la supposer juste.

Motif recherché (point 2 de l'issue)
-------------------------------------
Un tour où l'IA forme, sur le plateau d'ARRIVÉE, une SUITE neuve de 3 tuiles
ou plus (ex. 3-4-5 rouge) dont les tuiles déjà posées (pas celles de la main)
proviennent d'AU MOINS DEUX combinaisons différentes du plateau de DÉPART.
Détection EXACTE (pas une heuristique d'aspect) : chaque tuile de la
simulation a un identifiant unique conservé tout au long de la partie —
``detecter_suites_multi_combos`` suit simplement, pour chaque tuile de la
suite neuve, l'indice de la combinaison de départ qui la contenait (ou
« main » si elle n'existait pas encore sur le plateau).

Nécessité de la réorganisation (point 3)
-----------------------------------------
Pour chaque occurrence détectée, on réutilise le JUGE INDÉPENDANT de
``scripts/verifier_simplicite_expert.py`` (#215, suite de #199) : le solveur
exact interrogé avec un budget généreux, qui donne le coup posant le plus de
tuiles, puis, à ce nombre de tuiles, de perturbation minimale. Si le coup
réellement joué est déjà à ce minimum, la réorganisation était NÉCESSAIRE ;
sinon elle était ÉVITABLE. Aucune duplication : on appelle directement
``verifier_simplicite_expert.analyser_coup`` sur les coups qui déclenchent le
motif — jamais sur les autres poses (le juge, coûteux, n'est interrogé que
pour les occurrences réellement trouvées, pas à chaque tour).

Arrêt anticipé (point 1)
-------------------------
Pour chaque niveau, les parties s'enchaînent et s'arrêtent dès que le motif a
été observé dans 2 parties DIFFÉRENTES (``--cases-cible``, défaut 2), ou à
défaut au bout de ``--donnes-max`` parties (défaut 30). Les deux niveaux sont
indépendants : l'arrêt de l'un n'arrête pas l'autre.

Usage
-----
    PYTHONPATH=src python3 scripts/analyser_suites_multi_combos.py \
        --niveaux "Avancé,Expert" --donnes-max 30 --sortie /tmp/suites_288

Ne modifie JAMAIS le moteur/IA : script d'analyse seul (lecture + appels en
lecture au solveur existant), comme ``verifier_simplicite_expert.py``.
"""

import argparse
import copy
import logging
import random
import sys
import tempfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SRC = RACINE / "src"
SCRIPTS = RACINE / "scripts"
for _p in (SRC, SCRIPTS):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import verifier_simplicite_expert as vse
from _verif_solveur_exact import (
    entete_dependances,
    exiger_solveur_exact_ou_quitter,
)

from rummikub.moteur import description_coup
from rummikub.moteur.ia import jouer_niveau_bride
from rummikub.moteur.partie import (
    annuler_tour,
    backup_debut_tour,
    creer_partie,
    jouer_tour,
    passer_tour,
    piocher,
)
from rummikub.moteur.tuiles import tuile_depuis_dict
from rummikub.moteur.validation import valider_combinaison

logger = logging.getLogger("analyser_suites_multi_combos")

BUDGET_JUGE_DEFAUT = 5.0
BUDGET_SOLVEUR_DEFAUT = 1.5  # budget de production réel (BUDGET_TEMPS_EXPERT)
DONNES_MAX_DEFAUT = 30
CASES_CIBLE_DEFAUT = 2
MAX_TOURS_DEFAUT = 200


# --------------------------------------------------------------------------- #
# Détection EXACTE du motif (point 2 de l'issue) : suite neuve de 3+ tuiles
# formée à partir de tuiles déjà posées venant d'au moins 2 combinaisons de
# départ différentes.
# --------------------------------------------------------------------------- #

def detecter_suites_multi_combos(plateau_avant: list, plateau_apres: list) -> list:
    """Repère les suites neuves (3+ tuiles) du plateau d'arrivée construites
    avec des tuiles déjà posées venant d'au moins DEUX combinaisons
    différentes du plateau de départ.

    Suit les identifiants réels des tuiles (uniques sur toute la simulation),
    mais seulement APRÈS avoir appliqué
    ``description_coup._relabeler_tuiles_indiscernables`` (#207) : deux
    tuiles de même aspect (même valeur/couleur, ou deux jokers) sont
    INTERCHANGEABLES pour le solveur, qui peut renvoyer un plateau
    sémantiquement identique mais avec leurs identifiants échangés — sans ce
    relabelage, une combinaison restée EXACTEMENT identique (même après un
    échange d'identifiants indiscernables entre elle et une autre
    combinaison tout aussi inchangée) serait vue à tort comme une fusion
    d'origines multiples. Retourne une liste de ``{"combo": [...],
    "origines": [indices triés dans plateau_avant]}`` (vide si aucune
    occurrence)."""
    plateau_apres = description_coup._relabeler_tuiles_indiscernables(
        plateau_avant, plateau_apres)

    origine = {}
    ids_avant = []
    for i, combo in enumerate(plateau_avant):
        ids_avant.append(frozenset(t["id"] for t in combo))
        for t in combo:
            origine[t["id"]] = i

    matches = []
    for combo in plateau_apres:
        if len(combo) < 3:
            continue
        ids_combo = frozenset(t["id"] for t in combo)
        if ids_combo in ids_avant:
            continue  # combinaison reconduite telle quelle (ou identique)
        objs = [tuile_depuis_dict(d) for d in combo]
        info = valider_combinaison(objs)
        if not info["valide"] or info["type"] != "suite":
            continue
        origines = {origine[t["id"]] for t in combo if t["id"] in origine}
        if len(origines) >= 2:
            matches.append({"combo": combo, "origines": sorted(origines)})
    return matches


def _reverifier_evitable(etat_avant: dict, idx: int, plateau_avant: list,
                         plateau_apres: list, nb_tuiles_reel: int,
                         budget_juge: float, nb_essais: int = 2) -> bool:
    """Un coup « évitable » repose sur un budget de temps réel (le solveur
    exact est un algorithme ANYTIME borné par une limite de temps murale,
    voir ``docs/contexte/solveur_expert.md``) : un ralentissement MOMENTANÉ
    de la machine pendant la campagne peut faire manquer, une seule fois, une
    passe de départage qui aurait sinon confirmé le minimum — artefact
    observé en pratique pendant la préparation de l'issue #288 (une
    différence trouvée une fois disparaissait en rejouant la MÊME position).
    Confirme donc une décomposition évitable seulement si l'écart persiste
    sur ``nb_essais`` appels INDÉPENDANTS supplémentaires au juge (nouvelle
    résolution complète, pas une simple relecture) — pas un biais en faveur
    d'Expert : un écart qui ne se reproduit QU'UNE fois sur plusieurs essais
    n'est pas un résultat exploitable pour conclure à un défaut du solveur."""
    for _ in range(nb_essais):
        plateau_opt, nb_opt = vse.juge_optimum(etat_avant, idx, budget_juge)
        eva = vse.evaluer_simplicite(plateau_avant, plateau_apres, nb_tuiles_reel,
                                     plateau_opt, nb_opt)
        if not eva["evitable"]:
            return False
    return True


# --------------------------------------------------------------------------- #
# Simulation d'une partie (niveau contre lui-même), détection à chaque pose.
# --------------------------------------------------------------------------- #

def jouer_partie(niveau: str, graine: int, max_tours: int, budget_solveur: float,
                 budget_juge: float) -> tuple:
    """Joue une partie ``niveau`` contre lui-même, détecte le motif à chaque
    pose et, uniquement pour les occurrences trouvées, interroge le juge
    indépendant (coûteux, jamais appelé pour les poses sans motif).
    Retourne ``(cas, nb_tours)`` — ``cas`` une liste d'enregistrements
    (voir :func:`verifier_simplicite_expert.analyser_coup`, enrichis de
    ``nb_origines``)."""
    # aléa de jeu (distribution des tuiles, ``moteur/tuiles.melanger``, module
    # ``random`` global — ``graine_ia`` ne couvre que l'oubli de l'IA, voir
    # ``verifier_simplicite_expert.collecter_depuis_simulation``), sans enjeu
    # de sécurité — nécessaire pour que ``--seed`` reproduise réellement la
    # même donne.
    random.seed(graine)  # nosec B311
    config_joueurs = [
        {"nom": f"{niveau}#0", "est_ia": True, "niveau": niveau},
        {"nom": f"{niveau}#1", "est_ia": True, "niveau": niveau},
    ]
    etat = creer_partie(config_joueurs, {"nb_manches": 1, "graine_ia": graine})
    backup_debut_tour(etat)

    cas = []
    tours = 0
    while not etat["manche_terminee"] and tours < max_tours:
        tours += 1
        idx = etat["index_joueur_actuel"]
        plateau_avant = copy.deepcopy(etat["plateau"])
        chevalet_avant = copy.deepcopy(etat["joueurs"][idx]["chevalet"])
        nom = etat["joueurs"][idx]["nom"]
        etat_avant = copy.deepcopy(etat)

        backup_debut_tour(etat)
        try:
            res_ia = jouer_niveau_bride(etat, idx, niveau, budget_temps=budget_solveur)
        except Exception:
            logger.exception("Exception IA (%s) au tour %d", niveau, tours)
            annuler_tour(etat)
            etat = piocher(etat)["etat"]
            continue

        action = res_ia.get("action") if isinstance(res_ia, dict) else None
        if action == "jouer":
            res = jouer_tour(etat, res_ia["ids_tuiles"], res_ia["nouveau_plateau"])
            if not res["ok"]:
                annuler_tour(etat)
                etat = piocher(etat)["etat"]
                continue
            etat = res["etat"]
            plateau_apres = res_ia["nouveau_plateau"]
            matches = detecter_suites_multi_combos(plateau_avant, plateau_apres)
            for m in matches:
                enr = vse.analyser_coup(plateau_avant, plateau_apres, chevalet_avant,
                                        etat_avant, idx, nom, tours, budget_juge)
                enr["nb_origines"] = len(m["origines"])
                enr["combo_suite"] = m["combo"]
                if enr["eval"].get("evitable"):
                    enr["evitable_confirme"] = _reverifier_evitable(
                        etat_avant, idx, plateau_avant, plateau_apres,
                        enr["nb_tuiles_reel"], budget_juge)
                cas.append(enr)
        elif action == "piocher":
            etat = piocher(etat)["etat"]
        elif action == "passer":
            etat = passer_tour(etat)["etat"]
        else:
            annuler_tour(etat)
            etat = piocher(etat)["etat"]
    return cas, tours


# --------------------------------------------------------------------------- #
# Campagne par niveau, avec arrêt anticipé (point 1 de l'issue).
# --------------------------------------------------------------------------- #

def campagne(niveau: str, donnes_max: int, cases_cible: int, seed: int,
            max_tours: int, budget_solveur: float, budget_juge: float) -> dict:
    """Enchaîne des parties ``niveau`` contre lui-même jusqu'à observer le
    motif dans ``cases_cible`` parties différentes, ou ``donnes_max`` parties
    jouées. Retourne un résumé complet (cas, nb de parties jouées/avec motif,
    raison d'arrêt, durée)."""
    # aléa de jeu (graines de simulation), sans enjeu de sécurité
    rng_graines = random.Random(seed)  # noqa: S311  # nosec B311
    tous_les_cas = []
    nb_parties_avec_motif = 0
    nb_parties_jouees = 0
    debut = time.monotonic()

    for n in range(donnes_max):
        graine = rng_graines.randrange(2 ** 32)
        cas, nb_tours = jouer_partie(niveau, graine, max_tours, budget_solveur,
                                     budget_juge)
        nb_parties_jouees += 1
        if cas:
            nb_parties_avec_motif += 1
            tous_les_cas.extend(cas)
        logger.info(
            "[%s] partie %d/%d (graine %d) : %d tours, %d occurrence(s) du "
            "motif — %d/%d partie(s) concernée(s) jusqu'ici",
            niveau, n + 1, donnes_max, graine, nb_tours, len(cas),
            nb_parties_avec_motif, cases_cible)
        if nb_parties_avec_motif >= cases_cible:
            raison_arret = "cible"
            break
    else:
        raison_arret = "plafond"

    return {
        "niveau": niveau,
        "cas": tous_les_cas,
        "nb_parties_jouees": nb_parties_jouees,
        "nb_parties_avec_motif": nb_parties_avec_motif,
        "cases_cible": cases_cible,
        "donnes_max": donnes_max,
        "raison_arret": raison_arret,
        "duree_s": time.monotonic() - debut,
    }


# --------------------------------------------------------------------------- #
# Rapport texte (réutilise le fichier d'exemples de verifier_simplicite_expert).
# --------------------------------------------------------------------------- #

def afficher_resultat_campagne(resultat: dict) -> None:
    niveau = resultat["niveau"]
    print("=" * 78)
    print(f"NIVEAU {niveau} — parties jouées : {resultat['nb_parties_jouees']} "
          f"/ {resultat['donnes_max']} max, arrêt par « {resultat['raison_arret']} »")
    print(f"Parties où le motif a été observé au moins une fois : "
          f"{resultat['nb_parties_avec_motif']} / {resultat['nb_parties_jouees']}")
    print(f"Occurrences totales du motif (suite 3+ tuiles formée depuis "
          f"plusieurs combinaisons) : {len(resultat['cas'])}")
    print(f"Durée de la campagne : {resultat['duree_s']:.1f}s")
    if not resultat["cas"]:
        print("Aucune occurrence du motif détectée sur cet échantillon.")
        print("=" * 78)
        return
    resume = vse.resumer(resultat["cas"])
    print("-" * 78)
    print("Parmi ces occurrences, nécessité de la réorganisation (juge "
          "indépendant, #199/#215) :")
    comp = resume["comparables"]
    print(f"  comparables (même nb de tuiles que l'optimum) : {comp}")
    print(f"  déjà au minimum de perturbation (NÉCESSAIRE)   : "
          f"{resume['minimaux']} ({vse._pct(resume['minimaux'], comp)})")
    print(f"  décomposent plus que nécessaire (ÉVITABLE)     : "
          f"{resume['evitables']} ({vse._pct(resume['evitables'], comp)})")
    if resume["evitables"]:
        confirmes = sum(1 for e in resultat["cas"]
                       if e["eval"].get("evitable") and e.get("evitable_confirme"))
        print(f"    dont CONFIRMÉS après ré-vérification (écart reproductible "
              f"sur {2} essai(s) de plus, voir ``_reverifier_evitable``) : "
              f"{confirmes} / {resume['evitables']}")
    if resume["optimum_absent"]:
        print(f"  optimum indéterminé (budget du juge épuisé)   : "
              f"{resume['optimum_absent']}")
    print("=" * 78)


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(
        description="Vérifie par simulation si l'IA touche trop de "
                    "combinaisons pour poser une suite (issue #288).")
    parser.add_argument("--niveaux", default="Avancé,Expert",
                        help="Niveaux à tester, séparés par des virgules "
                             "(défaut : Avancé,Expert).")
    parser.add_argument("--donnes-max", type=int, default=DONNES_MAX_DEFAUT,
                        help=f"Plafond de parties par niveau si le motif "
                             f"n'apparaît pas (défaut {DONNES_MAX_DEFAUT}).")
    parser.add_argument("--cases-cible", type=int, default=CASES_CIBLE_DEFAUT,
                        help=f"Nombre de parties différentes où observer le "
                             f"motif avant d'arrêter ce niveau (défaut "
                             f"{CASES_CIBLE_DEFAUT}).")
    parser.add_argument("--seed", type=int, default=0,
                        help="Graine aléatoire (défaut 0, reproductible).")
    parser.add_argument("--max-tours", type=int, default=MAX_TOURS_DEFAUT,
                        help=f"Garde-fou anti-blocage par partie (défaut "
                             f"{MAX_TOURS_DEFAUT}).")
    parser.add_argument("--budget-solveur", type=float, default=BUDGET_SOLVEUR_DEFAUT,
                        help=f"Budget (s) du solveur de PRODUCTION, celui "
                             f"réellement utilisé en jeu par l'IA (défaut "
                             f"{BUDGET_SOLVEUR_DEFAUT}).")
    parser.add_argument("--budget-juge", type=float, default=BUDGET_JUGE_DEFAUT,
                        help=f"Budget (s) du juge indépendant, uniquement "
                             f"appelé sur les occurrences détectées (défaut "
                             f"{BUDGET_JUGE_DEFAUT}).")
    parser.add_argument("--sortie", default=None,
                        help="Dossier de SORTIE des fichiers d'exemples "
                             "(défaut : sous-dossier du répertoire temporaire "
                             "du système ; JAMAIS dans le dépôt).")
    parser.add_argument("--max-exemples", type=int, default=10,
                        help="Nombre d'exemples à écrire par niveau (défaut 10).")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Journalise le détail (une ligne par partie).")
    args = parser.parse_args(argv[1:])

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)-8s %(message)s", datefmt="%H:%M:%S")

    exiger_solveur_exact_ou_quitter()

    sortie = Path(args.sortie) if args.sortie \
        else Path(tempfile.gettempdir()) / "rummikub_suites_multi_combos"

    print("=" * 78)
    for ligne in entete_dependances():
        print(ligne)
    print("=" * 78)

    niveaux = [n.strip() for n in args.niveaux.split(",") if n.strip()]
    resultats = {}
    for niveau in niveaux:
        resultat = campagne(niveau, args.donnes_max, args.cases_cible, args.seed,
                            args.max_tours, args.budget_solveur, args.budget_juge)
        resultats[niveau] = resultat
        afficher_resultat_campagne(resultat)
        if resultat["cas"]:
            resume = vse.resumer(resultat["cas"])
            chemin = sortie / f"exemples_suites_multi_combos_{niveau}.txt"
            commande = (f"PYTHONPATH=src python3 scripts/analyser_suites_multi_combos.py "
                       f"--niveaux {niveau} --seed {args.seed} --sortie {sortie}")
            nb = vse.ecrire_fichier_exemples(resultat["cas"], chemin, resume,
                                             commande, nb_max=args.max_exemples)
            print(f"{nb} exemple(s) écrit(s) dans : {chemin}")

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
