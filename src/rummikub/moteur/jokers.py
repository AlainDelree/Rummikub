"""Tactiques de récupération et de libération de joker — extrait de
``moteur/ia.py`` (issue #286, pur déplacement de code, aucune ligne de
logique changée). Voir docs/contexte/joker_tactiques.md pour la liste des
tactiques et leur historique.

Couvre : l'échange direct d'un joker contre la tuile identique en main
(``_jokers_recuperables``), le détachement en bout de suite par extension
(``_jokers_detachables_par_extension``), la réduction d'un groupe de 4 à 3
(avec ou sans remplacement), la scission en milieu de suite, leur
combinaison en un seul coup (``_liberations_possibles``,
``_meilleur_coup_liberations``), ainsi que la notion de joker « libre »
(``jokers_libres_sur_plateau``, ``jokers_rendus_libres_par_coup``, voir
docs/contexte/ia_anti_don_joker.md) et l'échange « en réserve »
(``_joker_en_reserve``).

La chaîne de décision par niveau (échéance de tour, gestion du joker,
oubli — ``jouer_niveau_bride`` et les fonctions qui l'entourent) reste
dans ``moteur/ia.py`` : plusieurs fonctions de ce module y sont
monkeypatchées directement dans les tests (``_appliquer_joker_utile``,
``_appliquer_joker_libre``, ``_appliquer_echange_differe``) ou lisent
l'horloge (``time.monotonic``) — ce module n'importe jamais ``ia.py``.
"""

from itertools import combinations

from rummikub.config import NB_SERIES
from rummikub.moteur.partie import (
    _plateau_vers_dict,
    _points_tuiles_posees,
    plateau_depuis_dict,
)
from rummikub.moteur.recherche_coups import (
    _appliquer_extensions,
    _coup_maximal,
    _coup_valide,
    _selection_disjointe,
    _to_tuiles,
    trouver_combinaisons_depuis_chevalet,
)
from rummikub.moteur.validation import valider_combinaison, valider_suite


def _tuile_correspond_au_joker(combo, r, position_index, tuile):
    """Vrai si ``tuile`` peut remplacer directement le joker en
    ``position_index`` de ``combo`` (même valeur/couleur pour une suite,
    même valeur et une couleur absente du groupe pour un groupe), sans
    changer la validité ni les points de la combinaison."""
    if tuile.est_joker:
        return False
    if r["type"] == "suite":
        i0, t0 = next((i, tt) for i, tt in enumerate(combo)
                      if not tt.est_joker)
        valeur_attendue = t0.valeur - i0 + position_index
        return tuile.valeur == valeur_attendue and tuile.couleur == t0.couleur
    else:  # groupe
        valeur_attendue = next(tt.valeur for tt in combo if not tt.est_joker)
        couleurs_utilisees = {tt.couleur for tt in combo if not tt.est_joker}
        return (tuile.valeur == valeur_attendue
                and tuile.couleur not in couleurs_utilisees)


def _jokers_recuperables(plateau, chevalet):
    """Jokers du plateau échangeables contre une tuile identique de la main.

    Un joker est « récupérable » si le chevalet contient exactement la tuile
    qu'il représente dans sa combinaison (même valeur/couleur pour une suite,
    même valeur et une couleur absente du groupe pour un groupe) : l'échanger
    ne change ni la validité ni les points de la combinaison, et libère le
    joker pour un usage ailleurs sur le plateau.

    Retourne ``[{"combi_index", "position_index", "joker", "remplacement"}]``.
    """
    resultats = []
    for ci, combo in enumerate(plateau):
        r = valider_combinaison(combo)
        if not r["valide"]:
            continue
        for pi, t in enumerate(combo):
            if not t.est_joker:
                continue
            match = next((tt for tt in chevalet
                          if _tuile_correspond_au_joker(combo, r, pi, tt)),
                         None)
            if match is not None:
                resultats.append({"combi_index": ci, "position_index": pi,
                                  "joker": t, "remplacement": match})
    return resultats


def _jokers_detachables_par_extension(plateau, chevalet):
    """Jokers en bout de suite détachables grâce à une extension du bout opposé.

    Un joker à une extrémité d'une suite peut être détaché sans aucune tuile
    de remplacement si une tuile réelle du chevalet, jouée à l'AUTRE
    extrémité, allonge la portion de tuiles réelles (joker exclu) jusqu'à au
    moins 3 tuiles : cette portion reste alors valide seule une fois le
    joker retiré, qui devient libre pour un usage ailleurs sur le plateau.

    Contrairement à :func:`_coup_scission` (tuile réelle en bout, retirable
    sans rien y ajouter) et à :func:`_jokers_recuperables` (échange direct
    joker/tuile identique), ce cas porte sur un joker en bout de suite et
    nécessite de jouer une tuile à l'extrémité opposée pour y parvenir.

    Retourne ``[{"combi_index", "joker", "tuile_extension", "nouveau_combo"}]``.
    """
    resultats = []
    for ci, combo in enumerate(plateau):
        r = valider_combinaison(combo)
        if not r["valide"] or r["type"] != "suite" or len(combo) < 3:
            continue
        for bout_joker in ("debut", "fin"):
            joker = combo[0] if bout_joker == "debut" else combo[-1]
            if not joker.est_joker:
                continue
            reste = combo[1:] if bout_joker == "debut" else combo[:-1]
            if any(t.est_joker for t in reste):
                continue
            for t in chevalet:
                if t.est_joker:
                    continue
                nouveau_combo = [t] + reste if bout_joker == "fin" \
                    else reste + [t]
                if len(nouveau_combo) >= 3 \
                        and valider_suite(nouveau_combo)["valide"]:
                    resultats.append({"combi_index": ci, "joker": joker,
                                      "tuile_extension": t,
                                      "nouveau_combo": nouveau_combo})
    return resultats


def _jokers_liberables_par_reduction_groupe4(plateau, chevalet):
    """Tuile libérée en réduisant un groupe de 4 à un groupe de 3 valide,
    utilisée pour échanger directement un joker récupérable ailleurs sur
    le plateau.

    Un groupe de 4 tuiles de couleurs distinctes — déjà présent sur le
    plateau, ou obtenu en y ajoutant une tuile de la main de la 4e couleur
    manquante — peut perdre l'une de ses tuiles réelles tout en restant un
    groupe valide de 3. Si la tuile ainsi libérée correspond exactement au
    joker d'une AUTRE combinaison du plateau (même critère que
    :func:`_jokers_recuperables`), elle sert à l'échanger directement,
    libérant ce joker pour un usage ailleurs.

    Exemple : groupe plateau (11 bleu, 11 jaune, 11 noir) + 11 rouge de la
    main → groupe de 4 ; le 11 noir libéré (groupe restant : bleu/jaune/
    rouge, valide) correspond au joker d'une suite noire 10-joker-12-13
    ailleurs sur le plateau.

    Retourne ``[{"combi_index_groupe", "nouveau_groupe",
                "tuile_hand_utilisee", "tuile_liberee", "combi_index_joker",
                "position_index_joker", "joker"}, ...]``.
    """
    resultats = []
    for gi, groupe in enumerate(plateau):
        r = valider_combinaison(groupe)
        if not r["valide"] or r["type"] != "groupe":
            continue
        if len(groupe) == 4:
            candidats = [(groupe, None)]
        elif len(groupe) == 3 and not any(t.est_joker for t in groupe):
            valeur = groupe[0].valeur
            couleurs_utilisees = {t.couleur for t in groupe}
            candidats = [(groupe + [t], t) for t in chevalet
                         if not t.est_joker and t.valeur == valeur
                         and t.couleur not in couleurs_utilisees]
        else:
            continue
        for groupe4, tuile_hand in candidats:
            for libre in groupe4:
                if libre.est_joker or libre is tuile_hand:
                    continue
                nouveau_groupe = [t for t in groupe4 if t is not libre]
                if not valider_combinaison(nouveau_groupe)["valide"]:
                    continue
                for cj, combo_j in enumerate(plateau):
                    if cj == gi:
                        continue
                    rj = valider_combinaison(combo_j)
                    if not rj["valide"]:
                        continue
                    for pj, tj in enumerate(combo_j):
                        if not tj.est_joker:
                            continue
                        if _tuile_correspond_au_joker(combo_j, rj, pj, libre):
                            resultats.append({
                                "combi_index_groupe": gi,
                                "nouveau_groupe": nouveau_groupe,
                                "tuile_hand_utilisee": tuile_hand,
                                "tuile_liberee": libre,
                                "combi_index_joker": cj,
                                "position_index_joker": pj,
                                "joker": tj,
                            })
    return resultats


def _jokers_liberables_par_groupe4_sans_remplacement(plateau):
    """Joker libérable en retirant un groupe de 4 tuiles à 3, SANS aucune
    tuile de remplacement.

    Un groupe de 4 tuiles du plateau contenant un joker (3 tuiles réelles de
    couleurs distinctes + 1 joker) reste un groupe valide une fois le joker
    retiré : les 3 tuiles réelles suffisent seules. Contrairement à
    :func:`_jokers_recuperables` (qui exige une tuile identique en main pour
    remplacer le joker) et à :func:`_jokers_liberables_par_reduction_groupe4`
    (#180, qui retire une tuile RÉELLE, jamais le joker, pour l'échanger
    ailleurs), ici le joker est retiré sans qu'aucune tuile ne le remplace :
    le groupe de 4 devient simplement un groupe de 3, sans consommer de
    tuile du chevalet. Le joker ainsi libéré doit ensuite être rejoué
    ailleurs avec des tuiles de la main (cf. :func:`_liberations_possibles`).

    Retourne ``[{"combi_index", "joker", "nouveau_groupe"}, ...]``.
    """
    resultats = []
    for gi, groupe in enumerate(plateau):
        if len(groupe) != 4:
            continue
        r = valider_combinaison(groupe)
        if not r["valide"] or r["type"] != "groupe":
            continue
        for pi, joker in enumerate(groupe):
            if not joker.est_joker:
                continue
            nouveau_groupe = groupe[:pi] + groupe[pi + 1:]
            if not valider_combinaison(nouveau_groupe)["valide"]:
                continue
            resultats.append({"combi_index": gi, "joker": joker,
                              "nouveau_groupe": nouveau_groupe})
    return resultats


def _jokers_liberables_par_scission_milieu(plateau, chevalet):
    """Jokers en position INTÉRIEURE d'une suite, libérables en scindant
    celle-ci en deux suites valides (chacune d'au moins 3 tuiles) de part et
    d'autre du joker retiré.

    Ex. : suite bleue 3-4-5-joker-7-8-9 → retirer le joker laisse deux
    suites valides (3-4-5 et 7-8-9), qui remplacent la suite d'origine ; le
    joker libéré doit ensuite être rejoué ailleurs avec des tuiles de la
    main (cf. :func:`_liberations_possibles`).

    Contrairement à :func:`_jokers_detachables_par_extension` (joker en
    BOUT de suite, nécessitant une extension du bout opposé), ce cas porte
    sur un joker strictement intérieur et ne consomme aucune tuile du
    chevalet pour la scission elle-même : la combinaison d'origine devient
    DEUX combinaisons.

    Retourne ``[{"combi_index", "joker", "gauche", "droite"}, ...]``.
    """
    resultats = []
    for ci, combo in enumerate(plateau):
        r = valider_combinaison(combo)
        if not r["valide"] or r["type"] != "suite" or len(combo) < 7:
            continue
        for pi in range(1, len(combo) - 1):
            joker = combo[pi]
            if not joker.est_joker:
                continue
            gauche = combo[:pi]
            droite = combo[pi + 1:]
            if len(gauche) < 3 or len(droite) < 3:
                continue
            if not valider_suite(gauche)["valide"] \
                    or not valider_suite(droite)["valide"]:
                continue
            resultats.append({"combi_index": ci, "joker": joker,
                              "gauche": gauche, "droite": droite})
    return resultats


def _liberations_possibles(plateau, chevalet):
    """Toutes les libérations de joker possibles — échange direct,
    détachement en bout de suite, réduction d'un groupe de 4 à 3 (tuile
    réelle échangée contre un joker ailleurs, ou joker retiré sans
    remplacement), ou scission en milieu de suite — sous une forme
    uniforme ::

        [{"combis", "joker", "tuiles_consommees", "appliquer"}, ...]

    ``combis`` est la liste des ``combi_index`` du plateau modifiés par
    cette libération (un seul pour la plupart des mécanismes ; deux pour la
    réduction de groupe, qui modifie à la fois le groupe réduit et la
    combinaison du joker échangé). ``appliquer(plateau)`` modifie ces
    combinaisons en place pour effectuer la libération — pour la scission en
    milieu de suite, elle remplace la combinaison d'origine par sa moitié
    gauche et AJOUTE la moitié droite comme nouvelle combinaison du plateau
    (une combinaison devient deux). ``tuiles_consommees`` liste les tuiles du
    CHEVALET utilisées (remplacement, tuile d'extension, tuile complétant un
    groupe à 4 ; éventuellement aucune, comme pour la scission). Chaque
    entrée correspond à UNE libération ; en combiner plusieurs (sur des
    ``combis`` et ``tuiles_consommees`` disjoints) permet de récupérer
    plusieurs jokers en un seul coup.
    """
    liberations = []
    for rec in _jokers_recuperables(plateau, chevalet):
        ci = rec["combi_index"]
        pi = rec["position_index"]
        remplacement = rec["remplacement"]

        def appliquer(plateau_, ci=ci, pi=pi, remplacement=remplacement):
            plateau_[ci] = plateau_[ci][:pi] + [remplacement] \
                + plateau_[ci][pi + 1:]

        liberations.append({
            "combis": [ci],
            "joker": rec["joker"],
            "tuiles_consommees": [remplacement],
            "appliquer": appliquer,
        })
    for rec in _jokers_detachables_par_extension(plateau, chevalet):
        ci = rec["combi_index"]
        nouveau_combo = rec["nouveau_combo"]

        def appliquer(plateau_, ci=ci, nouveau_combo=nouveau_combo):
            plateau_[ci] = nouveau_combo

        liberations.append({
            "combis": [ci],
            "joker": rec["joker"],
            "tuiles_consommees": [rec["tuile_extension"]],
            "appliquer": appliquer,
        })
    for rec in _jokers_liberables_par_reduction_groupe4(plateau, chevalet):
        ci_groupe = rec["combi_index_groupe"]
        nouveau_groupe = rec["nouveau_groupe"]
        ci_joker = rec["combi_index_joker"]
        pj = rec["position_index_joker"]
        libre = rec["tuile_liberee"]
        tuile_hand = rec["tuile_hand_utilisee"]

        def appliquer(plateau_, ci_groupe=ci_groupe, nouveau_groupe=nouveau_groupe,
                      ci_joker=ci_joker, pj=pj, libre=libre):
            plateau_[ci_groupe] = nouveau_groupe
            plateau_[ci_joker] = plateau_[ci_joker][:pj] + [libre] \
                + plateau_[ci_joker][pj + 1:]

        liberations.append({
            "combis": [ci_groupe, ci_joker],
            "joker": rec["joker"],
            "tuiles_consommees": [tuile_hand] if tuile_hand is not None else [],
            "appliquer": appliquer,
        })
    for rec in _jokers_liberables_par_groupe4_sans_remplacement(plateau):
        ci = rec["combi_index"]
        nouveau_groupe = rec["nouveau_groupe"]

        def appliquer(plateau_, ci=ci, nouveau_groupe=nouveau_groupe):
            plateau_[ci] = nouveau_groupe

        liberations.append({
            "combis": [ci],
            "joker": rec["joker"],
            "tuiles_consommees": [],
            "appliquer": appliquer,
        })
    for rec in _jokers_liberables_par_scission_milieu(plateau, chevalet):
        ci = rec["combi_index"]
        gauche = rec["gauche"]
        droite = rec["droite"]

        def appliquer(plateau_, ci=ci, gauche=gauche, droite=droite):
            plateau_[ci] = list(gauche)
            plateau_.append(list(droite))

        liberations.append({
            "combis": [ci],
            "joker": rec["joker"],
            "tuiles_consommees": [],
            "appliquer": appliquer,
        })
    return liberations


def _coup_depuis_liberations(etat, idx, base_plateau, chevalet, liberations,
                              ordre_points):
    """Construit le coup résultant de l'application simultanée de
    ``liberations`` (un sous-ensemble non conflictuel renvoyé par
    :func:`_liberations_possibles`), puis tente de replacer chaque joker
    ainsi libéré ailleurs sur le plateau (nouvelle combinaison ou
    extension). Retourne ``None`` si un joker libéré ne peut être replacé.
    """
    plateau = [list(c) for c in base_plateau]
    consommees = set()
    jokers = []
    for lib in liberations:
        lib["appliquer"](plateau)
        for t in lib["tuiles_consommees"]:
            consommees.add(t.id)
        jokers.append(lib["joker"])

    disponibles = [t for t in chevalet if t.id not in consommees] + jokers
    resultats = trouver_combinaisons_depuis_chevalet(
        [t.as_dict() for t in disponibles],
        etat["config"]["mise_initiale_min"], True)
    if ordre_points:
        resultats = sorted(
            resultats, key=lambda r: (r["points"], len(r["tuiles"])),
            reverse=True)
    choisis = _selection_disjointe(resultats)

    ids = list(consommees)
    utilises = set(consommees)
    for r in choisis:
        plateau.append(list(r["tuiles"]))
        for t in r["tuiles"]:
            ids.append(t.id)
            utilises.add(t.id)

    restantes = [t for t in disponibles if t.id not in utilises]
    _appliquer_extensions(plateau, restantes, ids)

    places = {t.id for c in plateau for t in c}
    if not all(j.id in places for j in jokers):
        return None

    ids_joker = {j.id for j in jokers}
    ids_reel = [i for i in ids if i not in ids_joker]
    nouveau = _plateau_vers_dict(plateau)
    if ids_reel and _coup_valide(etat, idx, nouveau, ids_reel):
        return {"action": "jouer", "ids_tuiles": ids_reel,
                "nouveau_plateau": nouveau}
    return None


def _meilleur_coup_liberations(etat, idx, ordre_points=False):
    """Essaie toutes les combinaisons non conflictuelles de libérations de
    joker (échange direct, détachement, et/ou réduction de groupe de 4,
    sur des combinaisons distinctes du plateau) et retourne la meilleure,
    afin de récupérer plusieurs jokers en un seul coup quand c'est
    possible, plutôt que de n'en considérer qu'un seul à la fois.

    Retourne ``None`` si aucune combinaison de libérations n'est jouable.
    """
    joueur = etat["joueurs"][idx]
    if not joueur["mise_initiale_faite"]:
        return None
    base_plateau = plateau_depuis_dict(etat.get("plateau", []))
    chevalet = _to_tuiles(joueur["chevalet"])
    liberations = _liberations_possibles(base_plateau, chevalet)
    meilleur = None
    for taille in range(1, len(liberations) + 1):
        for sous_ensemble in combinations(liberations, taille):
            cis = [ci for lib in sous_ensemble for ci in lib["combis"]]
            ids_consommees = [t.id for lib in sous_ensemble
                              for t in lib["tuiles_consommees"]]
            if len(set(cis)) != len(cis) \
                    or len(set(ids_consommees)) != len(ids_consommees):
                continue  # deux libérations qui se marchent dessus
            coup = _coup_depuis_liberations(
                etat, idx, base_plateau, chevalet, sous_ensemble,
                ordre_points)
            if coup and (meilleur is None or (_valeur_coup(etat, idx, coup)
                                              > _valeur_coup(etat, idx, meilleur))):
                meilleur = coup
    return meilleur


def _valeur_coup(etat, idx, coup):
    """Valeur comparative d'un coup candidat : (nb tuiles jouées, points posés)."""
    plateau = plateau_depuis_dict(coup["nouveau_plateau"])
    ids = set(coup["ids_tuiles"])
    return (len(ids), _points_tuiles_posees(plateau, ids))


def _meilleur_coup_avec_joker(etat, idx, ordre_points=False):
    """Compare l'extension/combinaison évidente à la meilleure combinaison
    de libérations de joker (échange direct, détachement en bout de suite,
    et/ou réduction de groupe de 4, pouvant porter sur plusieurs jokers à
    la fois si le plateau en propose plusieurs) ; retourne le meilleur des
    coups trouvés (ou ``None`` si aucun n'est jouable).
    """
    simple = _coup_maximal(etat, idx, ordre_points=ordre_points)
    liberation = _meilleur_coup_liberations(etat, idx, ordre_points=ordre_points)
    candidats = [c for c in (simple, liberation) if c]
    if not candidats:
        return None
    return max(candidats, key=lambda c: _valeur_coup(etat, idx, c))



def _jokers_libres_par_bout_suite(plateau):
    """Jokers en BOUT de suite directement détachables SANS AUCUNE tuile de
    remplacement : la suite, privée de ce joker, reste une suite valide
    SEULE (au moins 3 tuiles restantes) — l'une des trois voies de la
    définition d'un joker « libre » (#253, nouvelle définition d'Alain, qui
    REMPLACE la notion de « joker offert » de #252).

    Distinct de :func:`_jokers_detachables_par_extension` (#150, #252) :
    cette dernière exige TOUJOURS une tuile du chevalet jouée à l'extrémité
    opposée (même quand la portion restante, sans extension, est déjà
    valide seule) — elle répond à la question « l'adversaire peut-il JOUER
    une tuile pour détacher ce joker », pas « peut-il le reprendre SANS
    rien poser », donc ne convient plus à la nouvelle définition. Ex. :
    suite rouge joker-7-8-9 (4 tuiles, joker en tête) → retirer le joker
    laisse 7-8-9 (valide, 3 tuiles) : le joker est libre, sans qu'aucune
    tuile ne soit nécessaire.

    Retourne ``[{"combi_index", "joker", "reste"}, ...]``."""
    resultats = []
    for ci, combo in enumerate(plateau):
        r = valider_combinaison(combo)
        if not r["valide"] or r["type"] != "suite" or len(combo) < 4:
            continue
        for bout in ("debut", "fin"):
            joker = combo[0] if bout == "debut" else combo[-1]
            if not joker.est_joker:
                continue
            reste = combo[1:] if bout == "debut" else combo[:-1]
            if len(reste) >= 3 and valider_suite(reste)["valide"]:
                resultats.append({"combi_index": ci, "joker": joker,
                                  "reste": reste})
    return resultats


def jokers_libres_sur_plateau(plateau):
    """Ids des jokers du ``plateau`` « libres » (issue #253, définition
    d'Alain qui REMPLACE la notion de « joker offert » de #252) : un joker
    est libre si N'IMPORTE QUI peut le reprendre à son tour SANS poser
    aucune tuile ET SANS recomposer le tapis — donc uniquement par une
    recombinaison du plateau SEUL, immédiatement disponible. Trois voies,
    toutes RÉUTILISÉES telles quelles (aucune ne consomme de tuile du
    chevalet, condition commune aux trois) :

    * ``_jokers_liberables_par_groupe4_sans_remplacement`` — joker d'un
      groupe de 4 tuiles (3 réelles de couleurs distinctes + le joker) : le
      groupe reste un groupe de 3 valide une fois le joker retiré ;
    * ``_jokers_liberables_par_scission_milieu`` — joker STRICTEMENT
      intérieur d'une suite d'au moins 7 tuiles : la suite se scinde en
      deux suites valides (au moins 3 tuiles chacune) de part et d'autre ;
    * :func:`_jokers_libres_par_bout_suite` — joker en BOUT d'une suite
      d'au moins 4 tuiles : la suite reste valide seule (au moins 3 tuiles)
      une fois le joker retiré.

    N'inclut JAMAIS l'échange direct (``_jokers_recuperables``) ni le
    détachement par extension (``_jokers_detachables_par_extension``) : ces
    deux voies exigent de JOUER une tuile (la tuile de remplacement, ou la
    tuile d'extension), donc ne rendent pas le joker libre au nouveau sens
    — même si l'IA elle-même peut s'en servir pour RÉCUPÉRER un joker lors
    de son propre coup (docs/contexte/joker_tactiques.md §8) ; elles ne
    comptent plus comme un « cadeau »
    (nuance d'Alain, #253, qui corrige la définition trop large de #252 :
    cf. docs/contexte/ia_anti_don_joker.md, exemple chiffré).

    Un joker au milieu d'une suite de 3 ou 4 tuiles, ou dans un groupe de 3,
    n'est PAS libre : aucune des trois voies ci-dessus ne s'applique (suite
    trop courte pour la scission milieu — qui exige 7 tuiles au moins —, et
    un groupe de 3 tomberait sous le minimum de 3 tuiles en perdant le
    joker). ``plateau`` : liste d'objets ``Tuile`` (pas de dicts)."""
    libres = set()
    for rec in _jokers_liberables_par_groupe4_sans_remplacement(plateau):
        libres.add(rec["joker"].id)
    for rec in _jokers_liberables_par_scission_milieu(plateau, []):
        libres.add(rec["joker"].id)
    for rec in _jokers_libres_par_bout_suite(plateau):
        libres.add(rec["joker"].id)
    return libres


def jokers_rendus_libres_par_coup(etat, idx, coup):
    """Ids des jokers NOUVELLEMENT libres (#253) après ``coup`` : libres
    (:func:`jokers_libres_sur_plateau`) sur le plateau résultant du coup,
    mais pas déjà libres sur le plateau AVANT ce coup — laisser en place un
    joker déjà libre avant ce coup n'est pas un cadeau fait PAR ce coup
    (même nuance qu'en #252). Compare donc deux PLATEAUX (celui d'``etat``
    et celui de ``coup``), jamais la main : la nouvelle définition ne
    dépend d'aucune tuile de main ou de pioche (contrairement à l'ancienne
    notion de « joker offert », #252, qui utilisait un chevalet
    hypothétique — devenue inutile, voir docs/contexte/
    ia_anti_don_joker.md)."""
    plateau_avant = plateau_depuis_dict(etat.get("plateau", []))
    plateau_apres = plateau_depuis_dict(coup.get("nouveau_plateau") or [])
    libres_avant = jokers_libres_sur_plateau(plateau_avant)
    libres_apres = jokers_libres_sur_plateau(plateau_apres)
    return libres_apres - libres_avant


def _joker_en_reserve(plateau, rec):
    """Vrai si le joker de ``rec`` (échange direct, ``_jokers_recuperables``)
    est EN RÉSERVE pour l'IA (#253, point 6 ; test complété par #254, point
    1) : l'AUTRE exemplaire de la tuile de remplacement (``NB_SERIES - 1``
    au total, soit 1 avec ``NB_SERIES=2``) est visible sur ``plateau`` — ET
    aucune recombinaison du plateau SEUL (sans aucune tuile de main, de
    quiconque) ne peut ni rendre ce joker libre, ni rendre une tuile de
    remplacement disponible ailleurs sur le plateau. Trois conditions
    cumulatives (toutes nécessaires) :

    1. ``vus_sur_plateau == NB_SERIES - 1`` : avec ``rec["remplacement"]``
       dans la main de l'IA (c'est de là qu'il vient, par construction de
       ``_jokers_recuperables``), cela comptabilise la TOTALITÉ des
       ``NB_SERIES`` exemplaires (1 en main + ``NB_SERIES - 1`` visibles) —
       AUCUN exemplaire ne peut donc se trouver ailleurs (main d'un
       adversaire, ou pioche). **Point explicitement vérifié (#254,
       point 1)** : la main de l'IA ELLE-MÊME ne peut PAS détenir un second
       exemplaire en plus de ``rec["remplacement"]`` — avec ``NB_SERIES=2``
       il n'existe que 2 exemplaires au total, déjà intégralement comptés
       (1 main + 1 plateau) ; la réserve n'en est donc que PLUS sûre
       (aucun autre joueur ne peut jamais y toucher), jamais moins sûre ;
    2. le joker n'est pas déjà libre (:func:`jokers_libres_sur_plateau`) ;
    3. **NOUVEAU (#254, point 1 — #253 ne vérifiait pas ce cas)** : aucune
       libération SANS tuile de main n'existe pour ce joker au sens LARGE
       de :func:`_liberations_possibles` (chevalet vide, donc seules les
       libérations GRATUITES comptent) — ce qui couvre, en plus des trois
       voies de :func:`jokers_libres_sur_plateau`, la réduction d'un groupe
       de 4 DÉJÀ COMPLET (:func:`_jokers_liberables_par_reduction_groupe4`,
       cas ``len(groupe) == 4``) : une tuile réelle libérée par cette
       réduction peut directement remplacer CE joker (ou tout autre),
       rendant la tuile de remplacement « disponible » par simple
       déplacement de l'autre exemplaire visible — exactement l'exemple de
       l'issue. Réutilise ``_liberations_possibles`` tel quel (aucune
       réécriture), avec un chevalet VIDE : par construction, seules les
       libérations qui ne consomment AUCUNE tuile de main peuvent y
       apparaître."""
    remplacement = rec["remplacement"]
    vus_sur_plateau = sum(
        1 for combo in plateau for t in combo
        if not t.est_joker and t.couleur == remplacement.couleur
        and t.valeur == remplacement.valeur)
    if vus_sur_plateau != NB_SERIES - 1:
        return False
    if rec["joker"].id in jokers_libres_sur_plateau(plateau):
        return False
    for lib in _liberations_possibles(plateau, []):
        if lib["joker"].id == rec["joker"].id:
            return False
    return True


def _joker_repris_utilise_avec_main(plateau_apres, ids_joues, joker_id,
                                    id_exclu):
    """Vrai si le joker ``joker_id``, dans sa position APRÈS ``coup``
    (``plateau_apres``), est combiné avec au moins une tuile RÉELLE jouée
    depuis la main CE tour (``ids_joues``) autre que ``id_exclu`` (la tuile
    de remplacement de l'échange lui-même) — càd que l'IA « peut utiliser
    le joker avec sa main » (#253, points 5/6), par opposition à un simple
    repositionnement structurel (extension seule, sans tuile de main)."""
    for combo in plateau_apres:
        if any(t.id == joker_id for t in combo):
            return any(t.id in ids_joues and t.id != id_exclu and not t.est_joker
                      for t in combo)
    return False
