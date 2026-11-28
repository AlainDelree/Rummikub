"""Tests de scripts/analyser_perturbation_tapis.py (issue #295, recherche).

Couvre uniquement les NOUVEAUX outils (critère de perturbation humain, les
deux détecteurs géométriques) — pas de modification du moteur/IA/solveur.
Charge le catalogue réutilisable ``tests/donnees/cas_perturbation_tapis.json``
pour vérifier que les deux cas catalogués (et leur variante minimale
déterministe) sont bien détectés, avec un coût de perturbation strictement
supérieur au coup minimal de référence.
"""

import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SCRIPTS = RACINE / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from analyser_perturbation_tapis import (
    cout_perturbation_humain,
    detecter_echanges_identiques,
    detecter_suites_coupees_sans_besoin,
    taille_plateau,
)

_DONNEES = RACINE / "tests" / "donnees" / "cas_perturbation_tapis.json"


def _charger_catalogue():
    return json.loads(_DONNEES.read_text(encoding="utf-8"))


def _cas(id_):
    for c in _charger_catalogue():
        if c["id"] == id_:
            return c
    raise KeyError(id_)


# --------------------------------------------------------------------------- #
# Le catalogue lui-même est un format d'ajout facile : vérifie la lisibilité.
# --------------------------------------------------------------------------- #

def test_catalogue_se_charge_et_a_les_champs_attendus():
    cas = _charger_catalogue()
    assert len(cas) >= 3
    for c in cas:
        for champ in ("id", "categorie", "description", "plateau_avant", "main",
                     "plateau_apres_reel", "plateau_apres_minimal",
                     "cout_reel", "cout_minimal", "niveaux_affectes", "source"):
            assert champ in c, f"champ manquant dans {c.get('id')} : {champ}"
        assert c["categorie"] in ("suite_coupee_sans_besoin", "echange_tuiles_identiques")


# --------------------------------------------------------------------------- #
# Coût de perturbation humain.
# --------------------------------------------------------------------------- #

def test_cout_perturbation_nul_quand_rien_ne_change():
    plateau = [[{"id": "a", "valeur": 5, "couleur": "rouge", "est_joker": False},
               {"id": "b", "valeur": 6, "couleur": "rouge", "est_joker": False},
               {"id": "c", "valeur": 7, "couleur": "rouge", "est_joker": False}]]
    assert cout_perturbation_humain(plateau, plateau) == (0, 0, 0)


def test_cout_perturbation_ordre_lexicographique_depart_sur_tuiles_deplacees():
    cas = _cas("coupure_suite_minimale")
    cout_reel = tuple(cas["cout_reel"])
    cout_minimal = tuple(cas["cout_minimal"])
    assert cout_reel > cout_minimal
    assert cout_reel[0] > cout_minimal[0]  # l'ecart porte deja sur le 1er critere


def test_taille_plateau():
    cas = _cas("coupure_suite_minimale")
    taille = taille_plateau(cas["plateau_avant"])
    assert taille["nb_combinaisons"] == 2
    assert taille["nb_tuiles"] == 10  # 7 (suite) + 3 (groupe)


# --------------------------------------------------------------------------- #
# Détecteur 1 : suite coupée sans besoin.
# --------------------------------------------------------------------------- #

def test_detecte_la_coupure_inutile_sur_le_cas_minimal():
    cas = _cas("coupure_suite_minimale")
    occ = detecter_suites_coupees_sans_besoin(cas["plateau_avant"], cas["plateau_apres_reel"])
    assert len(occ) == 1
    ids_fusion = {d["id"] for d in occ[0]["fusion"]}
    ids_attendus = {d["id"] for c in cas["plateau_avant"] for d in c
                   if d["couleur"] == "rouge"}
    assert ids_fusion == ids_attendus


def test_aucune_coupure_detectee_sur_le_coup_minimal_de_reference():
    cas = _cas("coupure_suite_minimale")
    occ = detecter_suites_coupees_sans_besoin(cas["plateau_avant"], cas["plateau_apres_minimal"])
    assert occ == []


def test_pas_de_faux_positif_sur_une_suite_deja_coupee_avant_ce_tour():
    """Deux suites déjà séparées AVANT le coup, ni l'une ni l'autre touchée
    ce tour-ci : pas un défaut de CE coup, aucune occurrence."""
    suite_a = [{"id": "r3", "valeur": 3, "couleur": "rouge", "est_joker": False},
              {"id": "r4", "valeur": 4, "couleur": "rouge", "est_joker": False},
              {"id": "r5", "valeur": 5, "couleur": "rouge", "est_joker": False}]
    suite_b = [{"id": "r6", "valeur": 6, "couleur": "rouge", "est_joker": False},
              {"id": "r7", "valeur": 7, "couleur": "rouge", "est_joker": False},
              {"id": "r8", "valeur": 8, "couleur": "rouge", "est_joker": False}]
    groupe = [{"id": "n9", "valeur": 9, "couleur": "noir", "est_joker": False},
             {"id": "n9b", "valeur": 9, "couleur": "bleu", "est_joker": False},
             {"id": "n9j", "valeur": 9, "couleur": "jaune", "est_joker": False}]
    main_tuile = {"id": "main1", "valeur": 1, "couleur": "noir", "est_joker": False}
    plateau_avant = [suite_a, suite_b, groupe]
    nouveau_groupe = groupe + [main_tuile]
    plateau_apres = [suite_a, suite_b, nouveau_groupe]
    assert detecter_suites_coupees_sans_besoin(plateau_avant, plateau_apres) == []


def test_fusion_invalide_non_signalee():
    """Deux suites contiguës mais dont la fusion dépasserait 13 (ou toute
    autre invalidité) ne doivent jamais être signalées."""
    suite_a = [{"id": f"r{v}", "valeur": v, "couleur": "rouge", "est_joker": False}
              for v in range(1, 8)]  # 1..7
    suite_b = [{"id": f"r{v}", "valeur": v, "couleur": "rouge", "est_joker": False}
              for v in range(8, 14)]  # 8..13 -> fusion = 1..13, 13 tuiles, VALIDE
    # On force une valeur hors bornes pour invalider la fusion seulement.
    suite_b_invalide = [dict(d) for d in suite_b]
    suite_b_invalide[-1]["valeur"] = 14  # hors limites 1-13
    main_tuile = {"id": "m1", "valeur": 1, "couleur": "bleu", "est_joker": False}
    groupe = [{"id": "g1", "valeur": 2, "couleur": "noir", "est_joker": False},
             {"id": "g2", "valeur": 2, "couleur": "jaune", "est_joker": False},
             main_tuile]
    plateau_avant = [suite_a, groupe]
    plateau_apres = [suite_a, suite_b_invalide, groupe]
    # suite_b_invalide n'est de toute façon pas une suite valide isolément :
    # aucune occurrence ne doit être levée (ni erreur).
    assert detecter_suites_coupees_sans_besoin(plateau_avant, plateau_apres) == []


# --------------------------------------------------------------------------- #
# Détecteur 2 : échange de tuiles identiques.
# --------------------------------------------------------------------------- #

def test_detecte_echange_identique_sur_le_cas_reference():
    cas = _cas("echange_identique_1")
    occ = detecter_echanges_identiques(cas["plateau_avant"], cas["plateau_apres_reel"])
    assert len(occ) == 1
    assert occ[0]["aspect"] == (11, "bleu")
    assert tuple(occ[0]["cout_reel"]) == tuple(cas["cout_reel"])
    assert tuple(occ[0]["cout_corrige"]) == tuple(cas["cout_minimal"])


def test_aucun_echange_detecte_sur_le_coup_minimal_de_reference():
    cas = _cas("echange_identique_1")
    occ = detecter_echanges_identiques(cas["plateau_avant"], cas["plateau_apres_minimal"])
    assert occ == []


def test_pas_de_faux_positif_echange_joker_legitime():
    """Un joker remplacé par une tuile réelle (changement réel, pas un
    échange sans effet) ne doit jamais être signalé par ce détecteur."""
    suite = [{"id": "r11", "valeur": 11, "couleur": "rouge", "est_joker": False},
            {"id": "j1", "valeur": None, "couleur": "rouge", "est_joker": True},
            {"id": "r13", "valeur": 13, "couleur": "rouge", "est_joker": False}]
    groupe = [{"id": "n5", "valeur": 5, "couleur": "noir", "est_joker": False},
             {"id": "b5", "valeur": 5, "couleur": "bleu", "est_joker": False},
             {"id": "j5", "valeur": 5, "couleur": "jaune", "est_joker": False}]
    plateau_avant = [suite, groupe]
    m_r12 = {"id": "r12_main", "valeur": 12, "couleur": "rouge", "est_joker": False}
    suite_apres = [{"id": "r11", "valeur": 11, "couleur": "rouge", "est_joker": False},
                  m_r12,
                  {"id": "r13", "valeur": 13, "couleur": "rouge", "est_joker": False}]
    plateau_apres = [suite_apres, groupe]
    assert detecter_echanges_identiques(plateau_avant, plateau_apres) == []


def test_pas_de_faux_positif_quand_une_seule_tuile_de_l_aspect():
    """Un aspect présent une seule fois sur le plateau d'avant (pas de
    doublon) : rien à échanger, jamais signalé."""
    combo_a = [{"id": "r1", "valeur": 5, "couleur": "rouge", "est_joker": False},
              {"id": "r2", "valeur": 6, "couleur": "rouge", "est_joker": False},
              {"id": "r3", "valeur": 7, "couleur": "rouge", "est_joker": False}]
    plateau_avant = [combo_a]
    plateau_apres = [combo_a]
    assert detecter_echanges_identiques(plateau_avant, plateau_apres) == []
