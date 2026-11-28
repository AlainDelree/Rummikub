"""Vérifie que le rejeu animé du coup de l'IA (`animerPoseTuiles`, jeu.js)
travaille combinaison par combinaison plutôt que de mélanger les
combinaisons touchées (issue #294).

Avant cette issue, `animerPoseTuiles` enchaînait deux blocs bruts : d'abord
TOUTES les tuiles déplacées (`tuilesDeplacees`), puis TOUTES les tuiles
neuves (`tuiAjoutees`) — sans regroupement par combinaison d'arrivée. Dès
qu'une combinaison recevait à la fois une tuile déplacée et une tuile neuve
(cas fréquent d'un réarrangement du solveur), ses deux tuiles se
retrouvaient très éloignées l'une de l'autre dans l'animation, avec
d'autres combinaisons posées entre les deux : visuellement, l'IA semblait
remodeler le tapis au hasard (exemple donné dans l'issue : un 8 posé, puis
un 11, puis un 13, puis un autre 8 rejoignant les deux premiers, etc.).

`tests/donnees/pas_a_pas_clara_tour45.json` est un coup RÉEL enregistré en
jeu (pas un scénario fabriqué à la main) où plusieurs combinaisons reçoivent
à la fois une tuile déplacée et une tuile neuve — reproduit exactement le
défaut ci-dessus, vérifié par calcul direct avant d'écrire ce test.

Chargé directement sur `jeu.html` (jamais la vraie application pywebview,
voir docs/contexte/tests_frontend.md §7). Nécessite `pip install playwright`
puis `playwright install chromium` ; sauté proprement sinon.
"""

import json
from pathlib import Path

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")

WEB_DIR = Path(__file__).resolve().parents[1] / "src" / "rummikub" / "ui" / "web"
DONNEES = Path(__file__).resolve().parent / "donnees"


@pytest.fixture(scope="module")
def browser():
    with playwright_sync.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as exc:  # navigateur non installé sur la machine
            pytest.skip(f"chromium indisponible pour Playwright : {exc}")
        yield b
        b.close()


@pytest.fixture(scope="module")
def page(browser):
    pg = browser.new_page()
    pg.goto(WEB_DIR.joinpath("jeu.html").as_uri())
    yield pg
    pg.close()


def _charger_plateaux(nom):
    d = json.loads((DONNEES / nom).read_text(encoding="utf-8"))
    return d["plateau_avant"], d["plateau_apres"]


def test_le_coup_reel_de_clara_touche_bien_des_combinaisons_mixtes():
    """Garde-fou sur la donnée de test elle-même : si le fichier change un
    jour et ne reproduit plus le défaut (combinaison avec déplacée ET
    ajoutée), ce test doit le signaler clairement plutôt que de laisser les
    tests suivants réussir pour une mauvaise raison."""
    avant, apres = _charger_plateaux("pas_a_pas_clara_tour45.json")
    ids_avant = {d["id"] for combo in avant for d in combo}
    combos_ajoutees, combos_deplacees = set(), set()
    for idx_combo, combo in enumerate(apres):
        for d in combo:
            if d["id"] not in ids_avant:
                combos_ajoutees.add(idx_combo)
    comptes_par_cible = {}
    ids_par_combo_apres = {
        d["id"]: idx for idx, combo in enumerate(apres) for d in combo
    }
    for combo in avant:
        par_cible = {}
        for d in combo:
            idx = ids_par_combo_apres.get(d["id"])
            if idx is None:
                continue
            par_cible.setdefault(idx, []).append(d["id"])
        if len(par_cible) <= 1:
            continue
        cible_continuation = max(par_cible.items(), key=lambda kv: len(kv[1]))[0]
        for idx in par_cible:
            if idx != cible_continuation:
                combos_deplacees.add(idx)
    assert combos_ajoutees & combos_deplacees, (
        "la donnée de test ne touche plus de combinaison mixte "
        "(déplacée + ajoutée) : ce test ne couvre plus le défaut de l'issue #294")


def test_groupes_animation_contigus_par_combinaison(page):
    """`construireGroupesAnimationIA` regroupe toutes les tuiles (déplacées
    ET ajoutées) d'une même combinaison d'arrivée à la suite, jamais
    éclatées par d'autres combinaisons intercalées."""
    avant, apres = _charger_plateaux("pas_a_pas_clara_tour45.json")
    resultat = page.evaluate(
        """([avant, apres]) => {
            const ajoutees = trouverTuilesAjoutees(avant, apres);
            const deplacees = trouverTuilesDeplacees(avant, apres);
            const groupes = construireGroupesAnimationIA(ajoutees, deplacees, avant, apres);
            return groupes.map(g => ({
                idxCombo: g.etapes[0].idxCombo,
                ids: g.etapes.map(e => e.dict.id),
            }));
        }""",
        [avant, apres],
    )

    # Au moins une combinaison mixte (déplacée + ajoutée) avec >= 2 tuiles à
    # animer, sinon le test ne couvre pas le cas qui motive l'issue.
    assert any(len(g["ids"]) >= 2 for g in resultat)

    # Contiguïté : une combinaison d'arrivée n'apparaît qu'une seule fois
    # dans la liste des groupes (jamais scindée en deux groupes séparés).
    idx_vus = [g["idxCombo"] for g in resultat]
    assert len(idx_vus) == len(set(idx_vus)), (
        f"une combinaison d'arrivée apparaît plusieurs fois, non contiguë : {idx_vus}")


def test_ordre_naturel_dans_chaque_combinaison(page):
    """Dans une suite, les tuiles animées suivent l'ordre croissant des
    valeurs ; dans un groupe, l'ordre des couleurs (COULEURS_ORDRE)."""
    avant, apres = _charger_plateaux("pas_a_pas_clara_tour45.json")
    groupes = page.evaluate(
        """([avant, apres]) => {
            const ajoutees = trouverTuilesAjoutees(avant, apres);
            const deplacees = trouverTuilesDeplacees(avant, apres);
            const groupes = construireGroupesAnimationIA(ajoutees, deplacees, avant, apres);
            return groupes.map(g => ({
                idxCombo: g.etapes[0].idxCombo,
                tuiles: g.etapes.map(e => e.dict),
            }));
        }""",
        [avant, apres],
    )

    ordre_couleurs = {"rouge": 0, "bleu": 1, "jaune": 2, "noir": 3}
    for g in groupes:
        combo_final = apres[g["idxCombo"]]
        couleurs_reelles = {d["couleur"] for d in combo_final if not d["est_joker"]}
        if len(couleurs_reelles) > 1:
            # Groupe : couleurs croissantes selon COULEURS_ORDRE (jokers en fin).
            rangs = [
                9 if d["est_joker"] else ordre_couleurs.get(d["couleur"], 9)
                for d in g["tuiles"]
            ]
            assert rangs == sorted(rangs), (
                f"groupe (combo {g['idxCombo']}) pas trié par couleur : {rangs}")
        else:
            # Suite : valeurs strictement croissantes.
            valeurs = [d["valeur"] for d in g["tuiles"] if not d["est_joker"]]
            assert valeurs == sorted(valeurs), (
                f"suite (combo {g['idxCombo']}) pas en valeurs croissantes : {valeurs}")


def test_combinaisons_existantes_avant_les_nouvelles(page):
    """Ordre entre combinaisons : celles qui complètent une combinaison déjà
    présente sur le tapis avant le coup passent avant les combinaisons
    entièrement nouvelles (issue #294, point 2)."""
    avant, apres = _charger_plateaux("pas_a_pas_clara_tour45.json")
    idx_combos = page.evaluate(
        """([avant, apres]) => {
            const ajoutees = trouverTuilesAjoutees(avant, apres);
            const deplacees = trouverTuilesDeplacees(avant, apres);
            const groupes = construireGroupesAnimationIA(ajoutees, deplacees, avant, apres);
            return groupes.map(g => g.etapes[0].idxCombo);
        }""",
        [avant, apres],
    )
    ids_avant = {d["id"] for combo in avant for d in combo}
    continuations = [
        idx for idx in idx_combos
        if any(d["id"] in ids_avant for d in apres[idx])
    ]
    nouvelles = [idx for idx in idx_combos if idx not in continuations]

    # Toutes les continuations doivent précéder toutes les nouvelles.
    if continuations and nouvelles:
        assert max(idx_combos.index(i) for i in continuations) < \
            min(idx_combos.index(i) for i in nouvelles)
    # Chaque catégorie est elle-même triée par index croissant (gauche à
    # droite, ordre stable et prévisible).
    assert continuations == sorted(continuations)
    assert nouvelles == sorted(nouvelles)


def test_plateau_final_identique_apres_animation_complete(page):
    """Le plateau final affiché après l'animation complète reste strictement
    identique au plateau réel du coup (issue #294, point 4) : seul l'ordre
    visuel change, jamais le résultat."""
    avant, apres = _charger_plateaux("pas_a_pas_clara_tour45.json")
    plateau_final = page.evaluate(
        """async ([avant, apres]) => {
            const ajoutees = trouverTuilesAjoutees(avant, apres);
            const deplacees = trouverTuilesDeplacees(avant, apres);
            await animerPoseTuiles(ajoutees, deplacees, avant, apres, 1, 1, 1, null);
            return plateauLocal;
        }""",
        [avant, apres],
    )
    assert [[d["id"] for d in combo] for combo in plateau_final] == \
        [[d["id"] for d in combo] for combo in apres]


def test_surlignage_combinaison_en_construction_puis_efface(page):
    """Pendant l'animation, exactement une combinaison porte le surlignage
    « en construction » à la fois (issue #294, point 3), et le surlignage
    disparaît une fois l'animation terminée."""
    avant, apres = _charger_plateaux("pas_a_pas_clara_tour45.json")
    snapshots = page.evaluate(
        """async ([avant, apres]) => {
            const ajoutees = trouverTuilesAjoutees(avant, apres);
            const deplacees = trouverTuilesDeplacees(avant, apres);
            const original = rafraichirPlateau;
            const releves = [];
            window.rafraichirPlateau = function() {
                original();
                releves.push(idsComboEnConstructionIA
                    ? [...idsComboEnConstructionIA] : null);
            };
            await animerPoseTuiles(ajoutees, deplacees, avant, apres, 1, 1, 1, null);
            window.rafraichirPlateau = original;
            return releves;
        }""",
        [avant, apres],
    )

    # Premier relevé = rendu initial avant la boucle (pas encore de
    # combinaison en construction) ; dernier relevé = effacement explicite
    # après la toute dernière étape. Entre les deux, un relevé par tuile
    # animée, chacun désignant une combinaison en construction (jamais null).
    assert snapshots[0] is None
    assert snapshots[-1] is None
    releves_boucle = snapshots[1:-1]
    assert releves_boucle, "aucune tuile animée dans ce scénario"
    assert all(s is not None for s in releves_boucle)
    # Au moins deux combinaisons différentes successivement en construction
    # (le coup touche plusieurs combinaisons).
    signatures = [tuple(sorted(s)) for s in releves_boucle]
    assert len(set(signatures)) >= 2
