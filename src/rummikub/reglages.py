import json

from rummikub import config
from rummikub.config import FICHIER_CFG, RACINE_DATA

DEFAUTS = {
    "prenom": "Joueur",
    "avatar_index": 0,
    "mise_initiale_min": 30,
    "valeur_joker_penalite": 30,
    "nb_manches": 1,       # nombre de manches du match (1 à 9, défaut 1 — issue #203)
    "vitesse_ia": "Lente",
    # Vitesse du rejeu à la demande du dernier coup IA (issue #160, échelle
    # décalée vers le bas par #164 : "Lente"/"Moyenne"/"Rapide" sont les mêmes
    # libellés qu'avant #164, mais associés à des multiplicateurs plus lents
    # — voir MULTIPLICATEURS_REJEU_IA dans jeu.js. Une préférence déjà
    # enregistrée sous un de ces 3 libellés reste donc valide telle quelle
    # après la mise à jour, sans conversion de valeur nécessaire.
    "vitesse_rejeu_ia": "Moyenne",
    "ia_auto": False,       # si True, le tour de l'IA se joue seul (sans clic sur "Jouer")
    "mode_reorg": "clic",   # "clic" (appui long + clic) ou "drag" (glisser-déposer)
    "log_parties": False,   # journal de partie (débogage) : voir config.LOG_PARTIES
    # Outil de test (issue #298), jamais visible ni réglable par un joueur
    # ordinaire : si True, affiche en jeu le chevalet de chaque IA (lecture
    # seule). Comme log_parties, pas de case dans les réglages : clé à
    # ajouter à la main dans config.json — voir docs/contexte/
    # coups_rates_bilan.md.
    "voir_main_ia": False,
    # Outil de test (issue #299), distinct de "voir_main_ia" ci-dessus (une
    # partie en conditions réelles ne doit JAMAIS activer "voir_main_ia", qui
    # révèle la main de l'IA ; activer l'un n'active jamais l'autre) : si
    # True, affiche dans le rejeu pas-à-pas d'un coup de l'IA les boutons
    # « Copier le coup »/« Signaler ce coup » (voir ui/web/jeu.js). Jamais de
    # case dans les réglages : clé à ajouter à la main dans config.json —
    # voir docs/contexte/coups_rates_bilan.md.
    "outils_signalement": False,
    "tri_auto": False,      # case "Tri automatique" du chevalet (issue #126/#130)
    "dezoom_auto": True,    # dé-zoom automatique du tapis s'il déborde (issue #104/#135)
}

def charger():
    try:
        cfg = {**DEFAUTS, **json.loads(FICHIER_CFG.read_text("utf-8"))}
    except Exception:
        cfg = dict(DEFAUTS)
    # La préférence log_parties pilote la constante globale config.LOG_PARTIES,
    # lue dynamiquement par persistance/journal.py (via getattr). On la synchronise
    # à chaque chargement de la config utilisateur.
    config.LOG_PARTIES = bool(cfg.get("log_parties", False))
    return cfg

def sauvegarder(data: dict):
    merged = {**charger(), **data}
    RACINE_DATA.mkdir(parents=True, exist_ok=True)
    FICHIER_CFG.write_text(json.dumps(merged, ensure_ascii=False, indent=2), "utf-8")
    return merged
