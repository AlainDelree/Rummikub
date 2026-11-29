#!/usr/bin/env python3
"""Catalogue, par simulation, les pertes de temps de l'IA sur le tapis — coups
qui perturbent le plateau plus que nécessaire sans jamais poser moins de
tuiles (issue #295, recherche, suite de #199/#215/#288).

Contexte
--------
Alain a repéré deux coups réels où l'IA (joueur « David ») remodèle le tapis
sans nécessité :

  1. **Coupure inutile d'une suite** : une suite déjà posée, à peine modifiée
     (une tuile retirée pour former un groupe ailleurs), se retrouve DÉCOUPÉE
     en deux suites plus courtes alors qu'elle aurait pu rester UNE seule
     combinaison, pour le même nombre de tuiles posées.
  2. **Échange de tuiles identiques** : deux tuiles d'aspect strictement
     identique (même valeur/couleur) changent de combinaison l'une avec
     l'autre, sans le moindre effet visible sur le tapis — mais le résumé/
     pas-à-pas les affiche comme une création + une destruction.

L'analyse précédente (``scripts/analyser_suites_multi_combos.py``, #288) n'a
rien trouvé parce qu'elle juge chaque coup avec le MÊME solveur qui l'a
produit (``verifier_simplicite_expert.juge_optimum``) : voir la note
méthodologique ci-dessous — ce juge est AVEUGLE aux deux défauts ci-dessus.
Ce script ne les cherche donc JAMAIS via un appel au solveur : les deux
détecteurs ci-dessous sont purement GÉOMÉTRIQUES, appliqués directement aux
plateaux avant/après d'un coup réel, indépendamment de la façon dont ce coup a
été trouvé.

Note méthodologique capitale (pourquoi #288 n'a rien vu)
---------------------------------------------------------
Le modèle exact (``moteur/solveur_exact.py``) n'énumère que des suites de
longueur 3 à 5 (``_MAX_LEN_SUITE = 5``, choix documenté pour garder le modèle
petit). Toute suite de 6 tuiles ou plus doit donc être reconstruite comme
PLUSIEURS ensembles courts — y compris quand elle n'est pas du tout concernée
par la main jouée ce tour-ci (vérifié : voir le rapport de clôture, une suite
de 7 tuiles totalement étrangère à la main ressort scindée en 3+4). Le JUGE
utilisé par #215/#288 est ce même modèle : il ne peut tout simplement JAMAIS
proposer « garder la suite entière » comme alternative, donc ne peut jamais
signaler la coupure comme évitable. D'où la nécessité du critère géométrique
indépendant ci-dessous.

Les deux détecteurs
--------------------
``detecter_suites_coupees_sans_besoin`` : repère, dans le plateau d'arrivée,
deux suites ou plus de la MÊME couleur, CONTIGUËS en valeur (la deuxième
commence juste après la fin de la première), dont AU MOINS UNE a été touchée
ce tour-ci, et qui se recombineraient en une seule suite VALIDE (même
identifiants de tuiles, donc même nombre de tuiles posées) si on les
fusionnait. Validité vérifiée avec le vrai validateur du jeu
(``moteur/validation.valider_combinaison``), jamais par approximation.

``detecter_echanges_identiques`` : pour chaque aspect de tuile (couleur+
valeur, ou « joker ») présent deux fois sur le plateau D'AVANT, regarde où ces
deux tuiles PHYSIQUES finissent après le coup. Si les relabelliser (échanger
leurs identifiants, qui ne changent rien à l'écran) réduirait le nombre de
combinaisons touchées, c'est que le coup réel contient un échange de tuiles
identiques sans effet — détecté sans appeler le solveur, juste en comparant
les deux relabellisations possibles avec ``moteur/description_coup.
mesurer_coup_ia``.

Coût de perturbation « humain » (point 2 de l'issue)
-----------------------------------------------------
``cout_perturbation_humain`` renvoie un triplet ordonné, dans l'ordre où il
sert de critère ET de départage :

  1. tuiles du plateau déplacées (``nb_tuiles_plateau_deplacees``,
     ``moteur/description_coup.mesurer_coup_ia`` — déjà conscient des tuiles
     indiscernables, #197) — LE critère principal : c'est ce qu'un joueur
     humain remarque en premier (« il a bougé mes tuiles »).
  2. combinaisons créées + détruites + modifiées (même source) — démêle deux
     coups à déplacement égal mais à fragmentation différente.
  3. nombre d'étapes à TITRE NON VIDE du pas-à-pas
     (``moteur/description_coup.etapes_coup_ia``, mode par défaut) — reflète
     la confusion réellement vécue en rejouant le coup, au-delà de la mesure
     brute des deux premiers nombres.

Limites documentées de ce critère : voir ``docs/contexte/
ia_perturbation_tapis.md`` §"Limites du critère".

Simulation, arrêt anticipé, mesure de charge (points 4, 6bis, 7)
------------------------------------------------------------------
Fait jouer chaque niveau contre lui-même (comme #288), détecte les deux
motifs à chaque pose, et s'arrête PAR NIVEAU dès que ``--cas-cible``
occurrences DISTINCTES (toutes catégories confondues) ont été vues, ou au
bout de ``--donnes-max`` parties. Pour chaque occurrence, enregistre la
taille du plateau d'avant (nb de combinaisons, nb de tuiles), la durée
RÉELLE de l'appel à l'IA pour ce tour, et le mécanisme de solveur employé
(clé ``"solveur"`` du coup, voir ``docs/contexte/niveaux_ia_calibrage.md``)
— pour corréler charge du plateau / temps utilisé / coup gaspilleur (point
6bis). Un garde-fou de temps global (``--limite-temps``, défaut 1500 s)
arrête proprement la campagne en cours de niveau si besoin, résultat partiel
clairement marqué.

Ne modifie JAMAIS le moteur/IA/solveur : script d'analyse seul, comme #215/
#288.

Usage
-----
    PYTHONPATH=src python3 scripts/analyser_perturbation_tapis.py \\
        --niveaux "Débutant,Facile,Intermédiaire,Avancé,Expert" \\
        --donnes-max 10 --cas-cible 3 --sortie /tmp/perturbation_295
"""

import argparse
import copy
import json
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

logger = logging.getLogger("analyser_perturbation_tapis")

BUDGET_SOLVEUR_DEFAUT = 1.5  # budget de production réel (BUDGET_TEMPS_EXPERT)
DONNES_MAX_DEFAUT = 10
CAS_CIBLE_DEFAUT = 3
MAX_TOURS_DEFAUT = 150
LIMITE_TEMPS_DEFAUT = 1500.0

NIVEAUX_DEFAUT = ["Débutant", "Facile", "Intermédiaire", "Avancé", "Expert"]


# --------------------------------------------------------------------------- #
# Coût de perturbation « humain » (point 2 de l'issue).
# --------------------------------------------------------------------------- #

def cout_perturbation_humain(plateau_avant: list, plateau_apres: list) -> tuple:
    """``(tuiles_deplacees, combinaisons_touchees, nb_etapes_pas_a_pas)`` —
    voir la docstring du module pour la justification de cet ordre. Comparable
    directement (tuple, ordre lexicographique = l'ordre de départage voulu)."""
    mesure = description_coup.mesurer_coup_ia(plateau_avant, plateau_apres)
    touchees = mesure["nb_combinaisons_modifiees"] + mesure["nb_combinaisons_creees"]
    etapes = description_coup.etapes_coup_ia(plateau_avant, plateau_apres)
    nb_etapes_reelles = sum(1 for e in etapes if e.get("titre") == "")
    return (mesure["nb_tuiles_plateau_deplacees"], touchees, nb_etapes_reelles)


def taille_plateau(plateau: list) -> dict:
    return {"nb_combinaisons": sum(1 for c in plateau if c),
            "nb_tuiles": sum(len(c) for c in plateau)}


# --------------------------------------------------------------------------- #
# Détecteur 1 : suite coupée sans besoin (géométrique, AUCUN appel solveur).
# --------------------------------------------------------------------------- #

def _ordonner_pour_fusion(combo_a: list, combo_b: list) -> list:
    """Concatène deux suites de la même couleur dans l'ordre croissant des
    valeurs (ordre positionnel déjà respecté à l'intérieur de chacune — le
    moteur stocke toujours une suite tuile par tuile dans l'ordre croissant)."""
    def premiere_valeur_reelle(combo):
        for t in combo:
            if not t.get("est_joker"):
                return t["valeur"] - combo.index(t)
        return None
    va = premiere_valeur_reelle(combo_a)
    vb = premiere_valeur_reelle(combo_b)
    if va is None or vb is None:
        return None
    return (combo_a + combo_b) if va < vb else (combo_b + combo_a)


def detecter_suites_coupees_sans_besoin(plateau_avant: list, plateau_apres: list) -> list:
    """Repère les suites de la même couleur, contiguës en valeur, touchées ce
    tour-ci, qui se recombineraient en UNE SEULE suite valide (mêmes
    identifiants de tuiles). Retourne une liste de
    ``{"combos_idx": [...], "fusion": [tuiles...], "ids": frozenset}``."""
    apres = description_coup._relabeler_tuiles_indiscernables(plateau_avant, plateau_apres)
    ids_avant_combo = {frozenset(t["id"] for t in c) for c in plateau_avant if c}

    suites = []
    for i, combo in enumerate(apres):
        if not combo or len(combo) < 3:
            continue
        objs = [tuile_depuis_dict(d) for d in combo]
        info = valider_combinaison(objs)
        if not info["valide"] or info["type"] != "suite":
            continue
        couleurs_reelles = {t.couleur for t in objs if not t.est_joker}
        if len(couleurs_reelles) != 1:
            continue
        touchee = frozenset(t["id"] for t in combo) not in ids_avant_combo
        pos, premiere = next(((p, t) for p, t in enumerate(objs) if not t.est_joker),
                            (None, None))
        if premiere is None:
            continue
        v1 = premiere.valeur - pos
        v2 = v1 + len(combo) - 1
        suites.append({"idx": i, "combo": combo, "couleur": next(iter(couleurs_reelles)),
                       "v1": v1, "v2": v2, "touchee": touchee})

    suites.sort(key=lambda s: (s["couleur"], s["v1"]))
    occurrences = []
    deja_vu = set()
    for a in range(len(suites)):
        for b in range(a + 1, len(suites)):
            sa, sb = suites[a], suites[b]
            if sb["couleur"] != sa["couleur"]:
                break
            if sb["v1"] != sa["v2"] + 1:
                continue
            if not (sa["touchee"] or sb["touchee"]):
                continue
            fusion = _ordonner_pour_fusion(sa["combo"], sb["combo"])
            if fusion is None:
                continue
            objs = [tuile_depuis_dict(d) for d in fusion]
            info = valider_combinaison(objs)
            if not info["valide"]:
                continue
            cle = frozenset(t["id"] for t in fusion)
            if cle in deja_vu:
                continue
            deja_vu.add(cle)
            occurrences.append({
                "combos_idx": [sa["idx"], sb["idx"]],
                "combos": [sa["combo"], sb["combo"]],
                "fusion": fusion,
            })
    return occurrences


# --------------------------------------------------------------------------- #
# Détecteur 2 : échange de tuiles identiques sans effet (géométrique).
# --------------------------------------------------------------------------- #

def _aspect(d: dict):
    return "joker" if d.get("est_joker") else (d["valeur"], d["couleur"])


def detecter_echanges_identiques(plateau_avant: list, plateau_apres: list) -> list:
    """Pour chaque paire de tuiles PLATEAU (déjà posées avant ce tour) de même
    aspect, vérifie si permuter leurs identifiants dans le plateau d'après
    (sans rien changer d'autre) réduit le nombre de combinaisons touchées. Si
    oui, le coup réel contient un échange sans effet. Retourne une liste de
    ``{"ids": (id1, id2), "aspect": ..., "gain": dict}``."""
    id_vers_avant_idx = {d["id"]: i for i, c in enumerate(plateau_avant) for d in c}
    id_vers_apres_idx = {d["id"]: j for j, c in enumerate(plateau_apres) for d in c}

    par_aspect = {}
    for d in (t for c in plateau_avant for t in c):
        par_aspect.setdefault(_aspect(d), []).append(d["id"])

    cout_reel = cout_perturbation_humain(plateau_avant, plateau_apres)
    occurrences = []
    for aspect, ids in par_aspect.items():
        if len(ids) != 2:
            continue
        p, q = ids
        if p not in id_vers_apres_idx or q not in id_vers_apres_idx:
            continue  # ne devrait pas arriver (aucune tuile du plateau ne disparaît)
        ap, aq = id_vers_avant_idx[p], id_vers_avant_idx[q]
        tp, tq = id_vers_apres_idx[p], id_vers_apres_idx[q]
        match_reel = (ap == tp) + (aq == tq)
        match_echange = (ap == tq) + (aq == tp)
        if match_echange <= match_reel:
            continue  # pas d'amélioration possible : pas un échange superflu

        apres_corrige = copy.deepcopy(plateau_apres)
        for c in apres_corrige:
            for d in c:
                if d["id"] == p:
                    d["id"] = q
                elif d["id"] == q:
                    d["id"] = p
        cout_corrige = cout_perturbation_humain(plateau_avant, apres_corrige)
        if cout_corrige < cout_reel:
            occurrences.append({
                "ids": (p, q), "aspect": aspect,
                "cout_reel": cout_reel, "cout_corrige": cout_corrige,
            })
    return occurrences


# --------------------------------------------------------------------------- #
# Simulation d'une partie (niveau contre lui-même), détection à chaque pose.
# --------------------------------------------------------------------------- #

def jouer_partie(niveau: str, graine: int, max_tours: int, budget_solveur: float) -> tuple:
    """Joue une partie ``niveau`` contre lui-même, détecte les deux motifs à
    chaque pose. Retourne ``(occurrences, nb_tours)``."""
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

    occurrences = []
    tours = 0
    while not etat["manche_terminee"] and tours < max_tours:
        tours += 1
        idx = etat["index_joueur_actuel"]
        plateau_avant = copy.deepcopy(etat["plateau"])
        nom = etat["joueurs"][idx]["nom"]

        backup_debut_tour(etat)
        debut_coup = time.monotonic()
        try:
            res_ia = jouer_niveau_bride(etat, idx, niveau, budget_temps=budget_solveur)
        except Exception:
            logger.exception("Exception IA (%s) au tour %d", niveau, tours)
            annuler_tour(etat)
            etat = piocher(etat)["etat"]
            continue
        duree_coup = time.monotonic() - debut_coup

        action = res_ia.get("action") if isinstance(res_ia, dict) else None
        if action == "jouer":
            res = jouer_tour(etat, res_ia["ids_tuiles"], res_ia["nouveau_plateau"])
            if not res["ok"]:
                annuler_tour(etat)
                etat = piocher(etat)["etat"]
                continue
            etat = res["etat"]
            plateau_apres = res_ia["nouveau_plateau"]

            contexte = {
                "niveau": niveau, "tour": tours, "nom": nom,
                "taille_plateau_avant": taille_plateau(plateau_avant),
                "duree_coup_s": duree_coup,
                "mecanisme_solveur": res_ia.get("solveur"),
                "plateau_avant": plateau_avant,
                "plateau_apres": plateau_apres,
            }
            for occ in detecter_suites_coupees_sans_besoin(plateau_avant, plateau_apres):
                occurrences.append({**contexte, "categorie": "suite_coupee_sans_besoin",
                                    "detail": occ})
            for occ in detecter_echanges_identiques(plateau_avant, plateau_apres):
                occurrences.append({**contexte, "categorie": "echange_tuiles_identiques",
                                    "detail": occ})
        elif action == "piocher":
            etat = piocher(etat)["etat"]
        elif action == "passer":
            etat = passer_tour(etat)["etat"]
        else:
            annuler_tour(etat)
            etat = piocher(etat)["etat"]
    return occurrences, tours


# --------------------------------------------------------------------------- #
# Campagne par niveau : arrêt anticipé + garde-fou de temps global.
# --------------------------------------------------------------------------- #

def campagne(niveau: str, donnes_max: int, cas_cible: int, seed: int,
            max_tours: int, budget_solveur: float, deadline: float) -> dict:
    # aléa de jeu (graines de simulation), sans enjeu de sécurité
    rng_graines = random.Random(seed)  # noqa: S311  # nosec B311
    toutes_occurrences = []
    nb_parties_jouees = 0
    debut = time.monotonic()
    raison_arret = "plafond"

    for n in range(donnes_max):
        if time.monotonic() >= deadline:
            raison_arret = "limite_temps_globale"
            break
        graine = rng_graines.randrange(2 ** 32)
        occurrences, nb_tours = jouer_partie(niveau, graine, max_tours, budget_solveur)
        nb_parties_jouees += 1
        toutes_occurrences.extend(occurrences)
        logger.info(
            "[%s] partie %d/%d (graine %d) : %d tours, %d occurrence(s) — "
            "%d au total", niveau, n + 1, donnes_max, graine, nb_tours,
            len(occurrences), len(toutes_occurrences))
        if len(toutes_occurrences) >= cas_cible:
            raison_arret = "cible"
            break

    return {
        "niveau": niveau,
        "occurrences": toutes_occurrences,
        "nb_parties_jouees": nb_parties_jouees,
        "donnes_max": donnes_max,
        "cas_cible": cas_cible,
        "raison_arret": raison_arret,
        "duree_s": time.monotonic() - debut,
    }


# --------------------------------------------------------------------------- #
# Rapport.
# --------------------------------------------------------------------------- #

def afficher_resultat_campagne(resultat: dict) -> None:
    niveau = resultat["niveau"]
    print("=" * 78)
    print(f"NIVEAU {niveau} — parties jouées : {resultat['nb_parties_jouees']} "
          f"/ {resultat['donnes_max']} max, arrêt par « {resultat['raison_arret']} »"
          f", durée {resultat['duree_s']:.1f}s")
    occs = resultat["occurrences"]
    if not occs:
        print("Aucune occurrence détectée sur cet échantillon.")
        print("=" * 78)
        return
    par_categorie = {}
    for o in occs:
        par_categorie.setdefault(o["categorie"], []).append(o)
    for cat, lot in par_categorie.items():
        print(f"  {cat} : {len(lot)} occurrence(s)")
        tailles = [o["taille_plateau_avant"]["nb_combinaisons"] for o in lot]
        durees = [o["duree_coup_s"] for o in lot]
        print(f"    taille du plateau (combinaisons) : min {min(tailles)}, "
              f"max {max(tailles)}, moyenne {sum(tailles)/len(tailles):.1f}")
        print(f"    durée du coup (s) : min {min(durees):.3f}, max {max(durees):.3f}, "
              f"moyenne {sum(durees)/len(durees):.3f} (budget {BUDGET_SOLVEUR_DEFAUT}s)")
        mecanismes = {o["mecanisme_solveur"] for o in lot}
        print(f"    mécanisme(s) solveur observé(s) : {sorted(m for m in mecanismes if m)}")
    print("=" * 78)


def _serialisable(occ: dict) -> dict:
    allege = {k: v for k, v in occ.items()
             if k not in ("plateau_avant", "plateau_apres", "detail")}
    allege["taille_plateau_avant"] = occ["taille_plateau_avant"]
    return allege


def ecrire_occurrences_json(toutes: dict, chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    data = {niveau: [_serialisable(o) for o in res["occurrences"]]
            for niveau, res in toutes.items()}
    chemin.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(
        description="Catalogue les coups de l'IA qui perturbent le tapis "
                    "plus que nécessaire (issue #295).")
    parser.add_argument("--niveaux", default=",".join(NIVEAUX_DEFAUT),
                        help="Niveaux à tester, séparés par des virgules.")
    parser.add_argument("--donnes-max", type=int, default=DONNES_MAX_DEFAUT)
    parser.add_argument("--cas-cible", type=int, default=CAS_CIBLE_DEFAUT,
                        help="Occurrences distinctes avant d'arrêter ce niveau.")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-tours", type=int, default=MAX_TOURS_DEFAUT)
    parser.add_argument("--budget-solveur", type=float, default=BUDGET_SOLVEUR_DEFAUT)
    parser.add_argument("--limite-temps", type=float, default=LIMITE_TEMPS_DEFAUT,
                        help="Plafond de temps (s) PAR NIVEAU (défaut "
                             f"{LIMITE_TEMPS_DEFAUT}).")
    parser.add_argument("--sortie", default=None,
                        help="Dossier de SORTIE (défaut : sous-dossier du "
                             "répertoire temporaire, jamais dans le dépôt).")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv[1:])

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)-8s %(message)s", datefmt="%H:%M:%S")

    exiger_solveur_exact_ou_quitter()

    sortie = Path(args.sortie) if args.sortie \
        else Path(tempfile.gettempdir()) / "rummikub_perturbation_295"

    print("=" * 78)
    for ligne in entete_dependances():
        print(ligne)
    print("=" * 78)

    niveaux = [n.strip() for n in args.niveaux.split(",") if n.strip()]
    resultats = {}
    for niveau in niveaux:
        deadline = time.monotonic() + args.limite_temps
        resultat = campagne(niveau, args.donnes_max, args.cas_cible, args.seed,
                            args.max_tours, args.budget_solveur, deadline)
        resultats[niveau] = resultat
        afficher_resultat_campagne(resultat)

    chemin_json = sortie / "occurrences_perturbation_295.json"
    ecrire_occurrences_json(resultats, chemin_json)
    print(f"Détail (sans les plateaux complets) écrit dans : {chemin_json}")

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
