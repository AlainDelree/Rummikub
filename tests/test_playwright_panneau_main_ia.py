"""Outil de test « Main de l'IA » (issue #298).

Réglage caché (jamais réglable par un joueur ordinaire, clé "voir_main_ia"
de config.json — voir reglages.py) : quand il est actif, affiche en jeu le
chevalet de chaque IA, en lecture seule, nommé quand il y en a plusieurs.
Replié par défaut (dépliable sans jamais modifier le jeu) et placé APRÈS le
sac de pioche et la légende des pourtours dans #colonne-gauche (voir
jeu.html/jeu.css) : vérifié ici qu'il ne les repousse jamais hors de vue,
qu'il soit plié ou déplié — même garde-fou que celui déjà posé pour le
résumé du dernier coup de l'IA (issue #287, voir
test_playwright_masquage_resume_ia.py).

Chargé directement sur `jeu.html` (jamais la vraie application pywebview,
voir docs/contexte/tests_frontend.md §7) ; état injecté via `page.evaluate`,
sans passer par `init()` qui dépend de `window.pywebview`.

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
def page(browser):
    pg = browser.new_page()
    pg.goto(WEB_DIR.joinpath("jeu.html").as_uri())
    pg.evaluate("brancherEvenements()")
    # Sac de pioche + légende : rendus normalement par init() (hors de portée
    # ici, dépend de window.pywebview) — on les peuple directement, comme le
    # ferait le vrai jeu dès le chargement (même préparation que
    # test_playwright_masquage_resume_ia.py).
    pg.evaluate("mettreAJourSac(42); afficherLegendeCouleurs();")
    yield pg
    pg.close()


def _tuile(id_, valeur, couleur, est_joker=False):
    return {"id": id_, "valeur": valeur, "couleur": couleur, "est_joker": est_joker}


def _etat(voir_main_ia, ias):
    """``ias`` : liste de (nom, chevalet) pour les joueurs IA. Un joueur
    humain est toujours présent en premier, comme en jeu réel."""
    joueurs = [{"nom": "Alain", "est_ia": False, "chevalet": []}]
    for nom, chevalet in ias:
        joueurs.append({"nom": nom, "est_ia": True, "niveau": "Expert",
                         "chevalet": chevalet})
    return {"config": {"voir_main_ia": voir_main_ia}, "joueurs": joueurs}


def _injecter(page, etat_dict):
    page.evaluate(
        "(e) => { etat = e; rafraichirPanneauMainIA(); }", etat_dict)


def test_panneau_absent_par_defaut(page):
    """Réglage absent de la config (cas normal d'un joueur ordinaire, qui ne
    l'a jamais réglé) : le panneau reste totalement invisible."""
    _injecter(page, _etat(False, [("Bruno", [_tuile("r1", 1, "rouge")])]))
    assert page.locator("#panneau-main-ia").is_hidden()


def test_panneau_absent_si_option_explicitement_desactivee(page):
    _injecter(page, _etat(False, [("Bruno", [_tuile("r1", 1, "rouge")])]))
    assert page.locator("#panneau-main-ia").is_hidden()


def test_panneau_present_si_option_active(page):
    _injecter(page, _etat(True, [
        ("Bruno", [_tuile("r1", 1, "rouge"), _tuile("b3", 3, "bleu")]),
    ]))
    assert not page.locator("#panneau-main-ia").is_hidden()


def test_plusieurs_ia_chacune_nommee_avec_ses_propres_tuiles(page):
    _injecter(page, _etat(True, [
        ("Bruno", [_tuile("r1", 1, "rouge")]),
        ("Clara", [_tuile("n5", 5, "noir"), _tuile("j1", None, "rouge", True)]),
    ]))
    page.click("#btn-plier-main-ia")  # déplie pour pouvoir lire le contenu
    blocs = page.locator("#contenu-main-ia .main-ia-bloc")
    assert blocs.count() == 2
    noms = blocs.locator(".main-ia-nom").all_inner_texts()
    assert noms == ["Bruno", "Clara"]
    assert blocs.nth(0).locator(".tuile-jeu").count() == 1
    assert blocs.nth(1).locator(".tuile-jeu").count() == 2


def test_replie_par_defaut_et_depliable(page):
    _injecter(page, _etat(True, [("Bruno", [_tuile("r1", 1, "rouge")])]))
    contenu = page.locator("#contenu-main-ia")
    assert contenu.is_hidden()
    page.click("#btn-plier-main-ia")
    assert not contenu.is_hidden()
    page.click("#btn-plier-main-ia")
    assert contenu.is_hidden()


def test_tuiles_affichees_ne_sont_jamais_modifiables(page):
    """Aucun écouteur de clic/glisser n'est posé sur les tuiles du panneau :
    cliquer dessus ne doit rien changer (ni planter, ni retirer la tuile,
    contrairement à une tuile du vrai chevalet du joueur)."""
    _injecter(page, _etat(True, [("Bruno", [_tuile("r1", 1, "rouge")])]))
    page.click("#btn-plier-main-ia")
    page.click("#contenu-main-ia .tuile-jeu")
    assert page.locator("#contenu-main-ia .tuile-jeu").count() == 1


@pytest.mark.parametrize("largeur,hauteur", [
    (1366, 768),  # taille d'écran de portable courante
    (1024, 600),  # encore plus petite (netbook / portable d'entrée de gamme)
])
def test_ne_masque_jamais_le_sac_ni_la_legende(page, largeur, hauteur):
    """Point 2 de l'issue #298 : quel que soit l'état (plié/déplié) du
    panneau, même avec plusieurs IA à main pleine sur un petit écran, le sac
    de pioche et la légende des pourtours gardent la même position dans la
    mise en page (``offsetTop``, insensible au défilement — contrairement à
    ``getBoundingClientRect``, qu'un simple défilement automatique du
    navigateur au clic suffit à faire bouger sans rien « masquer ») — seul
    le panneau lui-même (rien ne le suit dans #colonne-gauche) peut
    déborder et défiler."""
    page.set_viewport_size({"width": largeur, "height": hauteur})
    sac = page.locator("#compteur-pioche")
    legende = page.locator("#legende-couleurs")

    def offset_top(id_):
        return page.evaluate(f"document.getElementById('{id_}').offsetTop")

    offset_sac_avant = offset_top("compteur-pioche")
    offset_legende_avant = offset_top("legende-couleurs")

    gros_chevalet = [_tuile(f"r{i}", (i % 13) + 1, "rouge") for i in range(14)]
    _injecter(page, _etat(True, [
        ("Bruno", gros_chevalet), ("Clara", gros_chevalet), ("Driss", gros_chevalet),
    ]))
    assert not sac.is_hidden()
    assert not legende.is_hidden()
    assert offset_top("compteur-pioche") == offset_sac_avant
    assert offset_top("legende-couleurs") == offset_legende_avant

    page.click("#btn-plier-main-ia")  # déplie : bien plus de contenu affiché

    assert not sac.is_hidden()
    assert not legende.is_hidden()
    assert offset_top("compteur-pioche") == offset_sac_avant
    assert offset_top("legende-couleurs") == offset_legende_avant
