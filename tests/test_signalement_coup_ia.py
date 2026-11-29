"""Boutons « Copier le coup » / « Signaler ce coup » du rejeu pas-à-pas
(issue #299) : partie back-end.

- ``ui/api.py:jeu_ia_jouer`` expose désormais directement, dans
  ``etat["dernier_coup_ia"]``, le chevalet de l'IA juste avant son coup
  (``main_ia_avant``), les ids des tuiles réellement posées
  (``ids_tuiles_posees``) et le niveau de l'IA (``niveau``) — jusqu'ici
  disponibles uniquement dans le journal de partie (issue #298), donc
  absents si ``log_parties`` est désactivé (cas normal, voir
  reglages.py). Ce test vérifie leur présence et leur contenu exact, SANS
  activer le journal.
- ``ui/api.py:jeu_signaler_coup`` (nouveau) : refuse d'écrire si la clé
  "outils_signalement" de config.json n'est pas active (outil de test,
  jamais actif par défaut, voir reglages.py — distinct de "voir_main_ia"),
  refuse s'il n'y a aucun coup de pose à signaler, et sinon délègue à
  ``persistance/signalements.py:enregistrer_signalement``.
- ``persistance/signalements.py`` : format et emplacement du fichier de
  signalements (voir son docstring).
"""

import copy
import json

from rummikub import config
from rummikub import reglages as Reglages
from rummikub.persistance import signalements as Signalements
from rummikub.persistance import stockage as Stockage
from rummikub.ui.api import Api


class _FakeApp:
    def __init__(self, etat):
        self.etat_jeu = etat


def _tuile(id_, valeur, couleur, est_joker=False):
    return {"id": id_, "valeur": valeur, "couleur": couleur, "est_joker": est_joker}


def _etat_tour_ia(chevalet_ia, plateau, niveau="Expert", pioche=None,
                   dernier_coup_ia=None):
    return {
        "id": "partie_test", "phase": "jeu", "tour_numero": 5,
        "index_joueur_actuel": 0,
        "joueurs": [
            {"nom": "Clara", "est_ia": True, "niveau": niveau,
             "chevalet": chevalet_ia, "mise_initiale_faite": True,
             "score_manche": 0, "score_cumul": 0},
            {"nom": "Alain", "est_ia": False, "chevalet": [],
             "mise_initiale_faite": True, "score_manche": 0, "score_cumul": 0},
        ],
        "pioche": pioche or [],
        "plateau": plateau,
        "plateau_debut_tour": None, "chevalet_debut_tour": [], "index_debut_tour": 0,
        "tour_debut_tour": 5, "historique": [], "dernier_coup_ia": dernier_coup_ia,
        "manche_terminee": False, "gagnant_manche_index": None,
        "config": {"nb_manches": 1, "valeur_joker_penalite": 30, "mise_initiale_min": 30},
    }


# ======================================= dernier_coup_ia : nouveaux champs

def test_dernier_coup_ia_porte_main_avant_ids_poses_et_niveau(monkeypatch):
    """Ces champs doivent être présents même si le journal de débogage est
    désactivé (cas normal d'un joueur ordinaire) : contrairement au journal
    (issue #298), ils ne dépendent d'aucun réglage."""
    monkeypatch.setattr(config, "LOG_PARTIES", False)
    monkeypatch.setattr(Stockage, "sauvegarder_partie", lambda etat: None)

    r5, r6, r7 = _tuile("r5", 5, "rouge"), _tuile("r6", 6, "rouge"), _tuile("r7", 7, "rouge")
    r8 = _tuile("r8", 8, "rouge")
    filler = _tuile("noir_1_a", 1, "noir")
    plateau_avant = [[r5, r6, r7]]
    etat = _etat_tour_ia([r8, filler], plateau_avant, niveau="Avancé")

    import rummikub.moteur.ia as ia_module
    monkeypatch.setattr(ia_module, "jouer_ia", lambda etat, idx: {
        "action": "jouer", "ids_tuiles": ["r8"],
        "nouveau_plateau": [[r5, r6, r7, r8]],
    })

    api = Api(_FakeApp(etat))
    res = api.jeu_ia_jouer()
    assert res["ok"] is True

    coup = res["etat"]["dernier_coup_ia"]
    assert coup["nom"] == "Clara"
    assert coup["niveau"] == "Avancé"
    assert coup["main_ia_avant"] == [r8, filler]
    assert coup["ids_tuiles_posees"] == ["r8"]
    assert coup["plateau_avant"] == plateau_avant
    assert coup["plateau_apres"] == [[r5, r6, r7, r8]]


def test_dernier_coup_ia_pioche_ids_tuiles_posees_vide(monkeypatch):
    monkeypatch.setattr(config, "LOG_PARTIES", False)
    monkeypatch.setattr(Stockage, "sauvegarder_partie", lambda etat: None)

    main_ia = [_tuile("noir_1_a", 1, "noir")]
    main_ia_attendue = copy.deepcopy(main_ia)  # piocher() mute le chevalet en place
    etat = _etat_tour_ia(main_ia, [], pioche=[_tuile("r2", 2, "rouge")])

    import rummikub.moteur.ia as ia_module
    monkeypatch.setattr(ia_module, "jouer_ia", lambda etat, idx: {
        "action": "piocher", "ids_tuiles": [], "nouveau_plateau": [],
    })

    api = Api(_FakeApp(etat))
    res = api.jeu_ia_jouer()
    assert res["ok"] is True
    coup = res["etat"]["dernier_coup_ia"]
    assert coup["ids_tuiles_posees"] == []
    assert coup["main_ia_avant"] == main_ia_attendue


# ======================================= jeu_signaler_coup

def _coup_pose(nom="Clara", niveau="Expert"):
    r5, r6, r7 = _tuile("r5", 5, "rouge"), _tuile("r6", 6, "rouge"), _tuile("r7", 7, "rouge")
    r8 = _tuile("r8", 8, "rouge")
    filler = _tuile("noir_1_a", 1, "noir")
    return {
        "type": "pose", "nom": nom, "niveau": niveau, "joueur_index": 0,
        "plateau_avant": [[r5, r6, r7]],
        "plateau_apres": [[r5, r6, r7, r8]],
        "main_ia_avant": [r8, filler],
        "ids_tuiles_posees": ["r8"],
        "etapes": [{"titre": ""}],
    }


def _config_outils_signalement(monkeypatch, tmp_path, actif):
    fichier_cfg = tmp_path / "config.json"
    fichier_cfg.write_text(json.dumps({"outils_signalement": actif}), "utf-8")
    # reglages.py importe FICHIER_CFG par valeur (``from rummikub.config
    # import FICHIER_CFG``) : patcher config.FICHIER_CFG seul ne suffit pas,
    # il faut aussi patcher la référence locale au module reglages.
    monkeypatch.setattr(Reglages, "FICHIER_CFG", fichier_cfg)
    monkeypatch.setattr(config, "FICHIER_CFG", fichier_cfg)
    monkeypatch.setattr(config, "RACINE_DATA", tmp_path)


def test_signaler_coup_refuse_si_option_desactivee(tmp_path, monkeypatch):
    _config_outils_signalement(monkeypatch, tmp_path, actif=False)
    etat = _etat_tour_ia([], [], dernier_coup_ia=_coup_pose())
    api = Api(_FakeApp(etat))
    res = api.jeu_signaler_coup()
    assert res["ok"] is False
    assert not Signalements.fichier_signalements().exists()


def test_signaler_coup_refuse_si_aucun_coup_de_pose(tmp_path, monkeypatch):
    _config_outils_signalement(monkeypatch, tmp_path, actif=True)
    etat = _etat_tour_ia([], [], dernier_coup_ia=None)
    api = Api(_FakeApp(etat))
    assert api.jeu_signaler_coup()["ok"] is False

    etat2 = _etat_tour_ia([], [], dernier_coup_ia={"type": "piocher"})
    api2 = Api(_FakeApp(etat2))
    assert api2.jeu_signaler_coup()["ok"] is False


def test_signaler_coup_ecrit_un_enregistrement_valide(tmp_path, monkeypatch):
    _config_outils_signalement(monkeypatch, tmp_path, actif=True)
    coup = _coup_pose(nom="Clara", niveau="Expert")
    etat = _etat_tour_ia([], [], dernier_coup_ia=coup)
    etat["id"] = "partie_42"

    api = Api(_FakeApp(etat))
    res = api.jeu_signaler_coup()
    assert res["ok"] is True
    chemin = Signalements.fichier_signalements()
    assert str(chemin) == res["chemin"]
    assert chemin.parent == tmp_path

    lignes = chemin.read_text("utf-8").splitlines()
    assert len(lignes) == 1
    entree = json.loads(lignes[0])
    assert entree["partie_id"] == "partie_42"
    assert entree["nom_ia"] == "Clara"
    assert entree["niveau_ia"] == "Expert"
    assert entree["plateau_avant"] == coup["plateau_avant"]
    assert entree["plateau_apres"] == coup["plateau_apres"]
    assert entree["main_ia_avant"] == coup["main_ia_avant"]
    assert entree["tuiles_posees"] == [coup["main_ia_avant"][0]]  # r8 seul
    assert entree["nb_etapes_pas_a_pas"] == 1
    assert "date" in entree


def test_signaler_coup_deux_fois_ajoute_deux_lignes_sans_ecraser(tmp_path, monkeypatch):
    _config_outils_signalement(monkeypatch, tmp_path, actif=True)
    etat = _etat_tour_ia([], [], dernier_coup_ia=_coup_pose(nom="Clara"))
    api = Api(_FakeApp(etat))
    api.jeu_signaler_coup()

    etat["dernier_coup_ia"] = _coup_pose(nom="Bruno")
    api.jeu_signaler_coup()

    lignes = Signalements.fichier_signalements().read_text("utf-8").splitlines()
    assert len(lignes) == 2
    assert json.loads(lignes[0])["nom_ia"] == "Clara"
    assert json.loads(lignes[1])["nom_ia"] == "Bruno"


def test_outils_signalement_absent_de_la_config_par_defaut():
    """Un joueur ordinaire, qui n'a jamais touché à config.json, ne doit
    jamais voir cette clé active (cohérence avec voir_main_ia, #298)."""
    assert Reglages.DEFAUTS["outils_signalement"] is False
