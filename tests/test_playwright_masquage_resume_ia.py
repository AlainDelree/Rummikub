"""Masquage du texte des actions de l'IA sur petit écran (issue #287).

Sur un portable, un long résumé de coup de l'IA (#resume-coup-ia) pouvait
repousser le sac de pioche (#compteur-pioche) et la légende des pourtours
(#legende-couleurs), situés juste après lui dans #colonne-gauche, hors de la
zone visible sans défilement. Ce test vérifie, à une taille de fenêtre de
portable (et une plus petite encore) : la hauteur du texte reste bornée même
SANS action du joueur (garde-fou), le bouton de fermeture masque le texte et
rend le sac/la légende accessibles sans effort, et le texte revient
normalement dès le coup suivant de l'IA (texte différent).

Chargé directement sur `jeu.html` (jamais la vraie application pywebview,
voir docs/contexte/tests_frontend.md §7) ; état injecté via `page.evaluate`,
sans passer par `init()` qui dépend de `window.pywebview`.

Nécessite `pip install playwright` puis `playwright install chromium` (pas
une dépendance de production : absente de requirements.txt, le test est
sauté proprement si le module ou le navigateur ne sont pas disponibles).
"""

import json
from pathlib import Path

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")

from rummikub.moteur.description_coup import (
    decrire_coup_ia,
    etapes_coup_ia,
    mesurer_coup_ia,
)

WEB_DIR = Path(__file__).resolve().parents[1] / "src" / "rummikub" / "ui" / "web"
_DONNEES = Path(__file__).resolve().parent / "donnees"


def _coup_depuis_plateaux(avant, apres, nom):
    """Construit un dict ``dernier_coup_ia`` comme le ferait ``api.py`` après
    une pose (résumé, étapes, mesure) — même helper que
    ``test_playwright_pas_a_pas.py``."""
    return {
        "type": "pose", "nom": nom, "joueur_index": 0,
        "plateau_avant": avant, "plateau_apres": apres,
        "resume": decrire_coup_ia(avant, apres, nom=nom)["texte"],
        "etapes": etapes_coup_ia(avant, apres, mode="modification"),
        "etapes_detaillees": etapes_coup_ia(avant, apres, mode="detaille"),
        "mesure": mesurer_coup_ia(avant, apres),
    }


def _coup_clara():
    """Vrai coup de Clara au tour 45 (grande ampleur, 6 combinaisons touchées
    → résumé d'environ 570 caractères, déjà utilisé par
    test_playwright_pas_a_pas.py) : texte long représentatif du cas qui pose
    problème sur petit écran."""
    d = json.loads((_DONNEES / "pas_a_pas_clara_tour45.json").read_text("utf-8"))
    return _coup_depuis_plateaux(d["plateau_avant"], d["plateau_apres"], "Clara")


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
    # ferait le vrai jeu dès le chargement.
    pg.evaluate("mettreAJourSac(42); afficherLegendeCouleurs();")
    yield pg
    pg.close()


def _injecter_coup(page, coup):
    page.evaluate(
        """(coup) => {
            etat = { dernier_coup_ia: coup, config: {}, joueurs: [] };
            rafraichirBoutonRejouerIA();
        }""",
        coup,
    )


def _debordement_colonne_gauche(page):
    """Hauteur (px) qu'il faudrait faire défiler dans #colonne-gauche pour
    voir tout son contenu (0 = sac et légende déjà entièrement visibles sans
    le moindre défilement)."""
    return page.evaluate(
        """() => {
            const col = document.getElementById('colonne-gauche');
            return col.scrollHeight - col.clientHeight;
        }"""
    )


@pytest.mark.parametrize("largeur,hauteur", [
    (1366, 768),  # taille d'écran de portable courante
    (1024, 600),  # encore plus petite (netbook / portable d'entrée de gamme)
])
def test_hauteur_du_texte_bornee_meme_sans_action_du_joueur(page, largeur, hauteur):
    """Garde-fou (point 3 de l'issue) : même sans cliquer sur le bouton de
    fermeture, la hauteur du texte est bornée (défilement interne), ce qui
    réduit nettement le débordement du panneau gauche par rapport à un texte
    affiché sans aucune limite de hauteur — vérifié à deux tailles d'écran de
    portable."""
    page.set_viewport_size({"width": largeur, "height": hauteur})
    _injecter_coup(page, _coup_clara())

    resume = page.locator("#resume-coup-ia")
    assert not resume.is_hidden()

    hauteur_texte = page.evaluate(
        "document.getElementById('texte-resume-coup-ia').getBoundingClientRect().height")
    # Bornée nettement en-deçà de ce qu'un texte de ~570 caractères occuperait
    # sans limite (plusieurs centaines de pixels sur un panneau de 240px de
    # large) : le défilement interne (overflow-y) prend le relais.
    assert hauteur_texte <= 170

    debordement_borne = _debordement_colonne_gauche(page)
    # Débordement du MÊME texte sans la limite de hauteur (retirée
    # temporairement), pour mesurer l'effet réel du garde-fou.
    debordement_sans_limite = page.evaluate(
        """() => {
            const texte = document.getElementById('texte-resume-coup-ia');
            const col = document.getElementById('colonne-gauche');
            texte.style.maxHeight = 'none';
            texte.style.overflowY = 'visible';
            const debordement = col.scrollHeight - col.clientHeight;
            texte.style.maxHeight = '';
            texte.style.overflowY = '';
            return debordement;
        }"""
    )
    assert debordement_borne < debordement_sans_limite, (
        "le garde-fou (hauteur bornée) ne réduit pas le débordement du "
        "panneau gauche par rapport à un texte affiché sans limite")


def test_bouton_fermeture_visible_et_masque_le_texte(page):
    """Après le masquage, le sac et la légende retrouvent leur place normale
    (point 1 de l'issue) : le débordement du panneau gauche, déjà réduit par
    le garde-fou de hauteur, est cette fois entièrement résorbé."""
    page.set_viewport_size({"width": 1366, "height": 768})
    _injecter_coup(page, _coup_clara())
    debordement_avant = _debordement_colonne_gauche(page)

    btn = page.locator("#btn-fermer-resume-coup-ia")
    assert btn.is_visible()

    btn.click()
    assert page.locator("#resume-coup-ia").is_hidden()
    debordement_apres = _debordement_colonne_gauche(page)
    assert debordement_apres < debordement_avant
    assert debordement_apres <= 2  # sac et légende intégralement visibles


def test_masquage_persiste_tant_que_le_meme_coup_reste_affiche(page):
    """Un rafraîchissement sans nouveau coup de l'IA (ex. le joueur pose ses
    propres tuiles) ne doit pas faire réapparaître un texte déjà masqué par
    le joueur, tant qu'il s'agit toujours du même coup/texte."""
    page.set_viewport_size({"width": 1366, "height": 768})
    coup = _coup_clara()
    _injecter_coup(page, coup)
    page.click("#btn-fermer-resume-coup-ia")
    assert page.locator("#resume-coup-ia").is_hidden()

    # Re-rafraîchissement avec le MÊME coup (texte identique) : reste masqué.
    _injecter_coup(page, coup)
    assert page.locator("#resume-coup-ia").is_hidden()


def test_texte_revient_normalement_au_coup_suivant_de_l_ia(page):
    """Point 2 de l'issue : le masquage ne vaut que pour le message affiché —
    au tour suivant de l'IA (nouveau texte), le résumé s'affiche de nouveau,
    sans que le joueur n'ait rien à faire pour le "démasquer"."""
    page.set_viewport_size({"width": 1366, "height": 768})
    _injecter_coup(page, _coup_clara())
    page.click("#btn-fermer-resume-coup-ia")
    assert page.locator("#resume-coup-ia").is_hidden()

    nouveau_coup = _coup_depuis_plateaux(
        [], [[{"id": "r7", "valeur": 7, "couleur": "rouge"},
              {"id": "b7", "valeur": 7, "couleur": "bleu"},
              {"id": "n7", "valeur": 7, "couleur": "noir"}]],
        "David")
    assert nouveau_coup["resume"] != _coup_clara()["resume"]
    _injecter_coup(page, nouveau_coup)

    resume = page.locator("#resume-coup-ia")
    assert not resume.is_hidden()
    assert page.evaluate(
        "document.getElementById('texte-resume-coup-ia').textContent"
    ) == nouveau_coup["resume"]


def test_ne_retire_rien_des_moyens_existants_de_revoir_le_detail(page):
    """Point 4 de l'issue : masquer le texte du résumé ne doit pas toucher au
    bouton de rejeu animé ni au bouton « Pas à pas », qui restent inchangés."""
    page.set_viewport_size({"width": 1366, "height": 768})
    _injecter_coup(page, _coup_clara())
    page.click("#btn-fermer-resume-coup-ia")

    btn_rejouer = page.locator("#btn-rejouer-coup-ia")
    assert btn_rejouer.is_enabled()
    assert "Clara" in btn_rejouer.text_content()

    btn_pas_a_pas = page.locator("#btn-pas-a-pas-coup-ia")
    assert not btn_pas_a_pas.is_hidden()
    assert btn_pas_a_pas.is_enabled()
