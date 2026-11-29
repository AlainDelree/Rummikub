# Issue #298 — Mode test : voir la main de l'IA + rejeu d'un coup depuis le journal

## Contexte

Alain veut pouvoir tester le jeu en voyant les tuiles que l'IA a en main,
pour comprendre certains de ses coups (par exemple quand elle semble
remodeler des combinaisons sans nécessité). Cette fonction est réservée au
test : un joueur normal ne doit jamais la voir ni la déclencher par
accident. Il faut en plus pouvoir rejouer et analyser un coup d'IA plus
tard à partir du journal de parties.

## Modifications

- **Option de test « voir la main de l'IA »** : clé `voir_main_ia` de
  `config.json` (`reglages.py`, défaut `False`), même convention que
  `log_parties` — aucune case dans les réglages, réservée à un joueur qui
  sait éditer ce fichier. Propagée dans `etat["config"]["voir_main_ia"]`
  par `ui/application.py` (`naviguer_vers_jeu`/`reprendre_jeu`), comme
  `mode_reorg`/`tri_auto`/`dezoom_auto`.
- **Panneau « Main de l'IA (test) »** (`ui/web/jeu.html`/`jeu.css`/`jeu.js`) :
  affiche, en lecture seule, le chevalet de chaque IA (nommée quand il y en
  a plusieurs), mis à jour à chaque tour (`rafraichirPanneauMainIA`, appelée
  depuis `rafraichirTout`). Absent par défaut (`hidden`) ; repliable
  (`basculerPanneauMainIA`, replié par défaut) ; placé dans le HTML APRÈS le
  sac de pioche et la légende des pourtours dans le panneau gauche, pour
  qu'il ne puisse jamais les repousser hors de vue, plié ou déplié (hauteur
  interne bornée + défilement en complément, comme le résumé du dernier
  coup de l'IA, issue #287). Les tuiles affichées ne reçoivent aucun
  écouteur de clic/glisser : jamais modifiables, ne changent jamais le
  comportement du jeu.
- **Rejeu direct d'un tour d'IA depuis le journal** (`persistance/
  journal.py`, `ui/api.py:jeu_ia_jouer`) : chaque entrée d'un tour d'IA
  porte désormais aussi `plateau_avant`, `main_ia_avant` et
  `ids_tuiles_posees`, qui rendent ce coup entièrement rejouable à partir
  de la SEULE entrée courante — auparavant, il fallait relire l'entrée
  PRÉCÉDENTE du journal (méthode toujours utilisée par
  `persistance/coups_rates.py`, mais impossible pour la toute première
  action d'un fichier). Clés omises pour un coup humain ou une
  `"annulation"` : rétrocompatible, journaux antérieurs non affectés,
  comportement du jeu inchangé que l'option de test soit active ou non.
- **Documentation** : nouvelle section 12 dans
  `docs/contexte/coups_rates_bilan.md` (où régler l'option, ce qu'elle
  affiche, format exact des 3 nouveaux champs du journal).

## Tests

- `tests/test_journal_rejeu_ia.py` : `plateau_avant`/`main_ia_avant`/
  `ids_tuiles_posees` présents et exacts pour une pose et une pioche d'IA
  (IA pilotée par un `jouer_ia` monkeypatché, décision contrôlée), absents
  pour un coup humain.
- `tests/test_playwright_panneau_main_ia.py` (Playwright sur `jeu.html`,
  mock minimal, jamais l'application réelle — voir
  `docs/contexte/tests_frontend.md` §7) : panneau absent par défaut et
  quand l'option est explicitement désactivée, présent quand elle est
  active, chaque IA nommée avec ses propres tuiles, replié par défaut puis
  dépliable, tuiles jamais modifiables (clic sans effet), et ne masque
  jamais le sac de pioche ni la légende des pourtours à deux tailles
  d'écran de portable (vérifié via `offsetTop`, insensible au défilement
  automatique du navigateur au clic).
- Suite complète (`pytest -q -m "not lent"`) : 635 passed, 13 skipped (hors
  tests Playwright lourds marqués `lent`) — un seul échec rencontré
  (`test_echeance_tour.py::
  test_coup_inchange_avec_budget_confortable_intermediaire`), confirmé
  flaky et sans rapport avec cette tâche (passe seul, sensibilité connue à
  la charge machine, voir `docs/contexte/tests_frontend.md` §6).
- `ruff check --select S .` : aucun avertissement.

## Comment retrouver ces informations

- **Activer l'option** : ajouter `"voir_main_ia": true` dans `config.json`
  (racine du dépôt en développement, dossier de données utilisateur pour
  une installation — voir README « Données personnelles »), puis relancer
  le jeu. Le panneau apparaît replié en bas du panneau gauche, sous le sac
  de pioche et la légende ; cliquer sur son bandeau « 🧪 Main de l'IA
  (test) » pour le déplier/replier.
- **Rejouer un coup d'IA depuis un journal** (`data/logs_parties/
  partie_AAAAMMJJ_HHMMSS.json`, ou l'équivalent sous le dossier de données
  utilisateur) : chercher l'entrée du tour voulu dans `actions`. Si elle
  porte `auteur_index` sur un joueur IA, elle contient directement
  `plateau_avant`, `main_ia_avant` et `ids_tuiles_posees` ; le plateau après
  le coup est le champ `plateau` de cette MÊME entrée. Pour un tour plus
  ancien sans ces 3 champs (journal écrit avant cette issue), retomber sur
  la méthode décrite au §11 de `docs/contexte/coups_rates_bilan.md` :
  lire le `plateau`/`mains_joueurs` de l'entrée PRÉCÉDENTE.
