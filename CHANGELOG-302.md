# Issue #302 — Deux nettoyages issus du cinquième audit (raison des noqa S311, script retiré cité comme courant)

## Contexte

Le cinquième audit de sécurité ne relevait rien de bloquant, mais deux
nettoyages mineurs restaient à faire : des suppressions `noqa: S311` /
`nosec B311` sans raison écrite, et une mention obsolète de
`valider_bas_echelle.py` dans la doc de calibrage. Aucun comportement du
jeu ne change.

## 1. Raison des suppressions `S311`/`B311` sans justification

Recherche exhaustive de `S311`/`B311` dans tout le dépôt : 3 suppressions
dans `scripts/` étaient sans raison en clair au-dessus (les autres
occurrences, dans `scripts/`, `src/` et `tests/`, en portaient déjà une).
Raison ajoutée, copiée des scripts jumeaux qui la portent déjà (pas
inventée) :

- `scripts/analyser_perturbation_tapis.py:382` (`rng_graines =
  random.Random(seed)`, ligne 376 avant modification) — une ligne,
  formulation identique à
  `comparer_niveaux_ia.py`/`profil_joueur.py`/`verifier_simplicite_expert.py`/
  `verifier_solveur_exhaustif.py` : « aléa de jeu (graines de simulation),
  sans enjeu de sécurité ».
- `scripts/analyser_suites_multi_combos.py:256` (même motif, ligne 255
  avant modification) — même raison.
- `scripts/analyser_perturbation_tapis.py:314` (`random.seed(graine)`,
  fonction `jouer_partie`) — sans raison du tout (juste `# nosec B311`) ;
  raison copiée mot pour mot de son jumeau exact
  `scripts/analyser_suites_multi_combos.py:183-187` (même fonction
  `jouer_partie`, même usage du `random` global pour que `--seed`
  reproduise la donne, `graine_ia` ne couvrant que l'oubli de l'IA).

Les deux occurrences déjà sans raison citées dans l'issue (lignes 376 et
255 avant modification) sont incluses ci-dessus. Deux occurrences
supplémentaires sans raison ont été trouvées dans `tests/`
(`test_solveur_exact_maison.py:206`, `test_verif_solveur.py:62`) — hors
périmètre de l'issue (limité à `scripts/`), **non touchées** ;
signalé ici pour mémoire.

## 2. `scripts/valider_bas_echelle.py` cité comme outil courant

`docs/contexte/niveaux_ia_calibrage.md` lignes 82-84 présentait
`scripts/valider_bas_echelle.py` comme l'outil actuel de validation
ciblée du bas de l'échelle, alors que ce script n'existe plus dans
`scripts/` (retiré, remplacé par `scripts/calibrer_echelle.py` depuis
l'issue #240 — voir la section « Outils de calibrage » du même fichier,
plus bas). Corrigé pour citer l'outil actuel et ses options réelles
(`--reglage "Niveau=perturbation/oubli"`), avec un renvoi vers la section
qui le détaille. Aucune autre occurrence de `valider_bas_echelle.py` dans
`docs/contexte/` (recherche confirmée).

## 3. Vérification

- `~/Diagnostique_Programme/.venv_outils/bin/ruff check .` : 0 remarque
  `S`, 0 `RUF100` (86 remarques au total, toutes pré-existantes et hors
  famille `S`/`RUF100` — drift normal depuis l'état documenté de #284,
  sans rapport avec cette issue). Le crochet pre-push
  (`ruff --select S main.py src`) passerait.
- `python3 -m pytest` : 683 passed, 13 skipped.
