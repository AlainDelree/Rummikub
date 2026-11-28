#!/usr/bin/env python3
"""Empreinte de contrôle du découpage de ``moteur/ia.py`` (issue #286).

Joue des parties IA vs IA déterministes (graine fixe pour le mélange du sac
ET pour le tirage d'oubli — ``config.graine_ia``) à chaque niveau, avec un
budget de temps volontairement TRÈS LARGE (``--budget``, défaut 20 s) pour
qu'aucun appel au solveur ne puisse jamais être interrompu par l'horloge
réelle : la séquence de coups produite ne dépend alors plus de la vitesse de
la machine, seulement du CODE exécuté. Objectif : vérifier qu'un découpage de
``ia.py`` en plusieurs modules (pur déplacement de code, aucune ligne de
logique réécrite) ne change STRICTEMENT RIEN à la suite des coups joués, pour
les cinq niveaux.

Chaque partie est jouée directement via ``jouer_niveau_bride`` (jamais
``jouer_ia``, pour imposer le budget large explicitement et rester
indépendant des réglages de ``niveaux.BRIDAGES`` au moment de l'appel). La
séquence complète des coups (action, tuiles jouées triées, taille du
plateau résultant) est hachée (SHA-256) par (niveau, graine).

Usage ::

    python scripts/_empreinte_refactor_ia.py --sortie /tmp/empreinte_avant.json
    python scripts/_empreinte_refactor_ia.py --sortie /tmp/empreinte_apres.json
    python scripts/_empreinte_refactor_ia.py --comparer /tmp/empreinte_avant.json /tmp/empreinte_apres.json
"""

import argparse
import hashlib
import json
import logging
import random
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

RACINE = Path(__file__).resolve().parent.parent
SRC = RACINE / "src"
SCRIPTS = RACINE / "scripts"
for _p in (SRC, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from _verif_solveur_exact import exiger_solveur_exact_ou_quitter

from rummikub.config import NIVEAUX
from rummikub.moteur.ia import jouer_niveau_bride
from rummikub.moteur.partie import (
    annuler_tour,
    backup_debut_tour,
    creer_partie,
    jouer_tour,
    passer_tour,
    piocher,
)

BUDGET_PAR_DEFAUT = 20.0
MAX_TOURS_PAR_DEFAUT = 300
GRAINES_PAR_DEFAUT = [1, 2, 3]


def _jouer_un_tour(etat, idx, niveau, budget_temps):
    """Joue le tour ``idx`` au niveau ``niveau``, avec un budget large et
    explicite. Retourne ``(entree_trace, etat)`` — réplique le traitement
    « coup invalide/exception » des autres scripts (secours : pioche)."""
    try:
        res_ia = jouer_niveau_bride(etat, idx, niveau, budget_temps=budget_temps)
    except Exception:  # pragma: no cover - ne doit jamais arriver
        logger.exception("Exception de l'IA (niveau %s) au tour", niveau)
        annuler_tour(etat)
        res = piocher(etat)
        return {"action": "exception"}, res["etat"]

    action = res_ia.get("action")
    if action == "jouer":
        res = jouer_tour(etat, res_ia["ids_tuiles"], res_ia["nouveau_plateau"])
        if not res["ok"]:
            annuler_tour(etat)
            res = piocher(etat)
            entree = {"action": "coup_invalide_repli_pioche",
                      "erreur": res_ia.get("erreur")}
        else:
            entree = {"action": "jouer",
                      "ids_tuiles": sorted(res_ia["ids_tuiles"]),
                      "nb_combinaisons": len(res_ia["nouveau_plateau"])}
    elif action == "piocher":
        res = piocher(etat)
        entree = {"action": "piocher"}
    elif action == "passer":
        res = passer_tour(etat)
        entree = {"action": "passer"}
    else:  # pragma: no cover - action inconnue, ne doit jamais arriver
        annuler_tour(etat)
        res = piocher(etat)
        entree = {"action": "action_inconnue", "detail": repr(action)}

    if res_ia.get("oubli"):
        entree["oubli"] = True
    return entree, res["etat"]


def jouer_partie(niveau, graine, budget_temps, max_tours):
    """Joue une partie à 2 IA du même niveau (mains échangées par le mélange,
    chaque joueur voyant la même mécanique) jusqu'à la fin de la manche ou au
    garde-fou ``max_tours``. Retourne la trace complète (liste d'entrées de
    tour)."""
    random.seed(graine)
    config_joueurs = [
        {"nom": "IA-1", "est_ia": True, "niveau": niveau},
        {"nom": "IA-2", "est_ia": True, "niveau": niveau},
    ]
    etat = creer_partie(config_joueurs, {"nb_manches": 1, "graine_ia": graine})
    backup_debut_tour(etat)

    trace = []
    tours = 0
    while not etat["manche_terminee"]:
        tours += 1
        if tours > max_tours:
            trace.append({"action": "abandon_max_tours"})
            break
        idx = etat["index_joueur_actuel"]
        entree, etat = _jouer_un_tour(etat, idx, niveau, budget_temps)
        entree["tour"] = tours
        entree["joueur"] = idx
        trace.append(entree)
        backup_debut_tour(etat)

    fin = ("pioche_vide_test" if etat.get("manche_terminee_pioche_vide_test")
           else "manche_bloquee" if etat.get("manche_bloquee")
           else "chevalet_vide" if etat["manche_terminee"]
           else "en_cours")
    trace.append({"action": "fin", "type": fin})
    return trace


def empreinte(trace):
    """Hash SHA-256 de la trace complète (représentation JSON canonique)."""
    brut = json.dumps(trace, sort_keys=True, ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(brut).hexdigest()


def construire_releve(niveaux, graines, budget_temps, max_tours):
    releve = {}
    for niveau in niveaux:
        for graine in graines:
            trace = jouer_partie(niveau, graine, budget_temps, max_tours)
            cle = f"{niveau}:{graine}"
            releve[cle] = {
                "empreinte": empreinte(trace),
                "nb_tours": len(trace),
            }
    return releve


def comparer(fichier_a, fichier_b):
    a = json.loads(Path(fichier_a).read_text(encoding="utf-8"))
    b = json.loads(Path(fichier_b).read_text(encoding="utf-8"))
    cles = sorted(set(a) | set(b))
    identique = True
    for cle in cles:
        va = a.get(cle)
        vb = b.get(cle)
        if va != vb:
            identique = False
            print(f"DIFFÉRENT  {cle} : avant={va} après={vb}")
        else:
            print(f"identique  {cle} : {va['empreinte'][:12]}… "
                  f"({va['nb_tours']} entrées)")
    print("RÉSULTAT :", "IDENTIQUE" if identique else "DIFFÉRENT")
    return 0 if identique else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sortie", help="Fichier JSON où écrire le relevé.")
    p.add_argument("--niveaux", default=",".join(NIVEAUX),
                   help="Niveaux séparés par des virgules (défaut : les 5).")
    p.add_argument("--graines", default=",".join(map(str, GRAINES_PAR_DEFAUT)),
                   help="Graines séparées par des virgules.")
    p.add_argument("--budget", type=float, default=BUDGET_PAR_DEFAUT,
                   help="Budget de temps (s) par appel au solveur, volontairement "
                        "très large pour neutraliser la dépendance à l'horloge.")
    p.add_argument("--max-tours", type=int, default=MAX_TOURS_PAR_DEFAUT)
    p.add_argument("--comparer", nargs=2, metavar=("AVANT", "APRES"),
                   help="Compare deux relevés déjà écrits (n'en calcule aucun).")
    args = p.parse_args()

    if args.comparer:
        return comparer(*args.comparer)

    exiger_solveur_exact_ou_quitter()

    niveaux = [n.strip() for n in args.niveaux.split(",") if n.strip()]
    graines = [int(g) for g in args.graines.split(",") if g.strip()]
    releve = construire_releve(niveaux, graines, args.budget, args.max_tours)
    for cle, v in sorted(releve.items()):
        print(f"{cle} : {v['empreinte'][:12]}… ({v['nb_tours']} entrées)")
    if args.sortie:
        Path(args.sortie).write_text(
            json.dumps(releve, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Relevé écrit : {args.sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
