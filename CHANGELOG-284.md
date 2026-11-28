# Issue #284 — Style ruff : corrections sûres restantes et classement du reste avant la v15

Dernier nettoyage de style avant la v15 (point PRO-001 de l'audit) : aucun
changement de comportement du jeu, des scripts de mesure ni de l'installeur.
Ruff utilisé pour toutes les mesures : celui du crochet pre-push
(`~/Diagnostique_Programme/.venv_outils/bin/ruff`, version 0.17.3). Travail
en 3 commits (le 4e est cette documentation).

- **Commit 1 — corrections automatiques sûres** (`ruff check --fix`, sans
  `--unsafe-fixes`, 35 fichiers, 48 remarques) : `I001` (tri des imports,
  diff relu fichier par fichier — jamais de déplacement au-delà du bloc
  contigu suivant une manipulation de `sys.path`), `F401` (imports
  réellement inutilisés, vérifiés), `UP034`, `PIE808`, `RUF051`, `UP045`
  (`Optional[int]` -> `int \| None`, annotation seulement), `RUF010`,
  `PLR0402`, `FURB122`.
- **Commit 2 — EXE001** (24 scripts, `scripts/*.py`) : droit d'exécution
  git (755), aucune ligne de contenu touchée. Vérifié avant : aucun
  lancement documenté n'utilise le shebang (toujours `python3
  scripts/xxx.py`), `rummikub.spec` (PyInstaller) ne liste que `main.py` +
  `src/rummikub/ui/web`, `scripts/construire_deb.py` ne touche jamais
  `scripts/`.
- **Commit 3 — corrections manuelles neutres** (12 fichiers, 20
  remarques) : `C408` (9, `evaluation_main.py`, `dict(...)` -> littéral),
  `PERF102` (2, `ia.py`, clé de boucle inutilisée -> `.values()`),
  `SIM103` (1, `bilan.py`), `RUF059` (1, variable renommée `_niveau`),
  `RUF007` (1, `zip` -> `itertools.pairwise`), `PIE810` (1, `startswith`
  fusionné), `ISC004` (3, parenthèses ajoutées autour d'une concaténation
  de chaînes déjà voulue), `F841` (2, valeurs mortes sans effet de bord
  supprimées), `SIM115` (1, `tests/conftest.py`, `open()` -> `with`, même
  point de fermeture).
- **Documentation** : `docs/contexte/linter_securite.md` mis à jour — état
  final (171 -> 77 remarques), tableau des 77 restantes volontairement
  laissées (fichier, ligne, règle, raison), commande de vérification.

**Laissé volontairement, pas corrigé** (peut changer le comportement ou le
doute n'a pas pu être levé) : `BLE001` (33, `except Exception` à juger site
par site), `RUF013` (33, signatures publiques de `moteur/`/`persistance/`),
`RUF015` (4, changerait le type d'exception en cas d'échec de recherche),
`SIM115` (2 restants, fichiers ouverts/écrits sur toute la durée d'une
fonction de ~140 lignes), `PLW1510` (2, `check=True/False` explicite
changerait la gestion d'échec), `RUF046` (1, dépend du type réel renvoyé
par `highspy`, non vérifiable sans l'exécuter), `F841` (1, valeur issue
d'un appel à effet de bord, `M.comparer`), `UP031` (1, bloc JS mocké —
la correction de ruff lui-même nécessiterait d'échapper toutes les
accolades JS, marquée « unsafe » par ruff). Détail complet dans
`docs/contexte/linter_securite.md`.

**Vérifications finales** : `ruff check` 171 -> 77 (table complète dans
`linter_securite.md`) ; crochet pre-push (même `ruff --select S main.py
src`) toujours au vert (0 remarque de sécurité, inchangé depuis #281) ;
`ruff format --check` non lancé (pas demandé par l'issue) ; suite de tests
complète lancée 3 fois (avant, après le lot 1, après le lot 3) : **597
passed, 13 skipped** à chaque fois, aucune baisse ; `py_compile` de tous
les fichiers Python modifiés : OK ; `git diff --stat` des 3 commits : seuls
des fichiers de style/droits, aucune modification de logique de jeu.
