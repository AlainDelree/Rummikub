"""Vérifie que la vitesse « Rapide » de l'IA est bien la plus courte des
trois réglages exposés aux joueurs (Lente/Normale-« Moyenne »/Rapide), pour
l'animation du coup en direct ET pour son rejeu à la demande (issue #251).

Issue #290 : « Rapide » restait trop lente en fin de partie (beaucoup de
tuiles posées d'un coup). Un bug la ralentissait sans que les réglages ne le
laissent voir — `animerPoseTuiles()` ignorait son paramètre `finPause` et
attendait toujours 800 ms fixes en fin d'animation, quelle que soit la
vitesse. Les tests `test_duree_reelle_*` ci-dessous mesurent la durée RÉELLE
(horloge `performance.now()` dans la page) d'un tour IA « Rapide » en
appelant directement `animerPoseTuiles()`, plutôt que seulement comparer les
constantes de configuration comme le faisaient les tests existants
ci-dessus (qui ne voyaient pas ce bug, puisqu'ils ne lisaient que
`VITESSES_IA` sans jamais exécuter la fonction).

Chargé directement sur `jeu.html` (jamais la vraie application pywebview,
voir docs/contexte/tests_frontend.md §7) : les constantes du script (`VITESSES_IA`,
`MULTIPLICATEURS_REJEU_IA`, `PAUSES_REJEU_IA`) sont lues directement via
`page.evaluate`, sans passer par `init()`.

Nécessite `pip install playwright` puis `playwright install chromium` (pas
une dépendance de production : absente de requirements.txt, le test est
sauté proprement si le module ou le navigateur ne sont pas disponibles).
"""

from pathlib import Path

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")

WEB_DIR = Path(__file__).resolve().parents[1] / "src" / "rummikub" / "ui" / "web"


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


def test_vitesses_ia_rapide_plus_courte_que_normale_plus_courte_que_lente(page):
    vitesses = page.evaluate("VITESSES_IA")
    rapide, normale, lente = vitesses["Rapide"], vitesses["Normale"], vitesses["Lente"]
    # reflexion/tuile dépendent strictement des 3 vitesses depuis toujours.
    for cle in ("reflexion", "tuile"):
        assert rapide[cle] < normale[cle] < lente[cle], (
            f"{cle} : Rapide={rapide[cle]} Normale={normale[cle]} Lente={lente[cle]}")
    # premiereTuile/finPose (issue #251) : seule "Rapide" a été raccourcie,
    # "Normale" et "Lente" gardent volontairement la même valeur qu'avant.
    for cle in ("premiereTuile", "finPose"):
        assert rapide[cle] < normale[cle] <= lente[cle], (
            f"{cle} : Rapide={rapide[cle]} Normale={normale[cle]} Lente={lente[cle]}")


def test_rejeu_rapide_plus_court_que_moyenne_plus_court_que_lente(page):
    multiplicateurs = page.evaluate("MULTIPLICATEURS_REJEU_IA")
    assert multiplicateurs["Rapide"] < multiplicateurs["Moyenne"] < multiplicateurs["Lente"]

    pauses = page.evaluate("PAUSES_REJEU_IA")
    for cle in ("premiere", "fin"):
        assert pauses["Rapide"][cle] <= pauses["Moyenne"][cle] <= pauses["Lente"][cle]
    assert pauses["Rapide"]["fin"] < pauses["Moyenne"]["fin"]


def test_rapide_nettement_plus_rapide_sur_un_coup_a_une_tuile(page):
    # Le scénario qui motive l'issue #251 : un coup d'UNE seule tuile, le cas
    # le plus fréquent, où le délai entre tuiles ne joue aucun rôle (boucle
    # d'une seule itération) — seules premiereTuile + finPose comptent.
    vitesses = page.evaluate("VITESSES_IA")
    total_rapide = vitesses["Rapide"]["premiereTuile"] + vitesses["Rapide"]["finPose"]
    total_normale = vitesses["Normale"]["premiereTuile"] + vitesses["Normale"]["finPose"]
    assert total_rapide * 2 <= total_normale, (
        f"Rapide ({total_rapide} ms) n'est pas nettement plus court que "
        f"Normale ({total_normale} ms) sur un coup à une seule tuile")


def _tuile(i):
    return {"id": f"t{i}", "valeur": (i % 13) + 1,
            "couleur": ["rouge", "bleu", "noir", "orange"][i % 4]}


def _plateau_de_n_tuiles(n):
    """Un unique groupe de `n` tuiles, toutes nouvelles par rapport à un
    plateau de départ vide (donc toutes comptées comme « ajoutées » par
    `trouverTuilesAjoutees`)."""
    return [[_tuile(i) for i in range(n)]]


def _duree_animation_rapide_ms(page, nb_tuiles):
    """Durée réelle (ms, mesurée dans la page) d'un tour IA « Rapide »
    animant `nb_tuiles` nouvelles tuiles, en appelant directement
    `animerPoseTuiles()` comme le ferait `jouerIA()` — sans dépendre du mock
    `window.pywebview.api` ni du reste de l'état de partie, hors de portée
    de ce test."""
    return page.evaluate(
        """async (plateauApres) => {
            const vitesse = VITESSES_IA["Rapide"];
            const ajoutees = trouverTuilesAjoutees([], plateauApres);
            const debut = performance.now();
            await animerPoseTuiles(
                ajoutees, [], [], plateauApres, vitesse.tuile,
                vitesse.premiereTuile, vitesse.finPose,
                vitesse.plafondBoucle || null);
            return performance.now() - debut;
        }""",
        _plateau_de_n_tuiles(nb_tuiles),
    )


def test_duree_reelle_rapide_peu_de_tuiles_nettement_raccourcie(page):
    """Avec peu de tuiles (cas le plus fréquent), la durée réelle d'un tour
    IA « Rapide » doit être au moins deux fois plus courte qu'avant l'issue
    #290 — où le bug ci-dessus forçait 800 ms fixes en fin d'animation quelle
    que soit la config, pour un total de 80 + 800 = 880 ms sur 1 tuile."""
    duree = _duree_animation_rapide_ms(page, 1)
    ancienne_duree = 880  # avant #290 : premiereTuile(80) + 800 ms figés (bug)
    assert duree * 2 <= ancienne_duree, (
        f"durée réelle Rapide/1 tuile = {duree:.0f} ms, pas deux fois plus "
        f"courte que l'ancienne durée ({ancienne_duree} ms)")
    # Garde-fou : la tuile doit rester visible à l'œil, pas apparaître d'un
    # coup (0 ms).
    assert duree >= 100


def test_duree_reelle_rapide_beaucoup_de_tuiles_plafonnee(page):
    """Issue #290, point 3 : un tour de fin de partie posant beaucoup de
    tuiles (16, proche du maximum réaliste d'un chevalet) ne doit pas durer
    proportionnellement beaucoup plus longtemps qu'un tour d'une seule
    tuile — le plafond (`plafondBoucle`) doit avoir joué. Avant #290, ce
    même scénario durait environ 80 + 15 * (250 * 1.4) + 800 ≈ 6130 ms."""
    duree_1 = _duree_animation_rapide_ms(page, 1)
    duree_16 = _duree_animation_rapide_ms(page, 16)

    ancienne_duree_16 = 6130  # avant #290 : sans plafond, délai proportionnel
    assert duree_16 * 2 <= ancienne_duree_16, (
        f"durée réelle Rapide/16 tuiles = {duree_16:.0f} ms, pas deux fois "
        f"plus courte que l'ancienne durée ({ancienne_duree_16} ms)")

    # Le plafond doit empêcher une croissance proportionnelle au nombre de
    # tuiles : 16x plus de tuiles ne doit pas donner ~16x plus de temps.
    assert duree_16 <= duree_1 * 10, (
        f"16 tuiles ({duree_16:.0f} ms) scalent presque proportionnellement "
        f"à 1 tuile ({duree_1:.0f} ms) : le plafond ne semble pas appliqué")

    # Le plafond (`plafondBoucle` = 900 ms) + la pause finale (`finPose` =
    # 120 ms) bornent la durée totale, avec une marge pour la pause avant la
    # 1re tuile et l'arrondi du dernier intervalle.
    assert duree_16 <= 900 + 120 + 100
