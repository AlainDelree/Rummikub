# Issue #306 — Rendre fiable le test du plafond « préférer simple » sur le cas le plus dur (échec intermittent au pre-push)

## Contexte

Le crochet pre-push avait signalé `tests/test_ia.py::test_preferer_simple_
atteint_le_meme_plafond_sur_le_cas_le_plus_dur` (`lent`, ~20s à lui seul) en
échec au premier essai, réussi à la relance, avec le diagnostic « sensible à
la charge » posé par le crochet lui-même. Comme pour #305, la consigne était
de ne pas présumer de la cause.

Ce worktree est une **reprise d'une tentative précédente de cette même
issue** : plusieurs commits antérieurs (étiquetés par erreur « avant-306 »,
voir plus bas) avaient déjà appliqué le correctif principal et les
mesures qui le justifient. Ce traitement a vérifié ce travail, complété la
mesure (recherche d'autres tests exposés au même mécanisme, demandée par la
tâche mais non documentée dans le worktree repris), relancé la suite
complète plusieurs fois, et rédige ce rapport de clôture qui manquait.

## Mesure (cause établie par essais répétés, pas par supposition)

Le test comparait deux appels chronométrés l'un après l'autre
(`resoudre_coup(..., budget_temps=12.0 * facteur_machine, preferer_simple=
True)` puis `=False`) sur le cas le plus dur du corpus (cascade de jokers à
travers 13 combinaisons, `cas_expert_ia_261026172338_tour61.json`). Le
budget est en **secondes réelles**, même mis à l'échelle de la vitesse
machine par `facteur_machine` (#206, calibré **une seule fois** en début de
session) : une charge CPU **transitoire** (un autre processus qui démarre
ou s'arrête PENDANT le test, non vue par cette calibration faite une fois
pour toutes) peut couper l'un des deux appels plus tôt que l'autre et
inverser la comparaison sans que le solveur soit en cause.

- **Mesure réalisée par la tentative précédente** (conservée ici, vérifiée
  cohérente avec le mécanisme identifié) : 2 échecs sur 30 essais (6,7 %) à
  vide, machine par ailleurs IDLE, SANS charge injectée délibérément — donc
  dus à une activité tierce réelle, trop brève pour `facteur_machine` ; 0
  échec sur 15 essais supplémentaires SOUS CHARGE CPU SOUTENUE dès le début
  (`facteur_machine` compense alors correctement). Confirme que c'est
  l'ASYMÉTRIE d'une charge transitoire ENTRE les deux appels qui pose
  problème, pas la charge soutenue ni un aléa du solveur (le solveur de
  repli, `moteur/solveur.py`, est une recherche pure sans aléa).
- Un test voisin exposé au même cas et au même mécanisme (budget en secondes
  réelles sur le cas le plus dur), `test_solveur_cascade_joker_61_trouve_
  attendu_avec_gros_budget` (un seul appel chronométré, pas une
  comparaison), a été mesuré flaky pour la même raison par la tentative
  précédente : 1 échec observé (3 tuiles au lieu de 4 attendues) sur un
  passage de la suite complète, et à vide, durées mesurées entre 7 et 12,5 s
  sur 20 essais — déjà sans marge face au budget de 12,465 s
  (12 × `facteur_machine` ≈ 1,0385 sur cette machine).
- **Recherche des autres tests exposés au même mécanisme** (demandée par la
  tâche, non faite par la tentative précédente) : sur les 10 tests marqués
  `lent` de la suite (9 dans `test_ia.py`, 1 dans `test_match_solveurs.py`),
  un seul autre repose sur la même comparaison de deux appels chronométrés
  l'un après l'autre : `test_preferer_simple_ne_pose_jamais_moins_de_tuiles_
  au_budget_de_production` (7 cas paramétrés, au budget de PRODUCTION ×
  `facteur_machine`, pas au budget large de 12 s). Mesuré (nouvelle mesure
  de ce traitement, proportionnée à sa durée — ~12 s pour les 7 cas contre
  ~25 s pour le test principal) : **0 échec sur 30 essais à vide, 0 échec
  sur 15 essais sous charge CPU soutenue** (7 processus `yes` sur 8 cœurs) —
  **non flaky, donc non corrigé** (consigne de la tâche : ne corriger que ce
  qui est mesuré instable). Les 3 cas les plus proches du budget total
  (`tour81`, `tour59`, `tour66`, ~3,2 s chacun, proche du double budget de
  production) n'ont montré aucune inversion. Les autres tests `lent`
  utilisent soit un budget large à marge ×6 sans comparaison entre deux
  appels, soit (`test_petit_match_integrite`) une partie entière jouée avec
  contrôle de conservation/optimalité, pas une course entre deux budgets
  chronométrés — hors du mécanisme visé par cette issue, non touchés.
- Après correctif (mesure de cette tentative-ci, en plus de celle de la
  tentative précédente) : suite complète relancée 3 fois d'affilée
  (695 passed, 13 skipped à chaque fois, ~197-237 s), 0 échec.

## Modifications

- `tests/test_ia.py` (déjà committé par la tentative précédente dans ce
  worktree, vérifié correct par ce traitement, non modifié à nouveau) :
  - `test_preferer_simple_atteint_le_meme_plafond_sur_le_cas_le_plus_dur` et
    `test_solveur_cascade_joker_61_trouve_attendu_avec_gros_budget` utilisent
    désormais la fixture `horloge_solveur_deterministe` (déjà existante,
    `tests/conftest.py`, utilisée par `test_solveur_exact_maison.py` et les
    tests de dépassement de budget) au lieu de `facteur_machine` : le budget
    passé à `resoudre_coup` devient un budget de **volume de calcul** (200
    lectures de l'horloge factice) au lieu d'un budget en secondes réelles —
    indépendant de la vitesse ou de la charge de la machine, réelle ou
    simulée. Le résultat exigé est inchangé (même plafond atteint, même
    `attendu_min_tuiles`) : confirmé par mesure que 200 ticks est largement
    suffisant pour que les deux réglages (`preferer_simple` True/False)
    convergent vers leur plafond réel.
- `docs/contexte/solveur_expert.md` (§8bis-bis) : la ligne décrivant les
  tests de `tour61` mentionnait encore un budget de 10-12 s en secondes
  réelles ; mise à jour en 3 lignes pour signaler le passage au budget de
  volume via `horloge_solveur_deterministe` depuis #306 (convention de test
  qui change, le reste de la section — limites réelles du solveur — est
  inchangé).
- `CHANGELOG-306.md` (ce fichier) : rapport de clôture manquant dans le
  worktree repris.

## Points d'attention

- **Aucun changement de comportement du solveur ni du jeu** : seule
  l'horloge vue par `moteur/solveur.py` est substituée, PENDANT LA DURÉE DU
  TEST, par la fixture déjà existante `horloge_solveur_deterministe` — déjà
  utilisée ailleurs dans la suite, aucun nouveau mécanisme introduit.
  L'assertion vérifiée (`preferer_simple` atteint au moins le même plafond
  que l'ancien comportement ; `attendu_min_tuiles` atteint) n'est pas
  affaiblie.
- **Pas de décision de conception nécessaire ici** : contrairement à ce que
  la tâche envisageait comme possibilité (limiter le solveur par volume de
  calcul PLUTÔT QUE par secondes, étude déjà évoquée #222 pour la force des
  niveaux d'IA en production), ce correctif ne change RIEN à la façon dont
  le solveur est borné en production — il ne touche que l'horloge vue par
  DEUX tests qui mesuraient un plafond asymptotique, via une fixture de
  test déjà existante. Rien à trancher par Alain sur ce point pour #306.
  (La question plus large d'#222 — bornage de la force d'Expert par volume
  plutôt que par temps — reste un sujet séparé, déjà documenté dans
  `docs/contexte/solveur_verification_exacte.md` §18, non rouverte ici.)
- `tests/test_ia.py::test_preferer_simple_ne_pose_jamais_moins_de_tuiles_au_
  budget_de_production` reste au budget de production réel (× `facteur_
  machine`, pas de comparaison instable mesurée) — volontairement NON
  modifié : corriger un test non mesuré flaky aurait été hors périmètre de
  la tâche.
- Suite complète : 695 passed, 13 skipped avant et après vérification (le
  correctif était déjà en place dans ce worktree repris), stable sur 3
  relances consécutives.
- Processus de charge CPU (7 × `yes`) lancés et arrêtés par PID exact
  (jamais par nom), aucun processus de charge restant en fin de tâche.
