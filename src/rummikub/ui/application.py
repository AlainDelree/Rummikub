import contextlib
import json
import subprocess
import sys
from pathlib import Path

import webview

from rummikub.ui.api import Api

_WEB = Path(__file__).parent / "web"


def _handler_fermeture_actualise():
    """À la fermeture de Rummikub, si Actualise a déposé un flag de mise à
    jour, retire le flag et lance le bat de mise à jour. Ne doit JAMAIS
    empêcher la fermeture de la fenêtre. La suppression du flag est
    tolérante : un échec (ex. droits refusés sur le dossier d'installation)
    est journalisé et n'empêche ni la fermeture ni la tentative de lancer le
    bat. Le chemin ``bat`` est validé avant lancement (SEC-003, voir
    rummikub.actualise.valider_chemin_actualise) et lancé SANS shell : un
    chemin absent, de mauvaise extension ou hors de la racine Actualise
    autorisée est ignoré, sans lancer quoi que ce soit."""
    _flag = Path(sys.executable).parent / "actualise_update.flag"
    try:
        if not _flag.exists():
            return
    except OSError:
        return  # dossier/flag inaccessible : ne jamais empêcher la fermeture
    try:
        _data = json.loads(_flag.read_text(encoding="utf-8"))
    except Exception:
        return  # drapeau illisible : ne jamais bloquer la fermeture
    try:
        _flag.unlink(missing_ok=True)
    except OSError as exc:
        # Dossier d'installation non modifiable (droits non-admin) : ne
        # jamais empêcher la fermeture ni la tentative de lancer le bat.
        print(f"[Rummikub] Suppression du flag de mise a jour impossible : {exc}",
              file=sys.stderr)
    from rummikub.actualise import valider_chemin_actualise
    _bat = valider_chemin_actualise(_data.get("bat"))
    if _bat is None:
        print("[Rummikub] Bat de mise a jour ignore : chemin invalide ou "
              "hors de la racine Actualise autorisee.", file=sys.stderr)
        return
    with contextlib.suppress(Exception):  # ne jamais empêcher la fermeture de Rummikub
        # aucun shell ; _bat validé ci-dessus par valider_chemin_actualise
        # (existence, extension .bat/.exe, sous la racine Actualise
        # autorisée) : seul argument du lancement
        subprocess.Popen([str(_bat)])  # noqa: S603  # nosec B603


class ApplicationRummikub:
    def __init__(self):
        self._window = None
        self._etat_jeu = None   # dict JSON-sérialisable de la partie en cours

    @property
    def etat_jeu(self):
        return self._etat_jeu

    @etat_jeu.setter
    def etat_jeu(self, val):
        self._etat_jeu = val

    def naviguer_vers_jeu(self, config):
        from rummikub import reglages as Reglages
        from rummikub.moteur.partie import backup_debut_tour, creer_partie
        self.etat_jeu = creer_partie(config["joueurs"], config["regles"])
        # Mémorise la vitesse IA (utile côté JS, non gérée par le moteur).
        self.etat_jeu["config"]["vitesse_ia"] = \
            config.get("regles", {}).get("vitesse_ia", "Normale")
        # Jeu automatique du tour de l'IA, sans clic sur "Jouer" (issue #126).
        self.etat_jeu["config"]["ia_auto"] = \
            bool(config.get("regles", {}).get("ia_auto", False))
        # Mode de réorganisation du chevalet (préférence UI, lue depuis config.json).
        cfg_nouvelle = Reglages.charger()
        self.etat_jeu["config"]["mode_reorg"] = cfg_nouvelle.get("mode_reorg", "clic")
        # Tri automatique à la pioche (préférence UI persistée, issue #130).
        self.etat_jeu["config"]["tri_auto"] = bool(cfg_nouvelle.get("tri_auto", False))
        # Dé-zoom automatique du tapis s'il déborde (préférence UI, issue #135).
        self.etat_jeu["config"]["dezoom_auto"] = bool(cfg_nouvelle.get("dezoom_auto", True))
        # Vitesse du rejeu à la demande du dernier coup IA (préférence UI, issue #160).
        self.etat_jeu["config"]["vitesse_rejeu_ia"] = cfg_nouvelle.get("vitesse_rejeu_ia", "Moyenne")
        # Outil de test (issue #298) : affiche le chevalet de chaque IA en
        # jeu, en lecture seule. Réglage caché, jamais actif par défaut.
        self.etat_jeu["config"]["voir_main_ia"] = bool(cfg_nouvelle.get("voir_main_ia", False))
        # Outil de test (issue #299), distinct de "voir_main_ia" : affiche les
        # boutons « Copier le coup »/« Signaler ce coup » dans le pas-à-pas.
        self.etat_jeu["config"]["outils_signalement"] = \
            bool(cfg_nouvelle.get("outils_signalement", False))
        backup_debut_tour(self.etat_jeu)
        self._window.load_url(str(_WEB / "jeu.html"))

    def reprendre_jeu(self, etat):
        from rummikub import reglages as Reglages
        from rummikub.moteur.partie import backup_debut_tour, normaliser_etat_reprise
        # Reprise d'une partie sauvegardée (issue #203) : une partie d'avant
        # les manches multiples (sans compteur ``manche_numero``) est reprise
        # en une seule manche ; une partie récente conserve son vrai nombre de
        # manches, même reprise au milieu d'un match (voir docstring).
        self.etat_jeu = normaliser_etat_reprise(etat)
        # Reflète toujours la préférence UI courante, même sur partie reprise.
        cfg = Reglages.charger()
        self.etat_jeu.setdefault("config", {})["mode_reorg"] = \
            cfg.get("mode_reorg", "clic")
        self.etat_jeu["config"]["ia_auto"] = bool(cfg.get("ia_auto", False))
        self.etat_jeu["config"]["tri_auto"] = bool(cfg.get("tri_auto", False))
        self.etat_jeu["config"]["dezoom_auto"] = bool(cfg.get("dezoom_auto", True))
        self.etat_jeu["config"]["vitesse_rejeu_ia"] = cfg.get("vitesse_rejeu_ia", "Moyenne")
        self.etat_jeu["config"]["voir_main_ia"] = bool(cfg.get("voir_main_ia", False))
        self.etat_jeu["config"]["outils_signalement"] = \
            bool(cfg.get("outils_signalement", False))
        backup_debut_tour(self.etat_jeu)
        self._window.load_url(str(_WEB / "jeu.html"))

    def naviguer_vers_accueil(self):
        self._window.load_url(str(_WEB / "accueil.html"))

    def etat_jeu_serialise(self):
        return self.etat_jeu   # déjà dict JSON-sérialisable

    def run(self):
        api = Api(self)
        self._window = webview.create_window(
            "Rummikub",
            str(_WEB / "accueil.html"),
            js_api=api,
            width=1100, height=750,
            min_size=(900, 600),
        )

        # Handler de fermeture : déclenche la mise à jour Actualise si un flag
        # a été déposé pendant la session (voir _handler_fermeture_actualise).
        self._window.events.closing += _handler_fermeture_actualise

        def apres_demarrage():
            self._window.maximize()

        # Désactivation ciblée du cache WebKit SANS ouvrir la DevTools.
        # Le mode debug active `enable_developer_extras`, ce qui désactive le
        # cache mémoire/disque de WebKit2GTK — indispensable pour que les
        # modifications CSS/JS soient prises en compte sans vidage manuel.
        # Mais `debug=True` ouvre aussi l'inspecteur au démarrage, inacceptable
        # pour un jeu. On le supprime en forçant OPEN_DEVTOOLS_IN_DEBUG=False :
        # la DevTools n'est jamais affichée tout en gardant le cache désactivé
        # (cf. webview/platforms/gtk.py : `if settings['OPEN_DEVTOOLS_IN_DEBUG']:
        # self.webview.get_inspector().show()`).
        webview.settings['OPEN_DEVTOOLS_IN_DEBUG'] = False
        webview.start(apres_demarrage, debug=True)


def main():
    app = ApplicationRummikub()
    app.run()
