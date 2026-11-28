"""Tests du détecteur de « suite formée depuis plusieurs combinaisons »
(``scripts/analyser_suites_multi_combos.py``, issue #288).

Issue #288 : vérifier par simulation si l'IA réorganise le tapis en touchant
plusieurs combinaisons pour poser une suite (ex. 3-4-5 rouge formée depuis
des morceaux de deux combinaisons différentes), et si c'est parfois évitable.
``detecter_suites_multi_combos`` est la fonction qui REPÈRE ce motif — pure,
sans solveur, donc testable sans dépendance externe.

Un piège a été rencontré en construisant ce détecteur (voir sa docstring) :
deux tuiles de même aspect (même valeur/couleur, ou deux jokers) sont
INTERCHANGEABLES pour le solveur, qui peut renvoyer un plateau identique à
l'écran mais avec leurs identifiants échangés entre deux combinaisons par
ailleurs inchangées — sans le relabelage (#207,
``description_coup._relabeler_tuiles_indiscernables``), ce pur artefact
d'identifiants était compté à tort comme une fusion de deux origines. Ce
piège est spécifiquement épinglé ci-dessous.
"""

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import analyser_suites_multi_combos as M


def _t(id_, valeur, couleur, joker=False):
    return {"id": id_, "valeur": valeur, "couleur": couleur, "est_joker": joker}


def test_detecte_une_suite_formee_depuis_deux_combinaisons():
    """3-4-5 rouge formée en prenant le 3 rouge d'un groupe et le 4-5 rouge
    d'une autre suite : exactement le cas décrit par l'issue."""
    avant = [
        [_t("r3", 3, "rouge"), _t("b3", 3, "bleu"), _t("j3", 3, "jaune")],
        [_t("r4", 4, "rouge"), _t("r5", 5, "rouge"), _t("r6", 6, "rouge")],
    ]
    apres = [
        [_t("b3", 3, "bleu"), _t("j3", 3, "jaune"), _t("n3", 3, "noir")],
        [_t("r6", 6, "rouge"), _t("r7", 7, "rouge"), _t("r8", 8, "rouge")],
        [_t("r3", 3, "rouge"), _t("r4", 4, "rouge"), _t("r5", 5, "rouge")],
    ]
    matches = M.detecter_suites_multi_combos(avant, apres)
    assert len(matches) == 1
    assert matches[0]["origines"] == [0, 1]


def test_simple_extension_d_une_suite_n_est_pas_detectee():
    """Une suite simplement allongée d'une tuile de la MAIN reste une seule
    origine : pas une fusion."""
    avant = [[_t("j7", 7, "jaune"), _t("j8", 8, "jaune"),
              _t("j9", 9, "jaune"), _t("j10", 10, "jaune")]]
    apres = [[_t("j6", 6, "jaune"), _t("j7", 7, "jaune"), _t("j8", 8, "jaune"),
              _t("j9", 9, "jaune"), _t("j10", 10, "jaune")]]
    assert M.detecter_suites_multi_combos(avant, apres) == []


def test_suite_entierement_depuis_la_main_n_est_pas_detectee():
    """Une suite neuve ne contenant AUCUNE tuile déjà posée (tout vient de la
    main) n'a aucune origine sur le plateau : pas une fusion de plateau."""
    avant = [[_t("b9", 9, "bleu"), _t("j9", 9, "jaune"), _t("n9", 9, "noir")]]
    apres = [[_t("b9", 9, "bleu"), _t("j9", 9, "jaune"), _t("n9", 9, "noir")],
             [_t("m1", 1, "rouge"), _t("m2", 2, "rouge"), _t("m3", 3, "rouge")]]
    assert M.detecter_suites_multi_combos(avant, apres) == []


def test_echange_de_tuiles_indiscernables_n_est_pas_une_fusion():
    """Deux combinaisons par ailleurs INCHANGÉES dont les identifiants de
    tuiles indiscernables (même valeur/couleur) ont simplement été échangés
    entre elles ne doivent jamais compter comme une fusion d'origines — piège
    rencontré en construisant ce détecteur (#207), voir la docstring du
    module. Ici, les deux « 12 bleu » (b12_a / b12_b) sont interchangeables ;
    le plateau d'après est, à l'écran, identique à celui d'avant."""
    avant = [
        [_t("b12_a", 12, "bleu"), _t("j12", 12, "jaune"), _t("joker", None, "noir", joker=True)],
        [_t("b9", 9, "bleu"), _t("b10", 10, "bleu"), _t("b11", 11, "bleu"),
         _t("b12_b", 12, "bleu"), _t("b13", 13, "bleu")],
    ]
    apres = [
        [_t("b12_b", 12, "bleu"), _t("j12", 12, "jaune"), _t("joker", None, "noir", joker=True)],
        [_t("b9", 9, "bleu"), _t("b10", 10, "bleu"), _t("b11", 11, "bleu"),
         _t("b12_a", 12, "bleu"), _t("b13", 13, "bleu")],
    ]
    assert M.detecter_suites_multi_combos(avant, apres) == []


def test_fusion_en_groupe_n_est_pas_detectee_motif_suite_seulement():
    """L'issue vise spécifiquement les SUITES (ex. 3-4-5 rouge) : un GROUPE
    neuf formé depuis plusieurs origines (ici deux suites de même valeur 9,
    chacune y perdant son 9) n'est volontairement pas remonté par ce
    détecteur (hors motif demandé)."""
    avant = [
        [_t("r7", 7, "rouge"), _t("r8", 8, "rouge"), _t("r9", 9, "rouge")],
        [_t("b7", 7, "bleu"), _t("b8", 8, "bleu"), _t("b9", 9, "bleu")],
    ]
    apres = [
        [_t("r7", 7, "rouge"), _t("r8", 8, "rouge"), _t("m1", 6, "rouge")],
        [_t("b7", 7, "bleu"), _t("b8", 8, "bleu"), _t("m2", 6, "bleu")],
        [_t("r9", 9, "rouge"), _t("b9", 9, "bleu"), _t("n9", 9, "noir")],
    ]
    assert M.detecter_suites_multi_combos(avant, apres) == []
