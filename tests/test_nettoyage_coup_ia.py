"""Tests du nettoyage géométrique du coup choisi par l'IA (issue #300, suite
de la recherche #295 : docs/contexte/ia_perturbation_tapis.md).

Rejoue les cas du catalogue ``tests/donnees/cas_perturbation_tapis.json``
(coupure de suite, échange de tuiles identiques) à travers
``description_coup.nettoyer_coup_geometrique`` et vérifie la règle absolue de
l'issue : même nombre de tuiles posées, plateau valide, coût de perturbation
amené au niveau du coup minimal de référence. Vérifie aussi le branchement
dans ``ia.jouer_niveau_bride`` (le coup finalement renvoyé est nettoyé, sans
jamais toucher au plateau avant la mise initiale)."""

import json
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
SCRIPTS = RACINE / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from analyser_perturbation_tapis import (
    cout_perturbation_humain,
    detecter_echanges_identiques,
    detecter_suites_coupees_sans_besoin,
)

from rummikub.moteur import ia
from rummikub.moteur.description_coup import (
    _corriger_echanges_identiques,
    _fusionner_suites_adjacentes,
    nettoyer_coup_geometrique,
)
from rummikub.moteur.tuiles import tuile_depuis_dict
from rummikub.moteur.validation import valider_plateau

_DONNEES = RACINE / "tests" / "donnees" / "cas_perturbation_tapis.json"


def _charger_catalogue():
    return json.loads(_DONNEES.read_text(encoding="utf-8"))


def _cas(id_):
    for c in _charger_catalogue():
        if c["id"] == id_:
            return c
    raise KeyError(id_)


def _ids(plateau):
    return sorted(t["id"] for combo in plateau for t in combo)


def _plateau_valide(plateau_dict):
    objs = [[tuile_depuis_dict(d) for d in combo] for combo in plateau_dict]
    return valider_plateau(objs)["valide"]


# --------------------------------------------------------------------------- #
# Les trois cas catalogués : règle absolue (tuiles posées, validité) + coût
# ramené au niveau du coup minimal de référence.
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("cas_id", [
    "coupure_suite_1", "coupure_suite_minimale", "echange_identique_1",
])
def test_nettoyage_ramene_au_cout_minimal_sans_rien_perdre(cas_id):
    cas = _cas(cas_id)
    avant = cas["plateau_avant"]
    reel = cas["plateau_apres_reel"]
    minimal = cas["plateau_apres_minimal"]

    nettoye = nettoyer_coup_geometrique(avant, reel)

    # Règle absolue de l'issue : mêmes tuiles posées (mêmes identifiants),
    # plateau valide.
    assert _ids(nettoye) == _ids(reel)
    assert _plateau_valide(nettoye)

    # Le coût de perturbation « humain » doit être ramené à celui du coup
    # minimal de référence (jamais pire que le coup réel, jamais besoin
    # d'être meilleur que le minimum documenté).
    cout_reel = cout_perturbation_humain(avant, reel)
    cout_nettoye = cout_perturbation_humain(avant, nettoye)
    cout_minimal = cout_perturbation_humain(avant, minimal)
    assert cout_nettoye == cout_minimal
    assert cout_nettoye <= cout_reel


@pytest.mark.parametrize("cas_id", ["coupure_suite_1", "coupure_suite_minimale"])
def test_plus_aucune_suite_coupee_detectee_apres_nettoyage(cas_id):
    cas = _cas(cas_id)
    avant = cas["plateau_avant"]
    nettoye = nettoyer_coup_geometrique(avant, cas["plateau_apres_reel"])
    assert detecter_suites_coupees_sans_besoin(avant, nettoye) == []


def test_plus_aucun_echange_identique_detecte_apres_nettoyage():
    cas = _cas("echange_identique_1")
    avant = cas["plateau_avant"]
    nettoye = nettoyer_coup_geometrique(avant, cas["plateau_apres_reel"])
    assert detecter_echanges_identiques(avant, nettoye) == []


# --------------------------------------------------------------------------- #
# Garde-fous géométriques : jamais une fusion/un échange hors de propos.
# --------------------------------------------------------------------------- #

def test_fusion_suites_ignore_une_paire_deja_separee_et_non_touchee():
    """Deux suites déjà séparées AVANT ce coup, ni l'une ni l'autre touchée :
    les fusionner produirait, côté description_coup, un faux « plusieurs
    combinaisons d'avant fusionnent en une » que le moteur ne sait pas
    décrire correctement (texte erroné) — jamais nécessaire de toute façon."""
    suite_a = [{"id": "r3", "valeur": 3, "couleur": "rouge", "est_joker": False},
              {"id": "r4", "valeur": 4, "couleur": "rouge", "est_joker": False},
              {"id": "r5", "valeur": 5, "couleur": "rouge", "est_joker": False}]
    suite_b = [{"id": "r6", "valeur": 6, "couleur": "rouge", "est_joker": False},
              {"id": "r7", "valeur": 7, "couleur": "rouge", "est_joker": False},
              {"id": "r8", "valeur": 8, "couleur": "rouge", "est_joker": False}]
    plateau_avant = [suite_a, suite_b]
    plateau_apres = [suite_a, suite_b]
    nettoye = _fusionner_suites_adjacentes(plateau_avant, plateau_apres)
    assert len(nettoye) == 2


def test_fusion_suites_fusionne_quand_une_des_deux_a_ete_touchee():
    suite_a_avant = [{"id": f"r{v}", "valeur": v, "couleur": "rouge",
                     "est_joker": False} for v in range(3, 9)]  # 3..8
    plateau_avant = [suite_a_avant]
    # Le coup a coupé la suite en 3-4-5 et 6-7-8, sans aucun besoin.
    suite_1 = suite_a_avant[:3]
    suite_2 = suite_a_avant[3:]
    nettoye = _fusionner_suites_adjacentes(plateau_avant, [suite_1, suite_2])
    assert len(nettoye) == 1
    assert sorted(t["id"] for t in nettoye[0]) == [f"r{v}" for v in range(3, 9)]


def test_echange_ne_touche_jamais_une_tuile_de_la_main():
    """L'échange ne doit jamais permuter un identifiant de la MAIN : seules
    deux tuiles déjà posées sur le plateau avant ce coup peuvent échanger
    leurs identifiants."""
    plateau_avant = [[{"id": "b11_a", "valeur": 11, "couleur": "bleu", "est_joker": False},
                      {"id": "n11", "valeur": 11, "couleur": "noir", "est_joker": False},
                      {"id": "j11", "valeur": 11, "couleur": "jaune", "est_joker": False}]]
    # Une seule tuile bleu-11 préexistante : rien à échanger avec une tuile
    # de la main de même aspect, même si elle apparaît dans le résultat.
    main_b11 = {"id": "b11_main", "valeur": 11, "couleur": "bleu", "est_joker": False}
    plateau_apres = [[main_b11,
                      {"id": "n11", "valeur": 11, "couleur": "noir", "est_joker": False},
                      {"id": "j11", "valeur": 11, "couleur": "jaune", "est_joker": False}]]
    nettoye = _corriger_echanges_identiques(plateau_avant, plateau_apres)
    assert _ids(nettoye) == _ids(plateau_apres)


# --------------------------------------------------------------------------- #
# Branchement dans ia.jouer_niveau_bride.
# --------------------------------------------------------------------------- #

def test_jouer_niveau_bride_nettoie_le_coup_final(monkeypatch):
    cas = _cas("coupure_suite_minimale")
    etat = {
        "plateau": cas["plateau_avant"],
        "joueurs": [{"nom": "Bot", "est_ia": True, "niveau": "Expert",
                     "chevalet": cas["main"], "mise_initiale_faite": True}],
        "config": {"mise_initiale_min": 30, "graine_ia": 0},
        "manche_numero": 1, "tour_numero": 0,
    }
    coup_brut = {"action": "jouer",
                "ids_tuiles": [t["id"] for t in cas["main"]],
                "nouveau_plateau": cas["plateau_apres_reel"]}

    monkeypatch.setattr(ia, "_coup_selon_perturbation",
                        lambda *a, **k: dict(coup_brut))

    res = ia.jouer_niveau_bride(etat, 0, "Expert")

    assert res["action"] == "jouer"
    assert sorted(res["ids_tuiles"]) == sorted(coup_brut["ids_tuiles"])
    assert detecter_suites_coupees_sans_besoin(
        cas["plateau_avant"], res["nouveau_plateau"]) == []


def test_jouer_niveau_bride_ne_nettoie_pas_avant_la_mise_initiale(monkeypatch):
    """Avant la mise initiale, le plateau (hors tuiles de la main) ne doit
    jamais être touché : le nettoyage géométrique est sauté entièrement."""
    cas = _cas("coupure_suite_minimale")
    etat = {
        "plateau": cas["plateau_avant"],
        "joueurs": [{"nom": "Bot", "est_ia": True, "niveau": "Expert",
                     "chevalet": cas["main"], "mise_initiale_faite": False}],
        "config": {"mise_initiale_min": 30, "graine_ia": 0},
        "manche_numero": 1, "tour_numero": 0,
    }
    coup_brut = {"action": "jouer",
                "ids_tuiles": [t["id"] for t in cas["main"]],
                "nouveau_plateau": cas["plateau_apres_reel"]}
    monkeypatch.setattr(ia, "_coup_selon_perturbation",
                        lambda *a, **k: dict(coup_brut))

    res = ia.jouer_niveau_bride(etat, 0, "Expert")

    assert res["nouveau_plateau"] == coup_brut["nouveau_plateau"]
