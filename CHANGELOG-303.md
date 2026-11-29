# Issue #303 — La construction du .deb doit utiliser toute seule le bon environnement Python (PyInstaller)

## Contexte

`scripts/publier_deb.py` reconstruit le `.deb` via `scripts/construire_deb.py`,
qui a besoin de PyInstaller, installé uniquement dans un environnement Python
dédié (`~/venv_build_rummikub`). Lancés avec le python3 actif au moment de
l'appel (par exemple celui d'un autre projet), les deux scripts échouaient
avec « PyInstaller introuvable » après plusieurs secondes de travail ; le
mode à blanc ne le montrait pas car il ne construisait rien. Seule parade
avant cette issue : la fonction shell `rummi_deb` d'Alain appelait
explicitement le python de cet environnement — fragile, tout autre appel
retombait dans le piège.

## 1. Nouveau module partagé `scripts/venv_build.py`

Résout le chemin de l'environnement dédié (`~/venv_build_rummikub` par
défaut, surchargeable par la variable d'environnement
`RUMMIKUB_VENV_BUILD`), vérifie sans rien construire ni installer qu'il
existe et contient PyInstaller (`verifier_pyinstaller_present`), et relance
le script en cours avec l'interpréteur de cet environnement si besoin
(`relancer_si_necessaire`, via `os.execv`). N'installe et ne crée jamais
l'environnement automatiquement : son absence lève un message clair en
français avec la commande à lancer pour le créer
(`python3 -m venv ~/venv_build_rummikub && ~/venv_build_rummikub/bin/pip
install pyinstaller`).

## 2. `scripts/construire_deb.py` se relance lui-même

`main()` appelle `venv_build.relancer_si_necessaire()` en tout premier :
si l'interpréteur courant n'est pas déjà celui de l'environnement dédié, le
script se relance avec lui (remplace le processus), quel que soit le python
qui l'a lancé. `construire_pyinstaller()` (qui lance `sys.executable -m
PyInstaller`) utilise donc toujours le bon interpréteur après coup.

## 3. `scripts/publier_deb.py` contrôle l'environnement dès les vérifications préalables

`main()` appelle `venv_build.verifier_pyinstaller_present()` juste après les
contrôles `gh` existants, avant de regarder la Release GitHub — y compris en
mode `--a-blanc`, qui ne construit toujours rien mais lève désormais
l'erreur dès ce contrôle si l'environnement est absent, au lieu de
l'apparition tardive après une reconstruction réelle. La reconstruction
réelle (hors `--a-blanc`) continue de passer par `construire_deb.py` en
sous-processus, qui s'auto-corrige comme au point 2 : aucun changement
nécessaire à cet appel.

## 4. Tests

- `tests/test_venv_build.py` (nouveau) : résolution du chemin par défaut et
  surchargé, variable d'environnement vide traitée comme absente, message
  d'erreur clair (environnement absent / PyInstaller absent), et choix de
  l'interpréteur (`relancer_si_necessaire` ne fait rien si déjà le bon
  interpréteur, relance avec le bon chemin sinon, ne relance jamais si
  l'environnement est absent). `os.execv` et `subprocess.run` entièrement
  simulés : aucune vraie relance ni vérification réelle de PyInstaller.
- `tests/test_publier_deb.py` : deux tests ajoutés pour `main()` en mode à
  blanc — arrêt avec message clair si l'environnement est absent (sans
  jamais appeler `gh release view`), et passage normal si l'environnement
  (simulé) contient PyInstaller.

## 5. Documentation

`docs/contexte/paquet_linux.md` : nouvelle section « Environnement Python
dédié à la construction (issue #303) », et précision que la fonction shell
`rummi_deb` n'a plus besoin d'appeler elle-même le python dédié.

## 6. Vérification

- `ruff check scripts/construire_deb.py scripts/publier_deb.py
  scripts/venv_build.py` : aucune remarque.
- `python3 -m pytest` : 695 passed, 13 skipped (suite complète, aucune
  régression).
- Vérifié en réel (sans construire ni publier) : `publier_deb.py v9999-test
  --a-blanc` avec `RUMMIKUB_VENV_BUILD` pointant vers un dossier absent
  affiche le message d'aide et s'arrête avant tout appel `gh` ; avec
  l'environnement dédié réel de la machine (déjà présent,
  `~/venv_build_rummikub`, PyInstaller 6.22.3), le contrôle passe et le
  script progresse normalement jusqu'à l'étape suivante (ici, Release
  absente pour cette balise de test — attendu). `construire_deb.py --help`
  lancé depuis un python3 sans PyInstaller se relance silencieusement avec
  l'interpréteur dédié et affiche l'aide normalement.
