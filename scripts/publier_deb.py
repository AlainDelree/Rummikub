"""Publie le paquet .deb Ubuntu sur une Release GitHub déjà existante
(issue #292).

Usage (depuis la racine du dépôt) :
    python3 scripts/publier_deb.py vNN [--a-blanc]

Exemple : ``python3 scripts/publier_deb.py v16``.

Ce script NE CRÉE JAMAIS de Release ni de balise : il suppose qu'Alain a
déjà publié la Release GitHub ``vNN`` (installeur et archive Windows). Il
reconstruit ensuite le paquet .deb à partir de la version courante du dépôt
(recompilation forcée, pour ne jamais publier un ancien build), l'envoie sur
cette Release — en remplaçant les fichiers .deb déjà présents, sans jamais
toucher à l'installeur ni à l'archive Windows — puis ajoute en tête de la
description de la Release le texte d'installation Ubuntu (déjà rédigé dans
``README.md``), sans effacer le reste de la description. Relancer le script
sur la même Release ne duplique rien : le texte est repéré et mis à jour,
les fichiers sont simplement remplacés.

Avec ``--a-blanc``, le script fait toutes ses vérifications puis affiche ce
qu'il ferait, sans rien envoyer ni modifier sur GitHub.

Nécessite l'outil ``gh`` (GitHub CLI) installé et connecté à un compte
GitHub (``gh auth login``) — voir docs/contexte/paquet_linux.md.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import venv_build

RACINE = Path(__file__).resolve().parent.parent

NOM_FICHIER_FIXE = "rummikub_amd64.deb"

# Bornes du bloc inséré dans la description de la Release : permettent de le
# retrouver pour le mettre à jour sans le dupliquer, à chaque relance.
MARQUEUR_DEBUT = "<!-- rummikub:installation-ubuntu:debut -->"
MARQUEUR_FIN = "<!-- rummikub:installation-ubuntu:fin -->"

# Texte repris de la section « Jouer » de README.md (installation Ubuntu).
TEXTE_INSTALLATION_UBUNTU = f"""{MARQUEUR_DEBUT}
## Installer sous Ubuntu 24.04 LTS ou plus récent

Deux façons d'installer, au choix :

- **Une seule commande**, dans un terminal (télécharge la dernière version
  et l'installe, dépendances comprises) :

  ```
  curl -fL -o rummikub_amd64.deb https://github.com/AlainDelree/Rummikub/releases/latest/download/rummikub_amd64.deb && sudo apt install -y ./rummikub_amd64.deb
  ```

- **Double-clic** : télécharger le fichier `.deb` ci-dessous, puis
  double-cliquer sur le fichier téléchargé pour l'ouvrir dans le centre de
  logiciels d'Ubuntu et cliquer sur « Installer » (mot de passe demandé au
  besoin).

**Mettre à jour** : relancer la même commande ci-dessus (ou re-télécharger
et réinstaller le fichier `.deb`). Les parties et réglages du joueur ne
sont jamais touchés.

**Désinstaller** : `sudo apt remove rummikub` retire le jeu et son
lanceur ; les parties et réglages du joueur ne sont jamais supprimés.
{MARQUEUR_FIN}"""

_MOTIF_BLOC_EXISTANT = re.compile(
    re.escape(MARQUEUR_DEBUT) + ".*?" + re.escape(MARQUEUR_FIN), re.DOTALL)


class ErreurPublication(SystemExit):
    """Levée pour arrêter le script avec un message clair en français."""

    def __init__(self, message: str) -> None:
        super().__init__(f"[publier_deb] ERREUR : {message}")


def executer_gh(args: list[str]) -> subprocess.CompletedProcess:
    cmd = ["gh", *args]
    # outil fixe ("gh"), aucun shell : même si certains arguments viennent de
    # la ligne de commande (balise) ou de chemins locaux, l'absence de shell
    # exclut toute injection de commande.
    return subprocess.run(cmd, cwd=RACINE, capture_output=True, text=True, check=False)  # noqa: S603  # nosec B603


def verifier_gh_installe() -> None:
    if shutil.which("gh") is None:
        raise ErreurPublication(
            "l'outil « gh » (GitHub CLI) n'est pas installé sur cette "
            "machine. Installez-le depuis https://cli.github.com/ puis "
            "réessayez.")


def verifier_gh_connecte() -> None:
    resultat = executer_gh(["auth", "status"])
    if resultat.returncode != 0:
        raise ErreurPublication(
            "l'outil « gh » n'est pas connecté à un compte GitHub. "
            "Lancez « gh auth login », connectez-vous, puis réessayez.")


def obtenir_release(tag: str) -> tuple[str, str]:
    """Vérifie que la Release de cette balise existe déjà et renvoie
    (description actuelle, adresse de la Release). Ne crée jamais de
    Release : une Release absente est une erreur d'utilisation, pas un cas à
    corriger automatiquement."""
    resultat = executer_gh(["release", "view", tag, "--json", "body,url"])
    if resultat.returncode != 0:
        raise ErreurPublication(
            f"aucune Release GitHub nommée « {tag} » n'existe encore. Ce "
            "script ne crée jamais de Release : publiez d'abord la Release "
            "Windows (installeur et archive) pour cette version sur GitHub, "
            "puis relancez ce script.")
    donnees = json.loads(resultat.stdout)
    return donnees.get("body") or "", donnees["url"]


def lire_build_version() -> int:
    donnees = json.loads((RACINE / "version.json").read_text("utf-8"))
    return int(donnees["build"])


def verifier_balise_correspond_version(tag: str) -> None:
    build = lire_build_version()
    attendu = f"v{build}"
    if tag != attendu:
        raise ErreurPublication(
            f"la balise « {tag} » ne correspond pas à la version actuelle "
            f"du dépôt (son fichier version.json donne la version "
            f"« {attendu} »). Vérifiez que vous avez choisi la bonne "
            "version avant de continuer : ce script ne publie jamais un "
            "paquet d'une version différente de celle de la balise.")


def reconstruire_deb(a_blanc: bool) -> tuple[Path, Path]:
    build = lire_build_version()
    version = f"1.0.{build}"
    fichier_versionne = RACINE / "dist" / f"rummikub_{version}_amd64.deb"
    fichier_fixe = RACINE / "dist" / NOM_FICHIER_FIXE

    if a_blanc:
        print(
            "[publier_deb] (à blanc) reconstruirait le paquet avec "
            "« python3 scripts/construire_deb.py --force-pyinstaller » "
            f"(recompilation forcée), produisant {fichier_versionne.name} "
            f"et {fichier_fixe.name}.")
        return fichier_versionne, fichier_fixe

    print("[publier_deb] Reconstruction du paquet .deb (recompilation "
          "forcée, pour ne jamais publier un ancien build)...")
    cmd = [sys.executable, str(RACINE / "scripts" / "construire_deb.py"),
           "--force-pyinstaller"]
    # script interne du dépôt, arguments fixes, aucun shell
    subprocess.run(cmd, cwd=RACINE, check=True)  # noqa: S603  # nosec B603

    for fichier in (fichier_versionne, fichier_fixe):
        if not fichier.exists():
            raise ErreurPublication(
                f"le fichier attendu « {fichier.name} » n'a pas été produit "
                "par la reconstruction du paquet.")
    return fichier_versionne, fichier_fixe


def envoyer_fichiers(tag: str, fichiers: list[Path], a_blanc: bool) -> None:
    noms = ", ".join(f.name for f in fichiers)
    if a_blanc:
        print(
            f"[publier_deb] (à blanc) enverrait sur la Release « {tag} » : "
            f"{noms} (remplace les fichiers de même nom déjà présents, ne "
            "touche à aucun autre fichier de la Release).")
        return
    print(f"[publier_deb] Envoi sur la Release « {tag} » : {noms}...")
    resultat = executer_gh(
        ["release", "upload", tag, *(str(f) for f in fichiers), "--clobber"])
    if resultat.returncode != 0:
        raise ErreurPublication(
            "l'envoi des fichiers sur la Release a échoué : "
            f"{resultat.stderr.strip()}")


def construire_nouvelle_description(description_actuelle: str) -> str:
    """Ajoute (ou met à jour, sans dupliquer) le texte d'installation Ubuntu
    en tête de la description. Idempotent : relancer sur un résultat déjà à
    jour renvoie une description identique."""
    if _MOTIF_BLOC_EXISTANT.search(description_actuelle):
        return _MOTIF_BLOC_EXISTANT.sub(
            TEXTE_INSTALLATION_UBUNTU, description_actuelle, count=1)
    separateur = "\n\n" if description_actuelle.strip() else ""
    return TEXTE_INSTALLATION_UBUNTU + separateur + description_actuelle


def mettre_a_jour_description(
        tag: str, description_actuelle: str, a_blanc: bool) -> None:
    deja_present = bool(_MOTIF_BLOC_EXISTANT.search(description_actuelle))
    nouvelle = construire_nouvelle_description(description_actuelle)

    if nouvelle == description_actuelle:
        print("[publier_deb] Le texte d'installation Ubuntu est déjà "
              "présent et à jour dans la description de la Release.")
        return

    verbe = "mettrait à jour" if deja_present else "ajouterait en tête de"
    if a_blanc:
        print(f"[publier_deb] (à blanc) {verbe} le texte d'installation "
              "Ubuntu dans la description de la Release.")
        return

    action = "Mise à jour" if deja_present else "Ajout en tête"
    print(f"[publier_deb] {action} du texte d'installation Ubuntu dans la "
          "description de la Release...")
    with tempfile.NamedTemporaryFile(
            "w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(nouvelle)
        chemin_temp = Path(f.name)
    try:
        resultat = executer_gh(
            ["release", "edit", tag, "--notes-file", str(chemin_temp)])
        if resultat.returncode != 0:
            raise ErreurPublication(
                "la mise à jour de la description de la Release a échoué : "
                f"{resultat.stderr.strip()}")
    finally:
        chemin_temp.unlink(missing_ok=True)


COMMANDE_INSTALLATION = (
    "curl -fL -o rummikub_amd64.deb "
    "https://github.com/AlainDelree/Rummikub/releases/latest/download/"
    "rummikub_amd64.deb && sudo apt install -y ./rummikub_amd64.deb")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "balise",
        help="Nom de la balise/Release déjà publiée sur GitHub (ex. v16).")
    parser.add_argument(
        "--a-blanc", action="store_true",
        help="Affiche ce qui serait fait sans rien envoyer ni modifier sur "
             "GitHub.")
    args = parser.parse_args()
    tag = args.balise
    a_blanc = args.a_blanc

    print(f"[publier_deb] Vérifications préalables pour la balise « {tag} » "
          + ("(mode à blanc)..." if a_blanc else "..."))
    verifier_gh_installe()
    verifier_gh_connecte()
    # Contrôlé ici, avant tout travail long, pour que le mode à blanc lève
    # aussi cette erreur sans rien construire (issue #303) : sans cela,
    # l'échec « PyInstaller introuvable » n'apparaissait qu'après la
    # reconstruction réelle, plusieurs secondes plus tard.
    venv_build.verifier_pyinstaller_present()
    description_actuelle, url_release = obtenir_release(tag)
    verifier_balise_correspond_version(tag)
    print(f"[publier_deb] Release trouvée : {url_release}")

    fichier_versionne, fichier_fixe = reconstruire_deb(a_blanc)
    envoyer_fichiers(tag, [fichier_versionne, fichier_fixe], a_blanc)
    mettre_a_jour_description(tag, description_actuelle, a_blanc)

    print()
    titre = "Récapitulatif"
    if a_blanc:
        titre += " (mode à blanc : rien n'a été envoyé ni modifié)"
    print(f"[publier_deb] {titre}")
    print(f"  Release                : {url_release}")
    print(f"  Fichiers envoyés       : {fichier_versionne.name}, "
          f"{fichier_fixe.name}")
    print("  Commande d'installation/mise à jour pour les joueurs :")
    print(f"    {COMMANDE_INSTALLATION}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
