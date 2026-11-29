"""Tests de ``scripts/venv_build.py`` (issue #303) : résolution du chemin de
l'environnement Python dédié à la construction (PyInstaller), surcharge par
variable d'environnement, vérification sans construire, et choix de
l'interpréteur utilisé pour relancer un script.

Aucun test ne lance de vraie construction ni ne relance réellement un
processus : ``subprocess.run`` et ``os.execv`` sont entièrement simulés.
"""
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import venv_build as M


class _ResultatFaux:
    def __init__(self, returncode: int):
        self.returncode = returncode
        self.stdout = ""
        self.stderr = ""


# --------------------------------------------------------------------------- #
# Chemin de l'environnement dédié : défaut et surcharge
# --------------------------------------------------------------------------- #

def test_chemin_venv_par_defaut(monkeypatch):
    monkeypatch.delenv(M.VARIABLE_ENV, raising=False)
    assert M.chemin_venv() == M.VENV_PAR_DEFAUT


def test_chemin_venv_surchargeable_par_variable_env(monkeypatch, tmp_path):
    autre = tmp_path / "autre_venv"
    monkeypatch.setenv(M.VARIABLE_ENV, str(autre))
    assert M.chemin_venv() == autre


def test_variable_env_vide_retombe_sur_le_defaut(monkeypatch):
    monkeypatch.setenv(M.VARIABLE_ENV, "")
    assert M.chemin_venv() == M.VENV_PAR_DEFAUT


def test_chemin_python_est_bin_python3_du_venv(monkeypatch, tmp_path):
    monkeypatch.setenv(M.VARIABLE_ENV, str(tmp_path))
    assert M.chemin_python() == tmp_path / "bin" / "python3"


# --------------------------------------------------------------------------- #
# Vérification sans construire (utilisée par le mode à blanc)
# --------------------------------------------------------------------------- #

def test_verifier_leve_message_clair_si_environnement_absent(monkeypatch, tmp_path):
    monkeypatch.setenv(M.VARIABLE_ENV, str(tmp_path / "inexistant"))
    with pytest.raises(SystemExit) as exc:
        M.verifier_pyinstaller_present()
    message = str(exc.value)
    assert "introuvable" in message
    assert "python3 -m venv" in message
    assert "pip install pyinstaller" in message
    assert M.VARIABLE_ENV in message


def test_verifier_leve_message_clair_si_pyinstaller_absent(monkeypatch, tmp_path):
    venv = tmp_path / "venv_build_rummikub"
    python = venv / "bin" / "python3"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setenv(M.VARIABLE_ENV, str(venv))
    monkeypatch.setattr(M.subprocess, "run", lambda *a, **k: _ResultatFaux(1))
    with pytest.raises(SystemExit) as exc:
        M.verifier_pyinstaller_present()
    assert "introuvable" in str(exc.value)


def test_verifier_ne_leve_rien_si_pyinstaller_present(monkeypatch, tmp_path):
    venv = tmp_path / "venv_build_rummikub"
    python = venv / "bin" / "python3"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setenv(M.VARIABLE_ENV, str(venv))
    monkeypatch.setattr(M.subprocess, "run", lambda *a, **k: _ResultatFaux(0))
    M.verifier_pyinstaller_present()  # ne doit pas lever


# --------------------------------------------------------------------------- #
# Choix de l'interpréteur / relance
# --------------------------------------------------------------------------- #

def test_relancer_ne_fait_rien_si_deja_le_bon_interpreteur(monkeypatch):
    monkeypatch.setattr(M, "chemin_python", lambda: Path(sys.executable))
    appels = []
    monkeypatch.setattr(M.os, "execv", lambda *a: appels.append(a))
    M.relancer_si_necessaire()
    assert appels == []


def test_relancer_relance_avec_le_python_dedie(monkeypatch, tmp_path):
    venv = tmp_path / "venv_build_rummikub"
    python = venv / "bin" / "python3"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setenv(M.VARIABLE_ENV, str(venv))
    monkeypatch.setattr(M, "verifier_pyinstaller_present", lambda: None)
    appels = []
    monkeypatch.setattr(M.os, "execv", lambda *a: appels.append(a))
    M.relancer_si_necessaire()
    assert len(appels) == 1
    programme, argv = appels[0]
    assert programme == str(python)
    assert argv[0] == str(python)
    assert argv[1:] == sys.argv


def test_relancer_leve_si_environnement_absent_sans_relancer(monkeypatch, tmp_path):
    monkeypatch.setenv(M.VARIABLE_ENV, str(tmp_path / "inexistant"))
    appels = []
    monkeypatch.setattr(M.os, "execv", lambda *a: appels.append(a))
    with pytest.raises(SystemExit):
        M.relancer_si_necessaire()
    assert appels == []
