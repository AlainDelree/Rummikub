"""Tests de l'échelle des cinq niveaux et de l'affaiblissement paramétré
(issue #213) : perturbation maximale, taux d'oubli, reproductibilité, repli
sans dépendances, et compatibilité du niveau retiré « Champion du Monde »
(issue #235).
"""

import copy
import json
import math
from itertools import pairwise
from pathlib import Path

import pytest

from rummikub.config import NIVEAUX
from rummikub.moteur import ia, niveaux
from rummikub.moteur.ia import (
    NIVEAUX_IA,
    SOLVEUR_AVANCE,
    SOLVEUR_EXACT,
    SOLVEUR_RECHERCHE,
    _coup_selon_perturbation,
    jouer_ia,
    jouer_niveau_bride,
)
from rummikub.moteur.partie import creer_partie
from rummikub.moteur.solveur import mesurer_perturbation
from rummikub.moteur.tuiles import tuile_depuis_dict
from rummikub.moteur.validation import valider_plateau

_DONNEES = Path(__file__).resolve().parent / "donnees"


class _RngFixe:
    """RNG factice : ``random()`` renvoie toujours ``valeur`` (pour forcer ou
    empêcher le déclenchement de l'oubli de façon déterministe)."""
    def __init__(self, valeur):
        self.valeur = valeur

    def random(self):
        return self.valeur


def _partie_2j(niveau="Débutant", graine_ia=None):
    return creer_partie(
        [{"nom": "Humain", "est_ia": False, "niveau": None},
         {"nom": "Bot", "est_ia": True, "niveau": niveau}],
        {"nb_manches": 1, "valeur_joker_penalite": 30,
         "mise_initiale_min": 30, "graine_ia": graine_ia})


def _etat_joker_recuperable(niveau="Facile"):
    """Plateau : suite rouge 4-5-(joker). La récupération du joker (coup riche,
    4 tuiles) exige de RÉARRANGER le plateau ; l'extension par le rouge 7 (1
    tuile) ne déplace rien. Repris de tests/test_ia.py."""
    etat = _partie_2j(niveau)
    etat["index_joueur_actuel"] = 1
    bot = etat["joueurs"][1]
    bot["mise_initiale_faite"] = True
    etat["plateau"] = [[
        {"id": "rouge_4_a", "valeur": 4, "couleur": "rouge", "est_joker": False},
        {"id": "rouge_5_a", "valeur": 5, "couleur": "rouge", "est_joker": False},
        {"id": "joker_1", "valeur": None, "couleur": None, "est_joker": True},
    ]]
    bot["chevalet"] = [
        {"id": "rouge_6_b", "valeur": 6, "couleur": "rouge", "est_joker": False},
        {"id": "noir_9_a", "valeur": 9, "couleur": "noir", "est_joker": False},
        {"id": "bleu_9_a", "valeur": 9, "couleur": "bleu", "est_joker": False},
        {"id": "rouge_7_a", "valeur": 7, "couleur": "rouge", "est_joker": False},
    ]
    return etat


# --------------------------------------------------------------------------- #
# L'échelle et le nouveau niveau
# --------------------------------------------------------------------------- #

def test_echelle_a_cinq_niveaux():
    assert NIVEAUX == ["Débutant", "Facile", "Intermédiaire", "Avancé",
                       "Expert"]
    assert list(NIVEAUX_IA) == NIVEAUX
    assert set(niveaux.BRIDAGES) == set(NIVEAUX)


def test_bridages_monotones_du_plus_faible_au_plus_fort():
    """Cohérence de l'échelle calibrée par duels (#267, méthode #240) : du
    niveau le plus FAIBLE au plus FORT (ordre de ``config.NIVEAUX``), la
    perturbation permise ne DÉCROÎT jamais (``None`` = ∞ = le solveur complet,
    le plus fort) et le taux d'oubli ne CROÎT jamais. Autrement dit, un
    niveau plus fort est TOUJOURS au moins aussi peu bridé que le niveau
    juste en dessous."""
    def perturbation_cle(b):
        return math.inf if b.perturbation_max is None else b.perturbation_max

    du_faible_au_fort = [niveaux.BRIDAGES[n] for n in NIVEAUX]
    perturbations = [perturbation_cle(b) for b in du_faible_au_fort]
    oublis = [b.taux_oubli for b in du_faible_au_fort]

    # Perturbation permise NON DÉCROISSANTE (le fort voit au moins aussi loin).
    assert perturbations == sorted(perturbations), perturbations
    # Taux d'oubli NON CROISSANT (le fort oublie au plus autant que le faible).
    assert oublis == sorted(oublis, reverse=True), oublis
    # Depuis #267, Avancé n'est PLUS identique à Expert : Avancé est un
    # solveur un-tour bridé (perturbation 6), seul Expert joue le solveur
    # complet.
    assert not niveaux.BRIDAGES["Avancé"].complet
    assert niveaux.BRIDAGES["Expert"].complet


def test_reglages_calibres_267():
    """Épingle les cinq réglages retenus par la campagne de calibration par
    duels (issue #267, méthode #240, résultats dans docs/contexte/
    niveaux_ia_calibrage.md) et vérifie que chaque niveau est strictement plus
    fort que le niveau juste en dessous sur AU MOINS un des deux leviers
    (perturbation plus grande, ou oubli plus faible), Expert au sommet de
    l'échelle (seul niveau au solveur complet)."""
    attendus = {
        "Débutant":      niveaux.Bridage(perturbation_max=1, taux_oubli=0.80),
        "Facile":        niveaux.Bridage(perturbation_max=1, taux_oubli=0.40),
        "Intermédiaire": niveaux.Bridage(perturbation_max=3, taux_oubli=0.15,
                                         eviter_don_joker=True),
        "Avancé":        niveaux.Bridage(perturbation_max=6, taux_oubli=0.04,
                                         eviter_don_joker=True),
        "Expert":        niveaux.Bridage(perturbation_max=None, taux_oubli=0.0,
                                         eviter_don_joker=True),
    }
    assert niveaux.BRIDAGES == attendus

    def perturbation_cle(b):
        return math.inf if b.perturbation_max is None else b.perturbation_max

    du_faible_au_fort = [niveaux.BRIDAGES[n] for n in NIVEAUX]
    for faible, fort in pairwise(du_faible_au_fort):
        plus_fort_en_perturbation = perturbation_cle(fort) > perturbation_cle(faible)
        plus_fort_en_oubli = fort.taux_oubli < faible.taux_oubli
        assert plus_fort_en_perturbation or plus_fort_en_oubli

    assert niveaux.BRIDAGES["Expert"].complet
    assert all(not niveaux.BRIDAGES[n].complet for n in NIVEAUX if n != "Expert")


def test_niveau_champion_du_monde_retombe_sur_expert():
    """Compatibilité (issue #235) : « Champion du Monde », niveau retiré,
    ne doit jamais planter — une partie sauvegardée, un réglage ou un
    journal qui le nomme encore est traité EXACTEMENT comme Expert."""
    assert niveaux.niveau_compatible("Champion du Monde") == "Expert"
    assert niveaux.bridage_pour("Champion du Monde") == niveaux.BRIDAGES["Expert"]
    etat = _partie_2j("Champion du Monde")
    etat["index_joueur_actuel"] = 1
    res = jouer_ia(etat, 1)
    assert res["action"] in ("jouer", "piocher", "passer")


def test_niveau_inconnu_retombe_debutant():
    # Une partie sauvegardée avec un libellé disparu reste jouable.
    assert niveaux.bridage_pour("Niveau fantôme") is niveaux.BRIDAGES["Débutant"]
    etat = _partie_2j("Niveau fantôme")
    etat["index_joueur_actuel"] = 1
    res = jouer_ia(etat, 1)
    assert res["action"] in ("jouer", "piocher", "passer")


# --------------------------------------------------------------------------- #
# Paramètre : perturbation maximale du plateau
# --------------------------------------------------------------------------- #

def test_perturbation_max_nulle_ne_deplace_aucune_tuile():
    etat = _etat_joker_recuperable()
    coup = _coup_selon_perturbation(etat, 1, perturbation_max=0,
                                    budget_temps=None, on_repli=None)
    assert coup["action"] == "jouer"
    # L'extension simple (rouge 7), aucune recomposition du plateau.
    assert set(coup["ids_tuiles"]) == {"rouge_7_a"}
    deplacees, _ = mesurer_perturbation(etat["plateau"], coup["nouveau_plateau"])
    assert deplacees == 0


def test_perturbation_max_illimitee_recupere_le_joker():
    etat = _etat_joker_recuperable()
    coup = _coup_selon_perturbation(etat, 1, perturbation_max=None,
                                    budget_temps=None, on_repli=None)
    assert coup["action"] == "jouer"
    # Sans limite, le solveur complet récupère le joker (4 tuiles posées).
    assert set(coup["ids_tuiles"]) == {
        "rouge_6_b", "noir_9_a", "bleu_9_a", "rouge_7_a"}


@pytest.mark.parametrize("pmax", [0, 1, 2, 3, 5])
def test_perturbation_respecte_la_borne(pmax):
    """Quelle que soit la borne, le coup choisi ne déplace jamais plus de
    ``pmax`` tuiles du plateau (soit le coup sans réarrangement, 0 déplacée,
    soit le coup complet s'il tient dans la borne)."""
    etat = _etat_joker_recuperable()
    coup = _coup_selon_perturbation(etat, 1, perturbation_max=pmax,
                                    budget_temps=None, on_repli=None)
    if coup["action"] == "jouer":
        deplacees, _ = mesurer_perturbation(etat["plateau"],
                                            coup["nouveau_plateau"])
        assert deplacees <= pmax
        plateau = [[tuile_depuis_dict(d) for d in c]
                   for c in coup["nouveau_plateau"]]
        assert valider_plateau(plateau)["valide"]


def test_coup_sans_rearrangement_calcule_seulement_si_necessaire(monkeypatch):
    """Issue #257 : ``_coup_sans_rearrangement`` (une résolution complète du
    solveur exact) ne doit être calculé QUE s'il sert vraiment en repli —
    jamais par avance. Avant #257, il était systématiquement calculé AVANT
    même de savoir si le coup complet tiendrait dans la borne, gaspillant une
    résolution à chaque tour dans le cas le plus fréquent (voir
    docs/contexte/ia_anti_don_joker.md et le profil de l'issue : sur un gros
    plateau, cette résolution coûte jusqu'à plusieurs secondes)."""
    etat = _etat_joker_recuperable()
    appels = []
    original = ia._coup_sans_rearrangement

    def _espion(etat_, idx_):
        appels.append((etat_, idx_))
        return original(etat_, idx_)

    monkeypatch.setattr(ia, "_coup_sans_rearrangement", _espion)

    # Cas fréquent : le coup complet déplace 1 tuile (voir
    # test_perturbation_max_illimitee_recupere_le_joker), qui tient dans une
    # borne de 5 — le coup sans réarrangement n'est alors JAMAIS calculé.
    coup = _coup_selon_perturbation(etat, 1, perturbation_max=5,
                                    budget_temps=None, on_repli=None)
    assert coup["action"] == "jouer"
    assert appels == [], (
        "le coup sans réarrangement a été calculé alors que le coup complet "
        "tenait déjà dans la borne de perturbation (résolution gaspillée)")

    # Cas de repli : si la perturbation mesurée dépasse la borne, le coup
    # sans réarrangement DOIT être calculé (une seule fois) pour y retomber.
    monkeypatch.setattr(ia, "mesurer_perturbation", lambda *a, **k: (999, 999))
    coup_repli = _coup_selon_perturbation(etat, 1, perturbation_max=5,
                                          budget_temps=None, on_repli=None)
    assert len(appels) == 1, (
        "le coup sans réarrangement aurait dû être calculé exactement une "
        "fois, en repli, puisque la perturbation mesurée dépasse la borne")
    assert coup_repli["action"] == "jouer"
    assert set(coup_repli["ids_tuiles"]) == {"rouge_7_a"}


# --------------------------------------------------------------------------- #
# Paramètre : taux d'oubli
# --------------------------------------------------------------------------- #

def test_oubli_declenche_pioche_coup_non_gagnant(monkeypatch):
    # Depuis #217, Facile a une perturbation de 1 : sur cette donne, la
    # récupération du joker (coup riche de 4 tuiles) VIDE la main (coup gagnant,
    # jamais oublié). On épingle donc la perturbation à 0 pour que le seul coup
    # disponible reste l'extension d'une tuile (NON gagnante) et vérifier que
    # l'oubli la fait piocher — c'est le MÉCANISME d'oubli qu'on teste ici, pas
    # le réglage de Facile (voir test_oubli_100pct_pioche_toujours, même motif).
    monkeypatch.setitem(niveaux.BRIDAGES, "Facile",
                        niveaux.Bridage(perturbation_max=0, taux_oubli=0.30))
    etat = _etat_joker_recuperable("Facile")  # main de 4 tuiles, coup non gagnant
    coup = jouer_niveau_bride(etat, 1, "Facile", rng=_RngFixe(0.0))
    assert coup["action"] == "piocher"
    assert coup.get("oubli") is True


def test_sans_oubli_le_coup_est_joue():
    etat = _etat_joker_recuperable("Facile")
    coup = jouer_niveau_bride(etat, 1, "Facile", rng=_RngFixe(0.999))
    assert coup["action"] == "jouer"


def test_oubli_100pct_pioche_toujours(monkeypatch):
    monkeypatch.setitem(niveaux.BRIDAGES, "Facile",
                        niveaux.Bridage(perturbation_max=0, taux_oubli=1.0))
    etat = _etat_joker_recuperable("Facile")
    # Main de 4 tuiles, coup non gagnant → oubli effectif > 0, tirage 0.0 → pioche.
    coup = jouer_niveau_bride(etat, 1, "Facile", rng=_RngFixe(0.0))
    assert coup["action"] == "piocher"


def test_coup_gagnant_jamais_oublie(monkeypatch):
    """Un coup qui vide le chevalet n'est jamais oublié, même à 100 % d'oubli."""
    monkeypatch.setitem(niveaux.BRIDAGES, "Débutant",
                        niveaux.Bridage(perturbation_max=None, taux_oubli=1.0))
    etat = _partie_2j("Débutant")
    etat["index_joueur_actuel"] = 1
    bot = etat["joueurs"][1]
    bot["mise_initiale_faite"] = True
    etat["plateau"] = []
    # Main = exactement un groupe de 3 → le poser vide le chevalet (victoire).
    bot["chevalet"] = [
        {"id": "rouge_7_a", "valeur": 7, "couleur": "rouge", "est_joker": False},
        {"id": "bleu_7_a", "valeur": 7, "couleur": "bleu", "est_joker": False},
        {"id": "noir_7_a", "valeur": 7, "couleur": "noir", "est_joker": False},
    ]
    coup = jouer_niveau_bride(etat, 1, "Débutant", rng=_RngFixe(0.0))
    assert coup["action"] == "jouer"
    assert set(coup["ids_tuiles"]) == {"rouge_7_a", "bleu_7_a", "noir_7_a"}


def test_oubli_decroit_quand_la_main_est_petite():
    # Jamais d'oubli avec une seule tuile en main, quel que soit le taux.
    assert niveaux.taux_oubli_effectif(0.9, 1) == 0.0
    # Plein taux au-dessus du seuil, décroissance linéaire en dessous.
    assert niveaux.taux_oubli_effectif(0.3, niveaux.SEUIL_OUBLI) == pytest.approx(0.3)
    assert niveaux.taux_oubli_effectif(0.3, 4) < 0.3


# --------------------------------------------------------------------------- #
# Reproductibilité sous graine
# --------------------------------------------------------------------------- #

def test_reproductibilite_meme_graine():
    etat = _partie_2j("Intermédiaire", graine_ia=12345)
    etat["index_joueur_actuel"] = 1
    etat["joueurs"][1]["mise_initiale_faite"] = True
    r1 = jouer_ia(copy.deepcopy(etat), 1)
    r2 = jouer_ia(copy.deepcopy(etat), 1)
    assert r1["action"] == r2["action"]
    assert r1.get("ids_tuiles") == r2.get("ids_tuiles")


# --------------------------------------------------------------------------- #
# Expert atteint le maximum exact
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("fichier", [
    "reference_victoire_manquee_ines_tour85.json",
    "cas_expert_coup_simple_david_tour31.json",
])
def test_expert_atteint_le_maximum_exact(fichier):
    cas = json.loads((_DONNEES / fichier).read_text(encoding="utf-8"))
    etat = cas["etat"]
    idx = cas["idx"]
    etat.setdefault("config", {})["graine_ia"] = 0
    coup = jouer_niveau_bride(etat, idx, "Expert", budget_temps=10.0)
    assert coup["action"] == "jouer"
    assert len(coup["ids_tuiles"]) == cas["attendu_exact_tuiles"]


# --------------------------------------------------------------------------- #
# Repli propre sans highspy / numpy
# --------------------------------------------------------------------------- #

def test_repli_sans_dependances(monkeypatch):
    """Quand le modèle exact est indisponible, les niveaux se replient sans
    erreur sur la recherche arborescente (puis Avancé), et le mécanisme est
    tracé (``solveur`` ≠ ``exact``)."""
    monkeypatch.setattr("rummikub.moteur.solveur_exact.DISPONIBLE", False)
    etat = _etat_joker_recuperable("Expert")
    coup = jouer_niveau_bride(etat, 1, "Expert", rng=_RngFixe(0.999))
    assert coup["action"] in ("jouer", "piocher", "passer")
    if coup["action"] == "jouer":
        assert coup.get("solveur") in (SOLVEUR_RECHERCHE, SOLVEUR_AVANCE)
        assert coup.get("solveur") != SOLVEUR_EXACT
