# Linter — sécurité (règles `S`/bandit, issue #248)

> À lire avant de traiter un avertissement de sécurité du linter (famille
> `ruff --select S`, codes bandit `Bxxx` correspondants).

## Principe

**Corriger plutôt que supprimer** quand c'est possible sans changement de
comportement :
- `try/except/pass` → `with contextlib.suppress(<exception>): ...` (mêmes
  exceptions captées, juste la forme).
- `urlopen` : vérifier que l'adresse commence par `https://` avant l'appel,
  plutôt que suppression aveugle.

## Suppression en ligne (faux positif restant)

Toujours DEUX lignes, jamais un `noqa` ou `nosec` seul :

```python
# raison en clair, par exemple URL constante en https, jamais saisie par l'utilisateur
x = urllib.request.urlopen(URL, timeout=15)  # noqa: S310  # nosec B310
```

Codes bandit/ruff déjà traités comme faux positifs jugés dans Rummikub :
- `S603`/`S607` (↔ `B603`/`B607`) : `subprocess` à arguments fixes ou
  contrôlés par le script appelant (scripts de mesure, `taskkill` par PID).
- `S311` (↔ `B311`) : aléa de jeu (mélange du sac, tirage de l'oubli des
  niveaux, nom aléatoire d'IA, graines de simulation) — sans enjeu crypto.

Un `subprocess` dont un argument provient d'un fichier externe validé par
`valider_chemin_actualise` (issue #234 : existence, extension `.bat`/`.exe`,
racine Actualise autorisée) est traité comme faux positif acquis et justifié
en ligne (`main.py`, `ui/application.py`, les trois lancements d'Actualise) :
cas jugé, pas laissé signalé. La validation des chemins est la mesure qui
justifie l'appel ; SEC-003 est la règle d'audit qui exige cette justification
en ligne.

`S101` (assert) dans `tests/` : convention pytest standard, ignoré par
configuration (voir ci-dessous) — pas une suppression en ligne au cas par
cas.

## État actuel de la configuration ruff (issue #281)

Le dépôt a désormais un `ruff.toml` à la racine :

```toml
[lint]
extend-select = ["S"]

[lint.per-file-ignores]
"tests/*" = ["S101"]
```

`ruff check` (sans option) tourne donc avec les règles `S` (sécurité)
activées en plus de la sélection par défaut, et ignore `S101` (assert) dans
`tests/`. Le crochet pre-push (`ruff --select S main.py src`) reste valide
avec cette configuration (il écrasait déjà la sélection par défaut, donc le
comportement ne change pas pour lui).

Avec cette configuration, les 17 anciens `noqa` `S311`/`S603`/`S607` ne sont
plus signalés `RUF100` : les deux restés nécessaires (`S311`, `S607`) sont
désormais réellement couverts par la sélection par défaut, et le `noqa:
S603` mort de `scripts/tournoi_niveaux.py` ligne 592 a été retiré (le
`S607` du même appel, lui, reste utile et est conservé).

Les 3 remarques `S` qui apparaissaient sous cette configuration ont été
traitées :
- `scripts/construire_deb.py` lignes 59/160 (deux appels `subprocess`,
  `S603`) : même traitement que les cas déjà jugés ci-dessus (arguments
  fixes du script ou fournis par lui-même, aucune saisie utilisateur) —
  raison en clair en commentaire + `noqa: S603  # nosec B603`.
- `tests/test_coups_rates_filtre_date.py` ligne 16 (`S108`, chemin `/tmp`
  en dur) : corrigé plutôt que supprimé — remplacé par la fixture pytest
  `tmp_path`, sans changer les vérifications ni ce que les tests testent
  (ils ne lisent que les noms de fichiers).

`ruff check .` : 0 `RUF100`, 0 remarque `S`.

## État après nettoyage de style (issue #284)

**Vérifier** : `~/Diagnostique_Programme/.venv_outils/bin/ruff check .`
(c'est ce `ruff` — pas forcément celui du `PATH` — que le crochet pre-push
utilise ; version au moment de l'issue #284 : 0.17.3). Avant #284 :
171 remarques. Après : **77**, toutes volontairement laissées en l'état
(aucune n'est une suppression silencieuse : chacune a été examinée). Le
détail (corrections automatiques sûres, `EXE001`, corrections manuelles
neutres) est dans `CHANGELOG.md`, commits de l'issue #284.

Les 24 `EXE001` (scripts/*.py, shebang sans droit d'exécution) sont réglées
(mode 755 en git, aucun lancement documenté n'en dépendait).

Remarques restantes, listées et non corrigées parce que leur correction
peut changer le comportement (ou que le doute n'a pas pu être levé) :

| Règle | Nombre | Fichiers (lignes) | Pourquoi laissée |
|---|---|---|---|
| `BLE001` | 33 | `main.py:41,80` ; `scripts/analyser_coups_rates.py:129,141,752` ; `scripts/analyser_partie.py:49` ; `scripts/bilan_parties.py:45,53` ; `scripts/comparer_solveur_exact.py:273` ; `scripts/match_solveurs.py:177,208,223` ; `scripts/profil_joueur.py:170` ; `scripts/solveur_exact.py:81` ; `src/rummikub/autotest.py:83,91,98,112,123,172` ; `src/rummikub/moteur/description_coup.py:741,974` ; `src/rummikub/moteur/ia.py:220` ; `src/rummikub/moteur/solveur_exact.py:112` ; `src/rummikub/reglages.py:30` ; `src/rummikub/ui/api.py:257` ; `src/rummikub/ui/application.py:32` ; `tests/test_autotest.py:33` ; `tests/test_playwright_*.py` (5 fichiers, un `except Exception` chacun) | `except Exception` large : restreindre le type capturé peut laisser passer une exception que le code actuel traite (dégradation propre, autotest, mock Playwright) — à juger site par site, pas en lot. |
| `RUF013` | 33 | `scripts/comparer_niveaux_ia.py` (23 lignes, fonctions `comparer`/`comparer_match_simple`/variantes) ; `src/rummikub/moteur/description_coup.py:717,759,923×2` ; `src/rummikub/persistance/bilan.py:192,193×2` ; `src/rummikub/persistance/coups_rates.py:109,598` ; `src/rummikub/persistance/journal.py:160,161` | `def f(x: int = None)` au lieu de `int \| None` : signatures publiques (fonctions de `moteur/`, `persistance/`, appelées par l'UI et les scripts) — corriger la signature sans vérifier chaque appelant risque de changer un contrat typé ailleurs dans le dépôt. |
| `RUF015` | 4 | `tests/test_coups_rates_parties_liees.py:166,178,212,241` | `[... for ... ][0]` vs `next(...)` : change le type d'exception si la recherche échoue (`IndexError` -> `StopIteration`) — effet de bord sur le diagnostic d'un futur échec de test, laissé pour ne pas changer ce signal. |
| `SIM115` | 2 | `scripts/comparer_niveaux_ia.py:690,692` | `open()` sans `with` mais fichiers gardés ouverts et écrits par petits bouts sur toute la durée de `comparer()` (~140 lignes, plusieurs points de retour) : passer par `with`/`ExitStack` est une restructuration, pas un simple renommage. |
| `PLW1510` | 2 | `scripts/_limite_temps_ferme.py:96` ; `tests/test_autotest.py:149` | `subprocess.run` sans `check` explicite : ajouter `check=True` changerait le comportement en cas d'échec (exception au lieu du code de retour actuellement inspecté) ; ajouter `check=False` est un choix silencieux qui mérite d'être examiné avec le reste de l'appel, pas en lot. |
| `RUF046` | 1 | `src/rummikub/moteur/solveur_exact.py:767` | `int(round(x))` où `x` vient de `highspy` (solution MILP) : si le binding renvoie un scalaire `numpy.float64` plutôt qu'un `float` Python, `round()` seul ne redonnerait pas forcément un `int` compatible avec l'usage en `range()` juste après — risque sur le solveur exact, pas vérifiable sans lancer `highspy`. |
| `F841` | 1 | `tests/test_export_trace.py:47` (`resume`) | Valeur jamais lue mais calculée par `M.comparer(...)`, qui joue une vraie manche IA et écrit un fichier de trace (effet de bord) : laissé pour ne pas toucher à l'appel lui-même. |
| `UP031` | 1 | `tests/test_playwright_accueil_reglages.py:37` | Formatage `%` d'un gros bloc JS mocké (`window.pywebview.api`) : passer à `.format()` exigerait d'échapper toutes les accolades JS littérales (`{`/`}` -> `{{`/`}}`) dans tout le bloc — correction proposée par ruff lui-même marquée « unsafe », trop risqué pour un gain cosmétique. |

Ces 77 remarques sont un état stable et documenté, pas un oubli : toute
nouvelle remarque au-delà de ce total doit être traitée avant de les
mélanger avec cette liste.
