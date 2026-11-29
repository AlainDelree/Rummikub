"""Résolution et vérification de l'environnement Python dédié à la
construction du paquet .deb (PyInstaller) — issue #303.

La construction (``scripts/construire_deb.py``) et la publication
(``scripts/publier_deb.py``) ont besoin de PyInstaller, installé uniquement
dans un environnement Python dédié (``~/venv_build_rummikub`` par défaut,
surchargeable avec la variable d'environnement ``RUMMIKUB_VENV_BUILD``), pas
dans l'environnement actif au moment du lancement. Ce module permet à ces
deux scripts d'utiliser automatiquement cet environnement, quel que soit le
python qui les a lancés, sans jamais créer cet environnement ni y installer
quoi que ce soit en silence.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

VARIABLE_ENV = "RUMMIKUB_VENV_BUILD"
VENV_PAR_DEFAUT = Path.home() / "venv_build_rummikub"


def chemin_venv() -> Path:
    override = os.environ.get(VARIABLE_ENV)
    return Path(override).expanduser() if override else VENV_PAR_DEFAUT


def chemin_python() -> Path:
    return chemin_venv() / "bin" / "python3"


def commande_creation() -> str:
    venv = chemin_venv()
    return f"python3 -m venv {venv} && {venv}/bin/pip install pyinstaller"


class EnvironnementBuildIntrouvable(SystemExit):
    """Levée pour arrêter un script avec un message clair en français,
    jamais pour créer ou réparer l'environnement automatiquement."""

    def __init__(self) -> None:
        super().__init__(
            "[venv_build] ERREUR : l'environnement Python dédié à la "
            f"construction ({chemin_venv()}) est introuvable ou n'a pas "
            f"PyInstaller. Créez-le avec : {commande_creation()}"
            f" (variable d'environnement {VARIABLE_ENV} pour utiliser un "
            "autre emplacement).")


def verifier_pyinstaller_present() -> None:
    """Vérifie, SANS rien construire ni installer, que l'environnement
    dédié existe et contient PyInstaller. Lève un message clair en français
    sinon."""
    python = chemin_python()
    if not python.exists():
        raise EnvironnementBuildIntrouvable
    # chemin fixe (environnement dédié local), aucune saisie utilisateur
    resultat = subprocess.run(  # noqa: S603  # nosec B603
        [str(python), "-c", "import PyInstaller"],
        capture_output=True, text=True, check=False)
    if resultat.returncode != 0:
        raise EnvironnementBuildIntrouvable


def relancer_si_necessaire() -> None:
    """Si l'interpréteur courant n'est pas celui de l'environnement dédié,
    vérifie que cet environnement existe et contient PyInstaller, puis
    relance le script en cours avec cet interpréteur (remplace le processus
    courant). Ne revient jamais si la relance a lieu ; ne revient normalement
    que si l'interpréteur courant est déjà le bon."""
    python = chemin_python()
    if Path(sys.executable).resolve() == python.resolve():
        return
    verifier_pyinstaller_present()
    # interpréteur fixe (environnement dédié résolu ci-dessus), aucune saisie utilisateur
    os.execv(str(python), [str(python), *sys.argv])  # noqa: S606  # nosec B606
