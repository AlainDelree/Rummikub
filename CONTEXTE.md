# CONTEXTE — Projet Rummikub

> Fichier injecté automatiquement (4000 premiers caractères) dans le prompt
> de chaque issue CCL. Tenir l'état actuel et les règles, jamais l'historique
> (détail et récits : fichiers de domaine ci-dessous, CHANGELOG.md).

## Règles impératives

- **Jamais de `git push`** : CCL committe en local, Alain vérifie et pousse.
- **Commit de sauvegarde `--allow-empty` AVANT** toute modification.
- **Vérification front-end** (`jeu.js/html/css`, `accueil.js/html/css`...) :
  **ne jamais lancer l'application pywebview réelle** ni un navigateur piloté
  sur l'app réelle (bloque en headless, dépassement de TIMEOUT). Toujours
  **Playwright** sur le fichier HTML concerné + **mock de
  `window.pywebview.api`** (état réaliste construit via le moteur réel si
  besoin) — détail : `tests_frontend.md`.

## Architecture résumée

Python 3.12, pywebview (fenêtre native, navigation par `load_url`, API JS via
`js_api`), PyInstaller onedir (`rummikub.spec`), SQLite (`sqlite3`), portable
Linux/Windows (`pathlib.Path`). `src/rummikub/moteur/` = logique pure (tuiles,
validation, partie, score, ia, niveaux, solveur, solveur_exact,
description_coup) ; `persistance/` = SQLite + journal/bilan/coups_rates ;
`ui/` = application pywebview + API + front `ui/web/`.

## Conventions clés

- État de partie = **dict JSON-sérialisable**, jamais d'objets Python stockés.
- **Le plateau ne perd jamais de tuile** (#187) — contrôlé dans `jouer_tour`.
- Chemins toujours via `pathlib.Path`.
- Suppressions de sécurité du linter (`ruff --select S`) : corriger plutôt que
  supprimer, sinon `noqa`/`nosec` précis + raison en clair sur deux lignes —
  voir `linter_securite.md`.

## Index des fichiers de domaine (`docs/contexte/`)

- `architecture.md` — stack détaillée : avant modif multi-modules.
- `moteur_regles.md` — moteur, manches, état de partie : avant `partie.py`/`score.py`.
- `tests_frontend.md` — tests + méthode Playwright/mock : avant tout test front-end.
- `joker_tactiques.md` — tactiques joker niveau Avancé : avant `ia.py`/`jokers.py` (Avancé).
- `solveur_expert.md` — réarrangement global (Expert) : avant `solveur.py`.
- `solveur_verification_exacte.md` — solveur exact, vérif bibliothèque, limites calcul : avant `solveur_exact.py`.
- `ia_anti_don_joker.md` — règle anti-don de joker (Interm./Avancé/Expert) : avant d'y toucher.
- `coups_rates_bilan.md` — journal, bilan par niveau, coups ratés IA, signalements manuels : avant `journal.py`/`bilan.py`/`coups_rates.py`/`signalements.py`.
- `description_coup.md` — résumé + pas-à-pas d'un coup IA : avant `description_coup.py`.
- `scripts_simulation.md` — scripts simulation IA vs IA : avant `simulation_ia.py`/`comparer_niveaux_ia.py`.
- `niveaux_ia_calibrage.md` — échelle des 5 niveaux IA + calibrage : avant `niveaux.py`.
- `pistes_amelioration_ia.md` — pistes d'amélioration IA à tester : avant de proposer une piste.
- `ia_perturbation_tapis.md` — coups IA perturbant le tapis sans besoin : avant de corriger un coup gaspilleur.
- `paquet_linux.md` — paquet `.deb`, chemins gelés Linux, publication Release : avant `construire_deb.py`/`publier_deb.py`/`config.py`.
- `linter_securite.md` — avertissements `ruff --select S` : avant d'en supprimer un.
