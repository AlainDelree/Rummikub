"""Boutons « Copier le coup » / « Signaler ce coup » du rejeu pas-à-pas
(issue #299), outils de TEST jamais visibles pour un joueur ordinaire :
affichés seulement si la clé "outils_signalement" de config.json est active
(voir reglages.py — réglage distinct de "voir_main_ia", activer l'un n'active
jamais l'autre, aucune case dans les réglages).

- « Copier le coup » place dans le presse-papiers un texte lisible contenant
  nom/niveau de l'IA, tapis avant/après (une combinaison par ligne, tuiles
  abrégées), main de l'IA avant le coup, tuiles posées, et le nombre
  d'étapes du pas-à-pas — avec une ligne de légende en tête.
- « Signaler ce coup » délègue à ``window.pywebview.api.jeu_signaler_coup``
  (mocké ici, jamais la vraie app pywebview) et affiche où le fichier a été
  écrit.
- Aucun des deux boutons ne doit modifier le pas-à-pas ni la partie.

Le scénario utilisé (``coupure_suite_minimale``, issue #295/#299) est un vrai
coup produit par le moteur réel (modèle exact, voir docs/contexte/
ia_perturbation_tapis.md) : une suite rouge de 7 tuiles coupée en deux sans
besoin, totalement étrangère à la main jouée (noir 5-6-7).

Chargé directement sur `jeu.html` (jamais la vraie application pywebview,
voir docs/contexte/tests_frontend.md §7) ; état injecté via `page.evaluate`.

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


def _coup_depuis_plateaux(avant, apres, main_avant, ids_posees, nom, niveau):
    """Construit un dict ``dernier_coup_ia`` comme le ferait ``api.py`` après
    une pose de l'IA (issue #299 : main_ia_avant/ids_tuiles_posees/niveau,
    en plus des champs déjà posés par #189/#207)."""
    return {
        "type": "pose", "nom": nom, "niveau": niveau, "joueur_index": 0,
        "plateau_avant": avant, "plateau_apres": apres,
        "main_ia_avant": main_avant, "ids_tuiles_posees": ids_posees,
        "resume": decrire_coup_ia(avant, apres, nom=nom)["texte"],
        "etapes": etapes_coup_ia(avant, apres, mode="modification"),
        "etapes_detaillees": etapes_coup_ia(avant, apres, mode="detaille"),
        "mesure": mesurer_coup_ia(avant, apres),
    }


def _coup_suite_coupee():
    """Vrai coup produit par le moteur (``coupure_suite_minimale`` —
    tests/donnees/cas_perturbation_tapis.json, issues #295/#299) : suite
    rouge de 7 tuiles (3 à 9) coupée en deux sans besoin, la main jouée (noir
    5-6-7) étant totalement étrangère au rouge."""
    cas = json.loads((_DONNEES / "cas_perturbation_tapis.json").read_text("utf-8"))
    d = next(c for c in cas if c["id"] == "coupure_suite_minimale")
    main_avant = d["main"]
    ids_posees = [t["id"] for t in main_avant]
    return _coup_depuis_plateaux(
        d["plateau_avant"], d["plateau_apres_reel"], main_avant, ids_posees,
        "Clara", "Expert")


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
    yield pg
    pg.close()


def _injecter_coup(page, coup, outils_signalement):
    page.evaluate(
        """([coup, actif]) => {
            etat = { dernier_coup_ia: coup,
                     config: { outils_signalement: actif }, joueurs: [] };
            rafraichirBoutonRejouerIA();
        }""",
        [coup, outils_signalement],
    )


def _mock_clipboard(page):
    """Remplace navigator.clipboard par un espion (certaines WebView
    embarquées peuvent ne pas exposer l'API ou refuser sans permission) :
    teste directement notre logique JS, pas le presse-papiers du système."""
    page.evaluate("""() => {
        window.__texteCopie = null;
        Object.defineProperty(navigator, "clipboard", {
            configurable: true,
            value: { writeText: (t) => { window.__texteCopie = t; return Promise.resolve(); } },
        });
    }""")


def _mock_api_signaler(page, reponse):
    page.evaluate(
        "(rep) => { window.pywebview = { api: { jeu_signaler_coup: () => Promise.resolve(rep) } }; }",
        reponse,
    )


def test_boutons_absents_par_defaut(page):
    """Réglage absent/faux de la config (cas normal d'un joueur ordinaire) :
    les deux boutons restent invisibles, même pour un coup qui mérite le
    pas-à-pas."""
    _injecter_coup(page, _coup_suite_coupee(), outils_signalement=False)
    page.click("#btn-pas-a-pas-coup-ia")
    assert page.locator("#outils-signalement-coup-ia").is_hidden()


def test_boutons_presents_si_option_active(page):
    _injecter_coup(page, _coup_suite_coupee(), outils_signalement=True)
    page.click("#btn-pas-a-pas-coup-ia")
    div = page.locator("#outils-signalement-coup-ia")
    assert not div.is_hidden()
    assert not page.locator("#btn-copier-coup-ia").is_hidden()
    assert not page.locator("#btn-signaler-coup-ia").is_hidden()


def test_copier_le_coup_contient_toutes_les_informations(page):
    coup = _coup_suite_coupee()
    _injecter_coup(page, coup, outils_signalement=True)
    _mock_clipboard(page)
    page.click("#btn-pas-a-pas-coup-ia")
    page.click("#btn-copier-coup-ia")

    texte = page.evaluate("window.__texteCopie")
    assert texte, "rien n'a été copié"

    # Légende des abréviations en tête.
    assert "Légende" in texte and "rouge" in texte and "joker" in texte
    # Identité de l'IA.
    assert "Clara" in texte and "Expert" in texte
    # Tapis avant : la suite rouge de 7 tuiles (3 à 9), abrégée R3..R9, et le
    # groupe de 10, sur des lignes distinctes.
    assert "R3 R4 R5 R6 R7 R8 R9" in texte
    assert "B10 J10 N10" in texte
    # Main avant le coup / tuiles posées : les 3 tuiles noires jouées.
    assert "N5 N6 N7" in texte
    assert texte.count("N5 N6 N7") >= 2  # main avant ET tuiles posées
    # Tapis après : la suite rouge coupée en deux + la nouvelle combinaison.
    assert "R3 R4 R5" in texte
    assert "R6 R7 R8 R9" in texte
    # Nombre d'étapes du pas-à-pas.
    assert "Nombre d'étapes du pas-à-pas : " + str(len(coup["etapes"])) in texte

    toast = page.locator("#toast")
    assert "succes" in toast.get_attribute("class")
    assert "copié" in toast.inner_text()


def test_signaler_ce_coup_appelle_l_api_et_affiche_le_chemin(page):
    _injecter_coup(page, _coup_suite_coupee(), outils_signalement=True)
    _mock_api_signaler(page, {"ok": True, "chemin": "/donnees-mock/signalements_coups_ia.jsonl"})
    page.click("#btn-pas-a-pas-coup-ia")
    page.click("#btn-signaler-coup-ia")

    toast = page.locator("#toast")
    assert "succes" in toast.get_attribute("class")
    assert "/donnees-mock/signalements_coups_ia.jsonl" in toast.inner_text()


def test_signaler_ce_coup_affiche_l_erreur_en_cas_d_echec(page):
    _injecter_coup(page, _coup_suite_coupee(), outils_signalement=True)
    _mock_api_signaler(page, {"ok": False, "erreur": "disque plein"})
    page.click("#btn-pas-a-pas-coup-ia")
    page.click("#btn-signaler-coup-ia")

    toast = page.locator("#toast")
    assert "erreur" in toast.get_attribute("class")
    assert "disque plein" in toast.inner_text()


def test_les_boutons_ne_modifient_jamais_le_pas_a_pas(page):
    coup = _coup_suite_coupee()
    _injecter_coup(page, coup, outils_signalement=True)
    _mock_clipboard(page)
    _mock_api_signaler(page, {"ok": True, "chemin": "/donnees-mock/x.jsonl"})
    page.click("#btn-pas-a-pas-coup-ia")
    page.click("#btn-pas-a-pas-suivant")  # avance d'une étape

    compteur_avant = page.locator("#compteur-etape-pas-a-pas").inner_text()
    sous_titre_avant = page.locator("#soustitre-etape-pas-a-pas").inner_text()

    page.click("#btn-copier-coup-ia")
    page.click("#btn-signaler-coup-ia")

    assert page.locator("#compteur-etape-pas-a-pas").inner_text() == compteur_avant
    assert page.locator("#soustitre-etape-pas-a-pas").inner_text() == sous_titre_avant
    # L'overlay est toujours ouvert, la partie (ici, le coup mémorisé)
    # n'a pas été touchée.
    overlay = page.locator("#overlay-pas-a-pas")
    assert "overlay-visible" in overlay.get_attribute("class")
    assert page.evaluate("etat.dernier_coup_ia.resume") == coup["resume"]
