"""Vérification du front-end de l'aide intégrée (issue #293) avec Playwright,
chargée directement sur `jeu.html` et `accueil.html` (jamais la vraie
application pywebview, inaccessible en test, voir
docs/contexte/tests_frontend.md §7) : on branche seulement les écouteurs
d'événements (`brancherEvenements()`), sans dépendre de `window.pywebview`,
comme le fait déjà `test_playwright_pas_a_pas.py`.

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


@pytest.fixture
def page_jeu(browser):
    pg = browser.new_page()
    pg.goto(WEB_DIR.joinpath("jeu.html").as_uri())
    pg.evaluate("brancherEvenements()")
    yield pg
    pg.close()


@pytest.fixture
def page_accueil(browser):
    pg = browser.new_page()
    pg.goto(WEB_DIR.joinpath("accueil.html").as_uri())
    pg.evaluate("brancherEvenements()")
    yield pg
    pg.close()


def test_aide_fermee_par_defaut_en_jeu(page_jeu):
    overlay = page_jeu.locator("#overlay-aide")
    assert "overlay-cache" in overlay.get_attribute("class")


def test_ouverture_et_fermeture_de_l_aide_en_jeu(page_jeu):
    page_jeu.click("#btn-aide")
    overlay = page_jeu.locator("#overlay-aide")
    assert "overlay-visible" in overlay.get_attribute("class")
    # Les rubriques minimales demandées par l'issue sont bien présentes.
    texte = page_jeu.inner_text("#contenu-aide")
    assert "zone de pose" in texte.lower()
    assert "trier" in texte.lower()
    assert "directement sur le tapis" in texte.lower()

    page_jeu.click("#btn-fermer-aide")
    assert "overlay-cache" in overlay.get_attribute("class")


def test_clic_sur_le_fond_ferme_l_aide(page_jeu):
    page_jeu.click("#btn-aide")
    overlay = page_jeu.locator("#overlay-aide")
    assert "overlay-visible" in overlay.get_attribute("class")
    # Clic sur l'overlay lui-même (hors de la carte, en haut à gauche).
    overlay.click(position={"x": 2, "y": 2})
    assert "overlay-cache" in overlay.get_attribute("class")


def test_touche_echap_ferme_l_aide(page_jeu):
    page_jeu.click("#btn-aide")
    overlay = page_jeu.locator("#overlay-aide")
    assert "overlay-visible" in overlay.get_attribute("class")
    page_jeu.keyboard.press("Escape")
    assert "overlay-cache" in overlay.get_attribute("class")


def test_contenu_non_duplique_a_la_reouverture(page_jeu):
    page_jeu.click("#btn-aide")
    page_jeu.click("#btn-fermer-aide")
    page_jeu.click("#btn-aide")
    nb_rubriques = page_jeu.locator("#contenu-aide .aide-rubrique").count()
    assert nb_rubriques > 0
    # Un deuxième aller-retour ne doit pas dupliquer les rubriques.
    page_jeu.click("#btn-fermer-aide")
    page_jeu.click("#btn-aide")
    assert page_jeu.locator("#contenu-aide .aide-rubrique").count() == nb_rubriques


def test_aide_lisible_sur_petit_ecran_portable(page_jeu):
    # Petit écran de portable (issue #293, même seuil que #287 côté CSS).
    page_jeu.set_viewport_size({"width": 360, "height": 640})
    page_jeu.click("#btn-aide")
    carte = page_jeu.locator(".carte-aide")
    boite = carte.bounding_box()
    # La carte ne dépasse jamais la hauteur ni la largeur de l'écran : elle
    # défile en interne (overflow-y: auto sur .carte-aide) plutôt que de
    # masquer le jeu de façon gênante ou de provoquer un débordement global.
    assert boite["height"] <= 640
    assert boite["width"] <= 360
    scroll_height = page_jeu.evaluate(
        "document.querySelector('.carte-aide').scrollHeight")
    assert scroll_height >= boite["height"]  # du contenu à faire défiler
    page_jeu.click("#btn-fermer-aide")
    assert "overlay-cache" in page_jeu.locator("#overlay-aide").get_attribute("class")


def test_aide_accessible_aussi_depuis_l_accueil(page_accueil):
    page_accueil.click("#btn-aide")
    overlay = page_accueil.locator("#overlay-aide")
    assert "overlay-visible" in overlay.get_attribute("class")
    texte = page_accueil.inner_text("#contenu-aide")
    assert "zone de pose" in texte.lower()
    page_accueil.click("#btn-fermer-aide")
    assert "overlay-cache" in overlay.get_attribute("class")
