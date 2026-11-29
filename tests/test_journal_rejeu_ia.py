"""Rejeu direct d'un tour d'IA depuis le journal (issue #298).

Avant cette issue, retrouver le plateau et la main d'une IA juste AVANT un
coup exigeait de relire l'entrée PRÉCÉDENTE du même journal (voir le
docstring de ``persistance/journal.py`` et ``persistance/coups_rates.py``) —
impossible pour la toute première action d'un fichier. ``ui/api.py:
jeu_ia_jouer`` enregistre désormais directement, pour un tour d'IA
uniquement, ``plateau_avant``, ``main_ia_avant`` et ``ids_tuiles_posees`` :
ce test vérifie leur présence et leur contenu exact pour une pose et pour
une pioche, et leur absence pour un coup humain (inchangé, issue #201/#211).
"""

import copy
import json

from rummikub import config
from rummikub.persistance import journal as Journal
from rummikub.persistance import stockage as Stockage
from rummikub.ui.api import Api


class _FakeApp:
    def __init__(self, etat):
        self.etat_jeu = etat


def _tuile(id_, valeur, couleur, est_joker=False):
    return {"id": id_, "valeur": valeur, "couleur": couleur, "est_joker": est_joker}


def _etat_tour_ia(chevalet_ia, plateau, pioche=None):
    return {
        "id": "partie_test", "phase": "jeu", "tour_numero": 5,
        "index_joueur_actuel": 0,
        "joueurs": [
            {"nom": "Bot", "est_ia": True, "niveau": "Expert",
             "chevalet": chevalet_ia, "mise_initiale_faite": True,
             "score_manche": 0, "score_cumul": 0},
            {"nom": "Alain", "est_ia": False, "chevalet": [],
             "mise_initiale_faite": True, "score_manche": 0, "score_cumul": 0},
        ],
        "pioche": pioche or [],
        "plateau": plateau,
        "plateau_debut_tour": None, "chevalet_debut_tour": [], "index_debut_tour": 0,
        "tour_debut_tour": 5, "historique": [], "dernier_coup_ia": None,
        "manche_terminee": False, "gagnant_manche_index": None,
        "config": {"nb_manches": 1, "valeur_joker_penalite": 30, "mise_initiale_min": 30},
    }


def _derniere_action(tmp_path):
    fichiers = list((tmp_path / "logs_parties").glob("partie_*.json"))
    assert len(fichiers) == 1
    journal = json.loads(fichiers[0].read_text(encoding="utf-8"))
    return journal["actions"][-1]


def test_pose_ia_enregistre_plateau_et_main_avant_plus_coup_joue(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RACINE_DATA", tmp_path)
    monkeypatch.setattr(config, "LOG_PARTIES", True)
    monkeypatch.setattr(Journal, "_journaux", {})
    monkeypatch.setattr(Stockage, "sauvegarder_partie", lambda etat: None)

    r5, r6, r7 = _tuile("r5", 5, "rouge"), _tuile("r6", 6, "rouge"), _tuile("r7", 7, "rouge")
    r8 = _tuile("r8", 8, "rouge")
    filler = _tuile("noir_1_a", 1, "noir")  # reste en main, non joué ce tour.
    plateau_avant = [[r5, r6, r7]]

    etat = _etat_tour_ia([r8, filler], plateau_avant)

    # Contrôle total du coup décidé, sans dépendre du solveur réel : l'IA
    # joue r8 pour étendre la suite rouge.
    import rummikub.moteur.ia as ia_module
    monkeypatch.setattr(ia_module, "jouer_ia", lambda etat, idx: {
        "action": "jouer", "ids_tuiles": ["r8"],
        "nouveau_plateau": [[r5, r6, r7, r8]],
    })

    api = Api(_FakeApp(etat))
    res = api.jeu_ia_jouer()
    assert res["ok"] is True

    derniere = _derniere_action(tmp_path)
    assert derniere["action"] == "pose"
    # Le plateau/la main AVANT le coup sont enregistrés tels qu'ils étaient,
    # indépendamment de l'état (déjà muté) au moment de l'écriture.
    assert derniere["plateau_avant"] == plateau_avant
    assert derniere["main_ia_avant"] == [r8, filler]
    assert derniere["ids_tuiles_posees"] == ["r8"]
    # Rejouable : partir de plateau_avant/main_ia_avant et jouer
    # ids_tuiles_posees retombe exactement sur le plateau après coup déjà
    # enregistré (champ "plateau", état après action, inchangé par #298).
    assert derniere["plateau"] == [[r5, r6, r7, r8]]


def test_pioche_ia_enregistre_aussi_main_avant_sans_tuile_posee(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RACINE_DATA", tmp_path)
    monkeypatch.setattr(config, "LOG_PARTIES", True)
    monkeypatch.setattr(Journal, "_journaux", {})
    monkeypatch.setattr(Stockage, "sauvegarder_partie", lambda etat: None)

    main_ia = [_tuile("noir_1_a", 1, "noir")]
    main_ia_attendue = copy.deepcopy(main_ia)  # piocher() mute le chevalet en place
    plateau_avant = []
    etat = _etat_tour_ia(main_ia, plateau_avant, pioche=[_tuile("r2", 2, "rouge")])

    import rummikub.moteur.ia as ia_module
    monkeypatch.setattr(ia_module, "jouer_ia", lambda etat, idx: {
        "action": "piocher", "ids_tuiles": [], "nouveau_plateau": plateau_avant,
    })

    api = Api(_FakeApp(etat))
    res = api.jeu_ia_jouer()
    assert res["ok"] is True

    derniere = _derniere_action(tmp_path)
    assert derniere["action"] == "pioche"
    assert derniere["plateau_avant"] == []
    assert derniere["main_ia_avant"] == main_ia_attendue
    assert derniere["ids_tuiles_posees"] == []


def test_coup_humain_n_a_pas_ces_champs(tmp_path, monkeypatch):
    """Rétrocompatibilité et portée limitée à l'IA (issue #298) : un coup
    HUMAIN n'enregistre aucune des 3 nouvelles clés (comportement inchangé,
    aucune information nouvelle n'est nécessaire pour un coup qu'un joueur a
    lui-même choisi de jouer)."""
    monkeypatch.setattr(config, "RACINE_DATA", tmp_path)
    monkeypatch.setattr(config, "LOG_PARTIES", True)
    monkeypatch.setattr(Journal, "_journaux", {})
    monkeypatch.setattr(Stockage, "sauvegarder_partie", lambda etat: None)

    etat = {
        "id": "partie_test_h", "phase": "jeu", "tour_numero": 1,
        "index_joueur_actuel": 0,
        "joueurs": [
            {"nom": "Alain", "est_ia": False, "chevalet": [],
             "mise_initiale_faite": True, "score_manche": 0, "score_cumul": 0},
            {"nom": "Bot", "est_ia": True, "niveau": "Expert", "chevalet": [],
             "mise_initiale_faite": True, "score_manche": 0, "score_cumul": 0},
        ],
        "pioche": [_tuile("r2", 2, "rouge")],
        "plateau": [],
        "plateau_debut_tour": None, "chevalet_debut_tour": [], "index_debut_tour": 0,
        "tour_debut_tour": 1, "historique": [], "dernier_coup_ia": None,
        "manche_terminee": False, "gagnant_manche_index": None,
        "config": {"nb_manches": 1, "valeur_joker_penalite": 30, "mise_initiale_min": 30},
    }
    api = Api(_FakeApp(etat))
    res = api.jeu_piocher()
    assert res["ok"] is True

    derniere = _derniere_action(tmp_path)
    assert derniere["action"] == "pioche"
    assert "plateau_avant" not in derniere
    assert "main_ia_avant" not in derniere
    assert "ids_tuiles_posees" not in derniere
