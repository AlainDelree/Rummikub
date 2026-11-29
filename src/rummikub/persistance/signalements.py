"""Signalement manuel d'un coup de l'IA jugé gaspilleur (issue #299), bouton
« Signaler ce coup » du rejeu pas-à-pas — outil de test, jamais actif pour un
joueur ordinaire (gardé côté ``ui/api.py:jeu_signaler_coup`` par la clé
"outils_signalement" de ``config.json``, voir ``reglages.py`` — distincte de
"voir_main_ia", qui ne doit JAMAIS être activée chez quelqu'un jouant en
conditions réelles).

Chaque signalement est une ligne JSON ajoutée à
``RACINE_DATA/signalements_coups_ia.jsonl`` (format JSON Lines, un objet par
ligne) : à côté du dossier ``logs_parties`` du journal de partie (voir
``persistance/journal.py``), donc dans le même dossier de données
utilisateur aussi bien sous Linux (``~/.local/share/rummikub`` ou
``$XDG_DATA_HOME/rummikub``) que sous Windows (``%APPDATA%\\Rummikub``) —
voir ``config.RACINE_DATA``. Aucune rotation/limite de taille n'est
appliquée (contrairement aux journaux de partie) : le fichier peut grossir
sans borne, chaque ligne restant courte.

Format d'une ligne (un objet JSON) :
    ``date`` (ISO) : horodatage du signalement (pas du coup lui-même).
    ``partie_id`` : identifiant de la partie en cours.
    ``nom_ia``/``niveau_ia`` : identité de l'IA auteur du coup.
    ``plateau_avant``/``plateau_apres`` : même format que le plateau de jeu
    (liste de combinaisons, chaque combinaison une liste de tuiles dict).
    ``main_ia_avant`` : chevalet complet de l'IA juste avant ce coup (liste
    de tuiles dict).
    ``tuiles_posees`` : sous-ensemble de ``main_ia_avant`` réellement posé
    ce coup (liste de tuiles dict, pas seulement des ids — pensé pour rester
    exploitable même sans recharger ``main_ia_avant``).
    ``nb_etapes_pas_a_pas`` : nombre d'étapes du rejeu pas-à-pas condensé
    (mode par défaut, voir ``moteur/description_coup.etapes_coup_ia``).

Pensé pour être relu plus tard par un convertisseur (pas écrit par cette
issue) qui en ferait un cas de test (position de départ, main, coup) pour le
catalogue des pertes de temps de l'IA — voir docs/contexte/
ia_perturbation_tapis.md (issue #295) et son « Comment ajouter un cas ».
"""

import json
from datetime import datetime
from pathlib import Path

from rummikub import config

NOM_FICHIER = "signalements_coups_ia.jsonl"


def fichier_signalements() -> Path:
    return config.RACINE_DATA / NOM_FICHIER


def enregistrer_signalement(etat: dict, coup: dict) -> Path:
    """Ajoute une ligne JSON décrivant ``coup`` (``etat["dernier_coup_ia"]``,
    un coup de type "pose") au fichier de signalements. Crée le dossier/
    fichier si besoin. Contrairement au journal de débogage (``journal.py``),
    une erreur d'écriture ici n'est PAS avalée : un signalement explicitement
    demandé par le joueur doit le prévenir en cas d'échec plutôt que rester
    silencieux — voir l'appelant ``ui/api.py:jeu_signaler_coup``."""
    main_avant = coup.get("main_ia_avant") or []
    ids_posees = set(coup.get("ids_tuiles_posees") or [])
    tuiles_posees = [t for t in main_avant if t.get("id") in ids_posees]
    entree = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "partie_id": etat.get("id"),
        "nom_ia": coup.get("nom"),
        "niveau_ia": coup.get("niveau"),
        "plateau_avant": coup.get("plateau_avant"),
        "main_ia_avant": main_avant,
        "tuiles_posees": tuiles_posees,
        "plateau_apres": coup.get("plateau_apres"),
        "nb_etapes_pas_a_pas": len(coup.get("etapes") or []),
    }
    chemin = fichier_signalements()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "a", encoding="utf-8") as f:
        f.write(json.dumps(entree, ensure_ascii=False) + "\n")
    return chemin
