"""Tests de ``scripts/publier_deb.py`` (issue #292) : vérifications
préalables (outil ``gh`` installé/connecté, Release déjà existante, balise
correspondant à ``version.json``) et idempotence de l'ajout du texte
d'installation Ubuntu dans la description de la Release.

Aucun test n'appelle le vrai ``gh`` ni ne touche à une vraie Release :
``subprocess.run`` est entièrement simulé.
"""
import json
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import publier_deb as M


class _ResultatFaux:
    def __init__(self, returncode: int, stdout: str = "", stderr: str = ""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class _GhSimule:
    """Simule ``gh`` : répond selon la sous-commande, sans jamais lancer de
    vrai processus. ``appels`` garde la trace de ce qui a été demandé."""

    def __init__(self, *, auth_ok=True, release_existe=True,
                 body="", url="https://github.com/AlainDelree/Rummikub/releases/tag/v15"):
        self.auth_ok = auth_ok
        self.release_existe = release_existe
        self.body = body
        self.url = url
        self.appels: list[list[str]] = []

    def __call__(self, cmd, **kwargs):
        self.appels.append(cmd)
        sous_commande = cmd[1:3]
        if sous_commande == ["auth", "status"]:
            return _ResultatFaux(0 if self.auth_ok else 1)
        if sous_commande == ["release", "view"]:
            if not self.release_existe:
                return _ResultatFaux(1, stderr="release not found")
            return _ResultatFaux(
                0, stdout=json.dumps({"body": self.body, "url": self.url}))
        if sous_commande == ["release", "upload"]:
            return _ResultatFaux(0)
        if sous_commande == ["release", "edit"]:
            return _ResultatFaux(0)
        raise AssertionError(f"commande gh inattendue : {cmd}")


@pytest.fixture
def version_json(tmp_path, monkeypatch):
    def _ecrire(build: int):
        fichier = tmp_path / "version.json"
        fichier.write_text(json.dumps({"build": build, "sha256": "x" * 10}), "utf-8")
        monkeypatch.setattr(M, "RACINE", tmp_path)
        return fichier
    return _ecrire


# --------------------------------------------------------------------------- #
# Point 1 : vérifications préalables
# --------------------------------------------------------------------------- #

def test_gh_non_installe_arrete_sans_rien_faire(monkeypatch):
    monkeypatch.setattr(M.shutil, "which", lambda nom: None)
    with pytest.raises(SystemExit) as exc:
        M.verifier_gh_installe()
    assert "gh" in str(exc.value)
    assert "install" in str(exc.value)


def test_gh_non_connecte_message_clair(monkeypatch):
    gh = _GhSimule(auth_ok=False)
    monkeypatch.setattr(M.subprocess, "run", gh)
    with pytest.raises(SystemExit) as exc:
        M.verifier_gh_connecte()
    assert "connecté" in str(exc.value)


def test_release_absente_ne_cree_rien(monkeypatch):
    gh = _GhSimule(release_existe=False)
    monkeypatch.setattr(M.subprocess, "run", gh)
    with pytest.raises(SystemExit) as exc:
        M.obtenir_release("v99")
    message = str(exc.value)
    assert "n'existe" in message
    assert "ne crée jamais" in message
    # Aucune commande de création n'a été tentée.
    assert all("create" not in appel for appel in gh.appels)


def test_balise_ne_correspond_pas_a_la_version(version_json):
    version_json(build=15)
    with pytest.raises(SystemExit) as exc:
        M.verifier_balise_correspond_version("v16")
    message = str(exc.value)
    assert "v16" in message
    assert "v15" in message


def test_balise_correspond_a_la_version_ne_leve_rien(version_json):
    version_json(build=15)
    M.verifier_balise_correspond_version("v15")  # ne doit pas lever


# --------------------------------------------------------------------------- #
# Point 4 : idempotence du texte d'installation Ubuntu
# --------------------------------------------------------------------------- #

def test_ajoute_le_texte_si_absent():
    description = "## Notes de version\n\nQuelques correctifs."
    nouvelle = M.construire_nouvelle_description(description)
    assert M.MARQUEUR_DEBUT in nouvelle
    assert M.MARQUEUR_FIN in nouvelle
    assert nouvelle.endswith(description)
    assert nouvelle.index(M.MARQUEUR_DEBUT) == 0


def test_relance_ne_duplique_pas_le_texte():
    description = "## Notes de version\n\nQuelques correctifs."
    premiere = M.construire_nouvelle_description(description)
    deuxieme = M.construire_nouvelle_description(premiere)
    assert deuxieme == premiere
    assert deuxieme.count(M.MARQUEUR_DEBUT) == 1
    assert deuxieme.count(M.MARQUEUR_FIN) == 1


def test_relance_met_a_jour_un_bloc_different():
    ancien_bloc = f"{M.MARQUEUR_DEBUT}\nancien texte périmé\n{M.MARQUEUR_FIN}"
    description = f"{ancien_bloc}\n\n## Notes de version"
    nouvelle = M.construire_nouvelle_description(description)
    assert "ancien texte périmé" not in nouvelle
    assert "## Notes de version" in nouvelle
    assert nouvelle.count(M.MARQUEUR_DEBUT) == 1


def test_mettre_a_jour_description_a_blanc_ne_touche_rien(monkeypatch, capsys):
    gh = _GhSimule()
    monkeypatch.setattr(M.subprocess, "run", gh)
    M.mettre_a_jour_description("v15", "## Notes de version", a_blanc=True)
    assert gh.appels == []
    assert "à blanc" in capsys.readouterr().out


def test_mettre_a_jour_description_appelle_release_edit(monkeypatch):
    gh = _GhSimule()
    monkeypatch.setattr(M.subprocess, "run", gh)
    M.mettre_a_jour_description("v15", "## Notes de version", a_blanc=False)
    assert any(appel[1:3] == ["release", "edit"] for appel in gh.appels)


def test_mettre_a_jour_description_deja_a_jour_n_appelle_rien(monkeypatch):
    gh = _GhSimule()
    monkeypatch.setattr(M.subprocess, "run", gh)
    deja_a_jour = M.construire_nouvelle_description("")
    M.mettre_a_jour_description("v15", deja_a_jour, a_blanc=False)
    assert gh.appels == []


# --------------------------------------------------------------------------- #
# Mode à blanc : aucun envoi, aucune reconstruction
# --------------------------------------------------------------------------- #

def test_envoyer_fichiers_a_blanc_ne_lance_rien(monkeypatch, tmp_path, capsys):
    gh = _GhSimule()
    monkeypatch.setattr(M.subprocess, "run", gh)
    M.envoyer_fichiers("v15", [tmp_path / "rummikub_amd64.deb"], a_blanc=True)
    assert gh.appels == []
    assert "à blanc" in capsys.readouterr().out


def test_reconstruire_deb_a_blanc_ne_lance_pas_construire_deb(
        version_json, monkeypatch, capsys):
    version_json(build=15)
    appels = []
    monkeypatch.setattr(
        M.subprocess, "run", lambda *a, **k: appels.append((a, k)))
    fichier_versionne, fichier_fixe = M.reconstruire_deb(a_blanc=True)
    assert appels == []
    assert fichier_versionne.name == "rummikub_1.0.15_amd64.deb"
    assert fichier_fixe.name == "rummikub_amd64.deb"
    assert "à blanc" in capsys.readouterr().out


# --------------------------------------------------------------------------- #
# Issue #303 : le mode à blanc contrôle aussi l'environnement dédié
# (PyInstaller), sans rien construire, et s'arrête avec un message clair si
# cet environnement est absent — avant même de regarder la Release GitHub.
# --------------------------------------------------------------------------- #

def test_main_a_blanc_s_arrete_sur_environnement_absent_sans_toucher_la_release(
        monkeypatch, version_json, tmp_path):
    version_json(build=15)
    gh = _GhSimule()
    monkeypatch.setattr(M.subprocess, "run", gh)
    monkeypatch.setattr(M.shutil, "which", lambda nom: "/usr/bin/gh")
    monkeypatch.setattr(
        M.venv_build, "chemin_python",
        lambda: tmp_path / "venv_absent" / "bin" / "python3")
    monkeypatch.setattr(sys, "argv", ["publier_deb.py", "v15", "--a-blanc"])

    with pytest.raises(SystemExit) as exc:
        M.main()

    assert "introuvable" in str(exc.value)
    # La vérification de l'environnement a lieu avant toute consultation de
    # la Release : « release view » n'a jamais été appelé.
    assert all(appel[1:3] != ["release", "view"] for appel in gh.appels)


def test_main_a_blanc_ne_leve_rien_si_pyinstaller_present(
        monkeypatch, version_json, tmp_path, capsys):
    version_json(build=15)
    gh = _GhSimule()

    venv = tmp_path / "venv_build_rummikub"
    python = venv / "bin" / "python3"
    python.parent.mkdir(parents=True)
    python.touch()

    def _run(cmd, **kwargs):
        if cmd[:1] == [str(python)]:
            return _ResultatFaux(0)
        return gh(cmd, **kwargs)

    monkeypatch.setattr(M.subprocess, "run", _run)
    monkeypatch.setattr(M.shutil, "which", lambda nom: "/usr/bin/gh")
    monkeypatch.setattr(M.venv_build, "chemin_python", lambda: python)
    monkeypatch.setattr(sys, "argv", ["publier_deb.py", "v15", "--a-blanc"])

    assert M.main() == 0
    assert any(appel[1:3] == ["release", "view"] for appel in gh.appels)
