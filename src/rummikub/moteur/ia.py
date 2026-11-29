"""Intelligence artificielle des adversaires — 5 niveaux de jeu.

Toutes les fonctions de niveau ont la signature ::

    jouer_niveau_X(etat, joueur_index) -> dict

et retournent un dictionnaire d'action ::

    {"action": "jouer"|"piocher"|"passer",
     "ids_tuiles": [str],        # ids des tuiles du chevalet jouées
     "nouveau_plateau": list}    # plateau résultant (list of list of dict)

Le point d'entrée public est :func:`jouer_ia`.

Principe : les fonctions ne modifient JAMAIS l'état ; elles travaillent sur
des copies (objets ``Tuile`` reconstruits) et tout coup ``jouer`` proposé est
revalidé avant d'être renvoyé, de sorte que ``jouer_tour`` ne le rejette
jamais (ce qui, côté UI, provoquerait une boucle infinie du tour IA).
"""

import random
import time

from rummikub.moteur import evaluation_main
from rummikub.moteur import niveaux as _niveaux
from rummikub.moteur.description_coup import nettoyer_coup_geometrique

# ``jokers_libres_sur_plateau`` : réexporté sans usage interne (#286) — importé
# directement depuis ``rummikub.moteur.ia`` par tests/test_ia_anti_don_joker.py.
from rummikub.moteur.jokers import (
    _joker_en_reserve,
    _joker_repris_utilise_avec_main,
    _jokers_recuperables,
    _meilleur_coup_avec_joker,
    _valeur_coup,
    jokers_libres_sur_plateau,  # noqa: F401
    jokers_rendus_libres_par_coup,
)
from rummikub.moteur.partie import plateau_depuis_dict
from rummikub.moteur.recherche_coups import (
    _combos_vers_coup,
    _coup_maximal,
    _coup_scission,
    _to_tuiles,
    trouver_combinaisons_depuis_chevalet,
)
from rummikub.moteur.solveur import (
    PREFERER_SIMPLICITE,
    BudgetDepasse,
    mesurer_perturbation,
    resoudre_coup,
)
from rummikub.moteur.solveur_exact import (
    BudgetExactDepasse,
    SolveurExactIndisponible,
    resoudre_exact,
)

# --------------------------------------------------------------------------- #
# Pioche/passe
# --------------------------------------------------------------------------- #

def _piocher_ou_passer(etat):
    """Pioche s'il reste des tuiles, sinon passe."""
    plateau = etat.get("plateau", [])
    if etat.get("pioche"):
        return {"action": "piocher", "ids_tuiles": [], "nouveau_plateau": plateau}
    return {"action": "passer", "ids_tuiles": [], "nouveau_plateau": plateau}


# --------------------------------------------------------------------------- #
# Les cinq niveaux
# --------------------------------------------------------------------------- #

def jouer_niveau_debutant(etat, idx):
    """Combinaisons pures depuis le chevalet ; choix aléatoire, sinon pioche."""
    joueur = etat["joueurs"][idx]
    resultats = trouver_combinaisons_depuis_chevalet(
        joueur["chevalet"], etat["config"]["mise_initiale_min"],
        joueur["mise_initiale_faite"])
    random.shuffle(resultats)
    for r in resultats:
        coup = _combos_vers_coup(etat, idx, [r])
        if coup:
            return coup
    return _piocher_ou_passer(etat)


def jouer_niveau_facile(etat, idx):
    """Comme débutant, mais pose le plus de tuiles + tente les extensions."""
    coup = _coup_maximal(etat, idx, ordre_points=False)
    if coup:
        return coup
    return _piocher_ou_passer(etat)


def jouer_niveau_intermediaire(etat, idx):
    """Comme facile + priorité aux tuiles de forte valeur (limite les pénalités)."""
    coup = _coup_maximal(etat, idx, ordre_points=True)
    if coup:
        return coup
    return _piocher_ou_passer(etat)


def jouer_niveau_avance(etat, idx):
    """Comme intermédiaire + peut scinder une suite longue pour libérer une
    tuile, et préfère récupérer (échange direct), détacher (extension du
    bout opposé), ou libérer en réduisant un groupe de 4 à 3, un joker
    exploitable du plateau si cela donne un coup plus riche que l'extension
    la plus évidente."""
    coup = _meilleur_coup_avec_joker(etat, idx, ordre_points=True)
    if coup:
        return coup
    coup = _coup_scission(etat, idx)
    if coup:
        return coup
    return _piocher_ou_passer(etat)


BUDGET_TEMPS_EXPERT = 1.5  # secondes ; voir solveur_exact / solveur (#206/#186).

# Plafond de temps pour un TOUR ENTIER (issue #279, étude #277) : chaque appel
# au solveur est borné par BUDGET_TEMPS_EXPERT, mais un même tour peut
# enchaîner plusieurs appels (étape principale, joker utile, échange différé,
# joker libre) qui recevaient CHACUN une échéance neuve — jusqu'à 2,6x le
# budget mesuré en jeu réel (#277). ``jouer_niveau_bride`` fixe désormais UNE
# échéance commune au tout début du tour (``_plafond_tour``, horloge
# monotone), propagée à toutes ces étapes via ``deadline_tour`` : chacune
# calcule son budget local comme le plus petit entre son budget habituel et le
# temps restant avant cette échéance (``_budget_selon_echeance``), au lieu
# d'une échéance neuve à chaque appel. Par défaut deux fois le budget d'un
# appel (3 s avec ``BUDGET_TEMPS_EXPERT`` = 1,5 s) ; suit le budget effectif
# (donc une réduction par les tests/scripts/simulations) et ne peut jamais
# être inférieur à ce budget, pour que la PREMIÈRE étape du tour dispose
# toujours d'un temps utile.
FACTEUR_PLAFOND_TOUR = 2


def _plafond_tour(budget_temps):
    """Plafond de temps du TOUR entier (#279) — voir ``FACTEUR_PLAFOND_TOUR``
    ci-dessus. ``budget_temps is None`` suit ``BUDGET_TEMPS_EXPERT``, comme le
    reste de ce module."""
    budget_effectif = BUDGET_TEMPS_EXPERT if budget_temps is None else budget_temps
    return max(FACTEUR_PLAFOND_TOUR * budget_effectif, budget_effectif)


def _budget_selon_echeance(budget_temps, deadline_tour):
    """Budget local d'un appel au solveur, borné par l'échéance commune du
    tour (#279) : ``budget_temps`` (déjà résolu, jamais ``None`` ici) si
    ``deadline_tour`` vaut ``None`` (compatibilité directe, hors
    ``jouer_niveau_bride``), sinon le plus petit entre ``budget_temps`` et le
    temps restant avant ``deadline_tour`` (horloge monotone). Retourne
    ``None`` si cette échéance est déjà dépassée : aucun nouvel appel au
    solveur ne doit alors être lancé."""
    if deadline_tour is None:
        return budget_temps
    restant = deadline_tour - time.monotonic()
    if restant <= 0:
        return None
    return min(budget_temps, restant)


def _deadline_effective(budget_temps, deadline_tour):
    """Échéance à transmettre à :func:`_coup_sans_tuile_main` (#279) :
    l'échéance commune du tour si elle est fournie, sinon une échéance
    fraîche d'un budget (compatibilité directe, hors ``jouer_niveau_bride`` —
    comportement identique à avant #279 dans ce cas)."""
    if deadline_tour is not None:
        return deadline_tour
    return time.monotonic() + (budget_temps or BUDGET_TEMPS_EXPERT)


# Réglage #206 : Expert joue avec le MODÈLE EXACT (programmation linéaire en
# nombres entiers, ``moteur/solveur_exact.py``), qui pose toujours le plus
# grand nombre de tuiles (y compris les victoires immédiates). ``False`` fige
# Expert sur l'ancienne recherche arborescente (``moteur/solveur.py``), utile
# pour comparer les deux versions par simulation (campagne « avant / après »,
# ``scripts/comparer_niveaux_ia.py --sans-exact``). Lu à l'appel.
UTILISER_SOLVEUR_EXACT = True

# Réglage #211 : évaluation de la main restante comme critère de départage du
# modèle exact (doublons, tuiles de bord, points selon le nombre de manches).
# ``evaluation_main.DEFAUT`` fixe les critères activés PAR DÉFAUT et tous les
# poids (réunis dans ``moteur/evaluation_main.py``). ``active=False`` par
# défaut : Expert départage comme avant #211 tant que la simulation n'a pas
# démontré de gain (voir docs/contexte/pistes_amelioration_ia.md §13). Lu à l'appel.
EVAL_MAIN_DEFAUT = evaluation_main.DEFAUT


def _coup_recherche(etat, idx, budget_temps, preferer_simple):
    """Recherche arborescente conservée comme repli (``solveur.resoudre_coup``,
    #186). Retourne ``(coup | None, timeout_bool)`` ; ``timeout_bool`` est vrai
    si le budget a été dépassé sans qu'aucune branche n'aboutisse."""
    try:
        return resoudre_coup(etat, idx, budget_temps=budget_temps,
                             preferer_simple=preferer_simple), False
    except BudgetDepasse:
        return None, True


def _coup_exact(etat, idx, budget_temps, preferer_simple, eval_config=None):
    """Modèle exact (#206). Ne lève JAMAIS. Retourne ``(statut, charge)`` :

    * ``("coup", coup)`` — un coup optimal a été trouvé ;
    * ``("aucun", None)`` — optimum PROUVÉ : aucune tuile posable (ou mise
      initiale inatteignable). Inutile de lancer la recherche de repli
      (incomplète) après un modèle COMPLET : Expert passe directement à Avancé
      pour décider pioche/passe ;
    * ``("echec", cause_timeout)`` — le modèle n'a pas pu conclure (dépendances
      absentes, budget dépassé sans solution, résultat non valide, erreur) :
      l'appelant se replie sur la recherche arborescente. ``cause_timeout``
      vaut ``True`` pour un dépassement de budget, ``False`` sinon."""
    try:
        res = resoudre_exact(etat, idx, budget_temps=budget_temps,
                             preferer_simple=preferer_simple,
                             eval_config=eval_config)
    except BudgetExactDepasse:
        return "echec", True
    except SolveurExactIndisponible:
        return "echec", False
    except Exception:  # pragma: no cover - filet, ne doit jamais bloquer le jeu
        return "echec", False
    if not res.valide_globalement:
        # Ne devrait jamais arriver (validation + conservation contrôlées) :
        # par prudence, on se replie sur la recherche plutôt que de jouer un
        # coup douteux.
        return "echec", False
    if res.nb_tuiles == 0 or not res.ids_tuiles:
        return "aucun", None
    return "coup", {"action": "jouer", "ids_tuiles": res.ids_tuiles,
                    "nouveau_plateau": res.nouveau_plateau}


# Codes du mécanisme ayant décidé le coup d'Expert, enregistrés dans le journal
# de partie (issue #211, point 5bis) pour que l'analyse puisse exclure/signaler
# les coups joués en repli (le repli est silencieux quand highspy/numpy
# manquent). Libellés lisibles : voir ``LIBELLES_SOLVEUR``.
SOLVEUR_EXACT = "exact"          # modèle exact HiGHS (#206)
SOLVEUR_RECHERCHE = "recherche"  # recherche arborescente de repli (solveur.py)
SOLVEUR_AVANCE = "avance"        # Avancé en dernier repli
# Affaiblissement des niveaux bridés (issue #213) :
SOLVEUR_SANS_REARR = "sans-rearrangement"  # coup sans toucher au plateau (pert. max nulle)

LIBELLES_SOLVEUR = {
    SOLVEUR_EXACT: "modèle exact",
    SOLVEUR_RECHERCHE: "recherche de repli",
    SOLVEUR_AVANCE: "Avancé en repli",
    SOLVEUR_SANS_REARR: "sans réarrangement (bridé)",
}


def _marquer_solveur(coup, code):
    """Annote le coup/action renvoyé par Expert du mécanisme qui l'a décidé
    (#211, 5bis). Tolère ``None`` (aucun coup)."""
    if isinstance(coup, dict):
        coup.setdefault("solveur", code)
    return coup


def _nettoyer_coup_final(etat, idx, coup):
    """Nettoyage géométrique (#300, catalogue docs/contexte/
    ia_perturbation_tapis.md §6) appliqué au tout dernier moment, sur le
    coup FINALEMENT choisi par ``jouer_niveau_bride`` — jamais à un coup
    intermédiaire comparé en interne (gestion du joker), pour qu'il ne
    change jamais la DÉCISION elle-même, seulement sa présentation finale
    (plateau stocké/journalisé, résumé, pas-à-pas, animation). Voir
    ``description_coup.nettoyer_coup_geometrique`` pour le détail et les
    garanties (nombre de tuiles posées et validité jamais affectés).

    Sans effet si l'action n'est pas ``"jouer"``, ou si la mise initiale du
    joueur n'est pas encore faite : avant la mise, le plateau (hors tuiles de
    la main) ne doit JAMAIS être touché (règle du jeu), et le modèle exact
    le gèle déjà intégralement (voir ``solveur_exact.resoudre_exact``) — par
    prudence, aucun nettoyage n'est tenté dans ce cas, même si aucune des
    deux corrections ne devrait en théorie toucher une combinaison gelée."""
    if not (isinstance(coup, dict) and coup.get("action") == "jouer"):
        return coup
    if not etat["joueurs"][idx].get("mise_initiale_faite", True):
        return coup
    coup["nouveau_plateau"] = nettoyer_coup_geometrique(
        etat.get("plateau", []), coup["nouveau_plateau"])
    return coup


def jouer_niveau_expert(etat, idx, budget_temps=None, on_repli=None,
                        preferer_simple=None, utiliser_exact=None,
                        eval_config=None, on_aucun=None, deadline_tour=None):
    """Niveau Expert : joue le coup qui pose le plus grand nombre de tuiles du
    chevalet, en conservant toutes les tuiles du plateau (#206).

    Depuis #206, le coup est calculé par un MODÈLE EXACT (programmation
    linéaire en nombres entiers résolue par HiGHS, ``moteur/solveur_exact.py``),
    qui trouve TOUJOURS le maximum du tour — y compris les victoires immédiates
    et les recombinaisons multi-zones que la recherche arborescente d'avant
    (``moteur/solveur.py``) ratait (Bruno tour 57, Ines tour 85 ; voir le
    rapport de #204). À nombre de tuiles égal, il départage par perturbation
    minimale du plateau (#199), puis points posés, puis économie de jokers.

    **Repli, sans jamais lever ni bloquer le jeu** : si ``highspy``/``numpy``
    est absent, si le budget de temps est dépassé sans solution, ou en cas
    d'erreur, Expert se replie sur la recherche arborescente conservée
    (``solveur.py``), puis sur Avancé. ``on_repli(timeout)``, si fourni, est
    appelé une fois lorsque le modèle exact ne produit pas le coup (``timeout``
    vrai si c'est un dépassement de budget, FAUX pour toute autre cause —
    dépendances absentes ou résultat/erreur invalide, voir
    ``scripts/comparer_niveaux_ia.py`` pour la façon de les distinguer à partir
    de ``solveur_exact.DISPONIBLE``) — uniquement pour la mesure, jamais
    utilisé en jeu normal. ``on_aucun()``, si fourni (#223, point 2), est
    appelé quand le modèle exact PROUVE qu'aucun coup n'est posable — cas
    légitime, distinct d'un repli : Expert reste décidé par le modèle exact,
    qui a simplement conclu qu'il n'y avait rien à jouer.

    ``utiliser_exact`` (``None`` → lit ``UTILISER_SOLVEUR_EXACT``) à ``False``
    rejoue l'ancien comportement (recherche seule) pour la comparaison
    « avant / après ». ``preferer_simple`` et ``budget_temps`` sont transmis
    aux deux moteurs (lus à l'appel pour rester ajustables en simulation).

    ``deadline_tour`` (#279, ``None`` par défaut → comportement inchangé,
    budget local = ``budget_temps``) : échéance commune du TOUR entier
    (horloge monotone), fixée une seule fois par ``jouer_niveau_bride`` et
    transmise ici. Le budget réellement utilisé pour CHAQUE appel (modèle
    exact, puis repli recherche) est alors le plus petit entre
    ``budget_temps`` et le temps restant avant cette échéance
    (``_budget_selon_echeance``) ; si elle est déjà dépassée, AUCUN nouvel
    appel au solveur n'est lancé — repli direct sur Avancé (qui n'appelle
    jamais le solveur)."""
    if budget_temps is None:
        budget_temps = BUDGET_TEMPS_EXPERT
    if preferer_simple is None:
        preferer_simple = PREFERER_SIMPLICITE
    if utiliser_exact is None:
        utiliser_exact = UTILISER_SOLVEUR_EXACT
    if eval_config is None:
        eval_config = EVAL_MAIN_DEFAUT

    budget_local = _budget_selon_echeance(budget_temps, deadline_tour)
    if budget_local is None:
        return _marquer_solveur(jouer_niveau_avance(etat, idx), SOLVEUR_AVANCE)

    if utiliser_exact:
        statut, charge = _coup_exact(etat, idx, budget_local, preferer_simple,
                                     eval_config)
        if statut == "coup":
            return _marquer_solveur(charge, SOLVEUR_EXACT)
        if statut == "aucun":
            # Optimum prouvé sans coup : pas de recherche redondante, Avancé
            # tranche directement entre pioche et passe (le modèle exact a
            # décidé qu'aucune pose n'était possible).
            if on_aucun is not None:
                on_aucun()
            return _marquer_solveur(jouer_niveau_avance(etat, idx), SOLVEUR_EXACT)
        # statut == "echec" : repli sur la recherche arborescente, puis Avancé.
        if on_repli is not None:
            on_repli(charge)  # charge = cause_timeout
        budget_repli = _budget_selon_echeance(budget_temps, deadline_tour)
        if budget_repli is None:
            return _marquer_solveur(jouer_niveau_avance(etat, idx), SOLVEUR_AVANCE)
        coup, _timeout = _coup_recherche(etat, idx, budget_repli, preferer_simple)
        if coup:
            return _marquer_solveur(coup, SOLVEUR_RECHERCHE)
        return _marquer_solveur(jouer_niveau_avance(etat, idx), SOLVEUR_AVANCE)

    # Mode « avant » (sans modèle exact) : recherche seule, puis Avancé.
    coup, timeout = _coup_recherche(etat, idx, budget_local, preferer_simple)
    if coup:
        return _marquer_solveur(coup, SOLVEUR_RECHERCHE)
    if on_repli is not None:
        on_repli(timeout)
    return _marquer_solveur(jouer_niveau_avance(etat, idx), SOLVEUR_AVANCE)


# --------------------------------------------------------------------------- #
# Échelle des cinq niveaux : un SEUL moteur exact, réglé par des paramètres
# (issue #213). Voir moteur/niveaux.py pour les paramètres (le seul endroit à
# régler) et la structure de l'échelle.
# --------------------------------------------------------------------------- #

# Fonctions HEURISTIQUES historiques conservées (jouer_niveau_debutant/facile/
# intermediaire/avance) : elles ne portent plus l'échelle (c'est le moteur exact
# bridé qui le fait), mais restent le REPLI naturel quand highspy/numpy manquent
# (via jouer_niveau_expert) et le support des tests de tactiques de joker. Ne
# plus s'y référer pour juger de la force d'un NIVEAU : voir jouer_niveau_bride.


def _rng_oubli(etat, idx):
    """RNG du tirage d'oubli (issue #213). Déterministe — donc simulations
    reproductibles — dès que ``config.graine_ia`` est fixée : la graine combine
    (graine, manche, tour, joueur) pour être indépendante de l'ordre d'appel.
    Sans graine (jeu normal), tirage non reproductible."""
    graine = etat.get("config", {}).get("graine_ia")
    if graine is None:
        # aléa de jeu (tirage de l'oubli des niveaux), sans enjeu de sécurité
        return random.Random()  # noqa: S311  # nosec B311
    seed = int(graine) & 0xFFFFFFFF
    for v in (etat.get("manche_numero", 1), etat.get("tour_numero", 0), idx):
        seed = (seed * 1_000_003 + int(v)) & 0xFFFFFFFFFFFF
    # aléa de jeu (tirage de l'oubli des niveaux), sans enjeu de sécurité
    return random.Random(seed)  # noqa: S311  # nosec B311


def _coup_sans_rearrangement(etat, idx):
    """Meilleur coup qui ne DÉPLACE aucune tuile du plateau : pose depuis la
    main et prolonge les combinaisons existantes, sans jamais recomposer le
    plateau (perturbation garantie nulle, mesure #199). C'est exactement la
    portée d'un joueur à ``perturbation_max=0``."""
    coup = _coup_maximal(etat, idx, ordre_points=True)
    return _marquer_solveur(coup, SOLVEUR_SANS_REARR)


def _coup_selon_perturbation(etat, idx, perturbation_max, budget_temps, on_repli,
                             preferer_simple=None, eval_config=None,
                             on_aucun=None, deadline_tour=None):
    """Meilleur coup « vu » compte tenu de la perturbation autorisée.

    ``perturbation_max is None`` → solveur complet (Expert, seul niveau à
    ``perturbation_max=None`` depuis la calibration de #267).
    ``perturbation_max == 0`` → coup sans réarrangement (jamais de déplacement).
    ``perturbation_max > 0`` → coup complet s'il ne déplace pas plus de
    ``perturbation_max`` tuiles du plateau, sinon on retombe sur le coup sans
    réarrangement (le joueur ne « voit » pas une recomposition plus ample).

    ``preferer_simple``/``eval_config``/``on_aucun`` (``None`` → réglages par
    défaut, comportement inchangé) : simples relais vers
    ``jouer_niveau_expert``, ajoutés par #223 pour que les scripts de mesure
    puissent faire jouer Expert par CE chemin (``jouer_niveau_bride``) plutôt
    que d'appeler ``jouer_niveau_expert`` directement en dupliquant la
    logique de ce niveau.

    ``deadline_tour`` (#279, ``None`` → comportement inchangé) : simple relais
    vers ``jouer_niveau_expert``, voir sa docstring."""
    if perturbation_max is None:
        return jouer_niveau_expert(etat, idx, budget_temps=budget_temps,
                                   on_repli=on_repli,
                                   preferer_simple=preferer_simple,
                                   eval_config=eval_config,
                                   on_aucun=on_aucun,
                                   deadline_tour=deadline_tour)

    if perturbation_max <= 0:
        return _coup_sans_rearrangement(etat, idx)

    # ``sans_rearr`` (issue #257) : calculé seulement s'il sert vraiment (l'un
    # des deux ``return`` ci-dessous qui le lit), jamais par avance — évite une
    # résolution complète du solveur exact (coûteuse sur un gros plateau)
    # systématiquement gaspillée dans le cas le plus fréquent où ``complet``
    # est déjà utilisable tel quel. Pure réorganisation de l'ordre des appels
    # (aucun des deux ne mute ``etat`` ni ne consomme le module ``random``
    # global, voir docs/contexte/ia_anti_don_joker.md) : le coup FINALEMENT
    # choisi est strictement identique à avant, à graine égale.
    complet = jouer_niveau_expert(etat, idx, budget_temps=budget_temps,
                                  on_repli=on_repli,
                                  preferer_simple=preferer_simple,
                                  eval_config=eval_config,
                                  deadline_tour=deadline_tour)
    if not (isinstance(complet, dict) and complet.get("action") == "jouer"):
        sans_rearr = _coup_sans_rearrangement(etat, idx)
        return sans_rearr if sans_rearr is not None else complet
    deplacees, _combos = mesurer_perturbation(etat.get("plateau", []),
                                              complet["nouveau_plateau"])
    if deplacees <= perturbation_max:
        return complet
    sans_rearr = _coup_sans_rearrangement(etat, idx)
    return sans_rearr if sans_rearr is not None else _piocher_ou_passer(etat)


# --------------------------------------------------------------------------- #
# Gestion du joker (issues #253/#254) — REMPLACE la règle d'attente de #252 :
# voir docs/contexte/ia_anti_don_joker.md pour la définition complète, l'arbre
# de décision exact et les limites. Règles, appliquées DANS CET ORDRE par
# ``jouer_niveau_bride`` à un coup déjà choisi par le niveau (jamais un coup
# gagnant — exception absolue, voir plus bas) :
#
#   1. joker en main UTILE, évalué SÉPARÉMENT pour chaque joker (#254, point
#      4 — REMPLACE l'évaluation collective de #253)
#      (``_appliquer_joker_utile``) : un joker de la main n'est joué que
#      s'il permet de poser STRICTEMENT plus de tuiles RÉELLES que le
#      meilleur coup sans lui (les autres jokers restant disponibles) —
#      SAUF en fin de match à plusieurs manches, où un joker inutile déjà
#      placé par le coup de base est posé quand même pour éviter sa
#      pénalité (#254, point 7) ;
#   2. échange différé (``_appliquer_echange_differe``) : un échange
#      facultatif « en réserve » (personne d'autre ne peut le prendre — test
#      complété par #254, point 1) que l'IA ne peut pas utiliser avec sa
#      main peut être différé ; toute pioche faute d'alternative compte
#      désormais dans le délai (#254, point 3) ; l'échange forcé par le
#      délai est désormais soumis à la règle 3 ci-dessous comme n'importe
#      quel autre coup (#254, point 2) ;
#   3. joker LIBRE évité (``_appliquer_joker_libre``) : parmi les coups
#      possibles, l'IA évite ceux qui rendent un NOUVEAU joker libre (nouvelle
#      définition d'Alain, ci-dessous — REMPLACE la notion de « joker
#      offert » de #252), y compris en posant moins de tuiles ; si aucune
#      alternative n'y échappe, elle pioche — SANS compteur ni limite (la
#      pioche bornée à 2 tours de #252 est SUPPRIMÉE) — SAUF si la pioche
#      est vide, où elle joue malgré tout le meilleur coup disponible (#254,
#      point 5), sans quoi passer n'apporterait rien de plus.
# --------------------------------------------------------------------------- #


def _coup_avec_chevalet(etat, idx, chevalet, bridage, budget_temps,
                        preferer_simple, eval_config, deadline_tour=None):
    """Meilleur coup VU par ``bridage`` (même ``perturbation_max``) avec un
    CHEVALET DE REMPLACEMENT (#253) — ne mute jamais ``etat`` (construit un
    état temporaire, comme l'ancienne recherche d'alternative de #252).
    ``deadline_tour`` (#279, ``None`` → comportement inchangé) : simple relais
    vers ``_coup_selon_perturbation``."""
    joueur = etat["joueurs"][idx]
    joueur2 = dict(joueur)
    joueur2["chevalet"] = chevalet
    joueurs2 = list(etat["joueurs"])
    joueurs2[idx] = joueur2
    etat2 = dict(etat)
    etat2["joueurs"] = joueurs2
    return _coup_selon_perturbation(
        etat2, idx, bridage.perturbation_max, budget_temps, None,
        preferer_simple=preferer_simple, eval_config=eval_config,
        deadline_tour=deadline_tour)


def _coup_sans_tuile_main(etat, idx, id_tuile, bridage, budget_temps,
                          preferer_simple, eval_config, deadline):
    """Meilleur coup du MÊME niveau en retirant ``id_tuile`` de la main
    (#253) — utilisé par la recherche d'alternative sans joker libre (point
    4) et par l'échange différé (point 6). Retourne ``None`` si ``deadline``
    (instant monotone — depuis #279, l'échéance COMMUNE du tour quand elle
    est fournie par l'appelant, voir ``jouer_niveau_bride``) est déjà
    dépassée, sinon le coup (``dict``, jamais ``None`` au-delà — voir
    ``_coup_selon_perturbation``). ``deadline`` est aussi transmise comme
    ``deadline_tour`` à :func:`_coup_avec_chevalet` : un éventuel repli
    interne (modèle exact puis recherche) reste ainsi borné par la MÊME
    échéance, au lieu de recevoir un budget figé une fois pour toutes ici."""
    restant = deadline - time.monotonic()
    if restant <= 0:
        return None
    chevalet = etat["joueurs"][idx]["chevalet"]
    chevalet2 = [t for t in chevalet if t["id"] != id_tuile]
    return _coup_avec_chevalet(
        etat, idx, chevalet2, bridage, budget_temps,
        preferer_simple, eval_config, deadline_tour=deadline)


# --------------------------------------------------------------------------- #
# Point 3 — joker en main UTILE
# --------------------------------------------------------------------------- #

def _adversaire_a_au_plus(etat, idx, seuil):
    """Vrai si au moins un AUTRE joueur a AU PLUS ``seuil`` tuiles en main —
    nombre de tuiles, visible de tous (longueur du chevalet), JAMAIS son
    contenu (#254, point 7 — même convention que :func:`_adversaire_a_moins_de`,
    mais borne LARGE, « au plus », pas stricte)."""
    return any(len(j["chevalet"]) <= seuil
              for j2, j in enumerate(etat["joueurs"]) if j2 != idx)


def _fin_de_match_proche_pour_debarras(etat, idx):
    """Vrai si les conditions de fin de match du point 7 (#254) sont
    réunies : match à PLUSIEURS manches (``nb_manches > 1`` —
    ``etat["config"]["nb_manches"]`` distingue toujours les deux types de
    match, posé à la création de la partie, voir ``moteur/partie.
    creer_partie`` : aucun cas où cette distinction serait indisponible),
    AU MOINS un autre joueur a AU PLUS ``niveaux.
    SEUIL_TUILES_ADVERSAIRE_FIN_MATCH`` tuiles en main, ET la pioche contient
    STRICTEMENT MOINS de ``niveaux.SEUIL_PIOCHE_FIN_MATCH`` tuiles.
    Désactivable en bloc par ``niveaux.DEBARRAS_JOKER_FIN_MATCH_ACTIF``."""
    if not _niveaux.DEBARRAS_JOKER_FIN_MATCH_ACTIF:
        return False
    if etat.get("config", {}).get("nb_manches", 1) <= 1:
        return False
    if not _adversaire_a_au_plus(
            etat, idx, _niveaux.SEUIL_TUILES_ADVERSAIRE_FIN_MATCH):
        return False
    return len(etat.get("pioche") or []) < _niveaux.SEUIL_PIOCHE_FIN_MATCH


def _appliquer_joker_utile(etat, idx, coup, bridage, budget_temps,
                           preferer_simple, eval_config, deadline_tour=None):
    """Règle du joker en main UTILE (#253, point 3 ; #254, point 4 —
    ÉVALUATION PAR JOKER, remplace l'évaluation collective). Si ``coup`` ne
    joue aucun joker de la MAIN, rien à faire (``evalue=False`` — ne
    concerne jamais un joker repris du plateau, cf. points 5/6 plus bas).

    Sinon, pour CHAQUE joker de la main joué par ``coup`` (pas « tous les
    jokers à la fois » comme #253), SÉQUENTIELLEMENT : compare le nombre de
    tuiles RÉELLES (jokers exclus) du meilleur coup avec l'ensemble encore
    disponible (tous les jokers non encore jugés non-utiles) au nombre de
    tuiles RÉELLES du meilleur coup obtenu en retirant CE SEUL joker de cet
    ensemble (``_coup_avec_chevalet`` ; un coup ``"piocher"``/``"passer"``
    y compte pour 0, ce qui couvre aussi l'ouverture rendue possible par le
    joker). **Pourquoi séquentiel et pas « chacun contre l'ensemble complet
    indépendamment »** : deux jokers sont INTERCHANGEABLES pour le solveur ;
    si un seul des deux suffit à occuper le seul emplacement qui en a
    besoin, le retirer INDÉPENDAMMENT (en laissant toujours l'AUTRE
    disponible) montre à chaque fois « l'autre suffit », donc AUCUN des
    deux ne paraîtrait utile — alors qu'ENSEMBLE, les retirer TOUS LES DEUX
    ferait perdre cet emplacement. Retirer chaque joker confirmé non utile
    de l'ensemble AVANT de juger le suivant évite ce piège.

    * STRICTEMENT plus de tuiles réelles AVEC (l'ensemble encore
      disponible) que SANS ce joker → ce joker est UTILE (reste
      disponible, posé) ;
    * autant ou moins → NON utile — **sauf** fin de match à plusieurs
      manches (#254, point 7, :func:`_fin_de_match_proche_pour_debarras`) :
      si les conditions sont réunies ET que ``coup`` prévoyait déjà une
      place pour ce joker (même sans gain réel), il est posé quand même
      pour ne pas rester en main à la pénalité ; sinon, gardé en main.

    Le coup final rejoue le meilleur coup avec {tuiles réelles} ∪ {jokers
    utiles ou débarrassés en fin de match} UNIQUEMENT — un joker jugé non
    utile (et non débarrassé) reste en main même si l'AUTRE est posé.

    Retourne ``(coup_final, info)`` — ``info`` :
    ``{"evalue": bool, "jokers_main_en_jeu": int, "jokers_gardes": int,
    "jokers_debarrasses_fin_match": int}``.

    ``deadline_tour`` (#279, ``None`` → comportement inchangé) : relayée à
    chaque appel de :func:`_coup_avec_chevalet` ci-dessous ; au-delà de
    l'échéance, celui-ci renvoie le repli Avancé (jamais ``None``) sans
    lancer de nouvel appel au solveur — ``_reel`` compte alors ce coup pour
    0 tuile réelle s'il ne joue pas, ce qui range PAR DÉFAUT le joker encore
    non jugé dans les jokers UTILES (gardés, posés tels quels dans ``coup``)
    plutôt que de risquer de retirer à tort un joker nécessaire sans l'avoir
    vérifié : repli prudent, jamais un coup incohérent."""
    chevalet = etat["joueurs"][idx]["chevalet"]
    est_joker_par_id = {t["id"]: bool(t.get("est_joker")) for t in chevalet}
    jokers_main_ids = [t["id"] for t in chevalet if t.get("est_joker")]
    ids_joues = set(coup.get("ids_tuiles") or [])
    jokers_en_jeu = [j for j in jokers_main_ids if j in ids_joues]
    if not jokers_en_jeu:
        return coup, {"evalue": False, "jokers_main_en_jeu": 0,
                      "jokers_gardes": 0, "jokers_debarrasses_fin_match": 0}

    def _reel(c):
        return (sum(1 for i in (c.get("ids_tuiles") or [])
                   if not est_joker_par_id.get(i))
               if isinstance(c, dict) and c.get("action") == "jouer" else 0)

    # Évaluation SÉQUENTIELLE (#254, point 4) : deux jokers étant
    # INTERCHANGEABLES pour le solveur, les retirer un par un en gardant
    # TOUJOURS l'autre disponible (comme s'ils étaient testés en parallèle,
    # chacun contre l'ensemble complet) ferait apparaître AUCUN des deux
    # comme utile dès qu'un seul suffit à occuper le seul emplacement qui
    # en a vraiment besoin (l'un couvrant cet emplacement à la place de
    # l'autre à chaque test) — alors qu'ENSEMBLE, en retirer les DEUX ferait
    # perdre cet emplacement. Retirer les jokers non utiles un par un, en
    # ÔTANT chaque joker confirmé non utile de l'ensemble disponible pour le
    # test du suivant, évite ce piège : le premier joker non nécessaire au
    # MEILLEUR coup restant disponible est retiré, puis le second est
    # réévalué SANS lui — seul le dernier joker réellement nécessaire à
    # l'emplacement reste donc jugé utile, quel qu'il soit.
    chevalet_disponible = chevalet
    reel_avec = _reel(coup)
    jokers_non_utiles = []
    for j in jokers_en_jeu:
        chevalet_sans_j = [t for t in chevalet_disponible if t["id"] != j]
        coup_sans_j = _coup_avec_chevalet(
            etat, idx, chevalet_sans_j, bridage, budget_temps,
            preferer_simple, eval_config, deadline_tour=deadline_tour)
        reel_sans_j = _reel(coup_sans_j)
        if reel_avec > reel_sans_j:
            continue  # utile : reste disponible pour le test suivant
        jokers_non_utiles.append(j)
        chevalet_disponible = chevalet_sans_j
        reel_avec = reel_sans_j

    jokers_debarrasses = []
    if jokers_non_utiles and _fin_de_match_proche_pour_debarras(etat, idx):
        # (#254, point 7) : un joker non utile, mais pour lequel ``coup``
        # (chevalet complet) prévoyait déjà une place, est posé quand même
        # — jamais une recherche supplémentaire pour lui EN TROUVER une.
        jokers_debarrasses = [j for j in jokers_non_utiles if j in ids_joues]
        jokers_non_utiles = [j for j in jokers_non_utiles
                             if j not in jokers_debarrasses]

    info = {"evalue": True, "jokers_main_en_jeu": len(jokers_en_jeu),
           "jokers_gardes": len(jokers_non_utiles),
           "jokers_debarrasses_fin_match": len(jokers_debarrasses)}

    if not jokers_non_utiles:
        return coup, info

    chevalet_filtre = [t for t in chevalet if t["id"] not in jokers_non_utiles]
    coup_final = _coup_avec_chevalet(etat, idx, chevalet_filtre, bridage,
                                     budget_temps, preferer_simple, eval_config,
                                     deadline_tour=deadline_tour)
    if isinstance(coup_final, dict) and coup_final.get("action") == "jouer":
        return coup_final, info
    # Repli (#279) : ``coup`` (avec TOUS les jokers, y compris ceux jugés non
    # utiles) reste un coup déjà trouvé et valide — préféré à une pioche, qui
    # perdrait sans raison un coup pourtant jouable (cas rare : re-résolution
    # finale sans solution, p. ex. échéance du tour dépassée pour cet appel).
    return coup, info


# --------------------------------------------------------------------------- #
# Point 6 — échange différé d'un échange facultatif « en réserve »
# --------------------------------------------------------------------------- #


def _adversaire_a_moins_de(etat, idx, seuil):
    """Vrai si au moins un AUTRE joueur a STRICTEMENT moins de ``seuil``
    tuiles en main — nombre de tuiles, visible de tous (longueur du
    chevalet), JAMAIS son contenu (#253, point 6)."""
    return any(len(j["chevalet"]) < seuil
              for j2, j in enumerate(etat["joueurs"]) if j2 != idx)


def _appliquer_echange_differe(etat, idx, coup, bridage, budget_temps,
                               preferer_simple, eval_config,
                               deadline_tour=None):
    """Échange différé (#253, point 6). Pour le premier échange direct
    facultatif (``_jokers_recuperables`` sur le plateau et la main AVANT ce
    tour) effectivement joué par ``coup`` dont le joker récupéré N'EST PAS
    utilisé avec le reste de la main
    (:func:`_joker_repris_utilise_avec_main`) ET qui est EN RÉSERVE
    (:func:`_joker_en_reserve`) :

    * si le compteur d'attente de CE joker (propre à chaque joker, ``dict``
      ``niveaux.CLE_ATTENTE_ECHANGE_DIFFERE``) n'a pas atteint la limite
      (``niveaux.LIMITE_ECHANGE_DIFFERE``, réduite à
      ``niveaux.LIMITE_ECHANGE_DIFFERE_ADVERSAIRE_FAIBLE`` si au moins un
      AUTRE joueur a STRICTEMENT moins de
      ``niveaux.SEUIL_TUILES_ADVERSAIRE_FAIBLE`` tuiles en main) : cherche
      le meilleur coup SANS la tuile de remplacement
      (:func:`_coup_sans_tuile_main`) — s'il existe (action ``"jouer"``), le
      joue à la place (l'échange est différé, le compteur incrémenté) ;
      s'il n'existe pas (l'échange était le SEUL coup possible), pioche
      plutôt que d'échanger (compteur inchangé — ce tour de pioche ne
      compte pas comme un tour d'attente « joué ») ;
    * au-delà de la limite, ``coup`` est joué TEL QUEL (l'échange est fait,
      compteur de CE joker remis à 0) — ``info["force"]=True``. **Changement
      #254 (point 2)** : ce cas N'EST PLUS exempté de la règle du joker
      libre du point 4 (``_appliquer_joker_libre``, voir
      ``jouer_niveau_bride``) — #253 l'exemptait par crainte que le point 4
      ne trouve SYSTÉMATIQUEMENT l'alternative sans l'échange et n'annule la
      décision de forcer ; or le point 4 ne se déclenche QUE si ``coup``
      rend RÉELLEMENT un nouveau joker libre (``jokers_rendus_libres_par_
      coup`` non vide) — ce qui n'est pas automatique (le joker récupéré
      peut très bien retomber dans une position non libre). Le point 4
      s'applique donc désormais normalement, y compris à un échange forcé :
      s'il laisse réellement un joker libre et qu'une alternative existe,
      l'alternative est prise (le joker reste alors « en réserve » sur le
      tapis, ce qui ne coûte rien puisque personne d'autre ne peut le
      prendre) ; si aucune alternative n'existe, le point 4 pioche SANS
      compteur ni limite (comportement générique inchangé, voir
      docs/contexte/ia_anti_don_joker.md §5) — ce
      n'est PAS une réouverture du délai de CE point 6 (son propre compteur
      reste remis à 0 par ce tour), seulement l'application normale, à
      n'importe quel coup, de la protection générique contre un joker
      laissé libre sans alternative.

    **Point 3 (#254)** : le compteur avance aussi pendant un tour où
    l'échange était le SEUL coup possible (la pioche qui en résultait ne
    comptait PAS comme un tour d'attente sous #253, ce qui permettait une
    attente sans limite) — voir ci-dessous.

    Un joker qui n'est plus en réserve (ses conditions ne tiennent plus,
    p. ex. le plateau a été recomposé par un adversaire) voit son compteur
    retiré du ``dict``, qu'il ait été concerné par ``coup`` ou non.

    MUTE ``etat["joueurs"][idx][niveaux.CLE_ATTENTE_ECHANGE_DIFFERE]`` en
    place (même exception que l'ancien compteur de #252 : métadonnée de
    décision multi-tours, jamais le plateau ni la main).

    Retourne ``(coup_final, info)`` — ``info`` :
    ``{"differe": bool, "pioche": bool, "force": bool}``.

    ``deadline_tour`` (#279, ``None`` → échéance fraîche, comportement
    inchangé) : transmise à :func:`_coup_sans_tuile_main` via
    ``_deadline_effective`` au lieu d'une échéance neuve à chaque appel."""
    joueur = etat["joueurs"][idx]
    plateau_avant = plateau_depuis_dict(etat.get("plateau", []))
    chevalet_avant = _to_tuiles(joueur["chevalet"])
    ids_joues = set(coup.get("ids_tuiles") or [])
    plateau_apres = plateau_depuis_dict(coup.get("nouveau_plateau") or [])
    ids_sur_plateau_apres = {t.id for c in plateau_apres for t in c}

    compteurs = dict(joueur.get(_niveaux.CLE_ATTENTE_ECHANGE_DIFFERE) or {})
    limite = (_niveaux.LIMITE_ECHANGE_DIFFERE_ADVERSAIRE_FAIBLE
             if _adversaire_a_moins_de(
                 etat, idx, _niveaux.SEUIL_TUILES_ADVERSAIRE_FAIBLE)
             else _niveaux.LIMITE_ECHANGE_DIFFERE)

    recuperables = _jokers_recuperables(plateau_avant, chevalet_avant)
    resultat = None
    for rec in recuperables:
        if rec["remplacement"].id not in ids_joues:
            continue
        if rec["joker"].id not in ids_sur_plateau_apres:
            continue  # pas repositionné par CE coup
        if _joker_repris_utilise_avec_main(
                plateau_apres, ids_joues, rec["joker"].id,
                rec["remplacement"].id):
            continue  # utile avec la main : échange normal, rien à différer
        if not _joker_en_reserve(plateau_avant, rec):
            continue  # pas en réserve : la règle #253 ne s'y applique pas
        n = compteurs.get(rec["joker"].id, 0)
        if n >= limite:
            compteurs.pop(rec["joker"].id, None)
            resultat = (coup, {"differe": False, "pioche": False, "force": True})
            break
        deadline = _deadline_effective(budget_temps, deadline_tour)
        alternative = _coup_sans_tuile_main(
            etat, idx, rec["remplacement"].id, bridage, budget_temps,
            preferer_simple, eval_config, deadline)
        if not (isinstance(alternative, dict)
                and alternative.get("action") == "jouer"):
            # Seul coup possible (#254, point 3 — CORRIGE #253, qui ne
            # comptait PAS ce tour comme un tour d'attente, permettant une
            # attente sans limite) : ce tour compte quand même dans la
            # limite, même s'il se solde par une pioche plutôt qu'un coup.
            compteurs[rec["joker"].id] = n + 1
            if not etat.get("pioche"):
                # (#254, point 5) Pioche vide : passer n'apporterait rien de
                # mieux (impossible de piocher au tour suivant non plus) —
                # l'échange est fait quand même, plutôt que de passer sans
                # fin ; compteur retiré (l'échange est fait).
                compteurs.pop(rec["joker"].id, None)
                resultat = (coup, {"differe": False, "pioche": False,
                                   "force": False, "force_pioche_vide": True})
            else:
                resultat = (_piocher_ou_passer(etat),
                           {"differe": True, "pioche": True, "force": False})
            break
        compteurs[rec["joker"].id] = n + 1
        resultat = (alternative, {"differe": True, "pioche": False,
                                  "force": False})
        break

    # Réserve cessée (recomposition adverse) : compteur retiré, que CE coup
    # ait concerné ce joker ou non.
    for rec in recuperables:
        if rec["joker"].id in compteurs and not _joker_en_reserve(
                plateau_avant, rec):
            compteurs.pop(rec["joker"].id, None)

    if compteurs != (joueur.get(_niveaux.CLE_ATTENTE_ECHANGE_DIFFERE) or {}):
        joueur[_niveaux.CLE_ATTENTE_ECHANGE_DIFFERE] = compteurs
    return resultat if resultat is not None else (
        coup, {"differe": False, "pioche": False, "force": False})


# --------------------------------------------------------------------------- #
# Point 4 — joker LIBRE évité (remplace la pioche bornée de #252)
# --------------------------------------------------------------------------- #

def _chercher_coup_sans_joker_libre(etat, idx, coup, bridage, budget_temps,
                                    preferer_simple, eval_config, deadline):
    """Cherche un coup ÉQUIVALENT (même mécanisme que ``coup``, quitte à
    poser moins de tuiles) qui ne rend NOUVEAU libre aucun joker (#253,
    point 4). Essaie, dans l'ordre :

    1. le coup SANS réarrangement du plateau (``_coup_sans_rearrangement``) —
       ne peut jamais rendre libre un joker déjà en place sur le plateau ;
    2. pour chaque tuile jouée par ``coup`` (les jokers joués d'abord — la
       cause la plus probable), le meilleur coup du MÊME niveau obtenu en
       retirant CETTE tuile de la main (:func:`_coup_sans_tuile_main`).

    S'arrête au premier coup trouvé qui n'en laisse aucun libre (pas
    nécessairement le plus riche) — borné par ``deadline``, pour rester
    dans la même échéance de temps que le coup normal. Retourne ``None`` si
    rien n'y échappe."""
    sans_rearr = _coup_sans_rearrangement(etat, idx)
    if (isinstance(sans_rearr, dict) and sans_rearr.get("action") == "jouer"
            and not jokers_rendus_libres_par_coup(etat, idx, sans_rearr)):
        return sans_rearr

    chevalet = etat["joueurs"][idx]["chevalet"]
    par_id = {t["id"]: t for t in chevalet}
    ids_joues = list(coup.get("ids_tuiles") or [])
    ids_jokers_joues = [i for i in ids_joues
                        if par_id.get(i, {}).get("est_joker")]
    ordre = ids_jokers_joues + [i for i in ids_joues if i not in ids_jokers_joues]

    for id_tuile in ordre:
        candidat = _coup_sans_tuile_main(etat, idx, id_tuile, bridage,
                                         budget_temps, preferer_simple,
                                         eval_config, deadline)
        if candidat is None:
            break
        if (isinstance(candidat, dict) and candidat.get("action") == "jouer"
                and not jokers_rendus_libres_par_coup(etat, idx, candidat)):
            return candidat
    return None


def _meilleur_candidat_si_pioche_impossible(etat, idx, coup, bridage,
                                            budget_temps, preferer_simple,
                                            eval_config, deadline):
    """(#254, point 5) La pioche est VIDE (plus aucune tuile à tirer) et
    aucun coup sans nouveau joker libre n'a été trouvé : passer n'apporte
    rien de mieux (la pioche restera vide au tour suivant — voir docs/
    contexte/ia_anti_don_joker.md pour la façon dont ceci est détecté),
    alors que jouer réduit le chevalet (ou gagne) — l'IA joue donc malgré
    tout, en comptant pouvoir récupérer le joker ensuite.

    Parmi ``coup`` et les MÊMES candidats que
    :func:`_chercher_coup_sans_joker_libre` (sans réarrangement, puis le
    meilleur coup sans chacune des tuiles jouées), choisit celui qui laisse
    le MOINS de nouveaux jokers libres (camouflage BEST-EFFORT, #254
    point 6 : une approximation — minimiser le nombre de jokers libres,
    PAS la préférence « recombinaison la plus profonde » parmi plusieurs
    placements d'un même joker repris, non implémentée ici non plus que
    dans #253, limite connue documentée dans le rapport), puis le plus
    riche en tuiles (:func:`_valeur_coup`). Ne manque jamais de candidat :
    ``coup`` lui-même y figure toujours."""
    candidats = [coup]
    sans_rearr = _coup_sans_rearrangement(etat, idx)
    if isinstance(sans_rearr, dict) and sans_rearr.get("action") == "jouer":
        candidats.append(sans_rearr)
    for id_tuile in (coup.get("ids_tuiles") or []):
        candidat = _coup_sans_tuile_main(etat, idx, id_tuile, bridage,
                                         budget_temps, preferer_simple,
                                         eval_config, deadline)
        if isinstance(candidat, dict) and candidat.get("action") == "jouer":
            candidats.append(candidat)

    def _cle(c):
        nb_libres = len(jokers_rendus_libres_par_coup(etat, idx, c))
        nb_tuiles, points = _valeur_coup(etat, idx, c)
        return (nb_libres, -nb_tuiles, -points)

    return min(candidats, key=_cle)


def _appliquer_joker_libre(etat, idx, coup, bridage, budget_temps,
                          preferer_simple, eval_config, deadline_tour=None):
    """Règle du joker LIBRE évité (#253, point 4 — remplace la pioche
    bornée de #252). Si ``coup`` ne rend libre aucun NOUVEAU joker
    (:func:`jokers_rendus_libres_par_coup`), rien à faire. Sinon, cherche
    une alternative (:func:`_chercher_coup_sans_joker_libre`) ; si elle en
    trouve une, la joue à la place (quitte à poser moins de tuiles).

    Si AUCUNE alternative n'en évite — le seul coup possible laisse un
    joker libre — et que la pioche n'est PAS vide, l'IA pioche plutôt que
    de jouer, SANS compteur ni limite (contrairement à l'attente bornée à 2
    tours de #252, supprimée). **Changement #254 (point 5)** : si la pioche
    EST vide, cette pioche est remplacée par le meilleur coup disponible
    (:func:`_meilleur_candidat_si_pioche_impossible`) — passer n'aurait
    servi à rien de plus.

    Retourne ``(coup_final, info)`` — ``info`` :
    ``{"declenchee": bool, "evite": bool, "pioche": bool,
    "force_pioche_vide": bool}``.

    ``deadline_tour`` (#279, ``None`` → échéance fraîche, comportement
    inchangé) : relayée via ``_deadline_effective``. Si l'échéance du tour
    est déjà dépassée, la recherche d'alternative n'a matériellement pas le
    temps de s'exécuter (:func:`_chercher_coup_sans_joker_libre` renvoie
    ``None`` dès le premier appel à :func:`_coup_sans_tuile_main`) — l'IA
    pioche alors exactement comme si aucune alternative n'existait (le
    chemin le plus prudent, jamais un coup qui laisse un joker libre à un
    adversaire)."""
    nouveaux = jokers_rendus_libres_par_coup(etat, idx, coup)
    if not nouveaux:
        return coup, {"declenchee": False, "evite": False, "pioche": False,
                      "force_pioche_vide": False}

    deadline = _deadline_effective(budget_temps, deadline_tour)
    alternative = _chercher_coup_sans_joker_libre(
        etat, idx, coup, bridage, budget_temps, preferer_simple,
        eval_config, deadline)
    if alternative is not None:
        return alternative, {"declenchee": True, "evite": True,
                             "pioche": False, "force_pioche_vide": False}

    if not etat.get("pioche"):
        meilleur = _meilleur_candidat_si_pioche_impossible(
            etat, idx, coup, bridage, budget_temps, preferer_simple,
            eval_config, deadline)
        return meilleur, {"declenchee": True, "evite": False,
                          "pioche": False, "force_pioche_vide": True}
    return _piocher_ou_passer(etat), {"declenchee": True, "evite": False,
                                      "pioche": True, "force_pioche_vide": False}


def jouer_niveau_bride(etat, idx, nom_niveau, budget_temps=None, rng=None,
                       on_repli=None, preferer_simple=None, eval_config=None,
                       on_aucun=None, eviter_don_joker=None):
    """Joue le tour du niveau ``nom_niveau`` avec le moteur exact RÉGLÉ par les
    paramètres de ``moteur/niveaux.py`` (issue #213).

    1. calcule le meilleur coup que le niveau « voit » (borné par
       ``perturbation_max``) ;
    2. un coup qui VIDE la main gagne la partie : renvoyé tel quel, jamais
       oublié, ni dégradé, ni soumis à la gestion du joker ci-dessous
       (docs/contexte/ia_anti_don_joker.md §3) ;
    2bis. gestion du joker (issue #253, Intermédiaire/Avancé/Expert, voir
       ``niveaux.Bridage.eviter_don_joker`` et docs/contexte/
       ia_anti_don_joker.md — REMPLACE la règle d'attente de #252), DANS CET
       ORDRE :
       a. joker en main UTILE (``_appliquer_joker_utile``) — un joker de la
          main n'est joué que s'il pose strictement plus de tuiles réelles
          que sans lui, sinon le coup sans joker est joué et le joker gardé ;
       b. échange différé (``_appliquer_echange_differe``) — un échange
          facultatif en réserve, inemployable avec la main, peut être
          différé quelques tours plutôt que fait tout de suite ;
       c. joker LIBRE évité (``_appliquer_joker_libre``) — si le coup
          résultant rend un nouveau joker libre, cherche une alternative qui
          l'évite, ou pioche sans compteur ni limite si aucune n'existe ;
    3. sinon, avec la probabilité ``taux_oubli`` (réduite si la main est petite,
       voir ``niveaux.taux_oubli_effectif``), le joueur « oublie » le coup et
       pioche à la place (tour raté). Tirage reproductible sous ``graine_ia``.

    Le mécanisme ayant décidé le coup est annoté sur l'action (clé ``solveur``,
    journalisée) : le repli silencieux quand highspy/numpy manquent reste donc
    traçable (``recherche``/``avance`` au lieu de ``exact``).

    ``preferer_simple``/``eval_config`` (``None`` → réglages par défaut,
    comportement inchangé pour ``jouer_ia`` et tout appelant existant) : relais
    vers ``_coup_selon_perturbation``, ajoutés par #223 (point 3) pour que
    ``scripts/comparer_niveaux_ia.py`` fasse jouer Expert par ce MÊME chemin
    de production que le jeu. ``on_aucun`` : voir ``jouer_niveau_expert`` —
    cas légitime (aucun coup posable, prouvé par le modèle exact), distinct
    d'un repli. ``eviter_don_joker`` (``None`` → suit ``bridage.
    eviter_don_joker`` ; ``True``/``False`` → force l'activation/
    désactivation ; nom du paramètre conservé de #252, gouverne maintenant
    l'ensemble de la gestion du joker de #253) : permet à ``scripts/
    comparer_niveaux_ia.py`` de comparer, pour un MÊME niveau, une campagne
    avec et sans la règle.

    **Échéance commune du TOUR entier (issue #279, étude #277)** : fixée ICI,
    une seule fois, au tout début du tour (horloge monotone,
    ``_plafond_tour``), et propagée (``deadline_tour``) à toutes les étapes
    ci-dessous qui peuvent rappeler le solveur — au lieu d'une échéance neuve
    à chaque étape (voir ``FACTEUR_PLAFOND_TOUR`` pour le détail et la
    justification). Le coup choisi est inchangé tant qu'aucune étape n'a
    besoin de plus de temps que ce plafond ; au-delà, chaque étape se replie
    sur le meilleur coup déjà trouvé (ou pioche pour la règle du joker libre,
    jamais un coup qu'elle refuserait sinon) plutôt que de lancer un nouvel
    appel au solveur."""
    bridage = _niveaux.bridage_pour(nom_niveau)
    applique_regle_joker = (bridage.eviter_don_joker
                            if eviter_don_joker is None else eviter_don_joker)
    if rng is None:
        rng = _rng_oubli(etat, idx)
    taille_main = len(etat["joueurs"][idx]["chevalet"])
    deadline_tour = time.monotonic() + _plafond_tour(budget_temps)

    coup = _coup_selon_perturbation(
        etat, idx, bridage.perturbation_max, budget_temps, on_repli,
        preferer_simple=preferer_simple, eval_config=eval_config,
        on_aucun=on_aucun, deadline_tour=deadline_tour)

    if not (isinstance(coup, dict) and coup.get("action") == "jouer"):
        # Aucun coup posable : pioche/passe (déjà décidé par le moteur).
        return coup if isinstance(coup, dict) else _piocher_ou_passer(etat)

    # Un coup qui vide la main gagne : jamais oublié, ni soumis à la gestion
    # du joker (docs/contexte/ia_anti_don_joker.md §3, exception absolue de
    # #252/#253).
    vide_la_main = (taille_main - len(coup.get("ids_tuiles") or [])) <= 0
    if vide_la_main:
        return _nettoyer_coup_final(etat, idx, coup)

    if applique_regle_joker:
        coup, info_utile = _appliquer_joker_utile(
            etat, idx, coup, bridage, budget_temps, preferer_simple,
            eval_config, deadline_tour)
        joker_info = {
            "jokers_main_gardes": info_utile.get("jokers_gardes", 0),
            "jokers_debarrasses_fin_match": info_utile.get(
                "jokers_debarrasses_fin_match", 0),
            "echange_differe": False, "echange_differe_pioche": False,
            "echange_differe_force_pioche_vide": False,
            "joker_libre_declenche": False, "joker_libre_evite": False,
            "joker_libre_pioche": False, "joker_libre_force_pioche_vide": False,
        }
        if not (isinstance(coup, dict) and coup.get("action") == "jouer"):
            # Pioche/passe décidé par la règle : jamais soumis à l'oubli
            # (qui ne s'applique qu'à un coup JOUÉ).
            coup["joker"] = joker_info
            return coup

        coup, info_differe = _appliquer_echange_differe(
            etat, idx, coup, bridage, budget_temps, preferer_simple,
            eval_config, deadline_tour)
        joker_info["echange_differe"] = bool(info_differe.get("differe"))
        joker_info["echange_differe_pioche"] = bool(info_differe.get("pioche"))
        joker_info["echange_differe_force_pioche_vide"] = bool(
            info_differe.get("force_pioche_vide"))
        if not (isinstance(coup, dict) and coup.get("action") == "jouer"):
            coup["joker"] = joker_info
            return coup

        if joker_info["jokers_debarrasses_fin_match"]:
            # (#254, point 7) : un joker vient d'être délibérément posé
            # pour s'en débarrasser en fin de match à plusieurs manches
            # (sa pénalité compterait dans le score cumulé) — le point 4
            # N'EST PAS appliqué à CE coup : il chercherait sinon
            # systématiquement l'alternative SANS ce joker (le garder en
            # main), ce qui annulerait toujours la décision de ce point 7
            # (tout placement « gratuit » d'un joker — pure extension —
            # étant quasi systématiquement libre par construction, voir
            # docs/contexte/ia_anti_don_joker.md). Point douteux (choix de
            # l'agent) : l'issue ne précise pas cette interaction ; le
            # risque d'un joker libre est jugé secondaire face à la
            # pénalité certaine en toute fin de match.
            pass
        else:
            # Échange différé FORCÉ (délai épuisé ou pioche vide, #253/#254
            # point 6) : désormais SOUMIS normalement au point 4
            # (``_appliquer_joker_libre``, #254 point 2 — CORRIGE #253, qui
            # l'exemptait par crainte qu'il n'annule systématiquement la
            # décision de forcer ; en réalité le point 4 ne se déclenche QUE
            # si ``coup`` rend RÉELLEMENT un nouveau joker libre, ce qui n'a
            # rien d'automatique — voir docstring de
            # ``_appliquer_echange_differe``).
            coup, info_libre = _appliquer_joker_libre(
                etat, idx, coup, bridage, budget_temps, preferer_simple,
                eval_config, deadline_tour)
            joker_info["joker_libre_declenche"] = bool(info_libre.get("declenchee"))
            joker_info["joker_libre_evite"] = bool(info_libre.get("evite"))
            joker_info["joker_libre_pioche"] = bool(info_libre.get("pioche"))
            joker_info["joker_libre_force_pioche_vide"] = bool(
                info_libre.get("force_pioche_vide"))
        if isinstance(coup, dict):
            coup["joker"] = joker_info
        if not (isinstance(coup, dict) and coup.get("action") == "jouer"):
            return coup

    p = _niveaux.taux_oubli_effectif(bridage.taux_oubli, taille_main)
    if p > 0 and rng.random() < p:
        repli = _piocher_ou_passer(etat)
        # On conserve la trace du mécanisme + marque explicite d'oubli.
        repli["solveur"] = coup.get("solveur")
        repli["oubli"] = True
        return repli
    return _nettoyer_coup_final(etat, idx, coup)


def _fabriquer_niveau(nom_niveau):
    """Fabrique la fonction de niveau (signature ``(etat, idx)``) branchée sur
    le moteur bridé pour ``nom_niveau``."""
    def _jouer(etat, idx):
        return jouer_niveau_bride(etat, idx, nom_niveau)
    _jouer.__name__ = "jouer_niveau_bride_" + nom_niveau.replace(" ", "_")
    return _jouer


# NIVEAUX_IA : les cinq niveaux (issue #213), tous branchés sur le moteur
# exact bridé. Clés = libellés de ``config.NIVEAUX``.
NIVEAUX_IA = {nom: _fabriquer_niveau(nom) for nom in _niveaux.ECHELLE}


def jouer_ia(etat, joueur_index):
    """Point d'entrée : joue le tour selon le niveau du joueur (défaut : le
    niveau le plus faible). Tous les niveaux passent par le même moteur exact
    réglé par ``moteur/niveaux.py`` (issue #213). ``NIVEAU_RETIRE`` (« Champion
    du Monde », #235) est d'abord traduit par ``niveaux.niveau_compatible``,
    pour qu'une partie sauvegardée ou un réglage antérieur reste valide."""
    niveau = etat["joueurs"][joueur_index].get("niveau")
    niveau = _niveaux.niveau_compatible(niveau)
    if niveau not in NIVEAUX_IA:
        niveau = _niveaux.ECHELLE[0]
    return jouer_niveau_bride(etat, joueur_index, niveau)
