from __future__ import annotations

import os
import sys

# Linux : WM_CLASS affiché dans la barre des tâches
os.environ.setdefault("GDK_PROGRAM_CLASS", "Rummikub")

# Windows : AppUserModelID affiché dans la barre des tâches
if sys.platform == "win32":
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Rummikub")

import contextlib
import json
import subprocess
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


def _lancer_actualise_ui_si_flag():
    """Si Actualise a déposé un flag de mise à jour dans le dossier
    d'installation, lance ActualiseUI.exe avant l'ouverture de la fenêtre.
    Ne doit JAMAIS bloquer le démarrage de Rummikub. Les deux chemins du
    flag (``actualise_ui``, ``bat``) sont validés avant tout lancement
    (SEC-003, voir rummikub.actualise.valider_chemin_actualise) : un chemin
    absent, de mauvaise extension ou hors de la racine Actualise autorisée
    est ignoré, sans lancer quoi que ce soit. Une erreur de droits sur le
    test d'existence du flag (``PermissionError``, non capturée par
    ``Path.exists()``) ne doit pas non plus bloquer le démarrage."""
    _flag = Path(sys.executable).parent / "actualise_update.flag"
    try:
        if not _flag.exists():
            return
    except OSError:
        return
    try:
        _data = json.loads(_flag.read_text(encoding="utf-8"))
    except Exception:
        return  # drapeau illisible : ne jamais bloquer le démarrage
    from rummikub.actualise import valider_chemin_actualise
    _actualise_ui = valider_chemin_actualise(_data.get("actualise_ui"))
    _bat = valider_chemin_actualise(_data.get("bat"))
    if _actualise_ui is None or _bat is None:
        print("[Rummikub] Flag de mise a jour ignore : chemin actualise_ui/bat "
              "invalide ou hors de la racine Actualise autorisee.",
              file=sys.stderr)
        return
    with contextlib.suppress(Exception):  # ne jamais bloquer le démarrage de Rummikub
        # aucun shell ; _actualise_ui/_bat validés ci-dessus par
        # valider_chemin_actualise (existence, extension .bat/.exe, sous la
        # racine Actualise autorisée) ; _flag et sys.executable sont des
        # chemins internes à Rummikub, non saisis par l'utilisateur
        subprocess.Popen([  # noqa: S603  # nosec B603
            str(_actualise_ui),
            "--bat", str(_bat),
            "--flag", str(_flag),
            "--relancer", sys.executable,
        ])


def _lancer_actualise_au_demarrage():
    """Au démarrage de Rummikub, lance Actualise en arrière-plan s'il est
    installé (C:\\Actualise\\Actualise.exe), avec l'argument `--config
    rummikub`. Non-bloquant : ne doit JAMAIS empêcher ni retarder le
    démarrage du jeu. Absence ou échec → simple log discret, aucune exception.
    Une erreur de droits sur le test d'existence (``PermissionError``, non
    capturée par ``Path.exists()``) est traitée comme une absence."""
    _actualise = Path(r"C:\Actualise\Actualise.exe")
    try:
        if not _actualise.exists():
            return
    except OSError:
        return
    try:
        # chemin et arguments fixes, aucune saisie utilisateur
        subprocess.Popen([str(_actualise), "--config", "rummikub"])  # noqa: S603  # nosec B603
    except Exception as exc:
        # Log discret : ne jamais bloquer le démarrage de Rummikub.
        print(f"[Rummikub] Lancement d'Actualise ignoré : {exc}", file=sys.stderr)


if __name__ == "__main__":
    # Autotest en ligne de commande (issue #208) : vérifie, SANS ouvrir de
    # fenêtre et SANS importer l'interface graphique (pywebview), que le
    # solveur exact d'Expert (highspy + numpy) fonctionne dans ce binaire. La
    # détection a lieu AVANT tout import de rummikub.ui.application pour ne
    # charger ni pywebview ni le moteur de fenêtre. Fonctionne depuis les
    # sources comme depuis l'exécutable gelé.
    if "--autotest" in sys.argv[1:]:
        from rummikub.autotest import executer_autotest
        raise SystemExit(executer_autotest(sys.argv[1:]))

    _lancer_actualise_au_demarrage()
    _lancer_actualise_ui_si_flag()
    from rummikub.ui.application import main
    raise SystemExit(main())
