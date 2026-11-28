# Issue #286 — Découpage de `moteur/ia.py` (2004 lignes) en modules plus petits

Point ARC-004 de l'audit. Pur déplacement de code : aucune ligne de logique
réécrite, aucune fonction renommée, aucune règle de jeu ni aucun réglage de
niveau touché — vérifié par comparaison AST des corps de fonctions déplacées
et par une empreinte de contrôle (parties IA vs IA à graines fixes, budget de
solveur large pour neutraliser l'horloge) identique avant/après sur les cinq
niveaux.

- **`scripts/_empreinte_refactor_ia.py`** (nouveau) : rejoue des parties
  déterministes par niveau (`jouer_niveau_bride`, budget large) et hache
  (SHA-256) la suite complète des coups joués — sert de garde-fou pour ce
  découpage et pour toute évolution future de `ia.py`. Applique le garde-fou
  solveur exact (`exiger_solveur_exact_ou_quitter`, issues #223/#224) comme
  les autres scripts de mesure.
- **`src/rummikub/moteur/recherche_coups.py`** (nouveau, 314 lignes) :
  génération de combinaisons candidates depuis le chevalet, extensions du
  plateau, construction/validation d'un coup, coup maximal, scission d'une
  suite longue.
- **`src/rummikub/moteur/jokers.py`** (nouveau, 640 lignes) : tactiques de
  récupération/libération de joker (échange direct, détachement, réduction
  de groupe de 4, scission en milieu de suite), notion de joker « libre »,
  échange « en réserve » — voir `docs/contexte/joker_tactiques.md`.
- **`src/rummikub/moteur/ia.py`** : passe de 2004 à 1128 lignes. Reste en
  bloc tout ce qui lit l'horloge de tour (`_plafond_tour`,
  `_budget_selon_echeance`, `_deadline_effective`), la chaîne de décision par
  niveau (`jouer_niveau_*`, `jouer_ia`, `_fabriquer_niveau`), et les
  fonctions directement monkeypatchées par les tests sur l'objet module
  (`_coup_exact`, `_coup_recherche`, `_coup_sans_rearrangement`,
  `_coup_selon_perturbation`, `_rng_oubli`, `mesurer_perturbation`,
  `_appliquer_joker_utile`, `_appliquer_joker_libre`,
  `_appliquer_echange_differe`) — ces trois dernières restent dans `ia.py`
  bien que tactiquement proches de `jokers.py`, car les tests les remplacent
  directement (`ia._appliquer_joker_libre = ...`) plutôt que d'en remplacer
  l'appelant. Toutes les fonctions déplacées restent réexportées depuis
  `ia.py` (noms publics et privés utilisés ailleurs dans le dépôt, ~40
  points d'import). Ni `recherche_coups.py` ni `jokers.py` n'importent
  `ia.py` (pas de cycle).
- Documentation mise à jour : `docs/contexte/architecture.md`,
  `joker_tactiques.md`, `niveaux_ia_calibrage.md`, `ia_anti_don_joker.md`,
  `linter_securite.md` (numéro de ligne de l'avertissement BLE001
  préexistant), `CONTEXTE.md`. `.audit.json` et `rummikub.spec` ne
  nécessitaient aucune mise à jour (vérifié — imports statiques normaux,
  déjà suivis par l'analyse PyInstaller).
- **Modification de test signalée** (hors cas prévu par l'issue, qui ne
  visait que le changement de cible d'une doublure) :
  `tests/test_garde_fou_scripts_tous.py::test_inventaire_connu` compare
  l'inventaire des scripts à une liste figée en dur ; le nouveau script y a
  été ajouté par nécessité, pas pour masquer une régression.
