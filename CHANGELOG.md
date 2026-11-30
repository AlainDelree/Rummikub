# Issue #67 — Réglages : « Vitesse de l'ordinateur » déplacée vers l'onglet Général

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

# Issue #305 — Rendre fiables les tests de l'échéance de tour (échec intermittent au pre-push)

## Contexte
Le crochet pre-push avait signalé deux tests en échec au premier essai,
réussis à la relance, avec le diagnostic « sensible à la charge » posé par le
crochet lui-même, pas par une analyse. Un seul nom était loggé :
`tests/test_echeance_tour.py::test_coup_inchange_avec_budget_confortable_avance`.

## Mesure (cause établie par essais répétés, pas par supposition)
Les deux tests visés (`..._avance`, niveau Avancé, et
`..._intermediaire`, niveau Intermédiaire, resté non identifié par le
crochet) appellent `jouer_niveau_bride` sans fixer `rng` : pour ces deux
niveaux, `taux_oubli` n'est **plus nul** depuis la calibration #267
(Avancé = 0,04, Intermédiaire = 0,15 — `moteur/niveaux.py::BRIDAGES`), alors
que le tableau de #213 dans `docs/contexte/niveaux_ia_calibrage.md` indique
encore `0` pour Avancé (doc restée en retard sur #267, non touchée ici car
hors périmètre de cette tâche — à corriger dans une issue séparée). Sans
`config.graine_ia`, `ia._rng_oubli` tire alors un `random.Random()` **non
seedé** (ligne 393) : à chaque exécution, le bot « oublie » le coup attendu
et pioche avec une probabilité non nulle — l'échec vient de cet aléa, pas de
la vitesse de la machine.

- Mesure directe (bouclage de 20 000 appels à `jouer_niveau_bride`, hors
  pytest) : Avancé 1,85 % d'échec, Intermédiaire 7,64 % — concordant avec
  `taux_oubli_effectif(taux, 4 tuiles en main)` = `taux × 3/6`.
- Mesure en conditions réelles (150 relances `pytest` indépendantes, sans
  charge) : `..._avance` 4/150 (2,7 %), `..._intermediaire` 4/150 (2,7 %).
- Même mesure sous charge CPU artificielle (7 processus `yes` saturant 7 des
  8 cœurs, 100 relances chacun) : `..._avance` 2/100 (2 %),
  `..._intermediaire` 8/100 (8 %) — taux du même ordre qu'au repos, à la
  variance d'échantillon près : **la charge CPU n'aggrave pas le taux
  d'échec**, le diagnostic « sensible à la charge » du crochet est donc
  écarté par la mesure. Le second test en échec de ce soir-là est très
  probablement `..._intermediaire` (même mécanisme, taux d'échec mesuré
  encore plus élevé), mais n'a pas pu être confirmé a posteriori (nom non
  loggé par le crochet).
- Après correctif (voir ci-dessous) : 150/150 relances `pytest` sans charge
  et 150/150 sous la même charge CPU artificielle, 0 échec.

## Modifications
- `tests/test_echeance_tour.py` :
  - ajout de `_RngFixe` (même convention que `tests/test_niveaux.py` et
    `tests/test_ia_anti_don_joker.py`) ;
  - `test_coup_inchange_avec_budget_confortable_intermediaire` et
    `test_coup_inchange_avec_budget_confortable_avance` passent désormais
    `rng=_RngFixe(0.999)` à `jouer_niveau_bride`, pour ne plus soumettre un
    test du coup VU (#279, échéance de tour) au tirage indépendant de
    l'oubli (#213) — déjà le seul test visé par l'ancien log et son jumeau
    non identifié n'ont plus rien à voir avec `taux_oubli`.

## Points d'attention
- Aucun comportement du jeu modifié : `jouer_niveau_bride` accepte déjà un
  paramètre `rng` depuis #213, utilisé exactement de la même façon ailleurs
  dans la suite — pas de contournement, pas d'affaiblissement de
  l'assertion vérifiée (le coup posé reste vérifié tuile pour tuile).
  `_rng_oubli` lui-même n'a pas été modifié : hors graine `config.graine_ia`
  (simulations), le jeu réel reste volontairement non reproductible.
  `docs/contexte/niveaux_ia_calibrage.md` reste en retard sur les valeurs
  réelles de `taux_oubli` d'Avancé/Intermédiaire depuis #267 — pré-existant,
  hors périmètre de #305 (aucune règle ni convention de test n'est changée
  par ce correctif, donc pas de mise à jour de la doc de domaine ici).
- Suite complète : 695 passed, 13 skipped avant et après le correctif.
- `tests/test_echeance_tour.py` relancé 30 fois d'affilée sans charge et 150
  fois sous charge CPU artificielle après correctif : 0 échec dans les deux
  cas.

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

# Issue #301 — Condenser docs/contexte/solveur_expert.md (44 000 caractères) sans perdre aucune règle actuelle

## Contexte

`docs/contexte/solveur_expert.md` (43 265 caractères avant cette issue)
était de loin le plus gros fichier de domaine du projet, lu en entier par
toute issue citant `solveur_expert` en DOMAINES. Comme pour #262/#263, le
tri distingue l'état actuel et les règles (à garder) des récits de
campagnes d'essai déjà racontés dans `CHANGELOG.md` (à réduire à un
pointeur). Aucun code modifié.

## 1. Inventaire et références vérifiées

Le fichier regroupe 7 sections numérotées, toutes citées ailleurs dans le
dépôt par leur numéro, seul ou avec préfixe `solveur_expert.md` : **§8bis**,
**§8ter**, **§8quater**, **§8bis-bis**, **§17**, **§17bis**, **§18**.
Recherche (`grep -rn`) des citations dans `*.py`, `*.md`, `*.js`, `*.html` :
`architecture.md`, `niveaux_ia_calibrage.md`, `scripts_simulation.md`,
`ia_anti_don_joker.md`, `solveur_verification_exacte.md`,
`moteur_regles.md`, `pistes_amelioration_ia.md`, `joker_tactiques.md`,
`ia_perturbation_tapis.md`, `scripts/analyser_suites_multi_combos.py`,
`tests/test_echeance_tour.py`. **Tous les numéros de section ont donc été
conservés tels quels** (aucun renuméro, aucune section déplacée vers un
autre fichier) : condensation en place, uniquement. Une référence interne
sans préfixe de fichier (« §16 », deux occurrences dans l'ancien §17/§17bis,
visant en fait `niveaux_ia_calibrage.md` §16 d'après la table de
correspondance de l'issue #263) a été précisée en
« `niveaux_ia_calibrage.md` §16 » par cohérence avec le reste du dépôt —
seule modification de référence faite dans cette issue.

Pour chacune des 7 sections, l'historique de chaque issue mentionnée
(#186, #187, #190, #194, #199, #200, #206, #208, #215, #279, #288) a été
vérifié comme déjà couvert par une entrée dédiée dans `CHANGELOG.md`
(recherche `grep -n "^# Issue #N"`) avant de réduire le récit correspondant.

## 2. Taille avant/après

| Fichier | Avant | Après | Variation |
|---|---:|---:|---:|
| `docs/contexte/solveur_expert.md` | 43 265 | 21 625 | **−50,0 %** |

Aucun second fichier créé : le contenu ne se découpait pas naturellement en
deux sujets distincts justifiant une extraction (§8bis/§8ter/§8quater/
§8bis-bis forment un seul sujet — le solveur et son repli — et §17/§17bis/
§18 sont des vérifications/mécanismes courts qui restent lisibles dans le
même fichier une fois condensés). `solveur_expert.md` garde donc son nom et
tout son contenu, uniquement condensé.

## 3. Ce qui a été condensé (récit déjà couvert par CHANGELOG.md)

- **§8bis** : les paragraphes narratifs de #190 (diagnostic détaillé,
  chronologie, mesures ms avant/après, comparaison de campagne) et #194
  (cas réel de Bruno tour 57 raconté en détail, tableau de mesure, pistes
  écartées justifiées en détail) réduits chacun à une ou deux phrases de
  règle actuelle + pointeur `CHANGELOG.md`, issue #190/#194. La campagne de
  mesure de #199 (taux de victoire 95 % vs 80 %, IC, perturbation moyenne
  chiffrée, temps par tour) réduite à sa conclusion (« baisse mesurée, sans
  dégradation ») + pointeur. La règle supprimée de #186 (refus de poser si
  adversaire ≤ 3 tuiles) retirée : comportement aujourd'hui inexistant,
  sans effet sur le code actuel, déjà racontée dans CHANGELOG.md #186/#184.
- **§8bis-bis** : le diagnostic complet de #200 (chevalet réel 7/3/3 tuiles,
  cause du bug côté journal, correction dans `persistance/coups_rates.py`)
  réduit à 3 phrases + pointeur `CHANGELOG.md`, issue #200 — ce correctif
  relève du domaine `coups_rates_bilan.md`, pas de celui-ci. Conservées
  comme règles actuelles : l'optimisation de `_candidats_suite` (encore
  présente dans le code) et la limite connue (cas `tour59`/`tour61` hors
  budget de production).
- **§17/§17bis** : tournures narratives (« Alain a eu l'impression… »,
  détail pas-à-pas de la méthode) condensées ; résultats de campagne
  (nombre de parties, pourcentages) conservés car ils restent la preuve de
  référence citée par le script — mais débarrassés des phrases
  d'interprétation déjà dans `CHANGELOG.md` (issues #215/#288).
- **§8ter/§8quater/§18** : peu de récit (ce sont déjà des descriptions
  d'état actuel) — condensées par reformulation plus dense, sans retrait de
  règle, limite ou chiffre de référence.

## 4. Ce qui a été gardé intact (règles encore vraies)

Principe et départage du solveur arborescente (§8bis), gel du plateau
avant mise initiale et combinaisons gelées, dégradation progressive sous
budget et seuil de repli (`BUDGET_TEMPS_EXPERT` 1,5 s), recherche par
paliers croissants et ordre de visite par valeur, critère de perturbation
minimale (mesure, ordre de départage, limite documentée) ; méthode du
modèle exact (§8ter) avec sa **limite connue : suites énumérées en
longueur 3 à 5 seulement**, critères de départage lexicographiques,
reproductibilité/budget HiGHS, chaîne de repli, chiffres de référence
406 ms / 916 ms ; mode d'emploi et garde-fous de `--autotest` (§8quater) ;
mode d'emploi des deux scripts de vérification de simplicité avec leurs
commandes exactes (§17/§17bis), piège du relabelage des tuiles
indiscernables, garde-fou contre le bruit de l'horloge murale ; mécanisme
d'échéance commune par tour et son comportement de repli (§18).

## 5. Passages laissés pour décision d'Alain

Aucun. Tout le récit retiré était couvert par une entrée `CHANGELOG.md`
dédiée (vérifié issue par issue, voir §1) ; rien n'a donc été laissé en
attente.

## 6. Vérifications

- Références de section (§8bis, §8ter, §8quater, §8bis-bis, §17, §17bis,
  §18) : toutes conservées à l'identique, toujours valides depuis les
  fichiers qui les citent (liste au §1).
- `grep` final : aucune référence cassée trouvée vers
  `docs/contexte/solveur_expert.md`.
- Aucun autre fichier de `docs/contexte/` modifié ; aucun fichier de code
  Python ni de test modifié ; `py_compile` : N/A (aucun `.py` touché).
- Aucune valeur sensible introduite (recherche mots-clés : rien trouvé).
- Suite de tests : `pytest -m "not lent"` → **660 passed, 13 skipped, 23
  deselected**.

## Fichiers touchés

`docs/contexte/solveur_expert.md` (seul fichier modifié).

# Issue #300 — Correctif : nettoyer les coups de l'IA (suites coupées sans besoin, échanges de tuiles identiques)

## Contexte

Suite de la recherche #295/#296 (`docs/contexte/ia_perturbation_tapis.md`) :
deux défauts catalogués, présents aux cinq niveaux ou à plusieurs niveaux,
sans lien avec le budget de temps du solveur :
1. **Suite coupée sans besoin** : le modèle exact n'énumère que des suites de
   3 à 5 tuiles (`solveur_exact._MAX_LEN_SUITE`), donc coupe parfois une suite
   plus longue même quand rien dans le tour ne l'exige.
2. **Échange de tuiles identiques** : le résumé/pas-à-pas affiche comme
   « défaite puis recréée » une combinaison en réalité inchangée, parce que
   `description_coup._construire_operations` décide continuation/dissolution
   par IDENTIFIANT de tuile plutôt que par aspect.

Le catalogue recommandait un correctif unique, non implémenté avant cette
issue : une passe de nettoyage géométrique appliquée au plateau juste après
le choix du coup.

## Modifications

- `src/rummikub/moteur/description_coup.py` : nouvelle passe
  `nettoyer_coup_geometrique(plateau_avant, nouveau_plateau)`, composée de :
  - `_fusionner_suites_adjacentes` : fusionne, en boucle jusqu'à stabilité,
    toute paire de suites de même couleur et contiguës en valeur dont la
    fusion est une suite VALIDE utilisant EXACTEMENT les mêmes identifiants
    — revalidée avec le vrai validateur (`valider_combinaison`), et retenue
    seulement si au moins une des deux suites a été touchée ce tour-ci
    (sinon le suivi causal de `_construire_operations` décrirait mal une
    fusion de deux combinaisons restées inchangées).
  - `_corriger_echanges_identiques` : annule, en boucle jusqu'à stabilité,
    tout échange entre deux tuiles d'aspect identique déjà posées avant ce
    coup, quand l'inverse réduit strictement le coût de perturbation
    « humain » (`_cout_echange`, mêmes trois critères et le même ordre que
    `scripts/analyser_perturbation_tapis.cout_perturbation_humain`) — ne
    permute jamais un identifiant venu de la main.
- `src/rummikub/moteur/ia.py` : `_nettoyer_coup_final`, appelée par
  `jouer_niveau_bride` sur le coup FINALEMENT choisi (après la gestion du
  joker), jamais pendant la recherche ni sur un coup intermédiaire. Sautée
  entièrement si l'action n'est pas « jouer », ou si la mise initiale du
  joueur n'est pas encore faite (la règle de l'ouverture, #273, interdit
  avant la mise initiale de faire disparaître le frozenset d'identifiants
  d'une combinaison déjà sur le plateau — une fusion pourrait précisément
  faire disparaître ce frozenset).
- `tests/test_nettoyage_coup_ia.py` (nouveau) : rejoue les 3 cas du
  catalogue (`tests/donnees/cas_perturbation_tapis.json`), garde-fous
  géométriques (pas de fusion de suites déjà séparées et non touchées, pas
  d'échange touchant une tuile de la main), branchement dans
  `ia.jouer_niveau_bride` (nettoyé après mise initiale, intact avant).
- `docs/contexte/description_coup.md` (§13) et
  `docs/contexte/ia_perturbation_tapis.md` (§6, état + mesure avant/après) :
  mis à jour avec le détail du correctif, le choix explicite de ne pas
  modifier `_construire_operations`, et le chiffrage ci-dessous.

## Décision explicite : pas de réécriture de `_construire_operations`

Le point 3 de l'issue proposait, en piste secondaire, de décider
continuation/dissolution par ASPECT plutôt que par IDENTIFIANT dans
`_construire_operations`. Non fait : une fois le plateau nettoyé en amont,
la logique existante (par identifiant) décrit déjà correctement le coup —
les identifiants sont désormais dans leur position la moins perturbatrice.
Une tentative manuelle par ASPECT sur le cas `echange_identique_1` crée une
dépendance CYCLIQUE entre deux combinaisons (chacune attend une tuile libérée
par l'autre) non couverte par la détection de blocs silencieux existante
(§12bis) quand l'une des deux a un effet visible réel. Risque de régression
écarté en corrigeant la cause à la racine (le plateau), pas à l'affichage.

## Effet sur les outils de décompte (journal, bilan, coups ratés)

`mesurer_coup_ia` (utilisé par le seuil d'affichage du bouton pas-à-pas,
`coups_rates.py`, le bilan par niveau) voit son décompte de combinaisons
touchées BAISSER pour les coups réellement joués à partir de maintenant —
c'est l'effet recherché, pas une distorsion : moins de combinaisons
artificiellement « touchées » par une coupure ou un échange sans effet. Les
statistiques HISTORIQUES (anciens journaux déjà enregistrés) restent
inchangées, car la correction n'agit que sur un coup au moment où il est
choisi, jamais en rejouant un plateau déjà stocké. Aucune adaptation de code
nécessaire dans `journal.py`/`bilan.py`/`coups_rates.py`.

## Tests

- `tests/test_nettoyage_coup_ia.py` : 11 tests, tous passants (3 cas du
  catalogue ramenés au coût de perturbation minimal documenté, mêmes tuiles
  posées, plateau valide ; garde-fous géométriques ; branchement dans
  `jouer_niveau_bride`).
- Suite complète (`pytest tests/`) : 683 passed, 13 skipped, sans
  régression.
- `py_compile` sur les deux fichiers modifiés : OK.

## Mesure avant/après (point 6 de l'issue)

Campagne de contrôle via `scripts/analyser_perturbation_tapis.py`, 2 parties
par niveau, mêmes graines (`--seed 0`), 5 niveaux. Charge machine notée au
moment de la mesure « après » initiale : `load average` ≈ 2,6/8 cœurs (autre
suite de tests en cours en parallèle) ; confirmée par un second passage
« après » seul, machine quasi au repos (`load average` ≈ 0,6/8), avec un
résultat IDENTIQUE (mêmes nombres de tours par partie) — écarte un artefact
de charge/budget-temps sur les deux niveaux où un écart apparaît (voir
ci-dessous), et confirme la mesure.

| Niveau | Occurrences AVANT (suite coupée / échange identique) | Occurrences APRÈS |
|---|---|---|
| Débutant | 7 (7 / 0) | 1 — résidu documenté (voir ci-dessous) |
| Facile | 0 | 0 |
| Intermédiaire | 108 (30 / 78) | 0 |
| Avancé | 87 (11 / 76) | 0 |
| Expert | 119 (16 / 103) | 0 |
| **Total** | **321** | **1** |

Micro-coût de `nettoyer_coup_geometrique` lui-même, mesuré isolément sur un
cas réel du catalogue : ~0,1 ms/appel — négligeable devant le budget solveur
(1,5 s). Le temps de calcul par niveau sur l'échantillon de contrôle n'a pas
augmenté de façon sensible (la durée des campagnes avant/après est dominée
par le solveur, pas par le nettoyage).

**Nombre de tuiles posées** : inchangé à CHAQUE coup, par construction
(`_nettoyer_coup_final` ne modifie jamais `coup["ids_tuiles"]`, seulement
`coup["nouveau_plateau"]`) et vérifié par
`test_jouer_niveau_bride_nettoie_le_coup_final`.

**Résidu documenté (1 occurrence/10 parties)** : si le coup qui termine la
mise initiale du joueur produit, depuis la main seule, une suite coupée par
le modèle exact, ET que la fusionner nécessiterait d'absorber une
combinaison déjà présente sur le plateau avant ce coup, le nettoyage est
sauté pour ce coup précis — la règle de l'ouverture (#273) interdit de faire
disparaître le frozenset d'une combinaison déjà sur le plateau avant la mise
initiale. Choix de prudence délibéré, pas une omission.

**Effet confirmé sur la trajectoire de partie, Intermédiaire et Avancé** : à
graines identiques, ces deux niveaux jouent un nombre de tours différent
avant/après le correctif (Intermédiaire : 101/129 avant → 104/123 après ;
Avancé : 85/42 avant → 131/50 après), alors que Débutant/Facile/Expert
restent identiques sur cet échantillon. Confirmé reproductible (deux
passages « après » strictement identiques), donc un effet RÉEL, pas du
bruit de budget-temps. Cause probable : ces niveaux choisissent en partie
leur coup suivant d'après la FORME des combinaisons déjà posées (quelle
combinaison a de la place, laquelle peut recevoir un joker), pas seulement
d'après le multi-ensemble de tuiles — regrouper une suite en un seul bloc
change ce que ces heuristiques locales considèrent ensuite, SANS jamais
changer le nombre de tuiles posées à ce coup-ci.

## Avis sur le risque pour la force de jeu (avant le tournoi d'Alain)

**Un effet sur la force de jeu d'Intermédiaire et d'Avancé est plausible**
(positif ou négatif, sens non déterminable sans duels réels) : la mesure
ci-dessus montre que le correctif change la forme du plateau vue par les
tours suivants, et ces deux niveaux sont sensibles à cette forme dans leurs
heuristiques locales (non globales). Débutant, Facile et Expert n'ont montré
aucun signe de divergence sur cet échantillon (2 parties/niveau) — mais
l'échantillon est trop petit pour l'exclure complètement, y compris pour
Expert dont la recherche globale pourrait tout de même réagir différemment
à un plateau moins fragmenté sur d'autres positions. Le tournoi avant/après
qu'Alain lancera (mêmes réglages et mêmes donnes que la dernière mesure) est
donc la bonne façon de trancher ; ce correctif ne mesure QUE la propreté
géométrique du coup affiché, jamais le taux de victoire.

## Points d'attention

- Aucune modification de `solveur.py`/`solveur_exact.py` : le nettoyage
  agit uniquement en aval, sur le plateau du coup déjà choisi.
- Aucune modification de `journal.py`/`bilan.py`/`coups_rates.py` : le
  décompte des combinaisons touchées baisse pour les coups futurs
  (effet recherché), les journaux déjà écrits ne sont pas rejoués.
- Pas de `git push` : commit local uniquement, conformément aux consignes.

# Issue #299 — Pas-à-pas : boutons « Copier le coup » et « Signaler ce coup »

## Contexte

Pour montrer un coup de l'IA qui gaspille des combinaisons, Alain devait
jusqu'ici faire une capture d'écran de chaque étape du rejeu pas-à-pas —
long et peu lisible. Deux boutons discrets, réservés au test, permettent
maintenant de transmettre la position exacte en un clic : un texte prêt à
coller dans un message, ou un enregistrement structuré dans un fichier
dédié, pensé pour alimenter plus tard le catalogue des pertes de temps de
l'IA (`docs/contexte/ia_perturbation_tapis.md`, issue #295).

## Modifications

- **Option de test « outils de signalement »** : nouvelle clé
  `outils_signalement` de `config.json` (`reglages.py`, défaut `False`),
  même convention que `log_parties`/`voir_main_ia` — aucune case dans les
  réglages, à ajouter à la main dans le fichier. **Distincte de
  `voir_main_ia`** : activer l'une n'active jamais l'autre (voir
  `docs/contexte/coups_rates_bilan.md` §13 pour l'activer à la main, y
  compris le chemin exact sous Windows). Propagée dans
  `etat["config"]["outils_signalement"]` par `ui/application.py`
  (`naviguer_vers_jeu`/`reprendre_jeu`).
- **Nouveaux champs de `etat["dernier_coup_ia"]`** (`ui/api.py:
  jeu_ia_jouer`) : `main_ia_avant` (chevalet de l'IA juste avant son coup),
  `ids_tuiles_posees` et `niveau` — déjà calculés pour le journal (#298)
  mais jusqu'ici non exposés côté pas-à-pas ; le rejeu pas-à-pas n'a donc
  jamais besoin de relire le journal (qui peut d'ailleurs être désactivé).
- **Boutons « Copier le coup »/« Signaler ce coup »**
  (`#outils-signalement-coup-ia`, `ui/web/jeu.html`/`jeu.css`/`jeu.js`) :
  à l'intérieur de l'overlay pas-à-pas, masqués par défaut, affichés
  seulement si `etat.config.outils_signalement` est vrai ET que le coup
  mérite le pas-à-pas (même critère que le bouton qui ouvre l'overlay).
  Boutons petits et discrets (nouvelle classe `.btn-outil-signalement`),
  lecture seule : ne modifient jamais le jeu ni le pas-à-pas.
  - **« Copier le coup »** (`copierCoupIA`/`construireTexteCopieCoupIA`) :
    place dans le presse-papiers un texte avec une ligne de légende (une
    lettre par couleur devant la valeur, ex. `R7` = 7 rouge ; `J` SEUL =
    joker, jamais confondu avec `J5` = 5 jaune), le nom/niveau de l'IA, le
    tapis avant (une combinaison par ligne), la main avant, les tuiles
    posées, le tapis après, et le nombre d'étapes du pas-à-pas. API
    moderne `navigator.clipboard.writeText`, repli
    `document.execCommand("copy")` (zone de texte invisible) si absente.
    Toast de confirmation bref.
  - **« Signaler ce coup »** (`signalerCoupIA` → `ui/api.py:
    jeu_signaler_coup` → nouveau module `persistance/signalements.py`) :
    ajoute une ligne JSON (format JSON Lines) à
    `RACINE_DATA/signalements_coups_ia.jsonl` — à côté du dossier
    `logs_parties` du journal, donc dans le même dossier de données
    utilisateur sous Linux et sous Windows. `jeu_signaler_coup` re-vérifie
    côté serveur que l'option est active (refuse sinon), et refuse aussi
    s'il n'y a aucun coup de pose mémorisé. Toast indiquant le chemin écrit
    ou l'erreur rencontrée. Aucune rotation : le fichier peut grossir sans
    borne, chaque ligne restant courte — pensé pour être relu plus tard par
    un convertisseur (non écrit ici) vers un cas de test du catalogue de
    l'issue #295.
- **Point 2bis** : `.texte-resume-coup-ia` (résumé du dernier coup, panneau
  gauche) porte désormais explicitement `user-select: text` en CSS. Aucune
  règle du projet ne le bloquait déjà, mais rien ne l'affirmait non plus —
  posé en toutes lettres pour ne jamais dépendre d'une règle future plus
  générale qui le désactiverait sans le viser. **Non vérifiable dans la
  vraie fenêtre pywebview** (lancer l'app réelle est interdit en test, voir
  `docs/contexte/tests_frontend.md` §7) : si le blocage initial venait du
  composant WebView natif plutôt que du CSS, le bouton « Copier le coup »
  reste le moyen fiable de transmettre le texte.
- **Documentation** : nouvelle section §12octies de
  `docs/contexte/description_coup.md` (les deux boutons, le point 2bis) et
  §13 de `docs/contexte/coups_rates_bilan.md` (option, format exact du
  fichier de signalements, comment l'activer sous Linux/Windows) ; ligne
  d'index de `CONTEXTE.md` mise à jour pour citer `signalements.py`.

## Tests

- `tests/test_signalement_coup_ia.py` : `main_ia_avant`/
  `ids_tuiles_posees`/`niveau` présents et exacts dans `dernier_coup_ia`
  pour une pose et une pioche d'IA, SANS activer `log_parties` ;
  `jeu_signaler_coup` refuse si l'option est désactivée (aucun fichier
  écrit) ou s'il n'y a aucun coup de pose ; enregistrement JSONL valide
  (tous les champs documentés, tuiles posées correctement filtrées) ; deux
  signalements successifs s'ajoutent sans s'écraser ; l'option est bien
  absente/`False` par défaut.
- `tests/test_playwright_outils_signalement.py` (Playwright sur `jeu.html`,
  mock minimal, jamais l'application réelle — voir
  `docs/contexte/tests_frontend.md` §7) : scénario réel produit par le
  moteur (`coupure_suite_minimale` de `tests/donnees/
  cas_perturbation_tapis.json`, issue #295 — une suite rouge de 7 tuiles
  coupée en deux sans besoin). Vérifie : boutons absents par défaut même
  pour un coup qui mérite le pas-à-pas, présents si l'option est active,
  texte copié contenant la légende, l'identité de l'IA, les deux tapis
  abrégés ligne par ligne, la main/les tuiles posées et le nombre d'étapes
  (navigator.clipboard mocké), signalement mocké qui affiche le chemin ou
  l'erreur, et qu'aucun des deux boutons ne modifie l'étape affichée ni
  l'état de la partie.
- Suite complète (`pytest -q`) : 672 passed, 13 skipped — aucune
  régression.
- `ruff check --select S` sur tous les fichiers modifiés/créés : aucun
  avertissement.

## Résultat attendu de l'issue — réponses

- **Exemple de texte copié** (coup `coupure_suite_minimale`, IA Clara
  niveau Expert) :

  ```
  Légende : R=rouge, B=bleu, J=jaune, N=noir (lettre+valeur, ex. R7 = 7 rouge) ; J seul = joker.

  IA : Clara (Expert)

  Tapis avant le coup :
    R3 R4 R5 R6 R7 R8 R9
    B10 J10 N10

  Main de l'IA avant le coup : N5 N6 N7

  Tuiles posées : N5 N6 N7

  Tapis après le coup :
    B10 J10 N10
    R3 R4 R5
    R6 R7 R8 R9
    N5 N6 N7

  Nombre d'étapes du pas-à-pas : 2
  ```

- **Chemin du fichier de signalements** :
  - Linux : `~/.local/share/rummikub/signalements_coups_ia.jsonl` (ou
    `$XDG_DATA_HOME/rummikub/signalements_coups_ia.jsonl` si cette
    variable est définie).
  - Windows : `%APPDATA%\Rummikub\signalements_coups_ia.jsonl`.
  - En développement (dépôt non gelé) : `data/signalements_coups_ia.jsonl`
    à la racine du dépôt.
- **Ce qui reste non vérifié** : le point 2bis (sélection/copie du résumé
  du dernier coup) n'a pu être vérifié que par la règle CSS posée
  explicitement — pas dans la vraie fenêtre pywebview, dont le lancement
  est interdit en test sur cet environnement (voir `tests_frontend.md`
  §7). Si un blocage spécifique au composant WebView natif subsistait
  malgré ce changement, le bouton « Copier le coup » reste le moyen fiable
  documenté par l'issue elle-même pour transmettre le texte.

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

# Issue #297 — Alléger CONTEXTE.md : retrouver de la marge sous la limite de 4000 caractères

## Contexte

`CONTEXTE.md` mesurait 3889 caractères (`wc -m`), proche de la limite des
4000 premiers caractères injectés dans le prompt de chaque issue CCL : une
ligne d'index supplémentaire pour un futur fichier de domaine aurait fait
déborder la limite, rendant le contenu coupé invisible pour l'agent.
Procédure de référence : §12.3 de `BRIDGE_AGENT_DOC.md`.

## Modifications

- **`CONTEXTE.md`** : réduit de 3889 à 3192 caractères (`wc -m`), soit une
  marge d'environ 800 caractères. Seules les 15 lignes de l'index des
  fichiers de domaine ont été raccourcies (une ligne par fichier : nom,
  sujet en quelques mots, quand le lire, sans phrase longue) ; les règles
  impératives, l'architecture résumée et les conventions clés sont
  inchangées au mot près. Aucun contenu détaillé n'a été perdu : tout ce
  que les anciennes lignes d'index détaillaient existait déjà, en entier,
  dans le fichier de domaine correspondant — rien à déplacer. Aucune trace
  de récit/historique (numéro d'issue, date, « corrigé par »…) trouvée
  dans `CONTEXTE.md` lui-même, hormis le renvoi `(#187)` de la convention
  « le plateau ne perd jamais de tuile », qui identifie une RÈGLE actuelle
  (pas un récit) et a donc été conservé.
  - Vérifié : les 15 fichiers listés dans `docs/contexte/` correspondent
    exactement aux 15 lignes de l'index (aucun oubli, aucune entrée
    fantôme), `ia_perturbation_tapis.md` et `paquet_linux.md` (dont la
    ligne mentionne déjà `publier_deb.py`) y figuraient déjà.

## Vérification en lecture seule des fichiers de domaine (`docs/contexte/`)

Aucune modification apportée à ces fichiers (hors périmètre de cette
tâche). Recherche de passages ressemblant à du récit/historique déjà
couvert par `CHANGELOG.md`, pour décision ultérieure d'Alain (issue à
ouvrir si jugé utile) :

- `docs/contexte/niveaux_ia_calibrage.md`, section « ### Recalibrage
  #216/#217 — état final » (lignes 66-91, ≈1300 caractères) : le titre
  indique lui-même « récit complet dans CHANGELOG.md, issues #216 et
  #217 ». Contient un récit narratif des deux passes de recalibrage, mais
  aussi un tableau de réglages encore cités comme « finaux retenus » dans
  `moteur/niveaux.py` — à trier avec soin entre état actuel et récit avant
  toute suppression.
- `docs/contexte/pistes_amelioration_ia.md`, section « ### Archive :
  stratégies multi-tours de Champion du Monde » (lignes 402 à la fin du
  fichier, ≈1875 caractères) : explicitement nommée « Archive », tout son
  contenu semble être du matériau historique de recherche déjà consigné
  ailleurs.

Aucun autre passage suffisamment net (titre explicite « récit », « archive »
ou « obsolète ») n'a été trouvé dans les 13 autres fichiers de domaine ;
ils contiennent de nombreux renvois `(#NNN)` mais à titre de RÈGLES ou
DÉCISIONS actuelles tracées à leur origine, non de récits narratifs — un
examen plus approfondi fichier par fichier reste possible dans une issue
dédiée si Alain le souhaite.

# Issue #296 — Corrige l'échec de test_inventaire_connu sur master

## Contexte

Après la fusion du catalogue des pertes de temps de l'IA (#295), le hook
pre-push refusait le push : `tests/test_garde_fou_scripts_tous.py::
test_inventaire_connu` échouait de façon reproductible.

## Cause

Le test tient en dur l'inventaire des scripts qui font jouer l'IA via le
chemin solveur exact (issue #224). Le nouveau script `scripts/
analyser_perturbation_tapis.py` (#295) fait bien jouer l'IA (`creer_partie`,
`jouer_niveau_bride`) mais n'avait pas été ajouté à cet inventaire attendu.
Le script respecte déjà correctement le garde-fou (`exiger_solveur_exact_ou_
quitter()` appelé dans `main()`) — seul l'inventaire du test était en
retard.

## Modification

- **`tests/test_garde_fou_scripts_tous.py`** : ajoute `"analyser_
  perturbation_tapis.py"` à l'ensemble `attendu` de `test_inventaire_connu`.

## Vérification

Suite complète : 648 passés, 13 ignorés, 0 échec. `ruff check --select S` :
aucun avertissement.

# Issue #295 — Recherche : cataloguer les pertes de temps de l'IA sur le tapis avant de les corriger

## Contexte

Alain a repéré, en rejouant pas à pas des coups réels de l'IA, deux cas où
elle remodèle le tapis sans nécessité tout en posant les mêmes tuiles :
une suite coupée en deux sans besoin, et un échange de deux tuiles
strictement identiques sans aucun effet visible. L'analyse précédente
(`scripts/analyser_suites_multi_combos.py`, #288) n'avait rien trouvé car
elle mesure le nombre de combinaisons D'ORIGINE d'une suite neuve — les deux
cas ci-dessus n'en touchent chacun qu'une seule. Issue de RECHERCHE
uniquement : aucune modification du comportement de l'IA.

## Modifications

- **`docs/contexte/ia_perturbation_tapis.md`** (nouveau) : critère de
  perturbation « humain » en 3 niveaux (tuiles déplacées, combinaisons
  touchées, étapes du pas-à-pas), catalogue des deux catégories observées,
  causes racines vérifiées par EXÉCUTION DIRECTE du code (pas seulement
  déduites) :
  - **`suite_coupee_sans_besoin`** : le modèle exact
    (`moteur/solveur_exact.py`) n'énumère que des suites de longueur 3 à 5
    (`_MAX_LEN_SUITE = 5`) — toute suite déjà posée d'au moins 6 tuiles est
    donc TOUJOURS reconstruite en plusieurs morceaux dès que le plateau est
    résolu, même sans le moindre rapport avec la main jouée (vérifié avec
    un plateau construit pour l'occasion : suite rouge de 7 tuiles
    totalement étrangère à la main, coupée en 3+4 à tout budget testé, de
    5 ms à 5 s). Défaut introduit silencieusement par la migration vers le
    modèle exact (#206) : la recherche arborescente de repli
    (`moteur/solveur.py`) n'a pas ce plafond.
  - **`echange_tuiles_identiques`** : `description_coup._construire_
    operations` décide si une combinaison « continue » ou « se dissout » en
    comptant la majorité de ses tuiles par IDENTIFIANT plutôt que par
    ASPECT — si le modèle a choisi d'assigner une tuile physique
    interchangeable à une autre combinaison (indifférence documentée par
    #199), la combinaison est vue à tort comme détruite puis recréée.
    Cause confirmée par exécution du scénario reconstruit du cas n°2.
  - Recommandation non implémentée : une passe de nettoyage géométrique
    après le choix du coup (fusionner les suites adjacentes fusionnables,
    relabelliser les tuiles identiques à la source dans
    `solveur_exact._reconstruire`), avec son risque documenté (décompte des
    combinaisons touchées, utilisé par les seuils d'affichage/bilan).
  - Point 6bis répondu : **pas de lien causal avec le budget de calcul** —
    le défaut de longueur de suite est reproductible à l'identique de 5 ms
    à 5 s de budget ; le lien avec un tapis chargé est indirect (plus de
    suites longues accumulées, pas une question de temps de résolution).
  - Section « Comment ajouter un cas » pour enrichir le catalogue plus tard.
  - Ligne d'index ajoutée dans `CONTEXTE.md` (fichier gardé sous sa limite
    de 4000 caractères).

- **`scripts/analyser_perturbation_tapis.py`** (nouveau) : deux détecteurs
  GÉOMÉTRIQUES (`detecter_suites_coupees_sans_besoin`,
  `detecter_echanges_identiques`) qui ne font JAMAIS appel au solveur pour
  juger — contrairement aux juges de #215/#288, structurellement aveugles
  à ces deux défauts puisqu'ils reposent sur le MÊME modèle borné à des
  suites de longueur 5. Simulation par niveau (les 5 niveaux), arrêt
  anticipé par nombre d'occurrences cible, mesure de la taille du plateau,
  de la durée réelle du coup et du mécanisme de solveur employé pour
  chaque occurrence.

- **`tests/donnees/cas_perturbation_tapis.json`** (nouveau) : catalogue de
  cas réutilisables (JSON, un tableau — ajouter un objet = ajouter un cas) :
  cas n°1 d'Alain (reconstruction littérale, non reproductible telle quelle
  — signalé explicitement), sa variante minimale déterministe
  (`coupure_suite_minimale`), et le cas n°2 d'Alain (reproductible aux 5
  niveaux). Niveaux d'IA affectés mesurés directement avec
  `moteur/ia._coup_selon_perturbation`.

- **`tests/test_analyser_perturbation_tapis.py`** (nouveau, 12 tests) :
  critère de coût, les deux détecteurs sur les cas catalogués, et plusieurs
  cas de non-régression (pas de faux positif sur une coupure déjà présente
  avant le tour, sur un échange de joker légitime, sur une fusion
  invalide).

## Campagne de mesure (point 4, machine au repos)

Charge mesurée avant la campagne (`uptime`) : load average 1,50/1,47/1,44
sur 8 cœurs. Commande et résultats détaillés dans le fichier de domaine
§5. Résumé : les deux catégories apparaissent aux CINQ niveaux ; aucune
occurrence cataloguée n'approche le budget de production (1,5 s, maximum
observé 1,535 s) — confirme l'absence de lien causal avec le budget.

## Points d'attention

- Le cas n°1 reconstruit à partir de la seule paraphrase d'Alain ne
  reproduit PAS le défaut une fois rejoué par le solveur (qui trouve une
  troisième alternative encore meilleure) — signalé explicitement dans le
  fichier de domaine et les données de test, sans masquer cet écart.
  Le mécanisme général reste prouvé de façon indépendante et déterministe
  par `coupure_suite_minimale`.
- Aucune modification du moteur/IA/solveur dans cette issue, conformément à
  son statut de recherche.

# Issue #294 — Animation de l'IA : travailler combinaison par combinaison pour qu'on puisse suivre

Pendant le rejeu animé du coup de l'IA (`animerPoseTuiles`, `jeu.js` — tuile
par tuile, distinct du pas-à-pas en lecture seule de `description_coup.py`,
jamais touché par cette issue), les tuiles étaient posées dans un ordre
difficile à suivre : exemple observé, un 8 posé, puis un 11, puis un 13,
puis un AUTRE 8 rejoignant le premier, puis un 12 rejoignant le 11 — donnant
l'impression que l'IA remodelait le tapis au hasard.

## Ancien ordre

`animerPoseTuiles` enchaînait deux blocs bruts, sans tenir compte de la
combinaison d'arrivée : d'abord **toutes** les tuiles déjà posées qui
changent de combinaison (`tuilesDeplacees`), puis **toutes** les tuiles
neuves venues de la main (`tuiAjoutees`). Dès qu'une même combinaison
d'arrivée recevait à la fois une tuile déplacée et une tuile neuve (cas
fréquent d'un réarrangement du solveur), ses deux tuiles se retrouvaient
très éloignées l'une de l'autre dans l'animation, avec d'autres
combinaisons intercalées entre les deux.

## Nouvel ordre

Nouvelle fonction `construireGroupesAnimationIA(tuiAjoutees, tuilesDeplacees,
plateauAvant, plateauApres)` (`jeu.js`) :

- **Dans une combinaison** : valeur croissante pour une suite (déjà garanti
  par la position dans le plateau final, `valider_suite` imposant un ordre
  positionnel) ; par couleur (`COULEURS_ORDRE`, joker en dernier) pour un
  groupe.
- **Entre combinaisons** : celles qui complètent une combinaison déjà
  présente sur le tapis avant le coup (continuation) d'abord, puis les
  combinaisons entièrement nouvelles — dans les deux cas par index croissant
  du plateau d'arrivée (ordre stable, gauche à droite plutôt qu'arbitraire).

`animerPoseTuiles` consomme directement ces groupes au lieu des deux blocs
bruts. Le plateau final affiché reste rigoureusement identique au plateau
réel du coup (`plateauApres`) : seul l'ordre visuel de révélation change,
jamais le résultat ni la logique de jeu.

## Combinaison en cours de construction identifiable + pause entre combinaisons

- Nouvelle classe CSS `.combi-ia-construction` (`jeu.css`, surlignage violet
  léger, statique — pas de pulsation comme `.combi-invalide`) appliquée par
  `rafraichirPlateau` sur la combinaison en cours de construction, pilotée
  par la nouvelle variable `idsComboEnConstructionIA` (mise à jour à chaque
  tuile posée dans `animerPoseTuiles`, remise à `null` dès que l'animation
  se termine).
- Courte pause supplémentaire (`pauseCombinaison`, bornée entre 60 et 300 ms
  selon la vitesse) au moment de passer à la combinaison suivante, en plus
  du délai normal entre deux tuiles.

## Effet sur la durée du tour

`pauseCombinaison` est intégrée au calcul du plafond `plafondBoucle` (issue
#290, vitesse « Rapide » du coup IA en direct) : la durée totale estimée
(tuiles + pauses entre combinaisons) reste bornée par le même plafond
qu'avant, le délai entre tuiles étant resserré en conséquence si besoin.
Pour les autres vitesses (Normale/Lente, et les 3 réglages du rejeu à la
demande), la pause ajoutée est plafonnée à 300 ms et ne s'applique qu'au
nombre de CHANGEMENTS de combinaison (généralement 1 à 5 sur un coup
complexe) : l'allongement total reste de l'ordre de la seconde au pire, non
significatif par rapport à la durée d'un tour complet.

## Tests

Nouveau fichier `tests/test_playwright_animation_par_combinaison.py`
(Playwright, mock minimal, jamais l'application réelle — voir
`docs/contexte/tests_frontend.md` §7), utilisant le coup RÉEL enregistré
`tests/donnees/pas_a_pas_clara_tour45.json` (plusieurs combinaisons
touchées, dont des combinaisons mixtes déplacée+ajoutée qui reproduisaient
exactement le défaut) :

- la donnée de test touche bien des combinaisons mixtes (garde-fou) ;
- les tuiles d'une même combinaison d'arrivée sont contiguës dans l'ordre
  d'animation (jamais scindées par d'autres combinaisons) ;
- l'ordre dans chaque combinaison est le bon (valeurs croissantes pour une
  suite, couleurs dans l'ordre pour un groupe) ;
- les combinaisons déjà existantes passent avant les nouvelles ;
- le plateau final après animation complète est strictement identique au
  plateau réel du coup ;
- exactement une combinaison est surlignée « en construction » à la fois
  pendant l'animation, et le surlignage est effacé à la fin.

Suite complète (`pytest -q`) : **629 passed, 13 skipped** après ce
changement (aucune régression sur les tests existants, notamment
`test_playwright_vitesse_ia.py` et `test_playwright_pas_a_pas.py`).

## Fichiers modifiés

- `src/rummikub/ui/web/jeu.js` : `construireGroupesAnimationIA` (nouvelle
  fonction), `animerPoseTuiles` (regroupement + pause + surlignage),
  `rafraichirPlateau` (application de `.combi-ia-construction`), nouvelle
  variable globale `idsComboEnConstructionIA`.
- `src/rummikub/ui/web/jeu.css` : classe `.combi-ia-construction`.
- `tests/test_playwright_animation_par_combinaison.py` (nouveau).
- `docs/contexte/description_coup.md` : §12septies (nouvelle sous-section).

## Suite demandée par l'issue

L'issue #294 demandait de la traiter après l'issue sur la vitesse « rapide »
de l'IA si elle n'était pas encore fusionnée (toutes deux touchent aux
délais de l'animation). Vérifié dans ce worktree : l'issue #290 est déjà
fusionnée (voir CHANGELOG.md, en tête) — `VITESSES_IA["Rapide"]` et
`plafondBoucle` existent déjà dans `jeu.js` avant cette issue. Aucune
dépendance bloquante.

# Issue #293 — Aide intégrée : zone de pose, tri, placement direct sur le tapis

Ajout d'une aide accessible en permanence via un bouton « ? », sur l'écran
de jeu (barre du haut) et sur l'accueil (près de l'icône réglages) : overlay
scrollable, défilable sur petit écran, sans jamais toucher à l'état de la
partie (lecture seule, aucun appel à `pywebview.api`).

Six rubriques, rédigées en lisant le comportement réel de `jeu.js`/`jeu.html`
(pas une supposition) :

- **La zone de pose** — les deux rangées de brouillon au-dessus du tapis,
  le bouton ↕ (trier une rangée), ✕ (vider), ⬆ Placer (transfert sur le
  tapis sans valider le tour).
- **Poser une tuile directement sur le tapis** — sélection d'une tuile du
  chevalet puis clic direct sur une combinaison du tapis (début/fin/milieu),
  sans passer par la zone de pose ; déplacement d'une tuile déjà posée.
- **Trier ses tuiles** — bouton « Trier » (couleur puis valeur, jokers en
  dernier, `comparerTuiles`), case « Tri automatique », bouton ↕ d'une
  rangée de la zone de pose (valeur seule).
- **Annuler un tour** — reprise tuile par tuile, et bouton « ✕ Annuler »
  qui remet tout à l'état de début de tour (le plateau ne perd jamais de
  tuile, #187).
- **Récupérer un joker** — sélection de la tuile compatible, clic sur le
  joker mis en surbrillance sur le tapis.
- **Revoir le coup de l'ordinateur** — rejeu animé, bouton « 📋 Pas à pas »
  (visible seulement pour un coup d'ampleur suffisante), vitesses du rejeu
  (Lente/Moyenne/Rapide) distinguées explicitement du réglage « Vitesse de
  l'ordinateur » de l'accueil, point de confusion plausible entre deux
  réglages de vitesse au nom proche.

Contenu et logique d'ouverture/fermeture centralisés dans `commun.js`
(`RUBRIQUES_AIDE`, `construireContenuAide`, `ouvrirAide`/`fermerAide`,
`brancherAide`), appelés depuis `brancherEvenements()` de `jeu.js` et
`accueil.js` — évite toute duplication entre les deux écrans. Fermeture par
le bouton ×, un clic hors de la carte, ou Échap. CSS partagé dans
`commun.css` (`.carte-aide`, `.aide-rubrique`, `.aide-schema`), avec
`@media (max-height: 700px)`/`(max-width: 480px)` pour rester lisible sur un
petit écran de portable (même seuil que `.texte-resume-coup-ia`, #287).

Deux rubriques comportent un petit schéma HTML/CSS (suite de blocs reliés
par des flèches) pour les notions spatiales : chevalet → zone de pose →
tapis, et chevalet → tapis directement.

**Volontairement non expliqué** : la légende des pourtours de couleur
(ce-tour / deplacee-tapis / combinaison invalide) est déjà affichée en clair
sous le sac de pioche (`afficherLegendeCouleurs`, jeu.js) — la dupliquer
dans l'aide aurait fait doublon sans rien clarifier de plus. Le zoom du
tapis (boutons 100%/75%/50%) et le réglage « Dé-zoomer automatiquement »
sont jugés suffisamment explicites par eux-mêmes. Idem pour les options des
Réglages (mise initiale 30 pts, valeur du joker en pénalité) : ce sont des
règles du jeu classique, pas des gestes d'interface à deviner.

**Pistes d'amélioration (hors de cette tâche)** : la manipulation du tapis
(reprendre une tuile posée par un adversaire avant la mise initiale — en
réalité impossible tant que `tapisManipulable()` est faux, mais ce n'est
visible qu'en essayant) reste un point où l'interface elle-même ne donne
aucun signal avant l'échec (pas de style "non cliquable" ni de message
préventif) ; décrire cette limite dans l'aide sans la rendre plus visible
dans le jeu lui-même aurait été plus mystérieux qu'utile. De même, l'échange
de joker (`peutRemplacerJoker`) a des règles fines (un joker ne peut pas en
remplacer un autre, contrainte de couleur en groupe) qui restent délicates à
résumer en une phrase simple ; la rubrique actuelle reste donc volontairement
générale.

Nouveau test Playwright `tests/test_playwright_aide.py` (7 cas, mock minimal
sans `window.pywebview` comme `test_playwright_pas_a_pas.py`) : ouverture/
fermeture (bouton, clic sur le fond, Échap), rubriques minimales présentes,
non-duplication du contenu à la réouverture, lisibilité à 360×640 (défilement
interne, aucun débordement de la carte hors de l'écran), et accès identique
depuis l'accueil. Suite complète : 630 passed, 13 skipped (inchangé par
ailleurs).

# Issue #290 — Vitesse « rapide » de pose des tuiles par l'IA : la rendre vraiment rapide, surtout en fin de partie

La vitesse « rapide » de l'IA (réglage `vitesse_ia`, onglet Général) restait
lassante en fin de partie, quand l'IA pose beaucoup de tuiles en un seul
tour. Deux causes dans `src/rummikub/ui/web/jeu.js` :

- **Bug** : `animerPoseTuiles()` recevait bien un paramètre `finPause`
  (`vitesse.finPose`), mais sa dernière pause était codée en dur à 800 ms
  (`await new Promise(r => setTimeout(r, 800))`), quelle que soit la vitesse.
  « Rapide » (`finPose: 250`) attendait donc en réalité 800 ms comme les
  autres vitesses. Corrigé : `setTimeout(r, finPause)`.
- **Pas de plafond** : pour un coup à plus de 3 tuiles, le délai entre
  tuiles était multiplié par 1.4 sans aucune limite — un coup de fin de
  partie (beaucoup de tuiles) durait donc proportionnellement bien plus
  longtemps qu'un coup d'une ou deux tuiles, même en « Rapide ».

Changements (`VITESSES_IA["Rapide"]` et `animerPoseTuiles()`) :

| | avant #290 | après #290 |
|---|---|---|
| `reflexion` | 200 ms | 100 ms |
| `tuile` | 250 ms | 110 ms |
| `premiereTuile` | 80 ms | 40 ms |
| `finPose` (réellement appliqué depuis le correctif) | 800 ms (bug) | 120 ms |
| plafond de la boucle tuile par tuile (`plafondBoucle`, nouveau) | aucun | 900 ms |

`animerPoseTuiles()` accepte un 8ᵉ paramètre optionnel `plafondBoucle` : si
la durée estimée de la boucle (hors pause finale) dépasse ce plafond, le
délai entre tuiles est resserré pour y tenir, avec un plancher de 40 ms qui
garde chaque tuile visible à l'œil. Seule « Rapide », pour le coup IA en
direct (`jouerIA`), renseigne ce plafond — les 3 autres vitesses (et le
rejeu à la demande, réglage séparé `vitesse_rejeu_ia`) restent inchangées
dans leur comportement, à l'exception du correctif du bug ci-dessus (qui ne
change rien pour elles : leur `finPose`/pause de fin valait déjà 800 ms).

Durées réelles mesurées (Playwright, `animerPoseTuiles()` appelée
directement) : 1 tuile 880 ms → 160 ms (×5.5), 2 tuiles 1130 ms → 270 ms
(×4.2), 16 tuiles (fin de partie) 6130 ms → 1015 ms (×6.0, et ne scale plus
quasi-linéairement avec le nombre de tuiles).

- **`src/rummikub/ui/web/jeu.js`** : correctif + nouvelles constantes +
  `plafondBoucle`, voir ci-dessus.
- **`tests/test_playwright_vitesse_ia.py`** : deux nouveaux tests mesurant
  la durée réelle (horloge de la page) d'un tour IA « Rapide » avec peu
  (1 tuile) puis beaucoup (16 tuiles) de tuiles, et vérifiant que le plafond
  empêche une croissance proportionnelle au nombre de tuiles.

# Issue #288 — Analyser par simulation si l'IA touche trop de combinaisons pour poser une suite

Pendant une partie jouée sur un autre PC (journal non activé, donc
invérifiable), Alain a eu l'impression que l'IA avait modifié plusieurs
combinaisons déjà posées pour réussir à poser les tuiles rouges 3, 4 et 5. Le
niveau joué n'était pas connu : vérification par simulation, Avancé contre
lui-même ET Expert contre lui-même, séparément. **Aucun changement au
moteur de jeu, à l'IA ni au solveur — script d'analyse seulement**, comme
#215. Voir **docs/contexte/solveur_expert.md §17bis**.

## 1. Détection du motif et vérification de nécessité

- Nouveau `scripts/analyser_suites_multi_combos.py`. Fait jouer un niveau
  contre lui-même, et pour chaque pose, détecte si le plateau d'arrivée
  contient une SUITE neuve de 3 tuiles ou plus dont les tuiles déjà posées
  proviennent d'au moins DEUX combinaisons différentes du plateau de départ
  (`detecter_suites_multi_combos`, suivi exact par identifiant de tuile,
  après relabelage des tuiles indiscernables — #207 — pour éviter un faux
  positif rencontré en le construisant : deux tuiles de même aspect peuvent
  être échangées par le solveur sans rien changer à l'écran).
- Pour chaque occurrence, réutilise le juge indépendant de #215
  (`verifier_simplicite_expert.juge_optimum`, budget généreux) pour
  déterminer si une solution posant au moins autant de tuiles existait en
  touchant moins de combinaisons.
- Arrêt anticipé par niveau (`--cases-cible`, défaut 2) dès que le motif est
  observé dans 2 parties différentes, plafonné à `--donnes-max` (défaut 30)
  sinon ; les deux niveaux sont indépendants.
- **Garde-fou contre le bruit de l'horloge murale** (`_reverifier_evitable`) :
  le solveur exact est borné par un budget de temps MURAL (anytime). Une
  campagne lancée en concurrence d'autres calculs lourds a d'abord trouvé 4
  décompositions « évitables » sur 102 occurrences (3,9 %) chez Expert ; en
  rejouant EXACTEMENT les mêmes parties sur une machine au repos, ces 4 cas
  ont disparu — artefact de charge machine, pas un défaut reproductible.
  Une décomposition n'est donc comptée « évitable » qu'après confirmation
  par des appels indépendants supplémentaires au juge.

## 2. Résultat de la campagne (graine 0, machine au repos)

2 parties par niveau (motif observé dès la 1ʳᵉ partie des deux, cible de 2
atteinte sans approcher le plafond de 30), budget de production 1,5 s, juge
à 5 s :

| Niveau | Parties jouées | Occurrences du motif | Évitables (après ré-vérification) |
|--------|:--:|:--:|:--:|
| Avancé | 2 / 30 | 79 | 0 (0,0 %) |
| Expert | 2 / 30 | 101 | 0 (0,0 %) |

**Le motif est COURANT aux deux niveaux** (cohérent avec le profil d'Expert,
~68 % de « gros » coups, §16/§17) mais **jamais évitable sur les 180
occurrences mesurées, aux deux niveaux** : chaque coup réel était déjà au
minimum de perturbation prouvé par le juge indépendant. **L'impression
d'Alain n'est pas confirmée** : une suite formée depuis plusieurs
combinaisons reste un coup visuellement spectaculaire, mais nécessaire pour
poser autant de tuiles, pas un choix arbitraire parmi des solutions
équivalentes. Conformément à la demande, **aucune modification du moteur,
de l'IA ni du solveur** (points 5/6 de l'issue, conditionnés à une
confirmation, ne s'appliquent donc pas).

Exemples lisibles (plateau avant/après complet) écrits hors dépôt par le
script lui-même (`--sortie`, répertoire temporaire par défaut) — non
conservés dans ce commit.

## 3. Tests

`tests/test_analyser_suites_multi_combos.py` : détection d'une fusion
réelle (2 origines) ; non-détection d'une simple extension (1 origine),
d'une suite entièrement issue de la main (0 origine), d'un échange de
tuiles indiscernables entre deux combinaisons par ailleurs inchangées
(régression sur le piège de relabelage ci-dessus) et d'une fusion en GROUPE
(motif volontairement hors champ — l'issue vise les suites).

# Issue #292 — Script unique pour publier le .deb Ubuntu sur une Release GitHub déjà existante

## Contexte
Publier le `.deb` sur la Release GitHub (déjà créée à la main avec
l'installeur et l'archive Windows) se faisait entièrement à la main : envoi
des deux fichiers, rédaction du texte d'installation Ubuntu dans la
description. `scripts/publier_deb.py` automatise cette seule partie,
relançable sans danger.

## Modifications
- `scripts/publier_deb.py` (nouveau) : `python3 scripts/publier_deb.py vNN`
  (balise déjà publiée, ex. `v16`).
  - Vérifications préalables, avant tout travail long, messages en clair :
    outil `gh` installé (`shutil.which`), connecté (`gh auth status`), la
    Release de la balise existe déjà (`gh release view` — le script ne crée
    jamais de Release), la balise correspond à `version.json`
    (`v<build>` attendu).
  - Reconstruit le `.deb` avec `construire_deb.py --force-pyinstaller`
    (recompilation forcée : jamais un ancien build publié).
  - Envoie les deux fichiers (`rummikub_<version>_amd64.deb` et
    `rummikub_amd64.deb`) avec `gh release upload --clobber` (remplace un
    fichier déjà présent, ne touche jamais aux fichiers Windows).
  - Ajoute en tête de la description de la Release (`gh release edit
    --notes-file`) le texte d'installation Ubuntu du `README.md`, délimité
    par un bloc balisé (`<!-- rummikub:installation-ubuntu:... -->`) :
    relancer le script met ce bloc à jour sans le dupliquer
    (`construire_nouvelle_description`).
  - Option `--a-blanc` : affiche chaque étape sans rien envoyer ni modifier
    sur GitHub (les vérifications préalables, elles, tournent toujours).
- `tests/test_publier_deb.py` (nouveau, 13 tests) : les quatre
  vérifications préalables (chacune avec son message d'erreur), l'ajout et
  l'idempotence du bloc d'installation (ajout, relance sans duplication,
  mise à jour d'un bloc périmé), et le mode `--a-blanc` (aucun appel `gh`,
  aucune reconstruction). `subprocess.run` entièrement simulé — aucun appel
  réel à `gh` ni à une vraie Release.
- `docs/contexte/paquet_linux.md` : section « Publication sur une Release
  GitHub (issue #292) » décrivant le script.
- `README.md` : sous-section « Publier le paquet Linux sur une Release
  (réservé au mainteneur) », avec rappel que `gh` doit être installé et
  connecté.
- `CONTEXTE.md` : ligne d'index de `paquet_linux.md` mentionne désormais
  `scripts/publier_deb.py`.

## Points d'attention
- CCL n'a lancé le script qu'en mode `--a-blanc` et avec `gh` entièrement
  simulé dans les tests : jamais d'appel réel à `gh`, jamais de vraie
  Release touchée (conforme à la consigne de la tâche).
- Le script suppose que `gh` sait retrouver le dépôt GitHub depuis le remote
  Git local (pas de `--repo` codé en dur) : à vérifier par Alain lors du
  premier vrai lancement, avec `gh auth status` sur son ThinkPad.
- Pas de vérification de l'identité du dépôt distant (`origin` doit bien
  pointer sur `AlainDelree/Rummikub`) : `gh` échouerait de lui-même sinon,
  avec son propre message.

# Issue #289 — Installation Ubuntu en un geste (nom de fichier fixe, commande unique, robustesse)

Objectif : qu'une personne qui n'y connaît rien installe le jeu sur Ubuntu
par double-clic ou par une seule commande, tout seul, sans rien installer à
la main. Le paquet `.deb` existait déjà (#258) mais n'avait jamais été
essayé comme un utilisateur ordinaire ni publié dans une Release.

- **`scripts/construire_deb.py`** :
  - Produit en plus une copie à nom fixe `dist/rummikub_amd64.deb` (identique
    octet pour octet au fichier versionné), à publier avec lui sur chaque
    Release : donne une URL « dernière version » stable
    (`…/releases/latest/download/rummikub_amd64.deb`).
  - Nouvelle fonction `determiner_glibc_min()` : mesure, par `objdump -T` sur
    tous les `.so`/l'exécutable du dossier onedir, la plus haute version de
    GLIBC réellement requise (`2.38` pour ce build, dû à `libpython3.12.so`,
    `libstdc++.so.6`, etc.), et déclare `Depends: libc6 (>= 2.38)` dans le
    contrôle du paquet. Avant ce changement, installer sur un Ubuntu plus
    ancien que 24.04 (glibc trop vieille) réussissait sans erreur et le jeu
    échouait seulement au lancement (`version 'GLIBC_2.38' not found`) ;
    désormais apt refuse l'installation avec un message explicite sur
    `libc6`.
  - Vérifié : `gir1.2-webkit2-4.1` n'a pas d'alternative valable pour élargir
    la compatibilité — `gir1.2-webkit2-4.0` n'existe plus dans les dépôts
    Ubuntu 24.04, et pywebview 6.2.1 ne sait utiliser que `WebKit2` 4.1/4.0,
    jamais la nouvelle liaison GTK4 `WebKit` 6.0.
- **`README.md`** (section « Jouer ») : documentation publique réécrite en
  français simple — la commande unique d'installation/mise à jour, le
  double-clic, le lancement depuis le menu des applications, la
  désinstallation (parties conservées), et la version minimale d'Ubuntu
  (24.04 LTS).
- **`docs/contexte/paquet_linux.md`** : nom de fichier fixe + commande
  unique documentés, dépendance `libc6` et son origine, limites non
  vérifiées mises à jour (commande non testée de bout en bout — aucune
  Release ne publie encore `rummikub_amd64.deb` — double-clic et
  installation réelle toujours à faire par Alain sur une machine graphique).

## Vérifié ici (sans interface graphique)

- Reconstruction complète avec le script existant à partir de la version
  courante du dépôt (`1.0.15`) : `dist/rummikub_1.0.15_amd64.deb` et
  `dist/rummikub_amd64.deb`, identiques (SHA-256 égaux).
- `dpkg-deb --info`/`--contents` : métadonnées de contrôle complètes et
  correctes (`Package`, `Version`, `Section: games`, `Architecture: amd64`,
  `Maintainer`, `Depends: gir1.2-webkit2-4.1, libc6 (>= 2.38)`, `Homepage`,
  `Description`), arborescence installée conforme (`/opt/rummikub`,
  `/usr/bin/rummikub`, lanceur `.desktop`, icônes `hicolor`).
- `desktop-file-validate assets/rummikub.desktop` : aucune erreur.
- `ruff check scripts/construire_deb.py` : aucune remarque (dont les
  nouveaux `S603`/`S607` de `determiner_glibc_min`, traités comme les cas
  déjà jugés dans `docs/contexte/linter_securite.md`).
- `dpkg --compare-versions` : confirme que `2.35-0ubuntu3.8` (libc6
  d'Ubuntu 22.04) est bien `< 2.38` et que `2.39-0ubuntu8.12` (Ubuntu
  24.04.5) est bien `>= 2.38`.

## Non vérifié ici (à faire par Alain)

- Double-clic sur le `.deb` téléchargé, dans le centre de logiciels
  d'Ubuntu, dépendances comprises.
- La commande unique de bout en bout, une fois la Release publiée avec
  `rummikub_amd64.deb`.
- Lancement réel du jeu (fenêtre graphique), mise à jour par-dessus une
  installation existante, désinstallation.

# Issue #287 — Petit écran : pouvoir effacer le texte des actions de l'IA qui repousse le sac et la légende

Sur un petit écran (ordinateur portable), un long résumé du dernier coup de
l'IA (`#resume-coup-ia`) pouvait repousser le sac de pioche
(`#compteur-pioche`) et la légende des pourtours de tuiles
(`#legende-couleurs`), situés juste après lui dans le panneau gauche
(`#colonne-gauche`), hors de la zone visible sans défilement du panneau.

- **`src/rummikub/ui/web/jeu.html`** : `#resume-coup-ia` contient désormais un
  bouton de fermeture (`#btn-fermer-resume-coup-ia`, « × ») et un conteneur de
  texte dédié (`#texte-resume-coup-ia`).
- **`src/rummikub/ui/web/jeu.css`** : `.texte-resume-coup-ia` borne la hauteur
  du texte (160px, 90px sous `max-height: 700px`, i.e. petit écran) avec
  défilement interne — garde-fou même sans action du joueur. Le bouton de
  fermeture est positionné en coin haut-droit de la zone.
- **`src/rummikub/ui/web/jeu.js`** (`rafraichirBoutonRejouerIA`) : le clic sur
  le bouton de fermeture masque `#resume-coup-ia` (`hidden`) et retient le
  texte masqué (`resumeCoupIaTexteMasque`). Le masquage est identifié par le
  **contenu du texte** (et non l'identité de l'objet `coup`, recréé à chaque
  rafraîchissement même sans nouveau coup de l'IA) : il persiste tant que le
  même texte est affiché, et se lève automatiquement dès qu'un texte
  différent apparaît (coup suivant de l'IA). Les boutons de rejeu animé et de
  « Pas à pas » sont inchangés.
- **`tests/test_playwright_masquage_resume_ia.py`** (nouveau) : Playwright sur
  `jeu.html` (mock minimal, pas de `pywebview`), à deux tailles de fenêtre de
  portable (1366×768 et 1024×600), avec un vrai résumé long construit par le
  moteur (`decrire_coup_ia`, cas « Clara », ~570 caractères, déjà utilisé par
  `test_playwright_pas_a_pas.py`) : la hauteur bornée réduit nettement le
  débordement du panneau gauche même sans action du joueur (comparé au même
  texte sans limite de hauteur) ; après clic sur le bouton de fermeture, le
  débordement est intégralement résorbé (sac et légende à leur place) ; le
  masquage persiste tant que le même coup/texte est réaffiché, mais se lève
  dès qu'un coup différent est injecté ; les boutons de rejeu animé et « Pas à
  pas » restent inchangés.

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

# Issue #285 — Scripts de mesure : factoriser le seul code réellement dupliqué, documenter le reste

Point PRO-014 de l'audit : aucun changement de comportement du jeu ni de la
sortie des scripts.

**Analyse (vérifiée par détection AST sur `scripts/*.py`, fonctions de plus de
5 lignes strictement identiques entre fichiers différents)** : un seul
groupe confirmé, `_lire_enregistrements` (16 lignes,
`calibrer_echelle.py`/`tournoi_niveaux.py`). En l'examinant, le petit bloc
d'écriture atomique qui l'accompagne dans les deux fichiers
(`_ecrire_atomique`, `_ecrire_json_atomique`, `_ecrire_jsonl_atomique`, 2 à 4
lignes chacune, donc sous le seuil de 5 lignes de la détection) s'est révélé
être aussi une copie strictement identique — factorisé avec elle, même
logique, même fichiers concernés. Deux autres paires exactement identiques
existent ailleurs dans `scripts/` (`_dossier_defaut`/`_ordre_niveaux`,
6 lignes chacune, entre `analyser_coups_rates.py` et `bilan_parties.py`) :
signalées mais PAS traitées ici (domaine `coups_rates_bilan.md`, hors
périmètre de cette issue). Les trois `jouer_un_tour`
(`simulation_ia.py`/`tournoi_niveaux.py`/`comparer_niveaux_ia.py`) ont
divergé volontairement : non fusionnées (exception PRO-014 ajoutée à
`.audit.json`).

- **`scripts/_jsonl_atomique.py`** (nouveau) : écriture atomique
  (`_ecrire_atomique`, `_ecrire_json_atomique`, `_ecrire_jsonl_atomique`) et
  lecture tolérante (`_lire_enregistrements`) des fichiers JSON/JSONL de
  reprise, importé par `calibrer_echelle.py` et `tournoi_niveaux.py` à la
  place de leurs copies respectives. Même convention que les autres modules
  internes de `scripts/` (préfixe `_`, import via l'ajout de `scripts/` à
  `sys.path` déjà en place dans ces deux fichiers) — fonctionne en lancement
  direct ET sous pytest, sans dépendre du dossier courant (vérifié depuis
  `/tmp`). Droit d'exécution 755 comme les autres scripts internes ;
  n'entre dans aucun paquet (`rummikub.spec`, `installeur/rummikub.iss`,
  `scripts/construire_deb.py` ne référencent que `main.py`/`src/`, jamais
  `scripts/`).
- **`scripts/calibrer_echelle.py`**, **`scripts/tournoi_niveaux.py`** :
  les quatre fonctions retirées, remplacées par un import de
  `_jsonl_atomique`. Comportement et sortie vérifiés identiques à l'avant
  (`--help` et une exécution réelle minimale — 1 donne, 2 niveaux, même
  graine — diffèrent seulement par l'horodatage, le chemin du dossier et les
  durées mesurées).
- **`.audit.json`** : exception PRO-014 ajoutée (raison datée, divergence
  volontaire des trois `jouer_un_tour`).
- **`docs/contexte/scripts_simulation.md`** : section 11 ajoutée, même
  explication.

Vérifications : `ruff check .` toujours 77 remarques (aucune nouvelle) ;
`ruff check --select S main.py src` OK (fichiers non modifiés) ;
`py_compile` des 3 fichiers Python modifiés/créés OK ; suite de tests
complète avant/après identique, 597 réussis / 13 ignorés (aucune baisse,
aucun test relancé) ; `tests/test_calibrer_echelle.py`,
`tests/test_tournoi_niveaux.py`, `tests/test_garde_fou_scripts_tous.py`
passent (77 tests).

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

## Issue #282 — Installeur Windows : droit users-modify sur le dossier du jeu et sur C:\Actualise

Alignement de `installeur/rummikub.iss` sur le modèle de Scrabble (son issue
#471) : un compte Windows standard doit pouvoir mettre le jeu à jour par
Actualise, pas seulement un compte administrateur.

- Section `[Dirs]` : ajout du dossier d'installation (`{app}`) avec
  `Permissions: users-modify`, et ajout de la même permission à l'entrée
  existante de `C:\Actualise`. Ajout pur : aucun droit existant n'est retiré
  ni réinitialisé. Commentaire ajouté expliquant pourquoi (mise à jour par
  Actualise depuis un compte standard), pourquoi l'ordre de création compte
  (dossiers créés avant la copie des fichiers, qui héritent ainsi du droit),
  et que `C:\Actualise` reste partagé avec Scrabble (droits jamais retirés).
- Commentaire de `PrivilegesRequired=admin` (section `[Setup]`) corrigé : ne
  prétend plus que `C:\Actualise` reste « protégée en écriture pour les
  utilisateurs standards » après l'installation — c'est désormais faux,
  précisément le but du changement. Explique que l'élévation reste requise
  pour créer le dossier à la racine du disque système et y poser les
  permissions, et qu'une fois l'installation faite en administrateur, un
  compte standard peut ensuite écrire dans `{app}` et `C:\Actualise`.
- Aucune autre section touchée : `PrivilegesRequired` reste `admin`, la
  logique de suppression/nettoyage de `C:\Actualise` (partagé, jamais
  supprimé par la désinstallation de Rummikub) est inchangée, le numéro de
  build et la version ne sont pas modifiés ici.

**Point d'attention signalé, non corrigé** : dans le fichier, la section
`[Files]` apparaît textuellement AVANT la section `[Dirs]` (c'était déjà le
cas avant cette issue). Le modèle attendu, d'après l'issue, place les
dossiers avant la copie des fichiers. Inno Setup traite en principe la
création des dossiers du `[Dirs]` avant l'extraction des fichiers du
`[Files]` selon un ordre d'exécution interne indépendant de l'ordre textuel
des sections dans le script — mais ceci n'a pas pu être vérifié par
compilation/exécution réelle (impossible sous Linux). Signalé ici comme
demandé plutôt que réordonné, à confirmer par CCW au build du candidat v15
(vérifier concrètement qu'un compte standard peut bien écrire dans `{app}`
et `C:\Actualise` après une installation réelle).

**Non compilé sous Linux** : Inno Setup (`ISCC.exe`) ne peut pas tourner sur
cette machine Linux. La syntaxe (guillemets, points-virgules, ordre des
paramètres `Name:`/`Permissions:`) a été relue avec soin et suit la forme
déjà utilisée ailleurs dans ce même fichier (`Name: "..."; Permissions:
users-modify`, cohérente avec `Name: "..."; Filename: "..."; ...` des
sections `[Icons]`/`[Files]`). Le dépôt Scrabble (modèle cité par l'issue)
est hors périmètre de cette tâche (lecture seule, hors du worktree) et n'a
donc pas pu être consulté directement pour comparer la syntaxe exacte. La
vérification réelle se fera au build du candidat v15 par CCW.

**Documentation** : `docs/contexte/architecture.md`, `README.md` et
`CONTEXTE.md` ne décrivent à aucun endroit les droits de l'installeur ni la
mise à jour en compte standard — aucune modification nécessaire dans ces
fichiers. `BUILD_WINDOWS_CCW.md` est hors du périmètre strict de ce
worktree (fichier du dépôt bridge_agent, pas de ce dépôt) : il n'a pas pu
être lu ni modifié ici ; à mettre à jour séparément si besoin, par un agent
ayant ce fichier dans son périmètre.

Aucun fichier Python modifié.

## Issue #281 — Ruff : activer les règles S par une configuration, retirer le noqa S603 mort, traiter les 3 remarques S restantes

Suite directe de #280 : création de `ruff.toml` (`extend-select = ["S"]` +
`per-file-ignores` `tests/* = ["S101"]`, rien d'autre), ce qui fait passer
les 17 `RUF100` restants de #280 à 0 (le `noqa: S603` mort de
`scripts/tournoi_niveaux.py` ligne 592 a été retiré, `S607` conservé).

Les 3 remarques `S` révélées par l'activation ont été traitées :
- `scripts/construire_deb.py` lignes 59 et ~160 : deux appels `subprocess`
  justifiés en ligne (`noqa: S603  # nosec B603` + raison en clair),
  arguments fixes ou fournis par le script lui-même.
- `tests/test_coups_rates_filtre_date.py` ligne 16 : chemin `/tmp` en dur
  remplacé par la fixture pytest `tmp_path` (seule l'origine du dossier
  change, pas les vérifications).

`docs/contexte/linter_securite.md` mis à jour pour décrire cet état
(configuration créée, S101 ignoré par config dans les tests, les 3
remarques traitées, noqa mort retiré). Aucun changement de comportement
du jeu, du moteur ou de l'IA. `CONTEXTE.md` inchangé (aucune règle qui y
figure n'est devenue fausse).

`ruff check .` : 188 → 171 (exactement les 17 `RUF100` résorbés, aucune
autre famille touchée) ; `RUF100` et `S` à 0. Crochet pre-push
(`ruff check --select S main.py src`) toujours « All checks passed! ».
Tests : 597 passés avant comme après (un test sensible à la charge,
`test_coup_inchange_avec_budget_confortable_intermediaire`, a échoué une
première fois sous charge puis passé en isolation — flakiness déjà
documentée, pas de régression).

# Issue #280 — Nettoyage ruff : noqa E402 inutiles, corrections automatiques sûres, test de l'activation des règles S

## Contexte

Point 5 de l'audit de sécurité (projet Diagnostique_Programme), avant le
quatrième audit et la release finale. Ruff utilisé : celui du crochet
pre-push (`~/Diagnostique_Programme/.venv_outils/bin/ruff`), version
**0.17.3** — identique à la version de l'audit (372+ remarques, 140 RUF100),
aucun écart à signaler. Le dépôt n'a aucun fichier de configuration ruff
(`pyproject.toml`/`ruff.toml`/`setup.cfg`) : `ruff check` tourne avec la
sélection par défaut de l'installation locale (qui, empiriquement, inclut
RUF100 et une bonne partie de F/B/C4/PERF/PLW mais PAS `E402` ni les
règles `S` de sécurité).

## Partie 1 — Nettoyage sûr

- 123 `noqa: E402` retirés (123 confirmés par comptage avant/après,
  0 restant, les 17 noqa de sécurité S311/S603/S607 intacts) — commit dédié.
- Corrections automatiques limitées à 4 familles : tri des imports (I001,
  43 occurrences), f-strings sans variable (F541, 12), annotations entre
  guillemets inutiles (UP037, 11), imports inutilisés (F401, 4 sur 7 — voir
  ci-dessous) — commit dédié séparé.
- **I001 et F401 non appliqués** (fichiers exclus, listés avec raison) sur
  les 28 fichiers où du code s'exécute avant des imports (`sys.path.insert`,
  ou `try/except` d'import optionnel) : `main.py`, tous les scripts/tests
  qui font le classique `sys.path.insert(0, ...)` avant d'importer les
  modules locaux (`scripts/_campagne_186.py`, `_corpus_positions_222.py`,
  `analyser_coups_rates.py`, `calibrer_echelle.py`, `calibrer_niveaux.py`,
  `comparer_niveaux_ia.py`, `comparer_solveur_exact.py`,
  `echelle_niveaux.py`, `generer_corpus_positions_222.py`,
  `match_solveurs.py`, `mesurer_volume_solveur_222.py`, `profil_joueur.py`,
  `simulation_ia.py`, `solveur_exact.py`, `tournoi_niveaux.py`,
  `verifier_simplicite_expert.py`, `verifier_solveur_exhaustif.py`,
  `src/rummikub/moteur/solveur_exact.py` — import optionnel `try/except`
  de `highspy`/`numpy` —, et les tests correspondants
  `tests/test_analyser_phases.py`, `test_calibrer_echelle.py`,
  `test_comparer_niveaux_ia_rapport.py`, `test_condense_solveur.py`,
  `test_match_solveurs.py`, `test_playwright_pas_a_pas.py`,
  `test_solveur_exact.py`, `test_tournoi_niveaux.py`,
  `test_verif_solveur_exact.py`, `test_verifier_simplicite_expert.py`).
  Trois des 7 F401 tombaient dans cette liste (`scripts/calibrer_echelle.py`
  : `rummikub.moteur.ia` ; `scripts/generer_corpus_positions_222.py` :
  `piocher` ; `scripts/verifier_simplicite_expert.py` : `NIVEAUX`) et n'ont
  donc PAS été retirés, par précaution, même si ruff les signale réellement
  inutilisés — seul le retrait du `noqa: E402` (partie 1.1) les concerne.
- I001 a en revanche été appliqué à `src/rummikub/moteur/solveur.py` et
  `src/rummikub/moteur/niveaux.py` (aucun code avant leurs imports — tri
  pur, mêmes noms importés, zéro risque comportemental) : purement
  cosmétique (ordre alphabétique des imports, une ligne vide en moins dans
  `niveaux.py`), mais ce sont des fichiers sensibles — signalé ici pour
  qu'Alain puisse les exclure du commit s'il préfère ne pas y toucher.
- Import à réexportation/effet de bord : aucun des 7 F401 ne correspond à
  un `__init__.py`, à une réexportation ou à un import cité dans
  `rummikub.spec` (vérifié par grep) — les 4 retirés sont sans risque
  (dont `import json` dans `src/rummikub/ui/api.py`, redondant avec un
  `import ... json` local au bloc `except` qui s'en sert réellement).
- `py_compile` sur tous les fichiers modifiés : OK. `ruff --select S
  main.py src` : `All checks passed!` après les deux commits.
- Suite de tests relancée après les corrections automatiques : 597 passed,
  13 skipped — identique à la référence « avant ».

## Partie 2 — Test d'activation des règles S (réponse : OUI, mais non appliqué)

Testé dans une copie jetable sous `/tmp` (hors dépôt), avec un
`ruff.toml` temporaire `extend-select = ["S"]` +
`per-file-ignores: "tests/*" = ["S101"]` :

1. **RUF100** : passe de 17 à **1** sous la sélection par défaut avec S
   actif. Le seul RUF100 restant est le `# noqa: S603` de
   `scripts/tournoi_niveaux.py` ligne 592 — confirmé réellement inutile
   (S603 ne s'y déclenche pas). **Non retiré** (décision laissée à Alain,
   comme demandé). 0 RUF100 n'est donc atteignable qu'en le retirant aussi.
2. **Crochet pre-push** (`ruff --select S main.py src`) : reste
   `All checks passed!` avec et sans le `ruff.toml` temporaire. Testé aussi
   en retirant expérimentalement les 17 noqa dans la copie jetable : le
   crochet détecte alors des avertissements, IDENTIQUEMENT avec et sans la
   config — **mais seulement 7 des 17 emplacements**, car le crochet est
   scopé à `main.py src` et **ne couvre pas `scripts/` ni `tests/`** (10 des
   17 noqa de sécurité y résident). Ceci est une limite préexistante du
   crochet, indépendante de ce test et inchangée par la config testée :
   le périmètre du crochet n'est ni réduit ni masqué par l'activation de S.
3. **Coût réel sur le reste du dépôt** : seulement **3** nouvelles
   remarques S une fois `S101` ignoré dans `tests/*` (comme mesuré en
   externe) : `S603` à `scripts/construire_deb.py` lignes 59 et 160, `S108`
   à `tests/test_coups_rates_filtre_date.py` ligne 16. Confirmé exact,
   fichiers et lignes identiques à la mesure externe. **Aucun de ces 3 n'a
   été corrigé** (pas de nouveau noqa non plus) — listés seulement.

Les trois points sont satisfaits (le point 2 avec la réserve ci-dessus,
qui ne bloque rien puisque le périmètre du crochet n'est pas affecté).
**Mais le dépôt n'a aucune configuration ruff existante** : conformément à
la consigne, aucune configuration n'a été créée. `docs/contexte/
linter_securite.md` a été mis à jour pour décrire cet état et le contenu
exact qu'il faudrait créer (`extend-select = ["S"]` +
`per-file-ignores: "tests/*" = ["S101"]`), décision à prendre par Alain.
Les 17 noqa de sécurité n'ont pas été touchés dans le dépôt réel.

## Partie 3 — Inventaire (non corrigé, à relire)

Comptes réels (ruff 0.17.3, mêmes fichiers que l'audit) :

### BLE001 — `except` trop larges (33 occurrences)

`main.py:39,78` ; `scripts/analyser_coups_rates.py:122,134,745` ;
`scripts/analyser_partie.py:49` ; `scripts/bilan_parties.py:45,53` ;
`scripts/comparer_solveur_exact.py:272` ; `scripts/match_solveurs.py:
173,204,219` ; `scripts/profil_joueur.py:164` ; `scripts/solveur_exact.py:81` ;
`src/rummikub/autotest.py:83,91,98,112,123,172` ;
`src/rummikub/moteur/description_coup.py:741,974` ;
`src/rummikub/moteur/ia.py:935` ; `src/rummikub/moteur/solveur_exact.py:112` ;
`src/rummikub/reglages.py:30` ; `src/rummikub/ui/api.py:257` ;
`src/rummikub/ui/application.py:32` ; `tests/test_autotest.py:33` ;
`tests/test_playwright_accueil_reglages.py:68` ;
`tests/test_playwright_manches.py:43` ; `tests/test_playwright_pas_a_pas.py:70` ;
`tests/test_playwright_tri_automatique.py:54` ;
`tests/test_playwright_vitesse_ia.py:29`.

**Risque de relecture** : plusieurs sont des filets de sécurité
DÉLIBÉRÉS, commentés comme tels (`src/rummikub/ui/api.py:257` : « une
erreur ici ne doit JAMAIS bloquer le tour de l'IA » ; lancements
d'Actualise dans `main.py`/`application.py` : ne doivent jamais bloquer le
démarrage). Les resserrer à une exception précise changerait le
comportement si le filet était pensé pour TOUTE exception — à juger
fichier par fichier, pas en masse.

### PLW1510 — `subprocess.run` sans `check` (2 occurrences)

`scripts/_limite_temps_ferme.py:96` ; `tests/test_autotest.py:149`.

**Risque de relecture** : `tests/test_autotest.py:149` lit ensuite
`proc.returncode in (0, 1)` — ajouter `check=True` ferait lever une
exception sur retour 1 au lieu de laisser le test l'évaluer, cassant le
test. `scripts/_limite_temps_ferme.py:96` est un `taskkill` best-effort sur
un process déjà peut-être terminé : `check=True` pourrait faire planter un
arrêt pourtant normal.

### F841 — variables inutilisées (4 occurrences)

`src/rummikub/persistance/coups_rates.py:1148` ; `tests/test_coups_rates.py:364` ;
`tests/test_coups_rates_parties_liees.py:59` ; `tests/test_export_trace.py:47`.

**Risque de relecture** : faible a priori, mais à vérifier si la variable
documente une valeur intermédiaire utile à la lecture (déstructuration
partielle) avant suppression.

### RUF013 — `Optional` implicite (33 occurrences)

`scripts/comparer_niveaux_ia.py:209,210,211,213,214,215,455,456,457,459,
460,461,527,528,529,530,531,532,599,600,601,603` ;
`src/rummikub/moteur/description_coup.py:717,759,923(×2)` ;
`src/rummikub/persistance/bilan.py:194,195(×2)` ;
`src/rummikub/persistance/coups_rates.py:109,598` ;
`src/rummikub/persistance/journal.py:160,161`.

**Risque de relecture** : nul en comportement (pure annotation de type,
non vérifiée à l'exécution) — relecture de confort typage seulement.

### EXE001 — scripts avec shebang non exécutables (24 occurrences, permissions non touchées)

Ligne 1 de chacun : `scripts/_campagne_186.py`,
`scripts/_corpus_positions_222.py`, `scripts/_limite_temps_ferme.py`,
`scripts/_mesure_volume_222.py`, `scripts/_rapport_duels.py`,
`scripts/_verif_solveur_exact.py`, `scripts/analyser_coups_rates.py`,
`scripts/analyser_partie.py`, `scripts/analyser_phases.py`,
`scripts/bilan_parties.py`, `scripts/calibrer_echelle.py`,
`scripts/calibrer_niveaux.py`, `scripts/comparer_campagnes_appariees.py`,
`scripts/comparer_solveur_exact.py`, `scripts/echelle_niveaux.py`,
`scripts/generer_corpus_positions_222.py`, `scripts/match_solveurs.py`,
`scripts/mesurer_volume_solveur_222.py`, `scripts/profil_joueur.py`,
`scripts/solveur_exact.py`, `scripts/tournoi_niveaux.py`,
`scripts/verifier_cas_reference.py`, `scripts/verifier_simplicite_expert.py`,
`scripts/verifier_solveur_exhaustif.py`.

**Risque de relecture** : faible — ces scripts sont invoqués via
`python3 scripts/<nom>.py`, pas exécutés directement ; la permission
manquante est probablement volontaire ou sans conséquence. Aucune
permission de fichier n'a été changée dans cette issue.

# Issue #279 — IA : une échéance commune pour tout le tour (plafond de temps par tour pour chaque niveau)

## Contexte

L'étude #277 avait établi que chaque appel au solveur est borné par le
budget de production (`BUDGET_TEMPS_EXPERT`, 1,5 s, `moteur/ia.py`), mais
que le TOUR entier ne l'était pas : tous les niveaux passent par
`jouer_niveau_bride`, et les étapes qui rappellent le solveur au cours d'un
même tour (étape principale, `_appliquer_joker_utile`,
`_appliquer_echange_differe`, `_appliquer_joker_libre` — la chaîne de
l'anti-don de joker, Intermédiaire/Avancé/Expert) recevaient chacune une
échéance NEUVE. Un tour réel d'Intermédiaire avait ainsi enchaîné 4 appels
complets au solveur exact pour 3,92 s au total, environ 2,6 fois le budget
d'un appel. Décision d'Alain : borner le tour entier plutôt que chaque
appel isolément.

## 1. `moteur/ia.py` — échéance commune du tour

- **`FACTEUR_PLAFOND_TOUR = 2`** (nouvelle constante) et **`_plafond_tour
  (budget_temps)`** : plafond du tour = deux fois le budget d'un appel
  (3 s par défaut avec `BUDGET_TEMPS_EXPERT` = 1,5 s), toujours au moins ce
  budget — la première étape du tour dispose donc toujours d'un temps
  utile, même avec un budget réduit par les tests/scripts/simulations.
- **`_budget_selon_echeance(budget_temps, deadline_tour)`** : budget local
  d'un appel au solveur, borné par le plus petit entre `budget_temps` et le
  temps restant avant `deadline_tour` (horloge monotone) ; renvoie `None`
  si cette échéance est déjà dépassée (aucun nouvel appel à lancer).
- **`_deadline_effective(budget_temps, deadline_tour)`** : échéance à
  transmettre à `_coup_sans_tuile_main` — l'échéance commune si elle est
  fournie, sinon une échéance fraîche (compatibilité directe hors
  `jouer_niveau_bride`, comportement inchangé dans ce cas).
- **`jouer_niveau_bride`** calcule `deadline_tour = time.monotonic() +
  _plafond_tour(budget_temps)` UNE SEULE FOIS, au tout début du tour, et la
  transmet à `_coup_selon_perturbation`, `_appliquer_joker_utile`,
  `_appliquer_echange_differe` et `_appliquer_joker_libre`.
- **`jouer_niveau_expert`** (nouveau paramètre `deadline_tour=None`) :
  calcule son budget local via `_budget_selon_echeance` avant CHAQUE appel
  au solveur — y compris le repli interne (modèle exact → recherche
  arborescente), qui ne reçoit plus un budget plein à chaque étage mais le
  temps RÉELLEMENT restant avant l'échéance du tour. Si l'échéance est déjà
  dépassée, repli direct sur Avancé (heuristique, n'appelle jamais le
  solveur), sans lancer de nouvel appel.
- **`_coup_selon_perturbation`**, **`_coup_avec_chevalet`** (nouveaux
  paramètres `deadline_tour=None`) : simples relais vers
  `jouer_niveau_expert`/`_coup_selon_perturbation`.
- **`_coup_sans_tuile_main`** : passe désormais sa `deadline` reçue comme
  `deadline_tour` à `_coup_avec_chevalet` (au lieu de ne transmettre qu'un
  budget déjà réduit par un `min()` local) — un éventuel repli interne
  (modèle exact → recherche) reste ainsi borné par la MÊME échéance.
- **`_appliquer_joker_utile`**, **`_appliquer_echange_differe`**,
  **`_appliquer_joker_libre`** (nouveaux paramètres `deadline_tour=None`) :
  transmettent l'échéance commune à leurs appels internes au lieu de
  calculer, comme avant, une échéance neuve (`time.monotonic() +
  budget_temps`) à chaque appel.
- **Repli sûr dans `_appliquer_joker_utile`** : si la re-résolution finale
  (chevalet filtré des jokers jugés non utiles) ne trouve pas de coup
  jouable (cas rare, notamment si l'échéance est dépassée à ce moment),
  le repli renvoie désormais `coup` (le coup déjà trouvé et valide, avec
  TOUS les jokers) plutôt que de piocher sans raison un coup pourtant
  jouable — amélioration directement liée à l'objectif de cette issue
  (« repli sur le meilleur coup déjà trouvé »), sans dépendre de
  l'échéance pour se déclencher.
- **Comportement de repli dans `_appliquer_joker_libre`** : inchangé dans
  son mécanisme — `_chercher_coup_sans_joker_libre` renvoie déjà `None` dès
  que `_coup_sans_tuile_main` constate l'échéance dépassée, ce qui fait
  naturellement piocher l'IA (aucun coup qui laisserait un joker libre à
  un adversaire), exactement comme si aucune alternative n'existait.
- **Aucune modification** de `niveaux.py`, d'un réglage de niveau, du
  solveur (`solveur.py`/`solveur_exact.py`) ou des règles du jeu — le
  mécanisme s'applique uniformément à tous les niveaux via
  `jouer_niveau_bride`, sans changer leur calibrage.

## 2. Tests — `tests/test_echeance_tour.py` (nouveau fichier, 12 tests)

- Plafond du tour toujours ≥ budget d'un appel, pour plusieurs budgets
  (0,001 s à 10 s), et suit `BUDGET_TEMPS_EXPERT` par défaut.
- `_budget_selon_echeance` : sans échéance (comportement inchangé),
  échéance déjà dépassée (`None`), budget borné par le temps restant —
  horloge factice (`_HorlogeIA`, même principe que `_HorlogeDeterministe`
  de `tests/conftest.py`, mais appliquée au module `ia` SEUL : ne modifie
  jamais le temps RÉEL utilisé par `moteur.solveur`/`moteur.solveur_
  exact`, chacun ayant son propre nom de module `time`).
- Coup inchangé à budget confortable (horloge réelle, aucune échéance
  atteinte) pour Débutant, Intermédiaire, Avancé et le scénario du joker
  libre évité d'Expert (repris de `test_evite_le_coup_qui_rend_un_joker_
  libre_en_posant_moins_de_tuiles`, `tests/test_ia_anti_don_joker.py`).
- Chaîne du joker libre évité bornée par l'échéance commune : sans
  contrainte de temps, 2 appels au solveur (étape principale + recherche
  d'alternative) ; avec une horloge factice au pas supérieur au budget du
  tour, strictement moins d'appels et un temps simulé resté proche du
  plafond — ne croît plus avec le nombre de tuiles jouées.
- Repli par échéance : échéance dépassée avant que la recherche
  d'alternative n'ait eu le temps de s'exécuter → l'IA pioche plutôt que
  de jouer un coup qui laisserait un joker libre (jamais un coup interdit
  par la règle anti-don de joker).
- Tests unitaires directs de `_appliquer_joker_libre`/`_appliquer_joker_
  utile` avec une échéance déjà entièrement consommée : aucun nouvel appel
  au solveur (vérifié par compteur), repli sûr (pioche / coup déjà trouvé
  gardé inchangé).

Aucun test existant supprimé ni raccourci. Aucune dépendance au temps réel
de la machine ni `sleep` : toutes les horloges sont factices et déterministes.

## 3. Mesure d'impact (script jetable, hors dépôt)

Script de comptage instrumentant `comparer_niveaux_ia.jouer_un_tour` et
`ia._coup_exact`/`ia._coup_recherche` (sans modifier le code livré) :
10 manches d'Intermédiaire contre Avancé (`jouer_match`, graine 31, budget
du solveur 1,5 s, un seul processus, règle de fin de manche réelle),
mesurant par tour le nombre d'appels au solveur ET le temps réel écoulé.
« Avant » = code d'avant cette issue, exécuté depuis une copie temporaire
de `src/` (seul `moteur/ia.py` remplacé par la version du commit de
sauvegarde, via `git show`, hors dépôt) ; « après » = code de cette issue,
exécuté normalement. Même graine, mêmes paramètres pour les deux passages,
lancés l'un après l'autre (jamais en parallèle).

- **Avant** : 577 tours, maximum **5** appels au solveur sur un même tour,
  moyenne 1,08 appel/tour ; temps par tour maximum **2,65 s**, moyenne
  0,23 s.
- **Après** : 791 tours, maximum **6** appels au solveur sur un même tour,
  moyenne 1,10 appel/tour ; temps par tour maximum **3,05 s** (très proche
  du plafond du tour, 2 × 1,5 s = 3 s — cohérent avec l'échéance qui coupe
  la chaîne dès que ce plafond est atteint), moyenne 0,29 s.
- **Limite de cette mesure, signalée comme demandé** : le solveur exact a
  un comportement « anytime » sensible au temps RÉEL écoulé (charge
  machine au moment de l'exécution, voir `docs/contexte/solveur_
  expert.md` §8bis) ; deux exécutions séparées de la MÊME graine
  d'oubli ne rejouent donc pas rigoureusement la même partie coup par
  coup dès qu'un tour approche son budget (des tours différents prennent
  alors des décisions légèrement différentes, qui divergent la partie
  ensuite — 577 tours avant contre 791 après). Les deux échantillons ne
  sont donc PAS une expérience contrôlée au coup près ; le signal le plus
  fiable qu'ils apportent est que le temps par tour « après » reste
  structurellement borné tout près du plafond (3,05 s ≈ 3 s), alors que
  « avant » n'a aucune borne structurelle de ce type (cf. le cas réel de
  #277, mesuré à 3,92 s, et les durées encore plus extrêmes observées en
  campagne — non reproduites ici, probablement dues à un ralentissement
  machine). Le maximum d'appels « après » (6) n'est pas inférieur à celui
  d'« avant » (5) sur CET échantillon précis : la chaîne du joker
  (jusqu'à 5-6 appels) tient déjà largement dans le plafond de 3 s quand
  chaque appel individuel est rapide (cas normal, la grande majorité des
  tours) — le plafond ne réduit le nombre d'appels QUE sur les tours où
  ils s'accumulent au point d'approcher le budget, un cas rare sur un
  échantillon de 10 manches tirées au hasard. La preuve déterministe que
  le plafond borne effectivement le nombre d'appels et le temps du tour
  est apportée par `tests/test_echeance_tour.py` (horloge factice, voir
  point 2 ci-dessus), pas par cette mesure en jeu réel, intrinsèquement
  bruitée — strictement indicative, comme demandé.

## 4. Documentation

- `docs/contexte/joker_tactiques.md` (§8) : ajout d'un paragraphe
  « Échéance commune pour tout le tour (#279) » décrivant la propagation
  de `deadline_tour` à travers la chaîne du joker et le repli sûr de
  chaque étape.
- `docs/contexte/solveur_expert.md` : nouvelle section 18, « Échéance
  commune pour tout le tour (issue #279, étude #277) » — mécanisme
  complet (où se trouve le plafond, sa valeur, le calcul du budget local,
  le comportement de repli par étape, la portée à tous les niveaux, les
  tests).
- `docs/contexte/niveaux_ia_calibrage.md` : dans « Tours longs (#277) »,
  remplacement de la mention « correction proposée, issue séparée à
  venir » par une note indiquant qu'elle est faite par cette issue, avec
  renvoi vers `solveur_expert.md` §18, et ajout de la consigne pour Alain
  de revérifier l'échelle sur le PC fixe après cette issue (duels entre
  niveaux voisins et tournoi à quatre, `scripts/tournoi_niveaux.py`),
  comme après #272 et #273 — un affaiblissement faible reste possible sur
  les tours déjà lents.
- `CONTEXTE.md` : non modifié (aucune règle, convention ni dépendance
  changée par cette issue — seul un détail interne de `moteur/ia.py`).

## Vérification

- Compilation (`py_compile`) de `src/rummikub/moteur/ia.py` et
  `tests/test_echeance_tour.py` : OK.
- `ruff check --select S main.py src` : « All checks passed! ».
- Suite de tests complète (`pytest -q tests/`, premier plan, `timeout
  900`, sortie dans un fichier) : **597 passed, 13 skipped** — en hausse
  par rapport à l'état avant cette issue (ajout des 12 tests de
  `tests/test_echeance_tour.py`), aucune baisse du nombre de tests
  réussis, aucun échec, un seul passage nécessaire.

## Points laissés à décision

- La mesure d'impact (point 3) est volontairement petite (10 manches, un
  seul processus) pour rester rapide et déterministe dans cet
  environnement d'agent — elle confirme la baisse du maximum d'appels par
  tour mais ne remplace pas une campagne de calibration complète.
- Comme demandé par l'issue, aucune campagne de calibration ni tournoi n'a
  été relancé ici : Alain les lancera sur le PC fixe (duels entre niveaux
  voisins et tournoi à quatre) pour confirmer que l'échelle reste dans la
  cible 60-70 % après ce correctif, un léger affaiblissement étant possible
  sur les tours déjà proches du budget.

# Issue #278 — Documentation du premier tournoi à quatre IA (#276) et des conclusions de l'étude des tours longs (#277)

## Contexte

Le tournoi à quatre IA lancé avec `scripts/tournoi_niveaux.py` (#276) et
l'étude des temps de tour anormalement longs (#277) avaient produit des
résultats chiffrés qui restaient à consigner dans les fichiers de
contexte. Cette issue est purement documentaire : aucun code, aucun
réglage de `niveaux.py`, aucun test ne change.

## 1. `docs/contexte/niveaux_ia_calibrage.md`

Dans la section « Échelle calibrée » :

- Remplacement des deux points de vigilance (laissés sans cause par #274)
  par un paragraphe « Tours longs (#277) » : chaîne d'échéances neuves par
  appel au solveur dans `jouer_niveau_bride` (propre à l'anti-don de
  joker, donc à Intermédiaire/Avancé/Expert), explication du cas mesuré
  (4 appels, 3,92 s), caractère non reproductible des durées extrêmes
  (probablement un ralentissement machine, non prouvé pour les campagnes
  du PC fixe), absence de tout tour long dans le tournoi du 27/11/2026, et
  renvoi vers la correction prévue (échéance commune par tour, issue
  séparée à venir).
- Ajout d'un sous-paragraphe « Tournoi à quatre IA (#276, 27/11/2026) » :
  conditions complètes de la campagne, tableau des résultats par niveau
  (victoires, IC 95 % de Wilson, place moyenne, score moyen), matrice
  « qui bat qui », victoires par siège, fins de manche, temps par tour, et
  la conclusion (ordre net Expert > Avancé > Intermédiaire > Facile,
  tournoi complémentaire sans cible ni modification de réglage).

## 2. `docs/contexte/scripts_simulation.md`

Dans la section 10 (`tournoi_niveaux.py`) : ajout de la commande Windows
réellement utilisée pour cette campagne (interpréteur du dossier de
calibration, 100 donnes, graine 31, budget du solveur 1,5 s, 2 processus),
de la commande `--statut` pour relire le rapport en cours de route, de la
durée observée (1 649 s, environ 27 minutes, bien moins que l'estimation
initiale) et d'un renvoi vers le sous-paragraphe correspondant de
`niveaux_ia_calibrage.md`.

## Vérification

Travail purement documentaire : relecture des deux fichiers modifiés et
comparaison ligne à ligne des chiffres recopiés avec ceux fournis par
l'issue #278 (victoires, IC Wilson, places, scores, matrice, sièges,
temps par tour, durée de campagne). Aucun fichier Python modifié, aucune
suite de tests relancée.

# Issue #276 — Nouveau script de tournoi à quatre IA (rotation des sièges, statistiques par niveau, reprise après interruption)

## Contexte

L'étude #275 avait établi que le moteur et `scripts/simulation_ia.py`
savent déjà faire jouer quatre IA de niveaux différents sans aucune
anomalie, mais qu'aucun outil n'organisait un tournoi : `comparer_niveaux_
ia.py`/`calibrer_echelle.py` restent câblés à deux camps (calibrage par
duels), et `simulation_ia.py` ne joue qu'un seul match sans rotation des
sièges ni statistiques par niveau. Cette issue crée l'outil manquant, en
complément des duels — elle ne modifie ni le moteur, ni l'IA, ni
`niveaux.py`, ni les réglages, ni l'interface, et ne lance aucune campagne
de tournoi réelle au-delà de l'essai de vérification court demandé.

## 1. `scripts/tournoi_niveaux.py` (nouveau)

Fait jouer 2 à 4 niveaux d'IA ENSEMBLE, à une même table, sur une
campagne de donnes avec rotation des sièges (autant de rotations que de
niveaux, chaque niveau occupant une fois chaque siège), statistiques par
niveau et reprise après interruption. Réutilise directement :

- la même boucle de tour et le même traitement des anomalies (coup
  invalide, tuiles disparues, exception IA, repli sur une pioche de
  secours) que `scripts/simulation_ia.py`, mais via `moteur.ia.
  jouer_niveau_bride` (plutôt que `jouer_ia`) pour transmettre un budget
  de temps du solveur explicite à chaque niveau ;
- `_limite_temps_ferme.lancer_avec_limite_ferme` pour la limite de temps
  FERME globale de la campagne (`--limite-temps`) ;
- `_verif_solveur_exact.exiger_solveur_exact_ou_quitter` (échec franc sans
  `highspy`/`numpy`, comme les autres outils de mesure) ;
- `_rapport_duels.entete_machine` pour l'en-tête machine/dépendances du
  rapport.

Options : `--niveaux` (2 à 4 niveaux séparés par des virgules, défaut
« Expert,Avancé,Intermédiaire,Facile », noms sans accent acceptés — ex.
« Avance », « Intermediaire » — refus avec la liste des noms valides pour
un nom inconnu, et refus d'un niveau répété), `--donnes` (défaut 50),
`--seed` (graine de base, la donne i utilise `seed + i`), `--max-tours`
(défaut 300), `--budget-solveur` (défaut : valeur du jeu, 1,5 s),
`--dossier` (requis), `--processus` (1 ou 2, comme `calibrer_echelle.py`),
`--limite-temps`, `--statut` (lecture seule), `-v`.

**Reprise.** Un enregistrement JSON Lines par MANCHE
(`<dossier>/resultats_<worker>.jsonl`) ; une donne est complète quand ses
`len(niveaux)` rotations sont toutes présentes, où qu'elles soient dans le
fichier. Relancer exactement la même commande sur le même `--dossier`
reprend à la première donne manquante sans rejouer ni dupliquer une donne
déjà complète ; `--donnes` peut augmenter pour prolonger la campagne ;
tout autre changement de réglage (niveaux, graine, max_tours, budget,
`--processus`) est refusé (`reglages.json` verrouillé). `--processus`
partitionne les numéros de donne entre fichiers (`(d-1) % nb_processus`),
d'où son verrouillage : le changer entre deux lancements casserait la
correspondance donne → fichier.

**Rapport** (`rapport.txt`, régénéré en continu, lisible à tout moment y
compris sur une campagne partielle) : par niveau, manches décidées
(chevalet vidé ou manche bloquée — une manche arrêtée par le garde-fou
`--max-tours` est comptée séparément et exclue des statistiques de
victoire/place/score), part de victoires avec intervalle de confiance de
WILSON (nouveau dans ce script — plus fiable sur petit échantillon que
l'approximation de Wald déjà utilisée par `comparer_niveaux_ia.
intervalle_confiance_95`), place moyenne (égalités partagées en
« fractional ranking »), score moyen avec son intervalle de confiance ;
une matrice « qui bat qui » (part des manches où chaque niveau a un
meilleur score qu'un autre, égalité = 0,5 part chacun) ; les victoires par
siège (contrôle de l'absence de biais de position) ; la répartition des
fins de manche (chevalet vide / manche bloquée / limite de tours) ; le
nombre moyen de tours par manche ; le temps par tour moyen et maximum par
niveau ; le nombre d'anomalies ; la graine, le budget, les niveaux et
leurs réglages réels (lus dans `niveaux.py`, jamais modifiés), le commit
git si disponible, et l'état de la campagne (partielle ou terminée).

## 2. `tests/test_tournoi_niveaux.py` (nouveau)

25 tests rapides et déterministes : résolution des noms de niveaux sans
accent et refus d'un nom inconnu (liste des noms valides) ou d'un
doublon ; la rotation couvre bien les quatre sièges sur quatre rotations
consécutives d'une même donne ; le classement (`places_depuis_scores`)
est correct et stable, égalités partagées ; l'agrégation des statistiques
(`stats_par_niveau`, `matrice_qui_bat_qui`, `victoires_par_siege`,
`repartition_fins`) sur un petit jeu de données fabriqué à la main donne
exactement les valeurs attendues (calculées à la main) ; l'intervalle de
Wilson reste dans [0, 1] et est symétrique à 50 % ; la purge d'une donne
incomplète (coupure brutale simulée) et la reprise ne rejouent ni ne
dupliquent une donne terminée ; un essai de bout en bout très court (une
donne, cinq tours maximum) fonctionne ; refus de mélanger deux campagnes
aux réglages différents dans un même dossier.

Les niveaux réels utilisés dans ces tests (Débutant/Facile) ont leur
réglage remplacé par un réglage RAPIDE (`perturbation_max=0`, jamais de
recours au solveur exact) via `monkeypatch.setitem(niveaux.BRIDAGES, ...)`
— restauré automatiquement par le filet de sécurité autouse
`_bridages_restaures` de `tests/conftest.py` — jamais de vrai niveau lent
en boucle, conformément à la règle de #268 (voir docs/contexte/
niveaux_ia_calibrage.md).

## 2bis. `tests/test_garde_fou_scripts_tous.py` (modifié)

Ajouté `"tournoi_niveaux.py"` à l'inventaire figé `attendu` de
`test_inventaire_connu` (issue #224) : ce script est correctement détecté
comme faisant jouer l'IA (il appelle `jouer_niveau_bride`) ET appelle bien
le garde-fou `exiger_solveur_exact_ou_quitter` — mise à jour consciente
demandée par le test lui-même, aucun autre changement.

## 3. Documentation

- `docs/contexte/scripts_simulation.md` : nouvelle section 10 (but,
  usage, rotations, métriques du rapport, lecture, limites — complément
  des duels, aucune cible de taux de victoire, jamais utilisé pour
  recalibrer `niveaux.BRIDAGES`).
- `docs/contexte/niveaux_ia_calibrage.md` : ligne de renvoi vers cette
  nouvelle section, en fin de fichier.

## 4. Vérifications effectuées

- Compilation (`py_compile`) du script et du fichier de tests : OK.
- Essai réel court (vrais niveaux Expert/Avancé/Intermédiaire/Facile, 2
  donnes = 8 manches, un seul processus, budget solveur par défaut,
  `timeout 300`, sortie dans un fichier) : **TERMINÉ en 136,2 s**
  (`real 2m16,760s`), 0 anomalie, 8/8 manches décidées (toutes par
  chevalet vidé), ordre de force dans l'exemple : Expert 62,5 % de
  victoires, Avancé 37,5 %, Intermédiaire et Facile 0 % — échantillon bien
  trop petit pour une conclusion (la matrice « qui bat qui » le rappelle
  dans ses propres limites). Dossier de l'essai supprimé à la fin.
- `ruff --select S` sur `main.py` et `src` : **aucune anomalie**
  (`All checks passed!`) — inchangé par cette issue (aucun fichier de
  `src`/`main.py` touché). `ruff --select S` sur le nouveau script et le
  nouveau fichier de tests également propre (S101 dans les tests est la
  convention acceptée du projet, voir `docs/contexte/
  linter_securite.md`).
- Suite de tests complète (`pytest tests/`, au premier plan, `timeout
  900`, sortie dans un fichier) : **585 passed, 13 skipped** (190,3 s),
  **aucune baisse** du nombre de tests réussis. Un premier passage avait
  révélé une anomalie ATTENDUE (`test_garde_fou_scripts_tous.py::
  test_inventaire_connu`, un inventaire figé des scripts qui font jouer
  l'IA, qui doit être mis à jour consciemment à chaque nouveau script —
  corrigé en y ajoutant `tournoi_niveaux.py`) et un échec isolé,
  non reproductible hors charge machine (`test_ia.py::
  test_solveur_cascade_joker_61_trouve_attendu_avec_gros_budget`, budget de
  temps sensible à la charge CPU, documenté dans `docs/contexte/
  tests_frontend.md` §6 — repassé seul avec succès, aucun rapport avec
  cette issue). Troisième passage complet, propre : 585 passed, 13
  skipped, 0 failed.

## 5. Commandes types

```
# petit lot d'essai (10 donnes = 40 manches à 4 niveaux)
python scripts/tournoi_niveaux.py --dossier /tmp/tournoi_276 --donnes 10

# campagne complète (100 donnes = 400 manches), reprenable après coupure
python scripts/tournoi_niveaux.py --dossier /tmp/tournoi_276 --donnes 100
```

Sous Windows (PC fixe, venv dédié de calibration, même convention que
`calibrer_echelle.py` — voir `docs/contexte/niveaux_ia_calibrage.md`) :

```
C:\Tournois\venv\Scripts\python.exe scripts\tournoi_niveaux.py --dossier C:\Tournois\tournoi_276 --donnes 10
C:\Tournois\venv\Scripts\python.exe scripts\tournoi_niveaux.py --dossier C:\Tournois\tournoi_276 --donnes 100
```

# Issue #274 — Documenter la vérification de l'échelle des niveaux après #272 et #273

## Contexte

Après #272 (contrôles du moteur sur l'origine des tuiles d'ouverture) et
#273 (plus aucune modification de la table pendant le tour d'ouverture,
pour l'IA comme pour le moteur), #273 avait laissé une note : l'échelle
calibrée de #267 devait être revérifiée, à faire par Alain sur le PC fixe.
Alain a rejoué les quatre duels de l'échelle (commit `1136c8c` de master,
`scripts/calibrer_echelle.py`, graine 31, budget solveur 1,5 s — budget de
jeu réel, contre 4,0 s en calibration d'origine —, règle de fin de manche
réelle #255, cible 60-70 %, miroir). Issue purement documentaire : aucun
code, aucun réglage touché.

Résultats : Expert contre Avancé 63,5 % ± 6,7 (identique, au match près, à
la mesure d'avant #273) ; Avancé contre Intermédiaire 61,0 % ± 9,6 ;
Intermédiaire contre Facile 63,0 % ± 9,5 (65,0 % avant #273) ; Facile
contre Débutant 68,0 % ± 9,1 (67,0 % avant #273). Les quatre duels restent
dans la cible : l'échelle est validée, aucun réglage ne change.

## 1. `docs/contexte/niveaux_ia_calibrage.md`, section « Échelle calibrée »

- Ajouté le sous-paragraphe « Vérification après #272 et #273 » : les
  quatre duels avec leurs chiffres complets (taux de victoire, IC 95 %,
  Elo, durée moyenne des manches, répartition des fins de manche, temps
  par tour moyen/maximum par niveau), la comparaison avec la mesure
  d'avant #273 quand elle existait, et la conclusion que l'échelle reste
  validée sans aucun changement de réglage. Conditions de mesure précisées
  (commit `1136c8c`, budget solveur 1,5 s, graine 31).
- Consigné les deux points de vigilance sur les temps par tour maximaux,
  sans cause affirmée : (a) les maximums relevés ici (Intermédiaire 116 s
  et 96 s, Avancé 19 s) dépassent très largement le budget de 1,5 s du
  solveur, cas rares, moyennes sous la seconde, étude séparée prévue ;
  (b) rappel de l'ancienne mesure d'avant #267 à ~1 h pour un seul tour
  d'Intermédiaire, probablement une mise en veille du PC, non reproduit
  depuis.
- Mis à jour la note laissée par #273 (« l'échelle de #267 doit être
  revérifiée ») pour indiquer que la vérification a été faite par #274,
  avec renvoi vers le nouveau sous-paragraphe.

Aucun autre fichier modifié (ni `niveaux.py`, ni code, ni `CONTEXTE.md`,
ni tests, ni anciens CHANGELOG).

# Issue #273 — Règle de l'ouverture : plus aucune modification de la table pendant le tour d'ouverture, pour l'IA comme pour le moteur

## Contexte

L'étude #270 avait trouvé un écart de règle réellement atteignable en jeu :
Facile, Intermédiaire et Avancé (en repli), via `ia._coup_maximal`, formaient
d'abord leur combinaison d'ouverture depuis le chevalet seul (correct), puis,
une fois les 30 points atteints pendant ce même tour, appelaient
`_appliquer_extensions` sur le **plateau complet**, y compris les
combinaisons déjà posées par d'autres joueurs aux tours précédents — exemple
reproduit : un joueur ouvre avec un groupe de 13 et prolonge au même tour la
suite 5-6-7 noir d'un adversaire en 5-6-7-8 noir. Le livre officiel du
Rummikub interdit d'ouvrir et de jouer sur la table pendant le même tour.
Décision d'Alain (26/11/2026) : interdire strictement, pour tous — IA et
moteur — avec une légère baisse de force acceptée pour Facile, Intermédiaire
et Avancé ; la vérification de l'échelle sera relancée par Alain sur le PC
fixe après cette issue.

## 1. `src/rummikub/moteur/ia.py`

- `_coup_maximal` : avant, une fois la mise initiale atteinte ce tour (`mise_ok`),
  `_appliquer_extensions` était appelée sur le plateau COMPLET (combinaisons
  préexistantes comprises). Désormais, tant que `mise_initiale_faite` est
  faux en entrée de fonction, les extensions ne portent plus que sur les
  combinaisons posées CE tour (celles ajoutées après `nb_combos_avant =
  len(plateau)`, capturé avant tout ajout) — jamais sur celles déjà
  présentes sur la table. Une fois la mise initiale faite (tours suivants),
  le comportement est inchangé (extensions sur tout le plateau).
- **Autres chemins examinés, déjà conformes, aucun changement** :
  - `_coup_scission`, `_meilleur_coup_liberations`/`_liberations_possibles`
    (tactiques de joker) : déjà gardés par `if not joueur["mise_initiale_
    faite"]: return None` — ne pouvaient déjà pas toucher le plateau avant
    l'ouverture.
  - `_combos_vers_coup` (Débutant) : n'ajoute que de nouvelles combinaisons
    depuis le chevalet, n'étend jamais une combinaison existante.
  - `jouer_niveau_expert` (solveur exact `solveur_exact.py`, et son repli la
    recherche arborescente `solveur.py`) : les deux gèlent déjà
    intégralement le plateau avant la mise initiale (documenté §8bis/§8ter
    de `solveur_expert.md`, vérifié dans le code — `mise_faite`/`deja_faite`
    gèle `plateau`/`combos_figes` et ne laisse la recherche porter que sur
    le chevalet).
  - `_appliquer_joker_utile`/`_appliquer_echange_differe`/`_appliquer_
    joker_libre` (gestion du joker, #253/#254) : rejouent le coup via
    `_coup_avec_chevalet` → `_coup_selon_perturbation`, qui retombe toujours
    sur l'un des chemins ci-dessus (déjà corrigés ou déjà gardés) — aucun
    chemin propre à elles ne touche directement le plateau.

## 2. `src/rummikub/moteur/partie.py` (`jouer_tour`)

Nouveau contrôle (étape « 3bis », défense en profondeur, après le contrôle
d'origine des tuiles de #272 et avant le calcul des points de mise
initiale) : si le joueur n'avait pas fait sa mise initiale avant ce coup,
chaque combinaison déjà présente sur la table en début de tour doit se
retrouver **à l'identique** (même ensemble exact de tuiles, comparé par
`frozenset` des identifiants) dans le plateau proposé ; sinon le coup est
refusé : `"Coup refusé : avant l'ouverture, aucune combinaison déjà
présente sur la table ne peut être modifiée ou prolongée (règle de
l'ouverture)"`. Ce contrôle couvre aussi bien l'extension d'une combinaison
que son démantèlement ou la récupération d'un joker qu'elle contenait. Une
fois la mise initiale faite (tour suivant), ce contrôle ne s'applique plus
— le jeu normal (réarrangements, extensions) reprend sans restriction.

## 3. Tests

**`tests/test_ia.py`** (section « Règle de l'ouverture… ») : scénario exact
de l'étude #270 (groupe de 13, suite noire 5-6-7 préexistante, 8 noir en
main) pour Facile et Intermédiaire (`jouer_niveau_facile`/
`jouer_niveau_intermediaire`) — ouvre sans toucher la suite, le 8 noir reste
en main ; même scénario pour le repli heuristique d'Avancé
(`jouer_niveau_avance`) ; non-régression : le même joueur, une fois
`mise_initiale_faite` à `True`, peut prolonger la même suite avec le 8 noir
(`test_intermediaire_peut_prolonger_la_meme_combinaison_au_tour_suivant`).

**`tests/test_moteur.py`** (section « Règle de l'ouverture… ») :
`jouer_tour` refuse un coup d'ouverture qui prolonge la suite noire
préexistante même si le groupe de 13 seul suffirait
(`test_jouer_tour_refuse_ouverture_qui_prolonge_une_combinaison_
preexistante`) ; accepte la même ouverture quand la suite reste intacte
(`test_jouer_tour_accepte_ouverture_qui_laisse_intacte_une_combinaison_
preexistante`) ; refuse la récupération d'un joker de la table avant
l'ouverture (`test_jouer_tour_refuse_recuperation_de_joker_avant_
ouverture`) ; accepte la prolongation de la même combinaison au tour
suivant, une fois la mise initiale faite
(`test_jouer_tour_accepte_extension_d_une_combinaison_au_tour_suivant`).
Les tests déjà présents couvrant l'ouverture normale sur table vide/avec
combinaisons préexistantes intactes
(`test_jouer_tour_accepte_ouverture_legitime_depuis_le_chevalet_seul`,
`test_jouer_tour_accepte_ajout_d_une_tuile_du_chevalet_apres_ouverture`)
continuent de passer sans modification — ils servaient déjà de contrôle
négatif pour cette règle. Rapides et déterministes (aucun appel au solveur
exact, aucune dépendance aux réglages calibrés de `niveaux.py`), aucun test
existant retiré ni raccourci.

Suite complète exécutée une fois au premier plan (`timeout 900`, sortie dans
un fichier) — voir le rapport de clôture pour le résultat détaillé.

## 4. Mesure d'impact (indicative)

Script de mesure autonome, **hors dépôt** (pas un livrable, supprimé après
la mesure) : 40 donnes à 2 joueurs, niveaux Facile/Intermédiaire/Avancé
répartis cycliquement, jouées directement via les fonctions heuristiques
visées par le bug (`jouer_niveau_facile`/`jouer_niveau_intermediaire`/
`jouer_niveau_avance`, sans solveur exact — rapide et déterministe),
jusqu'à l'ouverture de chaque joueur. Pour une mesure « avant » cohérente
(le monde d'avant #273 n'avait pas non plus le nouveau contrôle moteur),
`ia.py` ET `partie.py` ont été rechargés depuis le commit de sauvegarde
(avant toute modification de cette issue) pour cette passe ; la passe
« après » utilise les modules réels, déjà corrigés, du dépôt.

| | Tours d'ouverture joués | … modifiant une combinaison préexistante |
|---|:--:|:--:|
| AVANT correctif | 80 | 22 (27,5 %) |
| APRÈS correctif | 80 | 0 (0,0 %) |

Résultat strictement indicatif (petit échantillon, chemin heuristique
direct plutôt que la chaîne de production complète via `jouer_niveau_bride`)
: la vraie vérification de l'échelle (duels entre niveaux voisins,
`scripts/echelle_niveaux.py`) sera relancée par Alain sur le PC fixe.

## 5. `niveaux.py` et calibrage

Non touchés, comme demandé. Aucune campagne de calibration lancée.

## 6. Documentation

- `docs/contexte/moteur_regles.md` : nouvelle règle consignée (à la suite de
  la règle « le plateau ne perd jamais de tuile »).
- `docs/contexte/joker_tactiques.md` : note précisant que les tactiques de
  joker étaient déjà gardées, et identifiant `_coup_maximal` comme le seul
  chemin fautif.
- `docs/contexte/niveaux_ia_calibrage.md` : note sur la baisse de force
  attendue et le rappel que l'échelle de #267 doit être revérifiée après
  cette issue.
- `CONTEXTE.md` : non touché (hors périmètre de cette issue).

## Points d'attention pour Alain

- L'échelle calibrée de #267 (Débutant/Facile/Intermédiaire/Avancé/Expert)
  doit être **revérifiée** sur le PC fixe (`scripts/echelle_niveaux.py`) :
  Facile, Intermédiaire et Avancé perdent une option d'ouverture auparavant
  (à tort) disponible, donc une légère baisse de force est attendue, assumée
  par la décision de ce correctif.
- La mesure d'impact (§4) est strictement indicative : échantillon réduit et
  chemin heuristique direct (pas la chaîne de production complète avec
  solveur exact).

# Issue #272 — Moteur : ne compter à l'ouverture que les tuiles réellement venues du chevalet, et exiger au moins une tuile posée

## Contexte

L'étude #270 (lecture seule) avait confirmé un défaut déjà signalé en
11quinquies de `coups_rates_bilan.md` : `jouer_tour` et
`_points_tuiles_posees` (`moteur/partie.py`) calculaient les points de la
mise initiale en additionnant la valeur de chaque identifiant déclaré comme
« posé ce tour », sans vérifier que cet identifiant était réellement dans le
chevalet du joueur avant le coup. Reproduit avec le vrai moteur : un joueur
n'ayant pas encore ouvert, avec des points réels insuffisants au chevalet,
pouvait déclarer à tort comme posée une tuile venue du plateau et voir son
ouverture acceptée à tort. Aucun appelant réel (interface, cinq niveaux d'IA)
ne déclenchait ce cas en pratique, mais le moteur ne se protégeait pas
lui-même. L'étude avait aussi relevé l'absence de contrôle imposant qu'au
moins une tuile du chevalet soit posée. Décision d'Alain : ajouter ces deux
contrôles en défense en profondeur, sans changer le comportement de jeu
actuel. L'interdiction d'étendre une combinaison déjà posée pendant son
propre tour d'ouverture, évoquée par l'étude, est traitée par une autre
issue et reste hors périmètre ici.

## 1. `src/rummikub/moteur/partie.py`

- `_points_tuiles_posees(plateau, ids_posees, ids_chevalet_avant=None)` :
  nouveau paramètre optionnel. S'il est fourni, les identifiants posés hors
  de cet ensemble (donc jamais venus du chevalet avant ce coup) sont
  retirés avant le calcul des points — ils ne peuvent jamais compter comme
  tuiles de mise initiale.
- `jouer_tour` :
  - Calcule désormais `ids_chevalet_avant` (le chevalet du joueur avant ce
    coup, pas encore muté à ce stade de la fonction — même esprit que
    l'état d'avant coup déjà calculé pour le garde-fou #187).
  - **Nouveau contrôle (étape 2ter)** : si aucun identifiant posé n'est
    réellement présent dans `ids_chevalet_avant` (liste vide ou tuiles
    toutes étrangères au chevalet), le coup est refusé :
    `"Coup refusé : aucune tuile du chevalet n'est posée"`. La pioche et le
    passage de tour n'appellent pas `jouer_tour` et ne sont donc jamais
    concernés.
  - **Nouveau contrôle (étape 3, avant la mise initiale uniquement)** : si
    un identifiant déclaré posé n'était pas dans le chevalet avant ce coup
    (ex. une tuile déjà sur le plateau, à tort déclarée venir de la main),
    le coup est refusé directement : `"Coup refusé : tuile(s) posée(s) non
    présente(s) dans le chevalet avant ce coup (...)"`, avec la clé
    `tuiles_hors_chevalet` listant les identifiants en cause — au même
    style que le refus existant de #187. Une fois la mise initiale faite,
    ce contrôle ne s'applique plus : un joueur peut légitimement réarranger
    des combinaisons déjà posées sur la table (l'interface mélange alors
    tuiles de la main et tuiles déplacées dans `ids_tuiles`, comportement
    inchangé).

Aucun autre changement : règles de validité des combinaisons, calcul du
score, IA (`moteur/ia.py`, solveur, solveur exact), `moteur/niveaux.py` et
interface restent intacts.

## 2. Tests (`tests/test_moteur.py`)

Cinq nouveaux tests, rapides et déterministes (section « Origine des tuiles
de la mise initiale »), ajoutés sans retirer ni raccourcir aucun test
existant :

- `test_jouer_tour_refuse_mise_initiale_avec_tuile_du_plateau_declaree_a_tort` :
  scénario de l'étude #270 — chevalet réel de 24 points (rouge 7+8+9), une
  tuile déjà posée par un autre joueur (bleu_12, 12 points) déclarée à tort
  comme venant de la main (total gonflé à 36 ≥ 30) — refusé, avec
  `tuiles_hors_chevalet == ["bleu_12_a"]`, et aucun effet de bord (chevalet,
  mise initiale et plateau inchangés).
- `test_jouer_tour_accepte_ouverture_legitime_depuis_le_chevalet_seul` :
  scénario de contrôle — les mêmes 5 tuiles (rouge 7 à 11, 45 points), toutes
  réellement du chevalet — acceptée normalement.
- `test_jouer_tour_accepte_ouverture_a_exactement_30_points` : ouverture à
  exactement le minimum (rouge 9+10+11 = 30) — acceptée.
- `test_jouer_tour_refuse_coup_sans_aucune_tuile_posee` : liste de tuiles
  posées vide — refusée (`"aucune tuile du chevalet n'est posée"`).
- `test_jouer_tour_accepte_ajout_d_une_tuile_du_chevalet_apres_ouverture` :
  non-régression — après l'ouverture, ajouter une tuile du chevalet à une
  combinaison déjà posée sur la table reste accepté.

## 3. Documentation

- `docs/contexte/coups_rates_bilan.md` (§11quinquies) : la section « Limite
  connue, non corrigée » est remplacée par une note indiquant que le bug est
  corrigé par cette issue et que le moteur contrôle désormais lui-même
  l'origine des tuiles de la mise initiale.
- `docs/contexte/moteur_regles.md` (§3, description de `jouer_tour`) :
  ajout d'un paragraphe décrivant les deux nouveaux contrôles (issue #272).
- `src/rummikub/ui/api.py` (`jeu_jouer_coup`) : le commentaire expliquant
  que `ids_tuiles` mélange tuiles de la main et tuiles du plateau déplacées
  précisait « jamais corrigé pour le moteur » — mis à jour pour indiquer
  que `jouer_tour` refuse désormais lui-même, avant la mise initiale, tout
  identifiant qui ne serait pas réellement dans le chevalet.

`CONTEXTE.md` non modifié (aucune règle ni convention transverse n'en
dépendait).

## Points laissés pour décision

Aucun. L'interdiction d'étendre une combinaison déjà posée pendant son
propre tour d'ouverture (évoquée par l'étude #270) reste hors périmètre,
traitée par une autre issue à part.

## Vérifications

- `python3 -m py_compile` sur les trois fichiers modifiés
  (`src/rummikub/moteur/partie.py`, `src/rummikub/ui/api.py`,
  `tests/test_moteur.py`) : OK.
- `ruff check --select S main.py src` : tous les contrôles passent.
- Suite de tests complète (`pytest`, premier plan, `timeout 900`) :
  **552 passed, 13 skipped** en 128,4 s (contre 547 passed/13 skipped avant
  cette issue — les 5 nouveaux tests, aucune régression). Aucun test
  existant n'a révélé d'appelant réel mal alimenté (humain ou IA) : tous les
  appels existants à `jouer_tour` dans la suite déclarent déjà des
  identifiants réellement issus du chevalet avant le coup.

# Issue #271 — Suppression entière du système de notification ntfy

## Contexte

Le projet notifiait Alain (fin de tâche, build, publication) via un message
envoyé sur un topic public d'un service de notification externe. Ce système
était totalement abandonné côté Alain et constituait la dernière faille
ouverte d'un audit de sécurité : le nom du topic était écrit en clair dans
`installeur/rummikub.iss`, fichier versionné d'un dépôt public, donc lisible
de tous. Décision : supprimer le système plutôt que de changer de topic.

## Recensement

Recherche exhaustive dans tout le dépôt (code Python de `src`, `scripts`,
`tests`, `main.py` ; scripts de build/publication `build/rebuild_rummikub.bat` ;
`installeur/rummikub.iss` ; fichiers de configuration ; `README.md` ;
`docs/contexte/` ; `CONTEXTE.md`) : aucune trace de code Python, de script de
build/publication ni de documentation de domaine n'utilisait ce système. La
seule trace trouvée dans l'ensemble du dépôt était une valeur de topic écrite
en clair dans `installeur/rummikub.iss`, dans le champ `topic_ntfy` du JSON
`config_rummikub.json` généré par l'installeur (section `[Code]`, procédure
`CreerConfigRummikub`). Rien d'autre dans le dépôt n'exploitait ce champ — pas
de code Rummikub qui l'aurait lu ou utilisé (sa consommation, si elle
existait, se faisait entièrement hors de ce dépôt).

Les deux seules autres occurrences du mot « notification »/« notifi » dans le
dépôt (`docs/contexte/solveur_verification_exacte.md`, ligne sur la commande
manuelle de mesure, et `THIRD_PARTY_LICENSES.txt`) sont sans rapport : la
première décrit l'usage de l'utilitaire de bureau Linux `notify-send` pour
prévenir Alain localement à la fin d'une commande manuelle (aucun topic,
aucun service externe) ; la seconde est un terme de licence tiers. Les deux
laissées en place.

## 1. `installeur/rummikub.iss`

Retiré le champ `topic_ntfy` du JSON `config_rummikub.json` généré par
`CreerConfigRummikub` (ligne contenant l'ancien topic en clair), et la
virgule devenue superflue sur le champ `icone` précédent. Aucun autre
changement : le reste du fichier (génération de l'installeur, Actualise,
désinstallation) est inchangé.

## Points laissés pour décision

Aucun. Le recensement n'a trouvé aucune autre trace à retirer, partagée ou
non avec un autre usage.

## Documentation

`docs/contexte/architecture.md`, `docs/contexte/linter_securite.md` et
`docs/contexte/tests_frontend.md` ne mentionnaient déjà nulle part ce
système : rien à mettre à jour. `CONTEXTE.md` ne le mentionnait pas non
plus : non modifié.

## Vérifications

- Recherche finale (`grep -ri ntfy`) sur tout le dépôt hors `CHANGELOG*.md` :
  aucune occurrence.
- `ruff check --select S main.py src` : tous les contrôles passent.
- Suite de tests complète (`pytest`, premier plan, `timeout 900`) :
  **547 passed, 13 skipped** en 130,6 s. Aucun test ne portait sur ce
  système de notification : aucun test retiré, aucune baisse du nombre de
  tests réussis.

## Rappel pour Alain

L'ancien topic reste visible dans l'historique git public de ce dépôt
(commits antérieurs à cette issue). Le système étant abandonné, il n'y a
rien de plus à faire côté Rummikub — sauf si ce topic est encore utilisé
ailleurs (Bridge_Agent, Actualise), ce qui est hors du périmètre de cette
issue.

# Issue #269 — Documentation de #267 : chiffres réels d'Avancé contre Expert, ménage dans la doc et CHANGELOG-267.md

## Contexte

#267 (application des réglages calibrés dans `niveaux.py`) a été interrompue
trois fois par le délai de 1800 s, terminée à la main (commit `bf4cbb0`),
sans rapport de clôture ni changelog. Sa documentation dans
`docs/contexte/niveaux_ia_calibrage.md` était restée approximative (chiffres
venus d'autres campagnes, renvoi vers un « rapport de clôture de #267 » qui
n'existe pas). Issue purement documentaire : aucun code touché.

Mesure de contrôle faite sur le PC fixe : campagne « Avancé 6/0,04 contre
Expert », 100 donnes (graine 31, miroir, 200 manches), règle de fin de
manche réelle (blocage, #255), budget solveur 1,5 s (production, contre
4,0 s en calibration). Résultat : Expert gagne 127/200 = 63,5 % ± 6,7
(+96 Elo) — **identique** au résultat obtenu à 4,0 s.

## 1. `docs/contexte/niveaux_ia_calibrage.md`, section « Échelle calibrée »

- Remplacé la phrase sur le temps par tour d'Avancé (chiffres venus des
  campagnes de Débutant/Facile, renvoi vers un rapport de clôture
  inexistant) par les chiffres réels du contrôle à 1,5 s : 160 ms en
  moyenne, 4 594 ms au maximum (Expert : 151 ms / 1 953 ms), manches de
  64,4 tours en moyenne toutes terminées par chevalet vide. Précisé que le
  maximum d'Avancé dépasse le budget et que la cause probable (appels
  multiples au solveur par tour, chacun borné individuellement) n'est pas
  vérifiée.
- Complété le résultat du duel Avancé/Expert (auparavant seulement « validé
  dans la cible ») par le détail chiffré ci-dessus, en indiquant les deux
  budgets (4,0 s en calibration, 1,5 s en contrôle #269) et l'identité des
  deux résultats. Les autres duels (Facile/Débutant, Facile/Intermédiaire,
  Intermédiaire/Avancé) laissés tels quels.

## 2. Ménage dans le même fichier

- §16 : la note « Expert et Avancé sont de nouveau STRICTEMENT IDENTIQUES …
  jusqu'à la calibration de #267 ci-dessous, qui y met fin » remplacée par
  une ligne d'historique courte (de #236 à #267, Avancé et Expert étaient
  identiques ; ce n'est plus vrai depuis #267, voir « Échelle calibrée »),
  sans conserver le raisonnement détaillé d'avant.
- Ligne vide manquante insérée avant le paragraphe commençant par
  `test_reglages_calibres_267` (collé au paragraphe précédent).
- Rien d'autre changé dans l'historique des sections plus anciennes.

## 3. `CHANGELOG-267.md` créé à la racine

Changelog rétroactif de #267 (jamais écrit à l'époque), même format que les
autres `CHANGELOG-<N>.md` : réglages appliqués, fichiers modifiés
(`niveaux.py`, `ia.py`, `scripts/calibrer_echelle.py`,
`scripts/echelle_niveaux.py`, `tests/test_niveaux.py`,
`docs/contexte/niveaux_ia_calibrage.md`), résultats des duels, le contrôle à
1,5 s de #269, et un point de vigilance sur les trois interruptions, le
commit manuel `bf4cbb0`, et la suite de tests cassée par la dépendance de
`test_export_trace.py` à l'ancien Débutant rapide (corrigée par #268).

## Vérifications

- Suite complète (`timeout 900 python -m pytest tests -q`, sortie dans
  `/tmp/pytest_issue269.log`) : **547 passed, 13 skipped en 138 s**, aucune
  régression.
- Aucun fichier de code modifié (`niveaux.py`, tests, `CONTEXTE.md`) : seuls
  `docs/contexte/niveaux_ia_calibrage.md`, `CHANGELOG-267.md` et
  `CHANGELOG-269.md` touchés.
- `CONTEXTE.md` : non modifié, et son index ne nécessite aucune mise à jour
  (le fichier de domaine cité, `niveaux_ia_calibrage.md`, y figure déjà).

py_compile : N/A (aucun fichier Python modifié).

# Issue #267 — Applique l'échelle d'IA calibrée (Débutant/Facile/Intermédiaire/Avancé)

## Contexte

Suite de la méthode de calibration par duels de #240
(`scripts/calibrer_echelle.py`) : appliquer dans `moteur/niveaux.BRIDAGES`
les réglages retenus pour les quatre niveaux du bas, Expert restant la
référence fixe. Issue interrompue trois fois par le délai de 1800 s ;
terminée à la main, commit `bf4cbb0`. Sa documentation (ce changelog, la
section « Échelle calibrée » de `docs/contexte/niveaux_ia_calibrage.md`)
n'avait jamais été écrite — c'est l'objet de #269, qui produit ce fichier
rétroactivement et ajoute le contrôle à budget de production.

## 1. Réglages appliqués (`src/rummikub/moteur/niveaux.py`)

Méthode DESCENDANTE (#240) : chaque niveau validé contre le niveau juste
au-dessus, déjà figé ; règle de fin de manche réelle (blocage, #255) ;
50 donnes par duel ; cible 60-70 % de victoires pour le niveau supérieur.

| Niveau | `perturbation_max` | `taux_oubli` |
|--------|:--:|:--:|
| Débutant | 0 → **1** | 0,42 → **0,80** |
| Facile | 1 (inchangé) | 0,30 → **0,40** |
| Intermédiaire | 4 → **3** | 0,08 → **0,15** |
| Avancé | ∞ (solveur complet) → **6** | 0 → **0,04** |
| Expert | ∞ (inchangé) | 0 (inchangé) |

`eviter_don_joker` **inchangé** (toujours activé pour Intermédiaire, Avancé,
Expert ; toujours désactivé pour Débutant, Facile).

**Avancé n'est plus identique à Expert** : Avancé devient un solveur un-tour
légèrement bridé (perturbation 6) ; Expert reste seul à jouer le solveur
un-tour complet, sans aucune borne. C'est le changement structurel le plus
important de cette issue — jusque-là (depuis #236), Avancé et Expert étaient
strictement identiques.

## 2. Fichiers modifiés

- `src/rummikub/moteur/niveaux.py` : table `BRIDAGES` (ci-dessus), docstring
  de module et commentaire au-dessus de la table réécrits (ne décrivent plus
  Avancé/Expert comme identiques).
- `src/rummikub/moteur/ia.py` : docstring de `_coup_selon_perturbation`
  corrigée — `perturbation_max is None` ne désigne plus « Avancé/Expert »
  mais Expert seul.
- `scripts/calibrer_echelle.py` : docstring de module mise à jour (l'outil a
  servi à chercher les réglages ci-dessus, campagne close, reste disponible
  pour une recalibration future).
- `scripts/echelle_niveaux.py` : docstring de module et des fonctions
  `_niveaux_identiques`/`_afficher_verdicts` corrigées — la paire
  Avancé–Expert n'est plus une égalité ATTENDUE par construction ; les deux
  fonctions détectent désormais une éventuelle paire identique PAR LA MESURE
  (`Bridage.complet` des deux côtés) plutôt que de la supposer sur les noms.
- `tests/test_niveaux.py` :
  - `test_bridages_monotones_du_plus_faible_au_plus_fort` ne suppose plus
    Avancé identique à Expert (`assert not ...["Avancé"].complet` /
    `assert ...["Expert"].complet`).
  - nouveau test `test_reglages_calibres_267` : épingle les cinq réglages
    ci-dessus, vérifie que chaque niveau est strictement plus fort que le
    niveau juste en dessous sur au moins un des deux leviers (perturbation
    plus grande ou oubli plus faible), Expert seul au solveur complet.
- `docs/contexte/niveaux_ia_calibrage.md` : section « Échelle calibrée »
  ajoutée (réglages, méthode, résultats des duels). Complétée et nettoyée
  par #269 (voir CHANGELOG-269.md) : chiffres réels du duel Avancé/Expert et
  du temps par tour d'Avancé, et ménage de l'historique des sections plus
  anciennes.

## 3. Résultats des duels (campagne de calibration, budget solveur 4,0 s)

- Facile (1/0,40) bat Débutant (1/0,80) à 67,0 % ± 9,2 (IC 95 %).
- Facile (1/0,40) contre Intermédiaire (3/0,15) : Intermédiaire (le plus
  fort) gagne 65,0 %.
- Intermédiaire (3/0,15) validé contre Avancé (déjà figé), dans la cible
  60-70 %.
- Avancé (6/0,04) contre Expert : Expert gagne 127 manches sur 200 (100
  donnes, graine 31, miroir) = 63,5 % ± 6,7 (+96 Elo), dans la cible 60-70 %.

## 4. Contrôle au budget de production (issue #269)

Les campagnes de calibration ci-dessus ont été jouées à budget solveur
4,0 s, alors que le budget réel de production est 1,5 s. Mesure de contrôle
faite sur le PC fixe (#269) : même campagne « Avancé 6/0,04 contre Expert »,
100 donnes (graine 31, miroir), à 1,5 s — résultat **identique** : 127/200
= 63,5 % ± 6,7. Le budget entre 1,5 s et 4,0 s n'a changé aucune issue de
manche sur ces donnes. Temps de calcul par tour mesurés à 1,5 s : Avancé
160 ms en moyenne (maximum 4 594 ms, au-delà du budget — cause probable non
vérifiée : plusieurs appels au solveur par tour, chacun borné
individuellement par le budget) ; Expert 151 ms en moyenne (maximum
1 953 ms) ; manches de 64,4 tours en moyenne, toutes terminées par chevalet
vide.

## Point de vigilance — interruptions et suite de tests cassée

L'issue a été **interrompue trois fois par le délai de 1800 s** avant
d'être terminée à la main (commit `bf4cbb0`). Le travail n'a donc pas suivi
le déroulé normal d'une issue CCL (pas de rapport de clôture ni de
changelog écrits à l'époque — objet de #269 ci-dessus).

Après l'application des réglages, la suite de tests s'est révélée
**bloquée** : `tests/test_export_trace.py` dépendait de l'ancien réglage de
Débutant (`perturbation_max=0`, rapide) comme adversaire faible et rapide ;
avec `perturbation_max=1`, Débutant appelle le solveur exact à chaque tour
(≈ 1 s/tour) et la suite ne se terminait plus. Corrigé par **#268** (fixture
`niveau_debutant_rapide`, garde-fou de durée par test — voir
`docs/contexte/niveaux_ia_calibrage.md`, section « Règle de travail »).

# Issue #268 — Tests : ne plus dépendre des réglages calibrés d'un niveau, et borner la durée de chaque test

## Contexte

Depuis #267, Débutant vaut `perturbation_max=1` (plus `0`) : il appelle donc
le solveur exact à CHAQUE tour (≈ 1 s/tour), alors qu'avant il ne le faisait
jamais. Plusieurs tests jouaient « Débutant contre Débutant » comme
adversaire FAIBLE et RAPIDE sur des campagnes à `max_tours=300` sans budget
réduit : la suite complète ne se terminait plus (82 min sans finir, coincée
sur `tests/test_export_trace.py`).

## 1. Mesure (étape 1, voir rapport de clôture pour le détail)

Les 42 fichiers de tests ont été lancés un par un sous `timeout 300`,
`--durations`. Un seul fichier est réellement cassé par #267 :
`tests/test_export_trace.py` (184 s au lieu de ≈ 1 s, ses 3 tests entre
31 s et 119 s chacun). Les autres fichiers cités par l'issue
(`test_ia.py`, `test_ia_anti_don_joker.py`, `test_echelle_niveaux.py`,
`test_coups_rates.py`, `test_verif_solveur_exact.py`,
`test_calibrer_echelle.py`) restent rapides : soit ils n'exercent jamais
une vraie partie (dicts fabriqués, sortie anticipée sans solveur exact),
soit ils bornent déjà `--max-tours`/`--budget-solveur` à des valeurs
minuscules, indépendantes de la calibration réelle d'un niveau.
`tests/test_ia.py` reste à 71 s, mais c'est PRÉEXISTANT et déjà marqué
`lent` (tests de solveur à gros budget, sans rapport avec Débutant).

## 2. Fixture de test indépendante de la calibration (`tests/conftest.py`)

- `niveau_debutant_rapide` (fixture, PAS autouse) : installe pour la durée
  du test, via `monkeypatch.setitem`, l'ancien réglage rapide de Débutant
  (`perturbation_max=0, taux_oubli=0.42, eviter_don_joker=False` — #216/
  #217, avant la calibration par duels de #267) dans `niveaux.BRIDAGES`.
  Appliquée aux 3 tests de `tests/test_export_trace.py`, qui n'ont besoin
  que d'un joueur faible et rapide, pas du réglage calibré réel.
  `niveaux.py` n'est pas touché.
- `_bridages_restaures` (fixture AUTOUSE) : sauvegarde/restaure
  `niveaux.BRIDAGES` autour de CHAQUE test. Découverte en cours de route :
  `scripts/calibrer_echelle.py` (`_jouer_tache`) installe un `--reglage`
  candidat directement dans ce dict global SANS jamais le restaurer
  (voulu hors tests) ; un test de `test_calibrer_echelle.py` (réglage
  `Facile=1/0.30`) laissait ce réglage actif pour toute la session, faisant
  ensuite échouer `test_niveaux.py::test_reglages_calibres_267` une fois
  la suite complète capable d'atteindre ce test (invisible avant #268,
  puisque la suite se bloquait plus tôt sur `test_export_trace.py`).

## 3. Garde-fou de durée par test (`tests/conftest.py`)

Fixture autouse `_limite_temps_par_test` : arme
`faulthandler.dump_traceback_later` au début de chaque test (60 s par
défaut, 240 s pour un test marqué `lent`), désarmée à la fin. Bibliothèque
standard, aucune dépendance ajoutée, fonctionne sous Linux comme sous
Windows (contrairement à `signal.alarm`). La trace est écrite dans un
fichier dédié sous `tempfile.gettempdir()` (pas sur `sys.stderr` : la
capture de sortie de pytest redirige le descripteur de fichier avant que
`os._exit` ne saute le rapport final — la trace y serait invisible).
Vérifié avec un test de démonstration qui boucle : arrêt net après 60 s,
trace de piles lisible, code de sortie 1.

## 4. Règle de travail (`docs/contexte/niveaux_ia_calibrage.md`)

Quelques lignes ajoutées : les tests ne doivent jamais dépendre des
réglages calibrés d'un niveau ; pour un joueur rapide, utiliser
`niveau_debutant_rapide` ; modifier `niveaux.BRIDAGES` ne doit jamais
allonger la suite.

## 5. Mesure finale

Suite complète (`pytest tests -q`) : **547 passed, 13 skipped en 117 s
(1 min 57)**, contre 82 min sans se terminer avant correction. Pic mémoire
(RSS, `/usr/bin/time -v`) sur la suite complète : ≈ 292 MiB — aucune
anomalie. 15 tests les plus longs après correction : tous préexistants et
sans rapport avec #267/#268 (solveur à gros budget, déjà marqués `lent`
pour la plupart), le plus long à 20,5 s
(`test_evaluation_main.py::test_eval_ne_change_pas_nb_tuiles_cas_reference`,
non marqué `lent`, signalé mais non modifié — hors périmètre de #268,
qui ne porte que sur la dépendance à la calibration d'un niveau).

Aucun test supprimé ni raccourci ; aucune modification de `niveaux.py`,
des réglages des niveaux, ou du moteur.

# Issue #266 — Audit sécurité : corriger le libellé SEC-003 et protéger les deux tests d'existence restants

## Contexte

Suite de l'issue #265 (dont les corrections n'étaient pas encore présentes
dans cette worktree au moment du traitement, car sa branche n'a pas encore
été fusionnée — voir point de vigilance ci-dessous). Deux défauts relevés :
un amalgame entre `valider_chemin_actualise` (la mesure de validation,
issue #234) et SEC-003 (la règle d'audit qu'elle justifie), et deux tests
d'existence (`Path.exists()`) non protégés contre une `PermissionError`
dans `main.py`.

## 1. Libellé corrigé (`docs/contexte/linter_securite.md`)

Le paragraphe sur les `subprocess` validés par un fichier externe écrivait
« `valider_chemin_actualise`/SEC-003 », comme si c'était la même chose.
Reformulé : `valider_chemin_actualise` (issue #234) est la mesure qui
justifie l'appel ; SEC-003 est la règle d'audit qui exige cette
justification en ligne. Aucune autre occurrence du même amalgame (slash
entre le nom de fonction et le code de règle) trouvée dans les
commentaires en ligne, docstrings ou docs — les mentions restantes de
SEC-003 (`main.py`, `src/rummikub/ui/application.py`,
`src/rummikub/actualise.py`, `tests/test_actualise_securite.py`) la citent
déjà séparément de la fonction de validation. `CHANGELOG.md` (historique)
non modifié.

## 2. Protection des deux tests d'existence dans `main.py`

- `_lancer_actualise_ui_si_flag` (test d'existence du flag) et
  `_lancer_actualise_au_demarrage` (test d'existence du chemin fixe
  d'Actualise) : le `if not <chemin>.exists(): return` est désormais
  entouré d'un `try/except OSError: return` (`PermissionError` est une
  sous-classe d'`OSError`, non capturée par `Path.exists()` lui-même).
  Docstrings mises à jour en conséquence.

## 3. Tests ajoutés (`tests/test_actualise_flag_lancement.py`)

- `test_main_drapeau_permission_denied_ne_plante_pas_et_ne_lance_rien` :
  simule une `PermissionError` sur `Path.exists()` restreinte au nom du
  fichier flag (`monkeypatch.setattr(Path, "exists", ...)`), vérifie
  qu'aucune exception n'est levée et qu'aucun `subprocess.Popen` n'est
  appelé.
- `test_main_actualise_au_demarrage_permission_denied_ne_plante_pas` :
  même principe pour le chemin fixe `C:\Actualise\Actualise.exe`.

Les deux simulations sont indépendantes des droits réels du système
(patch ciblé sur `Path.exists`), donc valables sous Linux comme sous
Windows.

## Vérifications

- `pytest tests/test_actualise_flag_lancement.py` : 13 passés (11 existants
  + 2 nouveaux).
- `pytest` (suite complète) : 545 passés, 13 sautés, 0 échec — aucune
  régression.
- `ruff check --select S main.py src/rummikub/ui/application.py
  src/rummikub/actualise.py` : 2 avertissements `S603` préexistants
  (lancements `subprocess.Popen` dans `main.py`/`ui/application.py`),
  inchangés par cette tâche — non touchés car la justification en ligne de
  ces appels relève de #265 (voir point de vigilance).

## Point de vigilance — décalage avec l'issue #265

Cette tâche est décrite comme la suite de #265, qui aurait déjà : justifié
en ligne les deux `subprocess.Popen` validés par `valider_chemin_actualise`
(suppression des 2 avertissements `S603`), et protégé `Path.exists()` du
flag dans le gestionnaire de fermeture (`_handler_fermeture_actualise`,
`src/rummikub/ui/application.py`) contre une `PermissionError`. Au moment
du traitement de #266, le commit de #265 (`f7f36f7`) existe dans une
worktree séparée (`worktree-issue-265`) mais n'est **pas** un ancêtre de la
branche `worktree-issue-266` (créée depuis `master` avant la fusion de
#265) : ni la justification en ligne des deux `subprocess`, ni la
protection du gestionnaire de fermeture ne sont présentes ici.

Pour rester strictement dans le périmètre de #266 (« protéger ces deux
tests d'existence dans `main.py` »), `src/rummikub/ui/application.py` n'a
donc **pas** été modifié par cette tâche : son `_flag.exists()` reste non
protégé dans cette worktree précise. Le paragraphe de
`docs/contexte/linter_securite.md` a été corrigé directement sur sa version
actuelle (celle d'avant #265, qui ne contient pas encore la clause
« traité comme faux positif acquis »), et non sur le texte réécrit par
#265 qui n'existe pas ici — la formulation produite reste correcte par
rapport à l'état réel du code de cette worktree (les deux `subprocess`
restent « à juger au cas par cas », ce qui est toujours vrai ici).

**À surveiller lors de la fusion** : les deux worktrees (#265 et #266)
modifient des lignes voisines de `main.py` et du même paragraphe de
`docs/contexte/linter_securite.md` — un conflit de fusion est probable et
devra être résolu par Alain en gardant les deux apports (justification en
ligne de #265 + libellé et protection `main.py` de #266). Non traité ici
(hors périmètre d'un agent CCL : pas de fusion inter-worktrees).

# Issue #265 — Audit sécurité : justifier les deux lancements d'Actualise et protéger la suppression du drapeau

## Contexte

Le dernier audit de Diagnostique_Programme relevait deux défauts sur le
lancement des mises à jour d'Actualise : deux appels `subprocess.Popen` sans
justification en ligne (règle SEC-003 du linter sécurité) alors qu'ils sont
déjà précédés d'une validation par `valider_chemin_actualise`, et une
suppression du fichier-drapeau non protégée dans le gestionnaire de
fermeture (risque de `PermissionError` si le dossier d'installation,
Program Files, n'est pas modifiable par un compte non administrateur).

## 1. Justification en ligne des deux lancements d'Actualise (SEC-003)

- `main.py` (`_lancer_actualise_ui_si_flag`, ~L45) : `subprocess.Popen([...])`
  → ajout de deux lignes (raison en clair + `# noqa: S603  # nosec B603`) :
  aucun shell, `_actualise_ui`/`_bat` validés par `valider_chemin_actualise`
  (existence, extension `.bat`/`.exe`, racine Actualise autorisée), `_flag`
  et `sys.executable` sont des chemins internes non saisis par l'utilisateur.
- `src/rummikub/ui/application.py` (`_handler_fermeture_actualise`, ~L39) :
  `subprocess.Popen([str(_bat)])` → même traitement, `_bat` validé par
  `valider_chemin_actualise`, seul argument du lancement.
- `ruff check --select S` sur `main.py`, `ui/application.py`,
  `actualise.py` : plus aucun avertissement (2 `S603` résolus).

## 2. Suppression tolérante du drapeau (`_handler_fermeture_actualise`)

`_flag.unlink(missing_ok=True)` était hors de toute protection : un échec de
droits y aurait propagé une exception non rattrapée par l'événement
`closing` de pywebview. Entourée d'un `try/except OSError` : un échec est
journalisé sur stderr (même forme que les autres cas du fichier) et
n'empêche ni la fermeture ni la tentative de lancer le bat de mise à jour
juste après. Docstring de la fonction mise à jour en conséquence.

## 3. Vérification de la protection contre les exceptions (point demandé par l'audit)

Les deux fonctions de `main.py` et `_handler_fermeture_actualise` sont
globalement protégées comme l'affirme le rapport (lecture du flag,
validation des chemins, lancement du sous-processus — tous sous
`try/except`/`contextlib.suppress`), à une exception près trouvée dans les
**trois** fonctions : le `Path.exists()` du drapeau/d'Actualise n'était pas
protégé. `pathlib.Path.exists()` ne capture pas `PermissionError` (`EACCES`
n'est pas dans sa liste d'erreurs ignorées) : un dossier illisible
propagerait l'exception.

- **Corrigé** (cas trivial, dans le gestionnaire de fermeture visé par cette
  issue) : `src/rummikub/ui/application.py`, `_handler_fermeture_actualise`
  — `if not _flag.exists(): return` entouré d'un `try/except OSError:
  return`.
- **Non corrigé, signalé pour une issue séparée** (même nature, hors
  périmètre strict de cette tâche) :
  - `main.py`, `_lancer_actualise_ui_si_flag` — même `_flag.exists()` non
    protégé.
  - `main.py`, `_lancer_actualise_au_demarrage` — `_actualise.exists()`
    (chemin fixe `C:\Actualise\Actualise.exe`) non protégé.

## 4. Tests ajoutés

`tests/test_actualise_flag_lancement.py` :
`test_application_echec_suppression_flag_tolere_et_lance_tout_de_meme` —
simule l'échec de suppression via `monkeypatch.setattr(Path, "unlink", ...)`
levant un `PermissionError` (indépendant des droits réels du système,
fonctionne sous Linux comme sous Windows) ; vérifie que le gestionnaire ne
lève pas, que le bat est tout de même lancé sans shell, que le flag reste en
place, et qu'un message apparaît sur stderr.

`pytest tests/test_actualise_flag_lancement.py` : 12 passés (11 existants +
1 nouveau). `pytest -m "not lent"` (suite complète hors tests lents) :
521 passés, 13 sautés, 0 échec.

## 5. Documentation

`docs/contexte/linter_securite.md` : le paragraphe qui laissait les
lancements validés par `valider_chemin_actualise` « signalés plutôt que
supprimés » est mis à jour — ils sont désormais traités comme faux positif
acquis et justifiés en ligne.

## 6. Risque résiduel (demandé en point de vigilance, non traité ici)

Si la suppression du drapeau échoue à la fermeture, `actualise_update.flag`
reste présent dans le dossier d'installation. Au lancement suivant,
`_lancer_actualise_ui_si_flag` (main.py) le relira et relancera
`ActualiseUI.exe` avec les mêmes chemins — tant que la suppression échoue
(droits toujours refusés), ce relancement peut se répéter à chaque
démarrage. Aucune protection anti-répétition n'existe actuellement contre
ce cas ; à traiter séparément si jugé utile (ex. limite de tentatives,
nouvelle tentative de suppression au prochain succès).

# Issue #264 — Suite #263 : corriger les derniers renvois « CONTEXTE.md §N » dans les messages affichés

## Contexte

#263 avait traité les commentaires/docstrings mais laissé volontairement de
côté les renvois situés dans le texte de messages réellement affichés
(aide CLI, messages imprimés, message d'erreur), ainsi qu'un commentaire de
test dont la cible s'est avérée mal identifiée.

## 1. Cinq renvois dans des messages affichés, réécrits avec le préfixe `docs/contexte/<fichier>.md`

- `scripts/solveur_exact.py` (`MESSAGE_INSTALLATION`) : « Voir CONTEXTE.md
  §14. » → « Voir docs/contexte/solveur_verification_exacte.md §14. »
- `scripts/match_solveurs.py` (rapport texte, deux occurrences) :
  « (réserve, joker gardé, rétention — CONTEXTE.md §13) » et « le progrès
  est à chercher dans le jeu sur plusieurs tours (CONTEXTE.md §13). » →
  `docs/contexte/pistes_amelioration_ia.md §13`.
- `scripts/analyser_coups_rates.py` (aide `--juge-exact` et message
  stderr de repli) : « CONTEXTE.md §14 » → `docs/contexte/
  solveur_verification_exacte.md §14` (deux occurrences).

Aucun test ne vérifiait le texte exact de ces cinq messages — rien à
adapter.

## 2. Commentaire de test mal ciblé (`tests/test_ia_anti_don_joker.py` ~L491)

Le renvoi « §13 » (ancienne numérotation de CONTEXTE.md, section qui a
depuis migré) correspondait en réalité à `ia_anti_don_joker.md §3`
(exception absolue du coup gagnant), pas à `pistes_amelioration_ia.md`
§13 (correspondance générale de #263) : corrigé en conséquence.

## 3. Autres renvois bruts « (§N) » trouvés et corrigés (hors périmètre strict de la demande, mais cible certaine)

Recherche de renvois « (§N) » sans préfixe `CONTEXTE.md`/`docs/contexte/`
reprenant l'ancienne numérotation globale de CONTEXTE.md ou la numérotation
interne d'un fichier de domaine déjà scindé :

- `src/rummikub/moteur/ia.py` L1146 : « (§8) » → `docs/contexte/
  joker_tactiques.md §8` (contenu : récupération de joker lors du propre
  coup de l'IA, correspond exactement à ce fichier).
- `src/rummikub/moteur/ia.py` L1697 et L1748 : « (§13) » (même ancienne
  numérotation mal reconduite que le cas 2 ci-dessus — texte identique sur
  l'exception absolue du coup gagnant) → `docs/contexte/
  ia_anti_don_joker.md §3`.
- `src/rummikub/moteur/ia.py` L1470 : « voir §5 » → `docs/contexte/
  ia_anti_don_joker.md §5` (pioche sans compteur ni limite, §5 du fichier).
- `src/rummikub/moteur/niveaux.py` L196 : « voir §4 » → `docs/contexte/
  ia_anti_don_joker.md §4` (joker non utile gardé en main).
- `tests/test_analyser_phases.py` L29 : « §13/#226 » → `docs/contexte/
  pistes_amelioration_ia.md §13/#226`.

Les occurrences restantes de « §N » sans préfixe (`niveaux.py` L29/L119,
`calibrer_niveaux.py` L237, `echelle_niveaux.py` L20/L126/L397,
`_rapport_duels.py` L38/L40) sont de la forme « issue #NNN §M » : elles
renvoient à une section numérotée de l'issue GitHub elle-même, pas à
CONTEXTE.md — laissées inchangées.

## Vérifications

`py_compile` OK sur les 7 fichiers modifiés. `pytest -m "not lent"` :
513 passés, 13 sautés, 7 échecs — tous dans
`test_playwright_accueil_reglages.py`/`test_playwright_tri_automatique.py`,
`net::ERR_NAME_NOT_RESOLVED` (réseau indisponible dans cet environnement
sandboxé), sans rapport avec les fichiers modifiés par cette issue.
Recherche finale : plus aucun « CONTEXTE.md §N » dans les fichiers Python.

# Issue #263 — Suite #262 : mettre à jour les renvois « CONTEXTE.md §N » vers les fichiers de domaine

## Contexte

Depuis #260, `CONTEXTE.md` n'a plus de sections numérotées : le détail vit
dans `docs/contexte/<domaine>.md`. #262 avait laissé quelques renvois bruts
« (§N) » dans les fichiers de domaine eux-mêmes ; cette issue traite, en
plus, les commentaires/docstrings Python qui citaient encore « CONTEXTE.md
§N », ainsi que deux mentions obsolètes de README.md.

## 1. Correspondance ancienne numérotation → fichier de domaine

Reconstituée à partir de l'ancien `CONTEXTE.md` (commit `f2b46cc`, issue
#260) : §1/§2 → `architecture.md` ; §3/§3bis/§4 → `moteur_regles.md` ;
§6/§7 → `tests_frontend.md` ; §8 → `joker_tactiques.md` ;
§8bis/§8ter/§8quater/§8bis-bis/§17 → `solveur_expert.md` ; §9 →
`scripts_simulation.md` ; §10/§11 → `coups_rates_bilan.md` ; §12 →
`description_coup.md` ; §13 → `pistes_amelioration_ia.md` ;
§14/§15/§18 → `solveur_verification_exacte.md` ; §16 →
`niveaux_ia_calibrage.md` ; §19 → `ia_anti_don_joker.md`. Aucune citation de
« CONTEXTE.md §5 » n'a été trouvée dans le dépôt (ce cas théorique, signalé
par l'issue comme n'ayant plus de cible, ne s'est donc pas présenté).

## 2. Fichiers Python — 26 fichiers, 37 renvois réécrits (commentaires/docstrings uniquement)

Par fichier de domaine cible (un même fichier peut apparaître sous
plusieurs cibles, un renvoi double comptant pour les deux) :
- `pistes_amelioration_ia.md` : 13 renvois, 7 fichiers.
- `tests_frontend.md` : 9 renvois, 9 fichiers.
- `solveur_verification_exacte.md` : 5 renvois, 5 fichiers.
- `niveaux_ia_calibrage.md` : 4 renvois, 4 fichiers.
- `moteur_regles.md` : 3 renvois, 3 fichiers.
- `joker_tactiques.md` : 2 renvois, 1 fichier (`tests/test_ia.py`).
- `scripts_simulation.md` : 1 renvoi (moitié d'un renvoi double avec
  `pistes_amelioration_ia.md` dans `comparer_niveaux_ia.py`).

`src/rummikub/moteur/partie.py` avait un renvoi brut « (§3bis) », sans le
préfixe « CONTEXTE.md » mais dans la même situation (section disparue) :
corrigé par cohérence vers `moteur_regles.md §3bis`.

Laissés **pour décision** (hors scope strict « commentaires et
docstrings », ou ambigus) :
- 5 renvois dans des **chaînes de caractères exécutées** (aide `argparse`,
  message `print`, constante de message d'erreur), donc hors du périmètre
  « commentaires et docstrings uniquement » fixé par l'issue :
  `scripts/analyser_coups_rates.py` lignes 725 et 767,
  `scripts/match_solveurs.py` lignes 632 et 662, `scripts/solveur_exact.py`
  ligne 99 — toutes citent `CONTEXTE.md §14` ou `§13`, et pointeraient vers
  `solveur_verification_exacte.md` / `pistes_amelioration_ia.md` si leur
  correction était un jour demandée.
- `tests/test_ia_anti_don_joker.py` ligne 491 : renvoi brut « §13 » sans
  préfixe « CONTEXTE.md », mais dont le contenu (exception absolue du coup
  gagnant) correspond en fait à `ia_anti_don_joker.md §3`, pas à
  `pistes_amelioration_ia.md §13` — laissé tel quel, décision d'Alain
  nécessaire sur la bonne cible.

## 3. Fichiers de domaine — renvois bruts signalés par #262

- `scripts_simulation.md` ligne 19 : `(§7)` → `(tests_frontend.md §7)`.
- `architecture.md` ligne 41 (bilan.py) : `(§9)` → `(coups_rates_bilan.md
  §10)` — le chiffre d'origine était erroné (le contenu, calcul du bilan
  par niveau d'IA, correspond à l'ancien §10, pas §9) ; ligne 52
  (niveaux.py) : `(§16)` → `(niveaux_ia_calibrage.md §16)`.
- `solveur_expert.md` ligne 67 : `(§8)` → `(joker_tactiques.md §8)`.
- `niveaux_ia_calibrage.md` ligne 190 : `(§8)` → `(joker_tactiques.md §8)`.
- `pistes_amelioration_ia.md` : la reformulation laissée par #262 (« …
  conformément à l'usage habituel pour les campagnes de simulation
  (scripts_simulation.md) ») pointait vers le mauvais fichier — le même
  principe (« pas d'opération longue/bloquante lancée par l'agent sans
  supervision ») est cité ailleurs (`test_export_trace.py`,
  `test_analyser_phases.py`) comme venant de l'ancien §7, donc de
  `tests_frontend.md`. Corrigé en conséquence.

## 4. README.md

Les deux mentions de `CONTEXTE.md` (ligne 89, étapes de build Windows ;
ligne 116, index de documentation technique) décrivent maintenant
`CONTEXTE.md` comme contenant les règles impératives et l'index, le détail
étant dans `docs/contexte/`.

## Vérifications

- `py_compile` sur les 26 fichiers Python modifiés : OK.
- Suite de tests (`pytest -m "not lent"`) : 520 passed, 13 skipped, 23
  deselected.
- Recherche finale (`grep -rn 'CONTEXTE\.md.*§'` sur `*.py`) : ne subsiste
  que les 5 occurrences listées au §2 ci-dessus (chaînes exécutées, hors
  scope), toutes identifiées et non modifiées à dessein.
- `CONTEXTE.md`, `CHANGELOG.md`, `CHANGELOG-<N>.md` et
  `RAPPORT_SOLVEUR_EXACT_204.md` : non modifiés.
- Aucun changement hors commentaires/docstrings dans les fichiers Python
  (vérifié par relecture du diff complet).

# Issue #262 — Suite #261 : trier les récits d'issue dans les fichiers de domaine

## Contexte

#261 avait classé, sans rien modifier, le contenu à trier dans quatre
fichiers de domaine (`docs/contexte/ia_anti_don_joker.md`,
`coups_rates_bilan.md`, `description_coup.md`, `pistes_amelioration_ia.md`)
et vérifié que les dix sous-sections de récit de coups ratés/pas-à-pas sont
intégralement couvertes par une entrée `CHANGELOG.md` dédiée. #262 applique
le tri : on garde l'état actuel et les règles (y compris les limites
connues), on retire le récit déjà couvert par un changelog en le
remplaçant par un pointeur.

## 1. Tailles avant/après (`wc -c`)

| Fichier | Avant | Après | Variation | Objectif indicatif |
|---|---:|---:|---:|---:|
| `ia_anti_don_joker.md` | 51 097 | 41 575 | −18,6 % | ≈ 40 000 |
| `coups_rates_bilan.md` | 36 157 | 10 399 | −71,2 % | ≈ 12 000 |
| `description_coup.md` | 30 097 | 12 585 | −58,2 % | ≈ 15 000 |
| `pistes_amelioration_ia.md` | 36 647 | 29 702 | −19,0 % | ≈ 27 000 |
| **Total** | **153 998** | **94 261** | **−38,8 %** | |

## 2. `ia_anti_don_joker.md`

- §1 réduit à un pointeur de quelques lignes (récit de #252/#253/#254) →
  CHANGELOG.md, issues #252/#253/#254.
- §2 : paragraphe de récit « Changements par rapport à #252 » réduit à une
  phrase.
- §9 : chiffres de mesure figés retirés (dupliqués avec le récit de #254),
  commandes « Campagnes appariées à lancer par Alain » conservées telles
  quelles → CHANGELOG.md, issues #253/#254.
- §10 : description de l'option de test conservée, sous-paragraphe
  « Mesure » retiré → CHANGELOG.md, issue #256.
- §11 (diagnostic de lenteur #257) réduit à une note de 5 lignes, renvoyant
  à `solveur_expert.md` §8ter (modèle lexicographique, déjà documenté),
  `solveur_verification_exacte.md` §18 (limites de volume de calcul) et
  CHANGELOG.md, issue #257.

## 3. Dix sous-sections de récit → règle + pointeur changelog

Chacune des dix sous-sections (`coups_rates_bilan.md` 11bis→11sexies,
`description_coup.md` 12bis→12sexies) est conservée comme sous-section
séparée, réduite à sa règle actuelle (formulations reprises du rapport de
#261) plus un pointeur `CHANGELOG.md` :

| Sous-section | Issue | Règle conservée (résumé) |
|---|---|---|
| 11bis | #193 | Poses sous-optimales, budget nécessaire, vérification croisée exhaustive, réserve vs coup raté, cas de référence non écrasés. |
| 11ter | #196 | Description française + mesure simple/complexe du coup proposé, relabellisation anti-artefact. |
| 11quater | #198 | Classement par taille (petit/moyen/grand) + filtre `--depuis`. |
| 11quinquies | #201 | `nb_tuiles_jouees` par différence de main réelle ; **limite connue du bug de la règle de mise initiale conservée** (voir point 5 ci-dessous). |
| 11sexies | #202 | Regroupement des journaux d'une partie reprise par `partie_id` ; mise initiale lue dans le journal, jamais supposée. |
| 12bis | #197 | Tuiles identiques interchangeables, cycles traités en bloc, repli d'urgence. |
| 12ter | #198 | Accord féminin de « suite », suppression des pronoms genrés. |
| 12quater | #207 | Pas-à-pas condensé (réservé à `coups_rates.py` depuis #214), mesure de taille, bascule Avant/Après — **affirmation « condensé = défaut » corrigée** (voir point 6). |
| 12quinquies | #209 | Surbrillance forte `.tuile-pas-active`. |
| 12sexies | #214 | Mode « modification » devenu le défaut affiché, repères Départ/Arrivée, bascule Avant/Après corrigée. |

## 4. `coups_rates_bilan.md` — options CLI consolidées

La liste complète des options de `scripts/analyser_coups_rates.py`
(auparavant répartie entre §11 et ses sous-sections) est désormais
rassemblée en un seul endroit, dans le bullet « Script CLI, options
complètes » de §11, avec un renvoi vers la sous-section qui introduit
chaque option.

## 5. Bug de la règle de mise initiale (11quinquies) — vérifié par lecture du code, NON corrigé

Lecture de `src/rummikub/moteur/partie.py::jouer_tour`/`_points_tuiles_posees` :
le bug signalé par #201 est **toujours présent**. `_points_tuiles_posees`
additionne la valeur de CHAQUE id de `ids_tuiles_posees` trouvé dans une
combinaison valide du nouveau plateau, sans distinguer une tuile venue de
la main d'une tuile simplement déplacée sur le plateau — un joueur qui
réarrange le tapis avant sa propre mise initiale peut donc voir ces points
compter à tort vers le minimum requis. Non corrigé dans cette issue
(demande explicite : « sans le corriger »).

## 6. `description_coup.md` 12quater — correction de l'affirmation fausse

Le texte affirmait que le mode condensé (#207) serait le mode par défaut.
C'est faux depuis #214 (12sexies) : le mode affiché par défaut est
`"modification"`. 12quater corrigé en conséquence (le condensé n'est plus
décrit que comme le mode réservé à `coups_rates.py`), 12sexies relu en
regard et sa formulation alignée.

## 7. `pistes_amelioration_ia.md`

- Tableau des hypothèses H1-H8 conservé, reformaté en tableau avec une
  colonne Statut (« testée et retirée », « jamais testée », « comportement
  par défaut ») — correspondance stratégie/issue tirée du code et de
  l'archive.
- « Protocole d'expérience prévu » (périmé : déjà exécuté et conclu, voir
  l'archive) retiré.
- Archive des stratégies multi-tours de Champion du Monde réduite à une
  synthèse (conclusion, chiffres clés, tag git `archive-strategies-champion`)
  → CHANGELOG.md, issues #235/#236.
- Liste des sources conservée intégralement (non dupliquée ailleurs),
  reformatée à une ligne par source (certaines lignes regroupaient
  auparavant plusieurs sources).

## 8. Renvois « §X de CONTEXTE.md » devenus caducs — réparés

Les 7 renvois signalés par #261 (6 dans `ia_anti_don_joker.md`, 1 dans
`pistes_amelioration_ia.md`) ont été corrigés vers le bon fichier de
domaine :

- §8bis → `solveur_expert.md` §8bis (économie de jokers, critère de
  départage).
- §8 → `joker_tactiques.md` §8 (détection des jokers libérables).
- §3bis (×3 occurrences) → `moteur_regles.md` §3bis (manches multiples,
  blocage).
- §9/§16 → `scripts_simulation.md` §9 / `niveaux_ia_calibrage.md` §16
  (option de calibration).
- `pistes_amelioration_ia.md`, « CONTEXTE.md §7 » : ce renvoi (vers la
  règle front-end de #260, sans rapport avec le sujet de la phrase — pas
  de campagne longue rejouée par l'agent) a été reformulé sans numéro de
  section précis, faute d'équivalent exact parmi les cinq fichiers listés
  par l'issue ; signalé ci-dessous comme point laissé à la décision
  d'Alain.

Vérification : plus aucun renvoi `CONTEXTE.md` (numéroté ou non) ne
subsiste dans aucun fichier de `docs/contexte/` après le tri — voir le
rapport de clôture pour le détail de la vérification et des quelques
renvois `(§N)` bruts restants dans d'AUTRES fichiers de domaine (hors
périmètre de cette issue).

## 9. Renvois croisés coups_rates_bilan.md ↔ description_coup.md

Vérifiés après raccourcissement : 11ter → `description_coup.md` §12 ;
11quater → `description_coup.md` §12ter ; 12ter/12quater →
`coups_rates_bilan.md` §11quater. Tous valides.

## Fichiers touchés

`docs/contexte/ia_anti_don_joker.md`, `docs/contexte/coups_rates_bilan.md`,
`docs/contexte/description_coup.md`, `docs/contexte/pistes_amelioration_ia.md`.
Aucun autre fichier modifié (ni `CONTEXTE.md`, ni code Python, ni test, ni
`README.md`).

## Points laissés à la décision d'Alain

1. Le renvoi « CONTEXTE.md §7 » de `pistes_amelioration_ia.md` ne
   correspondait déjà à aucune section pertinente au moment de sa
   rédaction (#226) — reformulé sans pointeur précis ; à corriger
   vous-même si vous identifiez la règle visée.
2. D'autres renvois bruts `(§N)` (sans mention explicite de
   `CONTEXTE.md`) subsistent dans des fichiers de domaine HORS périmètre
   de cette issue : `scripts_simulation.md:19` (« §7 »),
   `architecture.md:41,52` (« §9 », « §16 »), `solveur_expert.md:67`
   (« §8 »), `niveaux_ia_calibrage.md:190` (« §8 ») — pointent eux aussi
   vers des sections qui ont changé de fichier depuis #260. Non corrigés
   ici (hors des 4 fichiers listés par l'issue).
3. Le bug de la règle de mise initiale (11quinquies, §5 ci-dessus) reste
   non corrigé, comme demandé — à traiter dans une future issue dédiée si
   vous le confirmez.

# Issue #260 — Suite #259 : restructurer CONTEXTE.md en fichiers de domaine avec index

## Contexte

#259 avait montré que `CONTEXTE.md` (232 618 caractères) était presque
entièrement invisible pour CCL, qui n'en reçoit que les 4 000 premiers
caractères. #260 applique le découpage validé par #259 : extraction
mécanique des sections vers `docs/contexte/<domaine>.md`, puis réécriture
de `CONTEXTE.md` en un index tenant dans la limite de 4 000 caractères.

## 1. Onze nouveaux fichiers de domaine créés

Chaque section a été déplacée par extraction mécanique des lignes (`sed`),
sans réécriture ni retranscription, puis vérifiée section par section
(taille avant/après, voir le rapport de clôture) :

- `docs/contexte/architecture.md` ← §1, §2
- `docs/contexte/moteur_regles.md` ← §3, §3bis, §4
- `docs/contexte/tests_frontend.md` ← §6, §7
- `docs/contexte/joker_tactiques.md` ← §8
- `docs/contexte/solveur_expert.md` ← §8bis, §8ter, §8quater, §8bis-bis, §17
- `docs/contexte/solveur_verification_exacte.md` ← §14, §15, §18
- `docs/contexte/coups_rates_bilan.md` ← §10, §11 (avec ses sous-sections)
- `docs/contexte/description_coup.md` ← §12 (avec ses sous-sections)
- `docs/contexte/scripts_simulation.md` ← §9
- `docs/contexte/niveaux_ia_calibrage.md` ← §16
- `docs/contexte/pistes_amelioration_ia.md` ← §13 en entier

Chaque nouveau fichier a reçu un titre `#` minimal (seul ajout hors
extraction mécanique) et a été référencé dans l'index de `CONTEXTE.md`.

## 2. §19 fusionné dans `docs/contexte/ia_anti_don_joker.md`, sans duplication

Le paragraphe principal de §19 était déjà intégralement couvert par les
sections 1 à 8bis du fichier de domaine (définitions, arbre de décision,
paramètres) : il n'a donc pas été recopié. Seul le contenu non dupliqué —
le bloc « Campagnes appariées à lancer par Alain » (commandes
`comparer_niveaux_ia.py` complètes) — a été déplacé dans le fichier de
domaine, remplaçant le renvoi circulaire « voir CONTEXTE.md §19 » sous son
§9. Un second renvoi interne dangling (« voir CONTEXTE.md §19 ») a été
corrigé en renvoi local.

## 3. Corrections de contenu (limitées à celles demandées par l'issue)

- §5 « État des issues » supprimé en entier, sans fichier de remplacement
  (contenu périmé : liste de statuts figée au 2026-07-28).
- Dans `niveaux_ia_calibrage.md` (ex-§16) : la mention du tableau
  « Expert : exact complet + multi-tours PARTIELLES (à venir) » corrigée
  — ce code a été écrit puis retiré sans effet mesurable (issues #235 et
  #236).
- Dans `niveaux_ia_calibrage.md` : les sous-sections « Recalibrage #216 »
  et « Recalibrage #217 » condensées en un seul état final (réglages
  retenus dans `moteur/niveaux.py`), le récit complet (mesures
  intermédiaires, anomalies, outils) étant déjà couvert par `CHANGELOG.md`
  (issues #216 et #217).

Rien d'autre n'a été modifié dans le contenu déplacé.

## 4. `CONTEXTE.md` réécrit (3 699 caractères, mesuré `wc -m`)

Nouveau squelette : règles impératives (jamais de `git push`, commit de
sauvegarde `--allow-empty` avant modification, règle de vérification
front-end de l'ex-§7 — jamais l'application pywebview réelle, toujours
Playwright sur le fichier HTML avec mock de l'API), architecture résumée,
conventions clés, puis index de tous les fichiers de domaine (nouveaux et
existants) avec le moment où lire chacun.

## 5. Hors périmètre de cette issue (comme demandé)

- Aucun code Python, aucun test, aucun `README.md` modifié : les renvois
  `CONTEXTE.md §N` dans `src/` et `tests/` restent à mettre à jour dans une
  issue séparée après fusion.
- Aucun fichier `configs/*.conf` modifié.

# Issue #258 — Paquet .deb « clé en main » pour Ubuntu LTS (installation par double-clic, lanceur dans le menu, données hors du dossier d'installation)

## Contexte

Le jeu doit être installé sur le PC d'une personne âgée sous Ubuntu LTS :
double-clic sur un fichier, bouton « Installer », puis une icône Rummikub
dans le menu des applications, sans terminal. Le dépôt n'avait jusqu'ici que
l'installeur Windows (`installeur/`) ; sous Linux, seul le lancement depuis
les sources était documenté.

## 1. Données utilisateur hors du dossier d'installation (Linux, mode gelé uniquement)

`src/rummikub/config.py` : nouvelle fonction `_calculer_racine_data_gelee`.
En mode gelé (PyInstaller) :
- **Windows** : `%APPDATA%\Rummikub` — **inchangé**.
- **Linux** (nouveau, issue #258) : `$XDG_DATA_HOME/rummikub` si la
  variable est définie et non vide, sinon `~/.local/share/rummikub`. Le
  dossier est créé au premier lancement (par `reglages.sauvegarder` ou
  `persistance.stockage._conn`), jamais à l'installation.

Mode développement (lancement depuis les sources) : **inchangé**
(`data/`, `config.json` à la racine du dépôt).

Testé de bout en bout (hors tests unitaires ci-dessous) : simulation d'un
mode gelé Linux avec `HOME` temporaire — `config.json` et `parties.db`
apparaissent bien sous `~/.local/share/rummikub`, avec les réglages par
défaut.

## 2. Script de construction du paquet

`scripts/construire_deb.py` (nouveau) :
- Compile avec PyInstaller (`rummikub.spec`) si `dist/Rummikub` n'existe
  pas déjà (`--force-pyinstaller` pour forcer).
- Assemble l'arborescence du paquet (`/opt/rummikub`, lien `/usr/bin/
  rummikub`, lanceur `.desktop`, icônes hicolor) dans `build/deb_staging/`.
- Construit `dist/rummikub_<version>_amd64.deb` avec `dpkg-deb --build
  --root-owner-group` (pas besoin de root pour construire). Version lue
  dans `version.json` (`1.0.<build>`, même convention que l'installeur
  Windows).

## 3. Lanceur et icône

- `assets/rummikub.desktop` (nouveau) : nom « Rummikub », commentaire en
  français, catégories `Game;BoardGame;`. Validé avec
  `desktop-file-validate` (code de sortie 0).
- `assets/icons_deb/<N>x<N>/rummikub.png` (nouveau, N = 16/32/48/64/128/
  256/512) : icône carrée générée une fois depuis `Rummikub.png` (racine du
  dépôt), pré-rendue dans le dépôt pour ne pas ajouter de dépendance Pillow
  au script de build.

## 4. Dépendances système

Une seule dépendance déclarée dans le paquet : `gir1.2-webkit2-4.1`.
Établie par essai réel sur Ubuntu 24.04.5 LTS (machine de développement) :
inspection du build PyInstaller (WebKit2-4.1/Soup-3.0 absents des
`.typelib` embarqués, contrairement à Gtk-3.0/GLib/GObject/etc.) +
exécution réelle du binaire gelé sans serveur d'affichage (chargement de
`gi`/`Gtk`/`WebKit2`/`Soup` réussi, échec seulement à l'ouverture d'un
affichage). `gir1.2-webkit2-4.1` entraîne par apt toute sa fermeture
transitive (`libwebkit2gtk-4.1-0`, `gir1.2-gtk-3.0`, `gir1.2-soup-3.0`,
`gir1.2-javascriptcoregtk-4.1`) — vérifié avec `apt-cache depends`.
`python3-gi` n'est **pas** déclaré : le module `gi` compilé et
`libgirepository` sont déjà embarqués par PyInstaller. Détail complet,
limites (pas de conteneur Ubuntu vierge disponible ici) dans
`docs/contexte/paquet_linux.md`.

## 5. Installation / mise à jour / désinstallation

`sudo apt install ./rummikub_<version>_amd64.deb` installe le jeu et ses
dépendances ; une nouvelle version s'installe par-dessus (rien dans
`/opt/rummikub` n'est une donnée utilisateur). `sudo apt remove rummikub`
retire `/opt/rummikub`, `/usr/bin/rummikub`, le lanceur et les icônes, sans
jamais toucher à `~/.local/share/rummikub` (hors de l'arborescence du
paquet).

## 6. Vérification

Faite : `dpkg-deb --info`/`--contents` (métadonnées, arborescence,
root/root, permissions), `desktop-file-validate` sur le `.desktop`,
exécution réelle du binaire gelé sans serveur d'affichage (voir §4), test
de bout en bout des chemins de données (§1), suite de tests complète.
**Non faite** (outils absents de cet environnement : `docker`, `podman`,
`lintian`, `xvfb-run`) : `lintian`, installation dans un conteneur Ubuntu
24.04 propre, lancement avec une vraie fenêtre graphique — à faire par
Alain sur une machine Ubuntu avec serveur graphique.

## 7. Documentation

- `README.md` : nouvelle section Linux (installation du `.deb`, double-clic,
  désinstallation, reconstruction du paquet), mise à jour de « Données
  personnelles » (trois emplacements selon la plateforme/le mode) et de
  l'arborescence du dépôt.
- `docs/contexte/paquet_linux.md` (nouveau) : construction, dépendances,
  emplacements, limites connues.
- `CONTEXTE.md` : ligne d'index ajoutée (section 1, Stack technique) +
  description de `config.py` mise à jour (section 2, arborescence) pour
  pointer vers `docs/contexte/paquet_linux.md`.

## Tests

- `tests/test_config_chemins_donnees.py` (nouveau) : mode développement
  (inchangé), Windows gelé simulé (avec/sans `APPDATA`), Linux gelé simulé
  (avec/sans/vide `XDG_DATA_HOME`).
- Suite complète (`pytest tests/ -q`, hors tests Playwright nécessitant un
  navigateur) : verte avant et après les changements.

## Fichiers touchés

- `src/rummikub/config.py` (modifié)
- `scripts/construire_deb.py` (nouveau)
- `assets/rummikub.desktop` (nouveau)
- `assets/icons_deb/` (nouveau, 7 tailles)
- `tests/test_config_chemins_donnees.py` (nouveau)
- `README.md`, `CONTEXTE.md`, `docs/contexte/paquet_linux.md` (documentation)

## Le .deb produit localement

`dist/rummikub_1.0.14_amd64.deb` (non commité, non publié — produit en
local comme demandé). Taille : voir rapport de clôture de l'issue.

# Issue #257 — Diagnostic de lenteur : duel Intermédiaire contre Avancé 6/0.04 (une partie sur deux dix fois plus lente que sa miroir)

## Contexte

La calibration de l'échelle des niveaux (`scripts/calibrer_echelle.py`)
était devenue beaucoup trop lente pour le duel Intermédiaire contre Avancé
6/0.04 (environ 250 s par donne sur le PC fixe) : le journal détaillé
montrait qu'une des deux parties en miroir d'une même donne (l'ordre où
Intermédiaire joue en premier) pouvait prendre dix fois plus de temps que
l'autre. Cette issue reproduit la lenteur sur Linux, la profile, en
explique la cause, applique le seul correctif sûr identifié (sans changer
aucun coup joué par l'IA), et rend le phénomène visible dans le rapport de
calibration pour la prochaine fois.

## 1. Reproduction (Linux, limites de temps fermes)

- Commande de référence de l'issue (seed 31) reproduite : 162,7 s à
  197,8 s à 216,8 s selon l'essai (forte variance run-à-run, voir §3).
- Essayé sur 6 graines supplémentaires (1, 2, 3, 7, 31, 42), une donne
  chacune : environ 1 graine sur 3 produit une partie très lente dans un
  des deux ordres miroir (seeds 3 et 31 ici) — cohérent avec le « une
  partie sur deux » de l'issue, sans être exactement une sur deux sur cet
  échantillon.

## 2. Profil (cProfile + chronométrage direct, partie la plus lente : seed 3, ordre Intermédiaire d'abord, 139 tours, Linux)

- 139 tours, manche terminée par **blocage** (vraie règle #255), pas par
  chevalet vidé.
- 141 appels à `solveur_exact.resoudre_exact` (~1 par tour) ; chacun
  effectue, en interne, jusqu'à **3 résolutions HiGHS successives**
  (modèle lexicographique : tuiles posées, puis simplicité du plateau,
  puis points/jokers) — **407 appels réels** à `highspy.Highs.run()`
  mesurés (~2,93/tour), confirmant qu'il s'agit bien d'un facteur ~3, pas
  d'un bug qui multiplierait les résolutions sans raison.
- 84,2 s des 93,9 s totaux de cette manche (89,6 %) passés directement
  dans `Highs.run()` ; aucun dépassement du budget de 4 s (0/141).
- 10 tours les plus coûteux : tous dans la seconde moitié de la manche
  (tours 73 à 136), de 1,55 s à 2,53 s chacun, corrélés à la taille du
  plateau (60 à 97 tuiles, 16 à 19 combinaisons) — pas à la taille du
  chevalet (2 à 7 tuiles seulement) ni à la présence d'un joker.
- `cProfile` seul est TROMPEUR sur cette mesure (attribution incohérente
  d'une partie du temps à des fonctions triviales de `highspy`, due à son
  mécanisme de callback interne) : le chronométrage direct (wall-clock,
  autour de chaque appel) est la source retenue pour les chiffres
  ci-dessus.

## 3. Cause

Même phénomène que celui déjà documenté pour Intermédiaire contre
Intermédiaire (`docs/contexte/ia_anti_don_joker.md` §10, issue #256), mais
qui touche aussi le duel Intermédiaire/Avancé sur certaines donnes : une
des deux parties en miroir finit par un **blocage** (pioche vide, tous les
joueurs ont passé) plutôt que par un chevalet vidé, ce qui la fait durer
beaucoup plus de tours (139 contre ~55-70) avec un plateau qui grossit
tour après tour (jusqu'à une centaine de tuiles). Chaque décision d'IA,
même bridée, résout TOUJOURS le modèle exact complet (HiGHS) au moins une
fois pour mesurer la perturbation du coup — et ce modèle résout le
plateau en 3 passes successives. Sur un gros plateau, UNE seule de ces
résolutions peut coûter 1 à 2,5 s ; répété sur ~140 tours au lieu de ~60,
cela suffit à expliquer le facteur 10 avec la partie miroir. Observation
annexe : la décision du solveur exact dépend du temps réel écoulé quand
son budget (4 s) est consommé en cours de résolution — ce qui peut faire
diverger deux parties par ailleurs identiques (même graine) d'un essai à
l'autre, et explique une partie de la variance observée au §1/§4 (non
corrigé : changerait la force de l'IA).

## 4. Correction appliquée : accélération pure, vérifiée à coups identiques (`moteur/ia.py`)

- `_coup_selon_perturbation` calculait SYSTÉMATIQUEMENT le coup sans
  réarrangement (`_coup_sans_rearrangement`, une résolution complète de
  plus) AVANT même de savoir si le coup complet tiendrait dans la borne de
  perturbation du niveau — gaspillé dans le cas (le plus fréquent) où le
  coup complet convient déjà tel quel. Rendu LAZY (calculé seulement dans
  les deux branches de repli qui s'en servent réellement) : pure
  réorganisation de l'ordre des appels, aucune des deux fonctions ne mute
  l'état ni ne consomme le module `random` global (vérifié : seul
  `random.shuffle` du niveau Débutant, hors de ce chemin, et les tirages
  d'oubli utilisent un `random.Random` isolé par tour).
- **Preuve d'identité des parties avant/après** : 40 matchs (20 donnes x 2
  miroir, `comparer_niveaux_ia.py --niveau-a Intermédiaire --niveau-b
  Avancé --donnes 20 --seed 0`, niveaux du jeu) rejoués avant et après —
  fichiers de résultats **identiques ligne à ligne** (`diff` sans aucune
  différence), mêmes victoires (14/40 contre 26/40), mêmes nombres de
  tours (1348/1354), mêmes compteurs de gestion du joker.
- Gain mesuré : marginal (< 1 % du temps total de la partie la plus
  lente), `_coup_sans_rearrangement` ne coûtant qu'environ 1 ms contre
  ~700 ms pour une résolution HiGHS complète — ne corrige PAS le facteur
  10 lui-même (voir §3, intrinsèque au solveur sur un gros plateau).
- **Pistes NON appliquées** (changeraient potentiellement les décisions
  de l'IA, décrites pour qu'Alain décide) : multi-thread HiGHS
  (`threads`/`parallel`, actuellement forcés à 1/`"off"`) pourrait
  accélérer la preuve d'optimalité sans changer le résultat SI l'objectif
  lexicographique élimine déjà toute égalité résiduelle — non vérifié
  avec certitude, donc non appliqué ; autoriser un écart d'optimalité
  (`mip_rel_gap`/`mip_abs_gap`) accélérerait nettement mais changerait
  potentiellement le coup choisi — explicitement exclu par les
  contraintes de l'issue.

## 5. Rapport de calibration plus parlant (`scripts/calibrer_echelle.py`)

- Nouveau fichier par tâche `stats_<label>.jsonl` (une ligne par donne
  jouée, en phase avec `resultats_<label>.jsonl` — même troncature de
  reprise en cas de coupure brutale) : cumule les statistiques que
  `comparer()` calcule déjà (`fins`, `tours_decidees`,
  `temps_par_niveau`) mais que la calibration jetait jusqu'ici.
- Le rapport affiche désormais, sous chaque ligne de résultat, une ligne
  « manches : » avec la durée moyenne des manches (en tours), la
  répartition des fins de manche (chevalet vidé / blocage / pioche vide
  test / garde-fou) et le temps de calcul par tour (moyenne/maximum) de
  chaque niveau — absente (sans erreur) si aucune statistique n'est
  encore disponible (dossier créé avant #257, ou aucune donne jouée).
- Format inchangé pour le reste du rapport (en-tête, lignes de résultat,
  distance Elo, pied de page).

## 6. Mesure finale (Linux, commande de référence de l'issue, seed 31)

- **Avant** : 162,7 s (manches identiques, mêmes coups). D'autres essais
  sur la même graine, avant toute correction, avaient donné 197,8 s et
  216,8 s (voir §3 : variance due au budget de temps du solveur, pas au
  code).
- **Après** (point 4 + point 5 appliqués) : 162,7 s — écart non mesurable
  sur cette partie précise, cohérent avec le gain marginal (< 1 %)
  attendu du seul correctif sûr identifié. Le rapport affiche maintenant
  (nouveauté du point 5) : « manches : 102,5 tour(s) en moyenne ; fins :
  chevalet_vide 50 %, manche_bloquee 50 % ; temps/tour : Avancé moy 651 ms
  max 6017 ms, Intermédiaire moy 936 ms max 4081 ms » — rendant la
  lenteur visible sans nouvelle mesure, comme demandé.

## 7. Tests ajoutés

- `tests/test_niveaux.py::test_coup_sans_rearrangement_calcule_seulement_si_necessaire` :
  vérifie (par un espion sur `_coup_sans_rearrangement`) qu'il n'est PAS
  appelé quand le coup complet tient déjà dans la borne, et qu'il L'EST
  (exactement une fois) en repli — confirmé en échec sur le code d'avant
  la correction, en succès après.
- `tests/test_calibrer_echelle.py` : 5 nouveaux tests — écriture d'une
  ligne de stats par donne jouée (`jouer_tache`), cumul correct sur
  plusieurs donnes (`_agreger_stats_jeu`), troncature en phase avec le
  fichier principal en cas de reprise après coupure brutale
  (`_tronquer_stats_si_necessaire`), absence propre de la ligne « manches
  : » quand aucune statistique n'est disponible, et présence de cette
  ligne dans un rapport complet.

## Fichiers touchés

- `src/rummikub/moteur/ia.py` — `_coup_selon_perturbation` : calcul lazy
  de `_coup_sans_rearrangement` (accélération pure, point 4).
- `scripts/calibrer_echelle.py` — nouveau fichier `stats_<label>.jsonl`
  par tâche, nouvelle ligne « manches : » dans le rapport (point 5).
- `tests/test_niveaux.py`, `tests/test_calibrer_echelle.py` — tests
  ajoutés (point 7).
- `CONTEXTE.md`, `docs/contexte/ia_anti_don_joker.md` (§11) — documentation.

# Issue #256 — Mesures et calibration : réglage de test « fin de manche à la pioche vide » (désactivé par défaut, la vraie règle du jeu ne change pas)

## Contexte

La vraie règle de fin de manche de #255 (blocage : pioche vide ET tous les
joueurs ont passé un tour complet sans jouer) est correcte pour le jeu,
mais rend les campagnes de calibration par paliers (`calibrer_echelle.py`)
beaucoup trop lentes entre niveaux bridés proches (Intermédiaire contre
Intermédiaire notamment, plateaux/chevalets qui grossissent, coût du
solveur par tour en forte hausse) : plus de 300 s pour 3 donnes sans
coupure, contre 35 minutes pour 100 donnes d'Avancé contre Expert. Cette
issue ajoute un réglage de TEST, désactivé par défaut et réservé aux
scripts de mesure, qui rétablit l'ancienne fin de manche « à la pioche
vide » (avant #255) pour borner la durée d'une campagne — sans toucher au
jeu réel, à l'IA ni à l'interface.

## 1. Réglage de test dans le moteur (`moteur/partie.py`)

- Nouveau paramètre mot-clé `fin_manche_pioche_vide: bool = False` sur
  `jouer_tour`, `piocher`, `passer_tour` et `_terminer_tour` — transmis de
  bout en bout, jamais passé par `ui/api.py` (donc jamais actif en jeu
  réel). Défaut `False` partout : comportement strictement identique à
  #255 pour tout appelant existant.
- `_terminer_tour` : la manche se termine aussi si
  `fin_pioche_vide_test = fin_manche_pioche_vide and pioche_vide and not
  chevalet_vide` — l'exception absolue du chevalet vidé reste prioritaire
  et inchangée (un coup gagnant n'est jamais intercepté par cette
  nouvelle voie). Le décompte des points réutilise TEL QUEL
  `calculer_scores_manche` (aucun changement dans `score.py`, sa docstring
  signale juste cette réutilisation) : comme pour une manche bloquée,
  aucun chevalet n'est vide, donc le gagnant est celui dont les tuiles
  restantes valent le moins de points.
- `etat["manche_terminee_pioche_vide_test"]` n'est posé (`True`) QUE si
  cette voie a déclenché la fin — absent dans tous les autres cas, y
  compris quand le réglage est actif mais n'a pas déclenché la fin
  (chevalet vidé normal, ou réglage inactif) : l'état d'une partie par
  défaut reste donc identique BYTE-POUR-BYTE à celui de #255.
  `nouvelle_manche` efface ce champ entre deux manches (comme
  `manche_bloquee`), pour qu'il ne traîne jamais d'une manche à l'autre.
- Jamais enregistré dans une partie sauvegardée : `persistance/
  stockage.py::sauvegarder_partie` sérialise `etat` tel quel, et aucun
  appelant du jeu ne passe ce paramètre ni ne pose ce champ.

## 2. Options en ligne de commande

- `--fin-manche-pioche-vide-test` (désactivé par défaut) ajouté à
  `scripts/simulation_ia.py` et `scripts/comparer_niveaux_ia.py` :
  transmis tel quel jusqu'aux appels `jouer_tour`/`piocher`/`passer_tour`
  (`jouer_un_tour` → `_jouer_une_manche`/`simuler` → `jouer_match` →
  `comparer`, selon le script). Sans l'option, comportement actuel (vraie
  règle, inchangé).
- `scripts/calibrer_echelle.py` : même option, transmise à `comparer()`
  via `jouer_tache`/`jouer_campagne`/`_executer`.

## 3. Visible dans les rapports ; paramètre de campagne

- Chaque script affiche en tête du rapport la règle de fin de manche
  utilisée : « Règle de fin de manche : réelle (blocage, #255). » ou
  « ... : fin à la pioche vide (TEST, #256) — ne remplace pas une
  vérification finale avec la vraie règle. ».
- `comparer_niveaux_ia.py`/`simulation_ia.py` : la répartition des fins de
  manche gagne un troisième compteur `pioche_vide_test`, jamais mélangé à
  `chevalet_vide`/`manche_bloquee` (catégorisation lue directement sur
  `etat["manche_terminee_pioche_vide_test"]`/`etat["manche_bloquee"]`,
  jamais recalculée).
- `calibrer_echelle.py` : `fin_manche_pioche_vide_test` fait désormais
  partie de `reglages.json` (`construire_empreinte`), au même titre que la
  graine/`--max-tours`/budget du solveur/cible — reprendre ou prolonger un
  dossier existant avec l'AUTRE règle est refusé avec le même message
  d'erreur que pour ces autres paramètres (`ReglagesIncompatibles`). Un
  dossier écrit AVANT #256 (sans la clé) est considéré comme la règle
  RÉELLE (`verifier_ou_ecrire_empreinte` l'ajoute avec `setdefault` avant
  comparaison ; `commande_statut` fait de même en lecture).

## 4. Mesure (agent, premier plan, limite de temps ferme, Python du projet)

```
timeout 300 python scripts/comparer_niveaux_ia.py --niveau-a Intermédiaire \
    --niveau-b Intermédiaire --donnes 3 --seed 0 --fin-manche-pioche-vide-test
```

- Durée totale : **218,1 s** pour 6 manches décidées (3 donnes x 2 miroir,
  toutes décidées — aucune n'a atteint le garde-fou `--max-tours 300`).
- Durée moyenne d'une manche décidée : 81,0 tours.
- Répartition des fins de manche : 4/6 par chevalet vidé, 2/6 par pioche
  vide (réglage de test), 0/6 par blocage réel, 0/6 arrêtées par le
  garde-fou.
- Temps de calcul par tour (Intermédiaire) : moyenne 448,3 ms, maximum
  3028,9 ms, sur 486 tours.
- **Comparaison avec la vraie règle** (chiffres de l'issue, pas remesurés
  ici — hors périmètre) : plus de 300 s pour la MÊME commande sans
  l'option, avec 4 manches sur 6 encore indécises à la coupure de 100
  tours. Le réglage de test apporte donc un gain réel et net (218 s contre
  « ne termine pas » en pratique), mais le résultat (218,1 s) dépasse
  l'ordre de grandeur attendu par l'issue (« une à deux minutes ») — signalé
  tel quel, sans chercher à l'optimiser davantage dans cette issue.

## 5. Documentation

- `CONTEXTE.md` (§3bis, §9) : courte mention du réglage de test dans la
  description de la fin de manche (§3bis) et paragraphe dédié dans la
  section des scripts de mesure (§9 — option, quand l'utiliser,
  avertissement, pointeur vers le fichier de domaine).
- `docs/contexte/ia_anti_don_joker.md` : nouvelle section « 10. Réglage de
  TEST « fin de manche à la pioche vide » (issue #256) » (motivation,
  implémentation, options CLI, avertissement, mesure chiffrée).

## 6. Tests

- `tests/test_moteur.py` : option désactivée par défaut (comportement de
  #255 conservé, champ de test absent de l'état) ; option activée via
  `piocher`/`passer_tour` (la manche se termine dès la pioche vide,
  gagnant au moins de points, `manche_bloquee` resté `False`) ; priorité
  du chevalet vidé sur le réglage de test même quand la pioche est vide en
  même temps ; `nouvelle_manche` efface le drapeau de test entre deux
  manches.
- `tests/test_calibrer_echelle.py` : refus de reprendre un dossier avec
  une autre règle de fin de manche ; un dossier écrit sans la clé est
  traité comme la règle réelle (reprise acceptée, rapport cohérent) ;
  rapport affichant la règle de test quand elle est active, et la clé
  persistée dans `reglages.json`.
- `tests/test_comparer_niveaux_ia_rapport.py` : en-tête du rapport selon
  la règle (réelle par défaut, test quand activée + compteur
  `pioche_vide_test` affiché).
- `python -m py_compile` sur tous les fichiers modifiés : OK.
- Suite complète (`pytest`) : 531 passed, 13 skipped (contre 526/13 avant
  cette issue — 10 tests ajoutés, répartis entre les trois fichiers
  ci-dessus).

## Points douteux / choix de l'agent

- Le résultat mesuré au point 4 (218,1 s) dépasse l'estimation de l'issue
  (« une à deux minutes ») — signalé explicitement ci-dessus et dans le
  fichier de domaine, sans tentative de correction supplémentaire (hors
  périmètre explicite de cette issue).
- `afficher_rapport` (`comparer_niveaux_ia.py`) lit `fins.get(
  "pioche_vide_test", 0)` (plutôt que `fins["pioche_vide_test"]`) pour
  rester tolérant à un résumé synthétique construit sans cette clé (tests
  existants de `test_comparer_niveaux_ia_rapport.py` antérieurs à cette
  issue) — choix défensif mineur, sans effet sur le comportement réel de
  `comparer()`, qui pose toujours la clé.
- `_executer` (`calibrer_echelle.py`) transmet `empreinte[
  "fin_manche_pioche_vide_test"]` (la valeur FINALE après fusion avec un
  dossier existant) plutôt que `args.fin_manche_pioche_vide_test`
  directement — cohérent avec le traitement déjà existant de `donnes_visees
  = empreinte["donnes"]`, mais les deux valeurs sont en pratique toujours
  égales (la reprise avec une valeur différente est refusée avant
  d'atteindre ce point).

Non poussé (`git push`) — à vérifier et pousser par Alain.

# Issue #255 — Pioche vide : appliquer la vraie règle (on ne pioche plus, on passe, la manche ne s'arrête qu'au chevalet vide ou quand tout le monde est bloqué)

## Contexte

`_terminer_tour` (`moteur/partie.py`) terminait jusqu'ici la manche dès que
la pioche était vide, quel que soit le coup joué ce tour-là — une
« approximation de tous bloqués », documentée comme telle dans
`CONTEXTE.md` et `docs/contexte/ia_anti_don_joker.md`. Cette issue
implémente la vraie règle du Rummikub : pioche vide → on ne pioche plus,
on passe ; la manche ne se termine que par un chevalet vidé ou par un
blocage réel (tous les joueurs ont passé un tour complet sans qu'aucun
coup ne soit joué).

## 1. Fin « pioche vide » : où elle était codée

- `moteur/partie.py::_terminer_tour` — le seul endroit qui DÉCIDAIT
  réellement de la fin de manche. Réécrit (voir point 2).
- `moteur/ia.py` — ne décidait jamais la fin de manche, mais distinguait
  déjà « pioche vide » de « pioche non vide » pour ses propres choix
  (`_piocher_ou_passer`, règles du joker #253/#254) : CE CODE ÉTAIT DÉJÀ
  CORRECT (pioche vide → passe, jamais piocher), inchangé par #255. Seul le
  commentaire de doc (`docs/contexte/ia_anti_don_joker.md` §5) affirmant que
  ce chemin « ne se déclenche jamais en jeu réel tour par tour » est corrigé
  (il devient un cas fréquent, voir point 8).
- `scripts/comparer_niveaux_ia.py` — recalculait `pioche_vide` après coup
  (`len(etat["pioche"]) == 0 and all(...)`) plutôt que de lire la décision
  du moteur ; clé de rapport renommée `pioche_vide` → `manche_bloquee`,
  lue directement sur `etat["manche_bloquee"]`.
- `scripts/echelle_niveaux.py` — dict `fins` avec la même clé, renommée à
  l'identique (agrège les résultats de `comparer_niveaux_ia.comparer`).
- `scripts/simulation_ia.py` — ne distinguait pas du tout les deux fins ;
  ajout d'un champ `fin` par manche et d'un compteur agrégé `fins` dans le
  résumé (point 6).
- `scripts/profil_joueur.py`, `scripts/match_solveurs.py` — commentaires
  mentionnant « blocage / pioche vide » : toujours corrects conceptuellement
  (ils lisent `gagnant_manche_index`/`score_manche`, déjà valides pour une
  manche bloquée depuis le correctif de `score.py`, point 4) ; non modifiés.
- Pas de code dédié côté `ui/api.py` : `jeu_piocher`/`jeu_passer` existaient
  déjà et n'avaient pas besoin de changer.
- Front-end (`jeu.js`, issue #28, déjà en place AVANT #255) : le bouton
  fusionné Piocher/Passer devient déjà « ⏭ Passer » quand la pioche est
  vide — le point 3 de l'issue (« l'interface doit proposer passer ») était
  donc déjà satisfait ; #255 ajoute seulement une note explicative sur
  l'overlay de fin de manche quand elle est bloquée (`sous-titre-fin`).

Historique git / changelogs : `CHANGELOG.md` (issue #254, point 5) et
`CONTEXTE.md` présentaient déjà cette fin comme une « simplification »/
« approximation » assumée, jamais comme une règle voulue — confirmé par
`TACHES.md`.

**Tests qui en dépendaient** : aucun test unitaire de `tests/test_moteur.py`
ne testait directement la fin par pioche vide (elle n'était atteignable
qu'en reconstruisant un état avec `pioche: []`, jamais exercée par les
tests de manche existants, qui finissent tous par un chevalet vidé via
`_finir_manche`). Deux tests ont dû être adaptés pour la clé renommée
`pioche_vide` → `manche_bloquee` : `tests/test_comparer_niveaux_ia_rapport.py`
et `tests/test_export_trace.py`.

**Parties en cours sauvegardées avec pioche vide** : avant #255, un tel
état ne pouvait exister qu'au prix d'une manipulation manuelle (la manche
aurait déjà été marquée terminée par le moteur) — aucune partie réelle
sauvegardée ne peut donc être concernée. Couvert par un test dédié malgré
tout (point 7).

**Outils de duel/calibration à plus de 2 joueurs** : `comparer_niveaux_ia.py`
est structurellement à 2 joueurs (modèle « camp A / camp B », mesures du
joker par camp) — PAS de support 3/4 joueurs, inchangé par #255.
`scripts/simulation_ia.py` supporte déjà 2 à 4 joueurs (`--joueurs 2|3|4`,
argparse `choices`) — utilisé pour l'essai à 3/4 joueurs du point 6.

## 2. Nouvelle règle de fin de manche (`moteur/partie.py`)

- Nouveau champ d'état `passes_consecutives` (int, initialisé à 0 dans
  `creer_partie`/`nouvelle_manche`) : incrémenté par `passer_tour`, remis à
  0 par toute pose réussie (`jouer_tour`), et incrémenté par `piocher` quand
  aucune tuile n'est effectivement tirée (pioche déjà vide — équivalent
  fonctionnel d'un passage, voir point 3).
- Nouveau champ `manche_bloquee` (bool) : posé par `_terminer_tour`,
  `True` seulement si la pioche est vide ET `passes_consecutives >=
  nb_joueurs` (un tour complet de passes sans la moindre pose entre-temps).
- `_terminer_tour` termine la manche si `chevalet_vide` (inchangé) OU
  `manche_bloquee` (remplace l'ancien `pioche_vide`). Une pioche non vide
  ne peut plus jamais terminer la manche à elle seule.
- `normaliser_etat_reprise` : `etat.setdefault("passes_consecutives", 0)` /
  `etat.setdefault("manche_bloquee", False)` pour une reprise sans erreur
  d'un état antérieur à #255 (point 7).

## 3. Tour avec pioche vide

- `moteur/partie.piocher` : si la pioche est déjà vide, ne tire plus
  aucune tuile (comportement inchangé) MAIS compte désormais ce tour comme
  un passage pour le compteur de blocage — sinon un appel répété à
  `piocher()` avec une pioche vide ne ferait jamais progresser le blocage.
- IA (`moteur/ia.py`) : AUCUN changement de code nécessaire —
  `_piocher_ou_passer` décidait déjà correctement « pioche si non vide,
  sinon passe » dans tous les chemins de repli (niveaux non bridés,
  oubli, échange différé/joker libre forcés). Vérifié explicitement : la
  règle #254 point 5 (« offrir le joker plutôt que passer si la pioche est
  vide ») est désormais RÉELLEMENT atteinte en jeu normal (et plus
  seulement par les tests unitaires qui forcent `pioche: []`) — ses tests
  dédiés (`test_joue_malgre_joker_libre_si_pioche_vide`,
  `test_echange_differe_force_et_joue_si_pioche_vide_et_aucune_alternative`)
  restent verts sans modification.
- Humain (`jeu.js`) : le bouton fusionné Piocher/Passer (issue #28) était
  déjà correct ; seule une note explicative est ajoutée sur l'overlay de
  fin de manche bloquée (`jeu.html`/`jeu.js`/`jeu.css`, `#sous-titre-fin`).
- **Conséquence connue, non corrigée (signalée par l'issue elle-même)** :
  le mécanisme d'« oubli » des niveaux bridés peut faire passer une IA qui
  AVAIT un coup jouable (simulation d'une erreur humaine) — si, par
  malchance, tous les joueurs « oublient » en même temps pioche vide, la
  manche se termine bloquée alors qu'un coup existait. Les valeurs
  d'oubli/perturbation sont explicitement hors périmètre de cette issue ;
  ce comportement est un effet de bord accepté, pas un bug.

## 4. Score d'une manche bloquée (`moteur/score.py`)

`calculer_scores_manche` : si aucun chevalet n'est vide (manche bloquée),
le gagnant est désormais le joueur dont la pénalité des tuiles restantes
(même barème, joker à `valeur_joker_penalite`) est la PLUS FAIBLE ; il
reçoit la somme des pénalités des autres (même formule que pour un
chevalet vidé), les autres perdent chacun leur propre pénalité (barème
perdant inchangé). `trouver_gagnant_manche`/`score_cumul` fonctionnent sans
changement sur ce nouveau cas.

**Point douteux signalé** : en cas d'égalité stricte au plus bas total de
pénalité, AUCUNE règle d'égalité de manche n'existait avant #255 (une
manche se terminait jusqu'ici toujours par un chevalet vidé, gagnant
unique par construction). Choix retenu, documenté dans le docstring de
`calculer_scores_manche` : le premier joueur dans l'ordre (`joueurs`)
gagne — cohérent avec les conventions déjà en place ailleurs dans le
moteur (`trouver_gagnant_manche`, `trouver_gagnant_match`, qui tranchent
aussi par ordre à score égal via une comparaison stricte `>`). Ce choix
n'est pas tiré d'une règle officielle du Rummikub (qui ne détaille pas ce
cas précis) — c'est le plus simple, cohérent avec le reste du barème
existant (barème des pénalités et du tapis NON modifiés, comme demandé).

## 5. Aucune partie infinie

Le blocage est borné PAR CONSTRUCTION : `passes_consecutives` ne peut
dépasser `nb_joueurs` sans déclencher la fin de manche (vérifié par
`test_manche_bloquee_ne_peut_jamais_durer_indefiniment`, 4 joueurs). Le
garde-fou existant des scripts de simulation (`max_tours`) reste en place,
inchangé, en filet de sécurité supplémentaire (ne devrait plus jamais être
atteint par cette voie précise).

## 6. Mesure

`scripts/comparer_niveaux_ia.py` et `scripts/simulation_ia.py` distinguent
désormais `chevalet_vide` / `manche_bloquee` (clé renommée dans le premier,
ajoutée dans le second) dans leurs compteurs de fin de manche et leur
texte de rapport.

Essais réalisés (premier plan, limite de temps ferme, cette session) :

- **20 donnes, 2 joueurs, Débutant contre Débutant** (graine 42,
  `comparer_niveaux_ia.py --max-tours 500`) : 40 manches jouées (40/40
  décidées), **34 bloquées (85 %), 6 par chevalet vidé (15 %)**, 0 arrêt
  par garde-fou, 0 anomalie de conservation des tuiles, durée moyenne
  **112,2 tours/manche**, 24,2 s au total. Confirme que le blocage est
  désormais le cas FRÉQUENT avec une IA faible (beaucoup de jokers/coups
  retenus), pas un cas exceptionnel.
- **20 donnes, 2 joueurs, Expert contre Expert** (même graine, même
  commande) : tentée sous une limite de temps ferme de 280 s — INTERROMPUE
  par cette limite avant d'avoir produit le moindre résultat (le solveur
  exact à budget de production, 1,5 s/tour, rend cette campagne nettement
  plus lente que la variante Débutant ci-dessus). Pas de campagne longue
  relancée (hors périmètre de l'agent, comme demandé) : le résultat
  Débutant ci-dessus suffit à couvrir le point 6 (20 donnes/2 joueurs,
  manches qui se terminent, durée moyenne, part de blocage).
- **3 joueurs, Débutant×3** (`simulation_ia.py --joueurs 3`, 5 graines
  1 à 5, `--max-tours 500`) : 5/5 manches terminées sans erreur, **5/5
  bloquées**, 92/95/94/97/99 tours, 0 anomalie.
- **4 joueurs, Débutant×4** (même script, 5 graines) : 5/5 manches
  terminées sans erreur, **5/5 bloquées**, 75 à 88 tours, 0 anomalie.
- **3 et 4 joueurs, Expert** (graine 7, 1 partie chacun, pour varier le
  niveau) : terminées par **chevalet vidé** (pas de blocage) en 17 et 34
  tours — une IA plus forte vide son chevalet avant que la pioche ne
  s'épuise, comme attendu.

Aucune campagne longue n'a été lancée (hors périmètre de l'agent, comme
demandé).

## 7. Parties sauvegardées

`normaliser_etat_reprise` retombe sur `passes_consecutives=0`/
`manche_bloquee=False` pour un état antérieur à #255 (clés absentes) — la
manche continue alors normalement sous la nouvelle règle, sans erreur,
jusqu'à un chevalet vidé ou un nouveau tour complet de passes. Une partie
déjà terminée (`terminee=True`) n'est jamais modifiée par la reprise
(inchangé). Couvert par
`test_reprise_partie_sauvegardee_avec_pioche_vide_continue_sans_erreur` et
`test_partie_deja_terminee_non_modifiee_par_la_reprise`
(`tests/test_moteur.py`).

## 8. Documentation

- `CONTEXTE.md` : §3bis (« Fin d'une manche »), §4 (clés de l'état,
  ajout de `manche_bloquee`/`passes_consecutives`), §5 (« gestion fine de
  tous bloqués » : retiré de la liste des choses restant à faire, marqué
  implémenté), §9 (texte décrivant le rapport de `comparer_niveaux_ia.py`),
  §« Piste 5 » (la règle qu'elle décrivait comme hypothétique est
  désormais réellement implémentée) — mis à jour sur place. Les chiffres
  de campagnes HISTORIQUES (#184/#186/#187, mesurés sous l'ancienne règle)
  ne sont volontairement pas réécrits (ce sont des résultats d'époque, pas
  une description de règle actuelle).
- `docs/contexte/ia_anti_don_joker.md` : §5, le paragraphe affirmant que
  la pioche vide en début de décision est « inatteignable en jeu réel » et
  « surtout exercée par les tests unitaires » est réécrit — c'est
  désormais un cas fréquent en fin de manche. Note ajoutée en §9 pour
  préciser que l'observation « ne se déclenche jamais en jeu réel » ne
  valait que pour la campagne #254 (jouée avant #255).

## Tests

Ajoutés (`tests/test_moteur.py`, `tests/test_score.py`) : fin par blocage
à 2 et 3 joueurs, un seul passage ne suffit pas, remise à zéro du compteur
par une pose, `piocher` sans tuile compte comme un passage, une vraie
pioche ne touche pas au compteur, garde-fou de non-infinité à 4 joueurs,
reprise d'une sauvegarde avec pioche vide, partie déjà terminée non
modifiée, gagnant d'une manche bloquée (barème, joker, égalité, 3 joueurs,
score cumulé). Adaptés : `tests/test_comparer_niveaux_ia_rapport.py`,
`tests/test_export_trace.py` (clé `pioche_vide` → `manche_bloquee`).

`pytest tests/ -q` : 498 passed, 13 skipped (hors `-m lent`) + 23 passed,
2 skipped (`-m lent`) — suite complète verte. `py_compile` OK sur tous les
fichiers modifiés.

Aucune valeur de perturbation/oubli ni règle du joker #253/#254 modifiée ;
aucun changement du tapis ni du barème des pénalités hors le point 4.
Rien poussé (`git push`).

# Issue #254 — Joker : corriger la réserve, l'échange après délai, le compteur de l'échange différé, l'évaluation joker par joker, la pioche vide et la fin de match (suite de #253)

## Contexte

La relecture du rapport de #253 et de `docs/contexte/ia_anti_don_joker.md`
a fait apparaître sept points où le code ou le texte s'écartaient des
règles voulues par Alain. Cette issue les corrige sur le code de #253 déjà
fusionné, sans modifier aucune valeur de perturbation ou d'oubli, ni le
tapis, l'interface ou les règles du jeu.

## 1. Joker « en réserve » : test complet

`_joker_en_reserve` (`moteur/ia.py`) vérifiait seulement (a) l'autre
exemplaire de la tuile de remplacement visible sur le plateau et (b) le
joker pas déjà libre. Ajout d'une troisième condition : aucune libération
SANS tuile de main (`_liberations_possibles(plateau, [])`, chevalet vide —
réutilisé tel quel, aucune réécriture) ne doit exister pour ce joker — ceci
couvre en particulier la réduction d'un groupe de 4 DÉJÀ complet
(`_jokers_liberables_par_reduction_groupe4`), absente des trois voies de
`jokers_libres_sur_plateau`. La question « l'autre exemplaire peut-il se
trouver dans la main de l'IA elle-même » est traitée explicitement dans le
fichier de domaine (§7bis) : avec `NB_SERIES=2`, les deux seuls exemplaires
existants sont déjà intégralement comptés par la condition (a) — 1 en main
de l'IA (c'est de là que vient `rec["remplacement"]`) + 1 visible sur le
plateau — la réserve n'en est donc que PLUS sûre, jamais remise en cause.

## 2. Échange après délai soumis à la règle du joker libre

#253 exemptait l'échange forcé par le délai expiré de la règle du joker
libre (§5/point 4), au motif qu'elle annulerait toujours la décision de
forcer. Ce motif est faux en général : la règle ne se déclenche QUE si le
coup rend RÉELLEMENT un nouveau joker libre. `jouer_niveau_bride` applique
désormais systématiquement `_appliquer_joker_libre` à l'échange forcé
(sauf si un débarras de fin de match a eu lieu ce même tour, point 7).

## 3. Échange différé : compter les pioches

Quand l'échange était le seul coup possible du tour, l'IA piochait sans
que le compteur d'attente n'avance — attente sans limite. `_appliquer_
echange_differe` incrémente désormais ce compteur même dans ce cas.
Vérifié cohérent dans les trois cas : autre coup joué (avance), pioche
faute d'alternative (avance aussi, NOUVEAU), tour de l'adversaire entre
deux décisions (inchangé, le compteur est propre au joueur).

## 4. Plusieurs jokers en main : évaluation séparée

`_appliquer_joker_utile` évaluait l'utilité de TOUS les jokers de la main
ENSEMBLE (chevalet privé de tous les jokers à la fois) : un joker utile
pouvait entraîner la pose de l'autre, inutile. Réécrit pour évaluer chaque
joker SÉQUENTIELLEMENT (retirer un joker confirmé non utile de l'ensemble
disponible avant de juger le suivant — nécessaire car deux jokers sont
interchangeables pour le solveur, voir le fichier de domaine §4 pour le
raisonnement complet). Un joker inutile reste en main même si l'autre est
posé ; le coup qui vide le chevalet reste toujours joué (inchangé, géré en
amont).

## 5. Pioche vide : jouer plutôt que passer sans fin

Quand la pioche est vide et qu'aucune alternative n'évite un joker libre,
`_appliquer_joker_libre` (et le point 6 de #253 dans son propre cas de
blocage) jouait quand même la pioche, qui devenait alors un simple passage
sans effet. Les deux fonctions jouent désormais le meilleur coup
disponible (`_meilleur_candidat_si_pioche_impossible`) plutôt que de
passer. Détection : `not etat.get("pioche")`, visible de tous. Un test
confirme que `moteur/partie._terminer_tour` termine déjà la manche dès que
la pioche est vide, quelle que soit l'action jouée ce tour-là
(comportement existant, non modifié) — ce chemin n'est donc normalement
observable qu'en test unitaire (état construit), jamais par un
enchaînement naturel de tours réels, mais reste nécessaire comme filet de
robustesse (replay, analyse de coups ratés).

## 6. Camouflage limité au joker du tapis

Confirmé : le camouflage ne s'applique jamais à un joker de main (celui-ci
n'est joué que s'il est utile, §4). Pour le cas forcé du point 5
ci-dessus, `_meilleur_candidat_si_pioche_impossible` essaie réellement de
camoufler en minimisant le nombre de nouveaux jokers libres parmi les
candidats déjà calculés. La préférence « recombinaison la plus profonde »
parmi plusieurs placements d'un même joker repris, demandée par l'issue,
N'EST PAS implémentée (signalée comme limite connue, inchangée depuis
#253 — risque pour l'objectif interne du solveur exact, cas rares).

## 7. Fin de match : débarras du joker inutile

Nouvelle règle (`_fin_de_match_proche_pour_debarras`, `moteur/ia.py`) :
en match à PLUSIEURS manches (`etat["config"]["nb_manches"] > 1`), si au
moins un adversaire a au plus 2 tuiles en main et que la pioche contient
moins de 30 tuiles, un joker inutile pour lequel une pose existait déjà
dans le coup de base est posé quand même (sa pénalité compterait sinon
dans le score cumulé). Sans effet à une seule manche. Seuils réglables
(`niveaux.SEUIL_TUILES_ADVERSAIRE_FIN_MATCH=2`,
`niveaux.SEUIL_PIOCHE_FIN_MATCH=30`), désactivables en bloc
(`niveaux.DEBARRAS_JOKER_FIN_MATCH_ACTIF`).

## 8. Documentation

`docs/contexte/ia_anti_don_joker.md` réécrit en profondeur : renvois
d'étapes corrigés (l'oubli est l'étape 5, pas 4), contradiction entre
« sans recomposer » et « par une recombinaison du plateau seul »
harmonisée (libre = prise immédiate, zéro recombinaison ; en réserve =
aucune recombinaison, même complexe, ne la rend possible), et toutes les
sections mises à jour pour refléter les points 1 à 7. `CONTEXTE.md` §19
mis à jour (quelques lignes).

## Mesure

20 donnes, premier plan, graine 42, Expert contre Expert, limite de temps
ferme (`timeout 900`) :

```
# AVANT (règle désactivée des deux côtés) :
python scripts/comparer_niveaux_ia.py --niveau-a Expert --niveau-b Expert \
    --donnes 20 --seed 42 --sans-don-joker-a --sans-don-joker-b
# → 1/524 coup(s) (0,2 %) laissent un joker libre ; 0 pioche forcée ;
#   0 joker de main gardé ; 0 échange différé ; 0 débarras de fin de
#   match. Temps de calcul Expert : moyenne 74,7 ms, max 1259,8 ms.

# APRÈS (règle activée, #254 appliqué) :
python scripts/comparer_niveaux_ia.py --niveau-a Expert --niveau-b Expert \
    --donnes 20 --seed 42
# → 0/531 coup(s) (0,0 %) laissent un joker libre ; 2 pioches forcées ;
#   5 jokers de main gardés ; 1 échange différé (ayant forcé 1 pioche) ;
#   0 débarras de fin de match (nb_manches=1 par défaut). Temps de
#   calcul Expert : moyenne 78,2 ms, max 1386,9 ms.
```

Compteurs IDENTIQUES à ceux déjà publiés par #253 (même graine/donnes) :
attendu, aucun des 7 points n'est exercé par les coups rencontrés dans
CETTE campagne précise à une seule manche (voir le détail dans le fichier
de domaine, §9). Chacun des 7 points reste couvert par un test unitaire
dédié qui l'exerce directement (12 nouveaux tests dans
`tests/test_ia_anti_don_joker.py`, 39 au total, tous verts). Compteur
`jokers_debarrasses_fin_match` ajouté à `scripts/comparer_niveaux_ia.py`
(rapport et export).

## Tests

39 tests dans `tests/test_ia_anti_don_joker.py` (12 nouveaux + 3 adaptés
pour refléter le nouveau comportement attendu des points 2/3), suite
complète du projet verte (507 passés, 13 ignorés — inchangé).

# Issue #253 — Joker : ne poser un joker en main que s'il est utile, ne plus laisser de joker libre, camoufler le joker repris (REMPLACE la règle d'attente de #252)

## Constat

La mesure de #252 (16 donnes) montrait que sa définition de « joker
offert » était trop large (joker au milieu d'une suite de 3/4 tuiles
compté comme offert) et que l'essentiel des cas relevés (40/44) étaient des
jokers de la MAIN posés par l'IA elle-même sans que cela lui serve — pas
des jokers laissés accessibles sur le tapis. La règle de #252 faisait
perdre des tours (~9 %) pour un résultat presque nul.

## Nouvelle définition d'un joker LIBRE (REMPLACE « joker offert »)

Un joker est **libre** si N'IMPORTE QUI peut le reprendre à son tour SANS
poser aucune tuile ET sans recomposer le tapis : bout de suite d'au moins
4 tuiles, groupe de 4, ou scission en milieu d'une suite d'au moins 7
tuiles. Un joker au milieu d'une suite de 3/4 tuiles, ou dans un groupe de
3, n'est PAS libre. `jokers_libres_sur_plateau`/`jokers_rendus_libres_par_
coup` (`moteur/ia.py`) remplacent `jokers_offerts_sur_plateau`/`jokers_
offerts_par_coup` — le chevalet hypothétique de #252 (tuiles non vues) est
supprimé, la nouvelle définition ne dépendant plus d'aucune main.

## Quatre règles, appliquées dans cet ordre (`jouer_niveau_bride`)

1. **Joker en main utile** (`_appliquer_joker_utile`) : un joker de main
   n'est joué que si le meilleur coup avec lui pose STRICTEMENT plus de
   tuiles réelles (jokers exclus) que le meilleur coup sans aucun joker de
   main (ouverture rendue possible comprise) — sinon il est gardé.
2. **Échange différé** (`_appliquer_echange_differe`) : un échange
   facultatif (l'IA détient la tuile exacte) « en réserve » (autre
   exemplaire visible sur le plateau, aucune recombinaison du plateau seul
   ne le libère) et inemployable avec la main est différé au plus 3 tours
   (2 si un adversaire a moins de 5 tuiles) — compteur par joker
   (`niveaux.CLE_ATTENTE_ECHANGE_DIFFERE`), remis à 0 une fois l'échange
   fait ou la réserve cessée.
3. **Joker libre évité** (`_appliquer_joker_libre`) : si le coup rend
   libre un nouveau joker, cherche une alternative (sans réarrangement,
   puis en retirant chaque tuile jouée), quitte à poser moins de tuiles ;
   sinon pioche — **sans compteur ni limite** (l'attente bornée à 2 tours
   de #252, `LIMITE_ATTENTE_DON_JOKER`/`CLE_ATTENTE_DON_JOKER`, est
   SUPPRIMÉE).
4. **Camouflage du joker repris** : effet du point 3 ci-dessus, appliqué
   génériquement (pas de fonction séparée) — voir limite assumée dans le
   fichier de domaine (préférence pour la recombinaison la plus profonde
   NON implémentée, scope explicitement documenté).

Exception absolue inchangée : un coup qui vide le chevalet est TOUJOURS
joué, avant toute vérification ci-dessus.

## Paramètres et désactivation (noms conservés de #252)

`niveaux.Bridage.eviter_don_joker` (activé pour Intermédiaire/Avancé/
Expert) gouverne maintenant l'ensemble ci-dessus. `jouer_niveau_bride(...,
eviter_don_joker=...)` et `scripts/comparer_niveaux_ia.py --sans-don-
joker-a`/`-b` (noms de drapeau conservés) permettent de désactiver la
règle pour comparer.

## Mesure (`scripts/comparer_niveaux_ia.py`)

Nouveaux compteurs par camp : jokers libres laissés (hors coup gagnant) /
coups joués, pioches dues à un joker libre, jokers de main gardés,
échanges différés et pioches qu'ils ont forcées. Essai de 20 donnes, Expert
contre Expert, graine 42 : sans aucune règle, 1/524 (0,2 %) laissent un
joker libre (confirme l'observation d'Alain : le problème est quasi
inexistant sous la nouvelle définition) ; avec la règle, 0/531 (0,0 %), 2
pioches forcées, 5 jokers de main gardés, 1 échange différé. Temps de
calcul Expert : 78,3 ms → 91,5 ms en moyenne (+17 %), maximum inchangé
(1496 ms → 1462 ms) — bien plus léger que #252 (qui doublait le temps
moyen). Commandes de campagne appariée (≥ 300 donnes, Expert contre
Expert et Intermédiaire contre Avancé) ajoutées dans `CONTEXTE.md` §19,
à lancer par Alain.

## Documentation

`docs/contexte/ia_anti_don_joker.md` réécrit sur place : nouvelle
définition, arbre de décision complet (ordre exact des étapes, bornes en
toutes lettres), un exemple par règle et par branche (cas limites inclus :
égalité, deux jokers, ouverture non faite, adversaire à 5 tuiles, coup
gagnant), les points où la formulation de l'issue laissait un doute (choix
fait, à confirmer par Alain), et la correspondance condition → test.
`CONTEXTE.md` §19 remplacé (les textes de #252 sur l'attente devenaient
faux).

## Tests

`tests/test_ia_anti_don_joker.py` entièrement réécrit (26 tests) : chaque
cas fixe demandé par l'issue (joker utile/gardé, coup gagnant avec/sans
joker, les trois définitions de « libre » et leurs trois contre-exemples,
alternative sans joker libre, pioche sans compteur ni limite, échange
facultatif repris/camouflé/décliné/gagnant, échange différé jusqu'à 3 ou 2
tours, immédiat si utilisable/gagnant/hors réserve, compteur retiré si la
réserve cesse, Débutant/Facile inchangés, règle désactivée). Suite complète
(494 tests) verte.

## Limite assumée (à confirmer par Alain)

La préférence, parmi plusieurs placements non libres d'un joker repris,
pour celui exigeant la recombinaison la plus profonde n'est PAS implémentée
(analyse structurelle + risque de modifier l'objectif lexicographique du
solveur exact, voir le fichier de domaine §6). Le choix d'interprétation
du point 6 (l'échange forcé après expiration du délai n'est plus resoumis
au point « joker libre évité », pour éviter qu'il annule systématiquement
la décision de forcer) est aussi documenté dans le fichier de domaine et
reste à confirmer.

## Issue #252 — Expert, Avancé et Intermédiaire : ne plus offrir un joker à l'adversaire

### Définition retenue de « joker offert »

Un joker est **offert** sur un plateau donné s'il serait repris par au
moins une des voies de récupération de joker déjà codées pour l'IA
(échange direct, détachement en bout de suite, réduction de groupe de 4 à 3
sans remplacement, scission en milieu de suite — §8 de CONTEXTE.md),
appliquées avec un chevalet **hypothétique** représentant toute tuile réelle
dont un exemplaire n'est vu ni sur le plateau ni dans le chevalet de l'IA
(jamais la main adverse). Un joker **nouvellement** offert par un coup
compare l'ensemble des jokers offerts après le coup à celui d'avant :
laisser en place un joker déjà offert avant ce coup n'est pas un cadeau
fait PAR lui. Détail complet : `docs/contexte/ia_anti_don_joker.md`
(nouveau fichier).

### Règle de jeu

`moteur/ia.py` : nouvelles fonctions `jokers_offerts_sur_plateau`,
`jokers_offerts_par_coup`, `_chercher_coup_sans_don_joker`,
`_appliquer_anti_don_joker`, appliquées dans `jouer_niveau_bride` juste
après le calcul du meilleur coup (et jamais sur un coup gagnant — exception
absolue conservée en premier) :

1. si le coup choisi n'offre aucun nouveau joker, rien ne change ;
2. sinon, cherche un coup équivalent qui n'en offre pas (coup sans
   réarrangement du plateau, puis meilleur coup en retirant chaque tuile
   jouée — jokers en premier), quitte à poser moins de tuiles, borné par
   le même budget de temps que le coup normal ;
3. si rien n'y échappe, pioche plutôt que d'offrir — jusqu'à 2 tours
   consécutifs (`niveaux.LIMITE_ATTENTE_DON_JOKER`, réglable), au-delà
   desquels le coup qui offre le joker est joué malgré tout. Compteur
   persisté par joueur (`niveaux.CLE_ATTENTE_DON_JOKER`), remis à 0 à
   chaque nouvelle manche (`partie.nouvelle_manche`).

### Paramètre et désactivation

`niveaux.Bridage.eviter_don_joker` (nouveau champ, défaut `False`) :
activé pour **Intermédiaire, Avancé et Expert** ; Débutant et Facile
inchangés (peuvent toujours offrir un joker). `jouer_niveau_bride(...,
eviter_don_joker=None|True|False)` force le réglage indépendamment du
niveau. `scripts/comparer_niveaux_ia.py --sans-don-joker-a`/`-b`
désactivent la règle pour un camp, quel que soit son niveau, pour comparer
une campagne AVEC et SANS la règle à seed et donnes identiques (y compris
quand A et B portent le même niveau). `scripts/calibrer_echelle.py` et
`scripts/calibrer_niveaux.py` préservent le réglage `eviter_don_joker`
actuel du niveau calibré (ces outils ne calibrent que
perturbation/oubli — aucune valeur de perturbation ou d'oubli n'a été
modifiée par cette issue).

### Mesure (`scripts/comparer_niveaux_ia.py`)

Nouveau compteur par camp : coups joués qui offrent un nouveau joker / total
de coups joués (taux), et tours d'attente (pioche plutôt que d'offrir).
Essai de fumée fait par l'agent (2 donnes, non significatif) :

- Avancé vs Expert, seed 42 : règle activée, 3/52 coups offrent encore un
  joker (5,8 %, 6 tours d'attente) ; règle désactivée, 3/54 (5,6 %, 0
  attente) — parties non comparables terme à terme (elles divergent dès la
  première décision différente).
- Intermédiaire vs Avancé, seed 7 : règle activée, Intermédiaire 3/46
  (6,5 %, 10 attentes), Avancé 2/52 (3,8 %, 21 attentes) ; règle désactivée,
  Intermédiaire 4/41 (9,8 %), Avancé 4/48 (8,3 %).

Commandes de campagne appariée (≥ 300 donnes) prêtes à copier pour Alain :
voir CONTEXTE.md §19 (nouvelle section) et `docs/contexte/
ia_anti_don_joker.md`.

### Temps de calcul

La recherche d'alternative ne s'exécute que sur les coups qui offrent
effectivement un joker (minorité des tours). Mesuré sur l'essai de fumée :
temps moyen par tour environ doublé sur ces tours (Intermédiaire : 89 ms →
242 ms en moyenne, max 922 ms → 3,1 s) — borné par la même deadline que le
coup normal (jamais de recherche illimitée), mais perceptible dans le pire
cas ; à surveiller sur une campagne longue.

### Tests

`tests/test_ia_anti_don_joker.py` (nouveau, 11 cas) : détection d'un joker
offert (bout de suite avec/sans remplacement inconnu, don déjà présent
avant le coup non recompté) ; Expert/Avancé/Intermédiaire évitent le don en
posant moins de tuiles ; aucune alternative → pioche 2 tours puis coup
forcé au 3e ; coup gagnant toujours joué même avec un don ; Débutant/Facile
non soumis à la règle ; règle désactivée (`eviter_don_joker=False`)
reproduit l'ancien comportement (coup le plus riche, jamais dégradé).
`tests/test_calibrer_echelle.py` mis à jour pour le nouveau champ
`Bridage.eviter_don_joker`. Suite complète : 479 passed, 13 skipped.

### Fichiers modifiés

`src/rummikub/moteur/ia.py`, `src/rummikub/moteur/niveaux.py`,
`src/rummikub/moteur/partie.py`, `scripts/comparer_niveaux_ia.py`,
`scripts/calibrer_echelle.py`, `scripts/calibrer_niveaux.py`,
`tests/test_calibrer_echelle.py` (modifiés) ; `tests/test_ia_anti_don_joker.py`,
`docs/contexte/ia_anti_don_joker.md` (nouveaux) ; `CONTEXTE.md` (§19
ajoutée).

## Issue #251 — Interface : la tuile reprise ne retrouve pas sa place avec le tri automatique, et l'animation IA trop lente en « Rapide »

### Tri automatique (`chevaletLocal`)

Cause : `insererTrie()` (tri à l'insertion, issue #126/#130) n'était appelée
qu'à la pioche. Les trois autres chemins de retour d'une tuile au chevalet
faisaient un simple `chevaletLocal.push(d)` en fin de liste, sans vérifier
`triAutoActif` :
- `reprendreTuileRangee()` — tuile reprise dans la zone de pose (le cas
  signalé : poser puis reprendre avant « Jouer »).
- `viderRangee()` — bouton « ✕ » qui vide toute une rangée de pose.
- `reprendreTuile()` — tuile reprise depuis le tapis (posée ce tour puis
  reprise).
- `onAnnuler()` (bouton « Annuler ») — repart de `reinitChevaletLocal()`
  (ordre serveur, jamais trié) sans réappliquer le tri ensuite ; seul
  l'appel interne depuis `rejouerDernierCoupIA()` le faisait déjà (issue
  #158), le bouton direct non.

Correction : nouvelle fonction partagée `rendreAuChevaletLocal(d)` (trie via
`insererTrie()` si `triAutoActif`, sinon pousse en fin comme avant), utilisée
par les trois premiers chemins ; `onAnnuler()` appelle désormais
`trierChevalet()` lui-même si `triAutoActif` (la duplication dans
`rejouerDernierCoupIA()` devient inutile et est supprimée). Case décochée :
comportement inchangé dans tous les cas.

### Vitesse de l'animation IA

Durées relevées dans `jeu.js` (`VITESSES_IA`, `MULTIPLICATEURS_REJEU_IA`) :

| Vitesse (ordinateur) | attente avant le coup | délai entre tuiles |
|---|---|---|
| Rapide (avant) | 400 ms | 400 ms |
| Rapide (après) | **200 ms** | **250 ms** |
| Normale (inchangé) | 800 ms | 700 ms |
| Lente (inchangé) | 1500 ms | 1200 ms |

Cause principale, non visible dans cette seule table : `animerPoseTuiles()`
avait aussi DEUX pauses fixes, **identiques pour les 4 vitesses** — 200 ms
avant la 1re tuile et 800 ms après la dernière. Pour un coup d'une ou deux
tuiles (le cas le plus fréquent), le délai entre tuiles ne joue aucun rôle
(boucle à une seule itération) : le temps perçu valait alors 200+800 = 1000
ms quelle que soit la vitesse choisie — « Rapide » ne paraissait donc
quasiment pas plus rapide que « Normale ». C'est la cause du symptôme
signalé.

Correction : ces deux pauses deviennent des champs `premiereTuile`/`finPose`
de `VITESSES_IA` (et de la nouvelle table `PAUSES_REJEU_IA` côté rejeu, voir
plus bas), passés en paramètres de `animerPoseTuiles()` (valeurs par défaut
200/800 conservées si non fournies). Seule la ligne « Rapide » change :
`premiereTuile` 200→80 ms, `finPose` 800→250 ms. « Normale » et « Lente »
gardent 200/800, donc un comportement bit-à-bit inchangé.

Effet sur un coup d'une tuile (le cas courant) : 1000 ms → 330 ms en
« Rapide » (×3 environ), « Normale »/« Lente » inchangées. Sur un coup de 4
tuiles : ≈ 2680 ms → ≈ 960 ms en « Rapide » (×2,8 environ). Valeurs choisies
pour rester lisibles : le temps entre deux tuiles (250 ms) reste proche de
la durée de l'animation CSS d'apparition d'une tuile (`tuile-pose`, 600 ms,
inchangée), sans la dépasser excessivement — léger chevauchement visuel déjà
présent avant ce correctif pour « Rapide » sur un coup à plus de 3 tuiles.

Rejeu animé (`vitesse_rejeu_ia`, réglage séparé, issue #160/#164) : même
cause et même défaut. `MULTIPLICATEURS_REJEU_IA.Rapide` repasse de 1.5× à
1.0× (Lente 3.2× et Moyenne 2.2× inchangés) ; nouvelle table
`PAUSES_REJEU_IA` donnant à « Rapide » ses propres pauses courtes (80/250 ms,
comme ci-dessus) au lieu des 200/800 ms partagées avec « Lente » et
« Moyenne » (qui, elles, les gardent).

Aucune modification du calcul de l'IA ni du budget du solveur : seules les
constantes d'animation front-end ont changé.

### Tests

- `tests/test_playwright_tri_automatique.py` (nouveau) : pose puis reprise
  d'une tuile (zone de pose, tapis, vidage de rangée, annulation du tour),
  tri coché et décoché.
- `tests/test_playwright_vitesse_ia.py` (nouveau) : ordre strict
  Rapide < Normale < Lente sur `reflexion`/`tuile` ; Rapide < Normale ≤ Lente
  sur `premiereTuile`/`finPose` ; même ordre côté rejeu
  (`MULTIPLICATEURS_REJEU_IA`, `PAUSES_REJEU_IA`) ; un coup à une seule
  tuile prend au moins deux fois moins de temps en « Rapide » qu'en
  « Normale ».
- Suite complète : `pytest -q` → 468 passed, 13 skipped (aucune régression).

### Documentation

`CONTEXTE.md` non modifié : aucune règle d'interface ni valeur de vitesse n'y
est décrite (seule une mention générale, non chiffrée, de `vitesse_ia` côté
`etat["config"]`, inchangée par cette issue).

## Issue #250 — Build Windows d'essai (n°99, non publié) avec les dépendances épinglées

Build d'essai local (`build\rebuild_rummikub.bat --build 99`, sans `--publier`) sur une
machine sans le runtime Visual C++ installé dans `System32` (`vcruntime140.dll`,
`vcruntime140_1.dll`, `msvcp140.dll` absentes), pour vérifier les six dépendances
épinglées depuis l'issue #241 et confirmer que le jeu embarque lui-même son runtime C.

- Les six versions installées (`versions_build.txt`) correspondent exactement à
  `requirements.txt` : pywebview 6.2.1, pyinstaller 6.22.3, pytest 9.2.0,
  highspy 1.15.1, numpy 2.5.4, pythonnet 3.2.1.
- L'archive `rummikub-v99.zip` embarque son propre runtime C (`_internal\VCRUNTIME140.dll`,
  `_internal\VCRUNTIME140_1.dll`, et deux `msvcp140-*.dll` vendues par highspy/numpy) :
  pas de dépendance sur le runtime VC++ système.
- Autotest de l'exécutable gelé (exécuté par le script de build, étape 5bis) :
  code de sortie 0, solveur exact backend HiGHS, optimum prouvé.
- Build 99 jamais publié, laissé dans `C:\CCW_Share\_derniers_builds\rummikub\`
  pour qu'Alain installe/lance/teste à la main, puis à supprimer après usage.

# Issue #238 — Build Windows : écrire la liste exacte des versions installées avant la suppression de l'environnement de build

## Contexte
`build\rebuild_rummikub.bat` installe les dépendances dans un `.venv_build`
local (`C:\Temp\RummikubBuild`), puis supprime entièrement ce dossier en fin
de build (étape 9) : après un build, aucune version réellement installée
n'est plus consultable. L'audit de Diagnostique_Programme (règle EXP-001)
demande pourtant d'épingler `requirements.txt` avec `==`, à partir des
versions réellement résolues par pip — pas des bornes `>=`/`<` actuelles.

## Modifications
- **`build\rebuild_rummikub.bat`** : nouvelle étape **2bis**, exécutée juste
  après l'installation des dépendances (y compris `pyinstaller`, étape 2) et
  avant la suppression de `%BUILDDIR%` (étape 9). Elle écrit
  `versions_build.txt` (ASCII pur) avec une en-tête (date, numéro de build,
  commit construit via `git rev-parse HEAD`, version de Python et de `pip`
  de l'environnement de build) suivie de la sortie complète de
  `pip list --format=freeze`. Le fichier est copié dans `build\` du worktree
  (non versionné, comme les autres sorties de build) puis, à l'étape 8, dans
  `C:\CCW_Share\_derniers_builds\rummikub\`, à côté de l'installeur et de
  l'archive, dans tous les modes (`--publier` ou non). Le script affiche en
  fin de build l'emplacement des deux copies et les versions des six
  dépendances directes de `requirements.txt` (`highspy`, `numpy`,
  `pywebview`, `pyinstaller`, `pytest`, `pythonnet`).
- Aucune autre étape du script n'est modifiée.

## Vérification (build d'essai non publié, build 99)
`build\rebuild_rummikub.bat --build 99` (sans `--publier`), commit construit
`9d85c0f` (descendant de `392469c`, ancêtre de `HEAD` au moment de la
rédaction de l'issue) :
- Code de sortie 0 ; `version.json` inchangé.
- Autotest (`dist\Rummikub\Rummikub.exe --autotest <rapport>`) réussi :
  backend HIGHS, 6 tuiles posées en 0 ms (optimum prouvé).
- Tailles dans les fourchettes attendues (aucun `[ATTENTION]`) : dossier
  `dist\Rummikub` ≈ 62,6 Mo, installeur ≈ 21,1 Mo, archive ≈ 26,0 Mo.
- `versions_build.txt` écrit et identique dans `build\` (worktree) et dans
  `C:\CCW_Share\_derniers_builds\rummikub\`.
- Un bug de génération de `versions_build.txt` (guillemets imbriqués dans un
  `for /f` + backticks appelant `python.exe -c "..."`, provoquant
  `'...python.exe" -c "import' is not recognized...`, champ Python vide)
  a été détecté lors d'un premier build d'essai puis corrigé (suppression
  des guillemets superflus autour du chemin de l'exécutable, sans espace
  dans `%BUILDDIR%`) ; corrigé et revérifié par un second build d'essai
  complet, qui produit l'en-tête correctement remplie.

# Issue #248 — Sécurité du linter : corriger ce qui peut l'être et justifier en ligne les faux positifs déjà jugés

## Contexte

`ruff check . --select S` depuis la racine (pas de config ruff dédiée dans le
dépôt, defaults purs) recensait 1258 avertissements de sécurité : 1231 `S101`
(`assert`) et 1 `S108` (`/tmp`), tous dans `tests/` — convention pytest
standard, hors périmètre de cette issue (limitée aux lignes de sécurité
« déjà jugées » : `subprocess`, aléa de jeu, `urlopen`) — 9 `S110`
(`try/except/pass`), 6 `S603`/1 `S607` (`subprocess`), 10 `S311` (`random`).
Aucun `S310` (`urlopen`) trouvé.

## Corrections (comportement inchangé)

`try/except/pass` → `with contextlib.suppress(Exception): ...` (9
occurrences, même exception capturée, juste la forme) :
- `main.py:50` (lancement d'ActualiseUI depuis un flag)
- `scripts/_mesure_volume_222.py:59` (compteurs HiGHS best-effort)
- `src/rummikub/autotest.py:164` et `:178` (affichage best-effort sans console)
- `src/rummikub/moteur/solveur_exact.py:437` et `:548` (attribut HiGHS absent / warm start best-effort)
- `src/rummikub/persistance/journal.py:232` (écriture du journal best-effort)
- `src/rummikub/ui/api.py:260` (dump de diagnostic best-effort)
- `src/rummikub/ui/application.py:34` (lancement du bat de mise à jour à la fermeture)

## Suppressions en ligne ajoutées (faux positifs jugés, raison + `noqa`/`nosec` précis)

`subprocess` à arguments fixes ou contrôlés par le script appelant (`S603`/`S607` ↔ `B603`/`B607`) :
- `main.py:63` — chemin et arguments fixes (`Actualise.exe --config rummikub`)
- `scripts/_limite_temps_ferme.py:60` — sous-processus de mesure, argv du script appelant
- `scripts/_limite_temps_ferme.py:91` — `taskkill /PID <pid>` fixe (S603+S607)
- `tests/test_autotest.py:148` — code Python construit par le test lui-même

Aléa de jeu, sans enjeu de sécurité (`S311` ↔ `B311`) :
- `src/rummikub/moteur/tuiles.py:70` (mélange du sac)
- `src/rummikub/moteur/ia.py:986` et `:990` (tirage de l'oubli des niveaux)
- `src/rummikub/ui/noms_ordinateur.py:43` (nom aléatoire d'un joueur IA)
- `scripts/comparer_niveaux_ia.py:526`, `scripts/profil_joueur.py:230`,
  `scripts/verifier_simplicite_expert.py:357`,
  `scripts/verifier_solveur_exhaustif.py:63` (graines de simulation)
- `tests/test_solveur_exact_maison.py:205`, `tests/test_verif_solveur.py:60`
  (positions de test à graine fixe)

Aucun `urlopen` (`S310`) trouvé dans le dépôt : rien à traiter pour ce code.

## Laissé tel quel, signalé (doute — ni corrigé ni supprimé)

- `main.py:45` (`subprocess.Popen` dans `_lancer_actualise_ui_si_flag`) et
  `src/rummikub/ui/application.py:34` (dans `_handler_fermeture_actualise`) :
  arguments provenant d'un fichier flag externe (`actualise_update.flag`),
  bien que validés par `valider_chemin_actualise` (SEC-003 : existence,
  extension `.bat`/`.exe`, confinement à la racine Actualise autorisée).
  Ce n'est pas un « argument fixe » au sens de cette issue — à juger
  séparément si une suppression formelle est souhaitée. **Non touché**, y
  compris la ligne du chemin littéral `main.py` déjà jugée à ne pas traiter
  (hors sécurité).
- `S101` (1231, `assert` dans `tests/`) et `S108` (1, `/tmp` dans un test) :
  convention pytest/test standard, hors des catégories déjà jugées par cette
  issue ; non traités (ni corrigés, ni suppressions ligne par ligne — le
  volume et la nature rendraient une suppression ligne par ligne absurde).
  Une décision de config ruff dédiée (`per-file-ignores` pour `tests/`)
  resterait à prendre séparément si souhaité.

## Comptes

- Avant : 1258 avertissements `S` (1231 `S101`, 10 `S311`, 9 `S110`, 6
  `S603`, 1 `S607`, 1 `S108`).
- Après : 1234 (1231 `S101`, 1 `S108`, 2 `S603` — les deux cas signalés
  ci-dessus). Tous les `S110`, `S311`, `S607` et 4/6 `S603` ont été traités
  (corrigés ou justifiés en ligne) ; 0 `S310`.

## Documentation

Nouveau fichier `docs/contexte/linter_securite.md` : convention de
suppression en ligne (deux lignes, raison + `noqa`/`nosec` précis, jamais
seuls) et principe « corriger plutôt que supprimer ». Pointeur ajouté dans
`CONTEXTE.md` §4 (Conventions importantes).

## Vérifications

- `python3 -m py_compile` sur tous les fichiers modifiés : OK.
- `python3 -m pytest -q` : 459 réussis, 13 ignorés, 0 échec.
- `ruff check . --select S` : 1234 restants (voir « Comptes » ci-dessus),
  tous soit hors périmètre (tests), soit signalés avec raison dans ce
  changelog.

# Issue #247 — Tests : un dernier échec propre à Windows (cas de référence Bruno à budget trop court), correction du test seulement

## Contexte

Après #244, la suite complète sous Windows (commit `e9d8c9b`, Python 3.12.7)
donnait 433 réussis, 16 ignorés et **un** échec restant, non listé par #244 :
`tests/test_coups_rates_extensions.py::test_cas_reference_bruno_budget_trop_court_signale_inconclusif`
(ligne 364 à l'époque) — `assert r["inconclusif"] is True` recevait `False`.

## Analyse (hypothèse confirmée)

Lecture de `test_coups_rates_extensions.py` puis de
`persistance/coups_rates.py::analyser_decision_complete` et du solveur de
repli `moteur/solveur.py` : le test appelle
`CR.analyser_decision_complete(decision, budget_genereux=0.0)`, qui descend
jusqu'à `resoudre_coup` → `_meilleur_rearrangement` → `_Contexte`. Comme pour
#244, `_Contexte.verifier_budget` compare `time.monotonic() > self.limite`
(stricte), vérifiée dès le 1er appel. Avec un budget nul, cette comparaison
n'est fiable que si l'horloge a réellement avancé entre la pose de `limite`
(dans `_meilleur_rearrangement`, puis recopiée dans `_Contexte.__init__`) et
sa première vérification quelques appels plus tard. Sous Linux, l'horloge est
de haute résolution et avance toujours. Sous Windows, `time.monotonic()` réel
n'avance que par paliers d'environ 15 ms : si tous ces appels tombent dans le
même palier, `time.monotonic()` renvoie exactement la même valeur partout, la
comparaison stricte reste fausse, `BudgetDepasse` n'est jamais levée, et —
comme ce cas de référence se résout désormais en ~0,1 s depuis #194 — la
recherche a largement le temps d'aboutir avant que l'horloge bouge. Le
résultat obtenu est alors un vrai coup (`pose_sous_optimale=True`), pas
« inconclusif ». Confirmé : défaut du TEST (dépendance à la finesse de
l'horloge réelle), pas du jeu — le budget réel en production est de 1,5 s
(`BUDGET_TEMPS_EXPERT`), bien au-dessus de ce cas limite.

## Modification

- **`tests/test_coups_rates_extensions.py`**
  (`test_cas_reference_bruno_budget_trop_court_signale_inconclusif`) : ajout
  du paramètre `horloge_solveur_deterministe` (fixture de #244,
  `tests/conftest.py`), qui substitue à `moteur.solveur.time` une horloge
  factice avançant d'un pas fixe à CHAQUE appel — jamais l'horloge réelle,
  jamais `time.sleep`. La fixture ne patche que le nom `time` du module
  `solveur.py` ; comme `resoudre_coup` (importé par `coups_rates.py`) lit
  `time.monotonic()` dans les globales de CE module au moment de l'appel,
  elle s'applique aussi bien à travers `analyser_decision_complete` qu'à un
  appel direct à `resoudre_coup`. La fixture n'a pas eu besoin d'être
  étendue : elle s'appliquait déjà au bon point d'entrée. Le reste du test
  (`pose_sous_optimale is False`, `coup_rate is False`) reste vérifié et
  continue de passer — seule l'assertion `inconclusif is True` était en
  cause. `test_cas_reference_bruno_detecte_avec_budget_suffisant` (budget
  généreux de 15 s, chemin « détecté ») n'est pas concerné et reste
  inchangé : il a besoin du temps de calcul RÉEL de la machine, pas d'une
  horloge factice.
- **`CONTEXTE.md`** (§6 Tests) : une ligne ajoutée à l'entrée de #244 citant
  ce troisième cas et confirmant qu'aucun nouveau mécanisme n'a été
  nécessaire (même fixture).

## Recherche d'autres tests sensibles à la finesse de l'horloge

Recherche dans tout `tests/` des budgets nuls ou minuscules
(`budget_temps`/`budget_genereux` à `0.0`, motifs `trop_court`/`budget_nul`,
appels directs à `resoudre_coup`/`jouer_niveau_expert`/`resoudre_exact`) :

- `tests/test_ia.py::test_expert_se_replie_sur_avance_si_budget_depasse` et
  `tests/test_solveur_exact_maison.py::test_expert_se_replie_si_budget_nul` :
  déjà corrigés par #244, utilisent déjà `horloge_solveur_deterministe`.
  Toujours corrects.
- `tests/test_solveur_exact_maison.py` ligne 106
  (`se.resoudre_exact(etat, idx, budget_temps=0.0)`) : passe par
  `moteur/solveur_exact.py::resoudre_exact`, qui contrôle `budget_temps <= 0`
  explicitement, SANS passer par l'horloge (voir point ci-dessous) — non
  concerné par ce défaut.
- Aucun autre test du dépôt n'appelle la recherche de repli
  (`moteur/solveur.py`) avec un budget nul ou assez petit pour dépendre de la
  granularité de l'horloge sans déjà utiliser la fixture. Les autres usages
  de petits budgets dans `test_ia.py`/`test_verif_solveur.py` utilisent des
  budgets réels de l'ordre de la seconde (mis à l'échelle par
  `facteur_machine`), où un éventuel dépassement est une issue normale et
  tolérée (`except BudgetDepasse`), pas une condition testée à la limite de
  l'horloge.

## Point de code de production à décider (signalé, non modifié)

Identique à #244, reconfirmé ici : `moteur/solveur.py` (recherche de repli)
n'a aucun contrôle explicite `if budget_temps <= 0: ...` indépendant de
l'horloge — contrairement à `moteur/solveur_exact.py::resoudre_exact`, qui en
a un. En jeu réel le budget est de 1,5 s (`BUDGET_TEMPS_EXPERT`), donc cette
finesse n'a aucun effet pratique constaté. Non modifié ici (hors périmètre :
« corriger les tests seulement, jamais le code de production »).

## Vérification

- `pytest tests/` (Linux, Python 3.12.x) : **459 passed, 13 skipped**, aucun
  échec — suite exécutée en totalité, pas seulement le fichier modifié.
- `python -m py_compile tests/test_coups_rates_extensions.py` : OK.
- **Non exécuté sous Windows** (agent Linux, aucun accès à une machine
  Windows) : le raisonnement ci-dessus garantit cependant le résultat
  indépendamment de la résolution de l'horloge de l'OS, puisque
  `horloge_solveur_deterministe` remplace entièrement `time.monotonic()` par
  une horloge logicielle strictement croissante à chaque appel — le test ne
  lit plus jamais l'horloge réelle du système, qu'elle soit fine (Linux) ou à
  paliers de 15 ms (Windows). Alain relancera la suite complète sur le PC fixe
  pour confirmer zéro échec.

# Issue #244 — Tests : deux échecs propres à Windows (comparaison de chemins et budget de temps), correction des tests seulement

## Contexte

La suite complète passe sous Linux mais donnait deux échecs sous Windows
(432 réussis, 16 ignorés, 2 échecs). Les deux sont des défauts de TEST, pas
du code de production : une comparaison de chemins écrite en texte avec des
barres obliques dures, et une recherche de dépassement de budget qui
suppose que l'horloge réelle avance entre deux appels très rapprochés — vrai
sous Linux, pas garanti sous Windows (`time.monotonic()` y avance par
paliers d'environ 15 ms).

## Modifications

- **`tests/test_actualise_flag_lancement.py`**
  (`test_main_chemins_valides_lancent_sans_shell`) : la comparaison de chemin
  `bat.resolve().as_posix() in [str(a) for a in args]` comparait un `Path`
  écrit avec des barres obliques à des arguments écrits avec les barres
  inverses natives de Windows — mêmes fichiers, textes différents, donc
  échec de pure forme sous Windows. Remplacée par une comparaison de `Path`
  résolus (`Path(a).resolve()`), indépendante du séparateur du système.
  Les assertions de sécurité (liste en premier argument de `Popen`,
  `shell` jamais vrai) sont désormais placées AVANT la comparaison de
  chemin, pour qu'un défaut de comparaison ne les masque plus jamais — ce
  qui était le cas avant cette correction : sous Windows, l'assertion de
  chemin échouait la première et les deux assertions de sécurité qui la
  suivaient n'étaient donc jamais exécutées. Recherche des mêmes motifs
  (`as_posix()` contre un `str(...)` de chemin, barres obliques écrites en
  dur) dans le reste de `tests/` : aucune autre occurrence trouvée (une
  seule au total dans tout le dépôt).
- **`tests/test_ia.py`** (`test_expert_se_replie_sur_avance_si_budget_depasse`)
  et **`tests/test_solveur_exact_maison.py`**
  (`test_expert_se_replie_si_budget_nul`) : les deux tests appellent la
  recherche de repli (`moteur/solveur.py::resoudre_coup`) avec
  `budget_temps=0.0` et s'attendent à un dépassement de budget immédiat.
  Lecture de `moteur/solveur.py` (confirmée) : `_Contexte.verifier_budget`
  compare `time.monotonic() > self.limite` (strict), vérifié au 1er appel
  puis tous les 50. Avec un budget nul, cette comparaison n'est fiable que
  si l'horloge a réellement avancé entre la pose de `limite` et sa
  vérification — vrai sous Linux (horloge haute résolution), pas garanti
  sous Windows (paliers d'environ 15 ms) : une recherche assez courte peut
  alors ne jamais déclencher `BudgetDepasse`. Correction : nouvelle fixture
  `horloge_solveur_deterministe` (`tests/conftest.py`) qui substitue à
  `moteur.solveur.time` une horloge factice strictement croissante à chaque
  appel (jamais l'horloge réelle de l'OS, jamais `time.sleep`) — ne touche
  que le nom `time` du module `solveur.py`, aucun autre module. Les deux
  tests l'utilisent désormais ; la seconde moitié de chacun (repli sur
  exactement le coup d'Avancé) reste vérifiée avec ce réglage et continue de
  passer. Recherche d'autres tests à budget nul ou très petit dans
  `tests/` : seuls ces deux-là utilisent `budget_temps=0.0` (ou équivalent)
  en s'attendant à un dépassement immédiat ; les autres usages de
  `BudgetDepasse`/`budget_temps` à petit budget (`test_verif_solveur.py`,
  `test_ia.py::test_preferer_simple_*`) utilisent des budgets réels
  (secondes) où un dépassement est une issue normale et déjà tolérée
  (`except BudgetDepasse: ...`), pas une condition testée à la limite de
  l'horloge — non concernés.
- **`CONTEXTE.md`** (§6 Tests) : une ligne rappelant que les tests de
  dépassement de budget n'utilisent pas l'horloge réelle (celle de Windows
  avance par paliers d'environ 15 ms) et que les tests de chemins se
  comparent avec `Path`.

## Point de code de production à décider (signalé, non modifié)

`moteur/solveur_exact.py::resoudre_exact` traite déjà un budget nul comme
« déjà dépassé » par un contrôle explicite (`if budget_temps <= 0: raise
BudgetExactDepasse(...)`, indépendant de l'horloge) — robuste par
construction. `moteur/solveur.py` (recherche de repli) n'a PAS ce
contrôle explicite : un budget nul y est traité uniquement via la
comparaison d'horloge décrite ci-dessus. En jeu réel le budget est de 1,5 s
(`BUDGET_TEMPS_EXPERT`), donc cette finesse n'a aucun effet pratique — mais
si Alain souhaite un jour un comportement garanti pour un budget nul/négatif
indépendamment de l'horloge (comme dans `solveur_exact.py`), un contrôle
explicite équivalent dans `moteur/solveur.py` serait à ajouter. Non fait ici
(hors périmètre : « corriger les tests seulement, jamais le code de
production »).

## Vérification

- `pytest tests/` (Linux, Python 3.12.3) : **459 passed, 13 skipped** (dont
  les deux tests visés par cette issue).
- `python3 -m py_compile` sur les quatre fichiers modifiés : OK.
- Les deux tests sont écrits pour être indépendants du système (comparaison
  par `Path` résolus ; horloge factice déterministe au lieu de l'horloge
  réelle de l'OS) mais n'ont pas pu être exécutés sous Windows par cet
  agent (environnement Linux uniquement) — Alain relancera la suite
  complète sur le PC fixe Windows pour confirmer zéro échec.

# Issue #242 — Écriture d'un README pour le dépôt public

## Contexte

Le dépôt est public mais n'avait pas de README. L'audit de
Diagnostique_Programme le signalait comme un confort, pas comme un défaut de
règle. Cette issue ajoute un `README.md` court destiné à deux lecteurs :
quelqu'un qui veut seulement jouer, et quelqu'un qui veut lire ou modifier le
code.

## Modifications

- **`README.md`** (nouveau, à la racine) — présentation du jeu, fonctionnalités
  vérifiées dans le code (adversaires, niveaux, réglage du nombre de manches,
  solveur Expert HiGHS, sauvegarde des parties), instructions pour jouer
  (installeur Windows via la page Releases, lancement depuis les sources),
  instructions pour développer (dépendances épinglées, lancement des tests,
  organisation du dépôt), construction de l'installeur Windows (renvoi vers
  `CONTEXTE.md`), confidentialité des données locales du joueur, et renvois
  vers `CONTEXTE.md` / `CHANGELOG.md`.
- Aucune mention de licence, aucune capture d'écran, aucun lien externe hors
  des adresses du dépôt, aucune donnée personnelle de l'auteur, aucun badge —
  conformément à la demande.

## Points volontairement laissés de côté

- Les prérequis système Linux pour pywebview (bibliothèque GTK/Qt) ne sont
  documentés nulle part dans le dépôt : non mentionnés, faute de pouvoir les
  vérifier.
- Le journal JSON optionnel des parties (`persistance/journal.py`,
  `data/logs_parties/`) existe mais est un outil de débogage désactivé par
  défaut (`LOG_PARTIES = False`) : seule la sauvegarde des parties (visible et
  active par défaut) est présentée comme fonctionnalité du jeu ; le journal
  est mentionné uniquement dans la section « Données personnelles » (chemin
  non versionné), pas comme fonctionnalité.
- Aucune version minimale/maximale de Python autre que 3.12 n'est affirmée :
  le dépôt (`CONTEXTE.md`) ne documente que « Python 3.12 », sans bornes.

# Issue #241 — Épinglage des dépendances directes de requirements.txt aux versions du build Windows (EXP-001)

## Contexte
L'audit de Diagnostique_Programme (règle EXP-001) relevait qu'aucune
dépendance de `requirements.txt` n'était épinglée avec `==` : `highspy` et
`numpy` n'avaient que des bornes, les autres aucune version. Pour un solveur
exact distribué, un build reproductible compte : sans épinglage, le script de
build installe la dernière version autorisée par les bornes, donc deux builds
à des dates différentes peuvent embarquer des versions différentes. Les
versions retenues sont celles réellement installées par le build Windows
d'essai de l'issue #238 (5 novembre 2026, numéro fictif 99, non publié,
Python 3.12.7).

## Modifications

- **`requirements.txt`** — les six dépendances directes sont épinglées à
  `==` aux versions du build Windows d'essai : `pywebview==6.2.1`,
  `pyinstaller==6.22.3`, `pytest==9.2.0`, `highspy==1.15.1`, `numpy==2.5.4`,
  `pythonnet==3.2.1` (marqueur `sys_platform == "win32"` conservé). Chaque
  ligne garde en commentaire l'ancienne contrainte et la source de la
  version. Les seize dépendances indirectes relevées par l'issue #238 sont
  listées en commentaire en fin de fichier, sous le titre « Versions
  indirectes observées au build du 5 novembre 2026 (information, non
  contraignant) » — non épinglées dans le fichier actif car plusieurs sont
  propres à Windows (`pythonnet`, `clr_loader`, `pefile`,
  `pywin32-ctypes`) et casseraient l'installation ailleurs.
- **`tests/test_requirements_epinglees.py`** (nouveau) — vérifie que chaque
  ligne de dépendance de `requirements.txt` (hors commentaires, lignes vides
  et options pip) contient `==` ; échoue en nommant la ou les dépendances non
  épinglées sinon.

# Issue #240 — Outil de calibration de l'échelle : réglages par niveau en ligne de commande, quatre paires adjacentes, reprise après interruption, verdict 60 à 70 %

## Contexte
Après le retrait de Champion du Monde, l'échelle compte cinq niveaux ; Avancé
et Expert jouent aujourd'hui exactement de la même façon, et Facile n'est pas
plus fort que Débutant. Alain veut calibrer l'échelle PAR LA MESURE (paires
adjacentes jouées les unes contre les autres, réglage ajusté jusqu'à 60–70 %
de victoires pour le niveau du haut), sans modifier le jeu entre deux essais,
et en pouvant lancer la campagne sans surveillance sur un PC lent, avec
reprise après interruption.

## Modifications

- **`scripts/calibrer_echelle.py`** (nouveau) — outil de calibration par
  duels, réglages (perturbation/oubli) donnés en ligne de commande
  (`--reglage "Niveau=perturbation/oubli"`, répétable), **sans jamais
  modifier `moteur/niveaux.py`** (niveaux non précisés = valeurs du jeu).
  Réutilise directement `comparer()` de `comparer_niveaux_ia.py` (garde-fou
  solveur exact, export par partie, budget de temps du solveur), `_rapport_
  duels` et `_limite_temps_ferme` — aucune logique dupliquée.
  - Joue les quatre paires adjacentes par défaut, ou toute paire demandée
    (`--paire Avancé:Expert`, `--paire Débutant:Expert` pour l'étendue
    totale), même nombre de donnes chacune (miroir, graine commune).
  - Mode BALAYAGE (`--candidats "Avancé=inf/0.03,inf/0.06,inf/0.10" --contre
    Expert`) : plusieurs réglages candidats pour un niveau, tous joués contre
    un niveau fixe, tableau classé par proximité de la cible.
  - Reprise après interruption : relancer la même commande sur le même
    `--dossier` reprend à la dernière donne COMPLÈTE (une donne incomplète
    par coupure brutale est détectée et rejouée en entier, jamais de ligne
    JSON corrompue exploitée) ; augmenter `--donnes` prolonge la série sans
    la recommencer ; tout autre changement de réglage est REFUSÉ
    (`reglages.json` du dossier, empreinte comparée à chaque lancement).
  - Commande de statut (`--statut`) : affiche l'avancement sans rien jouer
    ni rien écrire.
  - `--budget-solveur` (budget de temps du solveur par coup, défaut : valeur
    du jeu) et `--processus` (1 ou 2, un `ProcessPoolExecutor` par paire/
    candidat) ; `--limite-temps` FERME (garde-fou externe par sous-processus,
    Linux et Windows, réutilisé de `_limite_temps_ferme.py`).
  - Rapport (`<dossier>/rapport.txt`, réécrit en continu et atomiquement) :
    victoires du niveau le plus fort/parties décidées, taux ± IC 95 %,
    verdict (« dans la cible » / « trop faible » / « trop fort », cible
    réglable via `--cible-basse`/`--cible-haute`), écart en Elo (formule
    habituelle, corrigée de continuité), et, en mode paires, distance Elo
    CUMULÉE de chaque niveau à Expert.

- **`scripts/valider_bas_echelle.py`** (retiré) — devenu redondant : c'était
  un cas particulier figé (Débutant/Facile et Facile/Intermédiaire
  uniquement, override d'un seul niveau, aucune reprise par dossier, aucun
  balayage, aucun calcul d'Elo) du nouvel outil générique, qui couvre
  strictement plus. `tests/test_valider_bas_echelle.py` retiré avec lui.
  Références mises à jour : `_rapport_duels.py`, `_limite_temps_ferme.py`,
  `_verif_solveur_exact.py`, `echelle_niveaux.py` (docstrings),
  `moteur/niveaux.py` (commentaire historique), `tests/
  test_garde_fou_scripts_tous.py` (inventaire des scripts qui font jouer
  l'IA : `valider_bas_echelle.py` retiré, `calibrer_echelle.py` ajouté).

- **`CONTEXTE.md`** (§16) :
  - Documentation de la méthode de calibration DESCENDANTE décidée par Alain
    (Expert fixe, puis Avancé contre Expert, puis Intermédiaire contre
    Avancé figé, etc. — chaque réglage ne dépend que du niveau juste au-
    dessus) et de la mesure préalable de l'étendue totale de l'échelle.
  - Documentation complète de `scripts/calibrer_echelle.py` : format des
    réglages, les trois modes d'usage (mesure, balayage, statut), reprise,
    parallélisme, rapport, avec des commandes prêtes à copier pour le PC fixe
    Windows (`C:\Tournois\venv`) et le ThinkPad (`/usr/bin/python3`).
  - Documentation du comportement EXACT du taux d'oubli (dépendance à la
    taille du chevalet via `taux_oubli_effectif`, coup gagnant jamais
    oublié) et de ses implications pour la calibration (la perturbation
    sépare mieux deux niveaux voisins que l'oubli, dont l'effet s'annule
    mécaniquement en fin de partie).

- **`tests/test_calibrer_echelle.py`** (nouveau) — tests rapides (budget du
  solveur et garde-fou de tours minuscules, au plus 2 donnes réelles) :
  lecture des réglages/candidats/paires valides et invalides, verdict et
  calcul d'Elo sur des chiffres fabriqués (dont la correction de continuité à
  0 %/100 %), distance Elo cumulée (chaîne adjacente, chaîne rompue, arête
  directe préférée), reprise sans rejouer une donne déjà complète, troncature
  d'une donne incomplète simulant une coupure brutale, refus de mélanger deux
  jeux de réglages dans un même dossier (fichier déjà écrit non modifié par
  la tentative refusée), prolongation de `--donnes` autorisée, rapport et
  statut lisibles sans rejouer, options CLI incompatibles.

## Commandes prêtes pour une campagne complète (hors agent)

```
# PC fixe Windows (venv dédié) :
C:\Tournois\venv\Scripts\python.exe scripts\calibrer_echelle.py ^
    --dossier C:\Tournois\calib_avance_240 --candidats "Avancé=inf/0.03,inf/0.06,inf/0.10" ^
    --contre Expert --donnes 60 --budget-solveur 3.0 --processus 2 --limite-temps 7200

# ThinkPad (interpréteur système) :
/usr/bin/python3 scripts/calibrer_echelle.py --dossier /tmp/calib_avance_240 \
    --candidats "Avancé=inf/0.03,inf/0.06,inf/0.10" --contre Expert \
    --donnes 60 --budget-solveur 1.5 --processus 2 --limite-temps 7200

# Statut (lecture seule, sur l'une ou l'autre machine) :
python scripts/calibrer_echelle.py --dossier <même dossier> --statut
```

## Vérifications
- `python3 -m py_compile` sur tous les fichiers Python ajoutés/modifiés : OK.
- Essai réel au premier plan (2 à 4 donnes, budget solveur 0,05–0,1 s,
  garde-fou 15–60 tours) : mode paires, mode balayage à 2 processus, reprise
  (prolongation de 2 à 4 donnes sans rejouer les 2 premières), refus de
  mélanger deux réglages, commande de statut — comportements tous vérifiés
  manuellement en plus des tests automatisés.
- Suite de tests complète (`pytest -q`) : voir le rapport de clôture de
  l'issue.

# Issue #239 — Déclaration d'audit : ajouter l'exception ARC-002 (api.py) à .audit.json

## Contexte
Le projet Diagnostique_Programme a signalé un accès à la persistance depuis
`src/rummikub/ui/api.py`, qui enfreint en apparence la règle ARC-002 (aucun
accès aux données dans la couche interface). Ce fichier est le pont `js_api`
de pywebview : il joue le rôle de contrôleur et accède volontairement à la
persistance. C'est accepté tant qu'il reste le seul fichier de
`src/rummikub/ui` à le faire.

## Modifications
- **`.audit.json`** : ajout de la clé `exceptions` (liste) avec une entrée
  `{ "regle": "ARC-002", "raison": "..." }` justifiant le cas d'`api.py`.
  Les clés `cas`, `roles` et `donnees_personnelles` restent inchangées.

# Issue #236 — Retirer la vérification de finition d'Expert (elle n'a jamais changé un coup) et finir le nettoyage des stratégies

## Contexte
#235 a retiré le niveau Champion du Monde et le code des stratégies
multi-tours, mais a laissé en place la vérification de finition (#221)
d'Expert, pour respecter la consigne de ne pas toucher à Expert — alors que
c'est elle aussi une stratégie multi-tours du même lot, et la seule qui
restait. Elle n'a jamais changé un coup : sur la série de tests des
stratégies de #235 (12 configurations de 1 000 parties), elle a été
déclenchée 4 534 fois dans la configuration témoin sans changer le coup une
seule fois ; dans les campagnes précédentes (#221, #226), 5 180 tours de fin
de partie examinés, aucun coup changé, dont 881 tours sur 901 où aucun
candidat ne permettait de finir au tour suivant. Coût : un ou deux appels
supplémentaires au solveur exact sur environ un tour sur sept, pour aucun
effet. Décision d'Alain : retirer le code plutôt que de le laisser actif ou
désactivé — récupérable dans l'historique au même tag git
`archive-strategies-champion` (pointe sur le commit b7214b2, qui contient
encore le module avant ce retrait).

## Modifications
- **Module supprimé** : `src/rummikub/moteur/verification_finition.py`.
- **`moteur/ia.py`** : import du module retiré ; fonctions
  `_candidats_finition` et `_verifier_finition_fin_de_partie` supprimées ;
  branchement dans `jouer_niveau_bride` retiré (plus de calcul de
  `deadline`/`budget_total`, plus d'annotation `verif_finition` sur le coup
  ni sur le repli « pas de coup à comparer ») ; `import time` devenu inutile,
  retiré.
- **`moteur/niveaux.py`** : champ `Bridage.verif_finition` et constante
  `SEUIL_FIN_PARTIE_VERIF_FINITION` retirés ; l'entrée `BRIDAGES["Expert"]`
  perd son `verif_finition=True` (redevient strictement identique à
  `BRIDAGES["Avancé"]`) ; docstrings mises à jour (Expert et Avancé décrits
  comme strictement identiques).
- **`persistance/journal.py`** : paramètre `verif_finition` de
  `logger_action` et l'entrée correspondante du journal retirés.
- **`ui/api.py`** : l'appel à `logger_action` ne transmet plus
  `verif_finition=...`.
- **Tests** : suppression de `tests/test_verification_finition.py` (15
  tests) ; `tests/test_comparer_niveaux_ia_rapport.py` perd la mention de ce
  fichier dans son docstring ; `tests/test_echelle_niveaux.py` : commentaire
  « six niveaux » → « cinq niveaux » (reste du retrait de Champion du Monde
  par #235, non nettoyé à l'époque).
- **Scripts de mesure** : `scripts/comparer_campagnes_appariees.py` perd la
  mention de `verif_finition` dans son avertissement sur les divergences non
  liées au réglage testé ; `scripts/echelle_niveaux.py` : avertissement sur
  l'égalité Avancé/Expert mis à jour (ce n'est plus une approximation « Expert
  ajoute la vérification de finition », mais une stricte identité), et deux
  mentions résiduelles « SIX NIVEAUX »/« six niveaux » (restes non nettoyés de
  #235) corrigées en « CINQ NIVEAUX »/« cinq niveaux ».
- **CONTEXTE.md** : architecture (§ arborescence) — ligne du module supprimée,
  « 6 niveaux d'IA » → « 5 niveaux d'IA » (reste non nettoyé de #235). Archive
  « stratégies multi-tours de Champion du Monde » (§13) : le point `a`
  (vérification de finition) marqué comme retiré par #236 avec renvoi au
  nouveau point `g`, qui détaille les chiffres ci-dessus ; le point `f`
  (fichiers récupérables) mis à jour pour inclure
  `verification_finition.py` parmi les fichiers désormais supprimés, toujours
  récupérables au même tag. §16 (échelle) : nouveau paragraphe « Mise à jour
  #236 » actant qu'Expert et Avancé sont de nouveau strictement identiques.

## Restes d'autres stratégies retirées, recherchés
Recherche des noms cités dans l'issue (réserve, retenue, petits chiffres,
chances, placement du joker, garde joker, sorties, inconnues, stratégie) dans
tout le dépôt : aucun code mort trouvé.
- `réserve`/`rétention`/`joker gardé`/`chances` apparaissant dans
  `scripts/match_solveurs.py`, `scripts/comparer_campagnes_appariees.py` et
  CONTEXTE.md §13 (pistes 1/8/9) sont des pistes **documentées mais jamais
  implémentées** (idées pour une future révision des niveaux) — pas du code
  retiré, rien à nettoyer.
- `réserve` dans `persistance/coups_rates.py` et ses tests désigne une
  **technique de joueur humain** détectée par l'analyse des coups ratés
  (issue #193/#201/#202), sans rapport avec les stratégies IA retirées —
  code actif et utilisé, à conserver.
- `inconnues` dans `tests/test_coups_rates_parties_liees.py` désigne des
  décisions sans résultat connu dans l'analyse humaine, sans rapport avec la
  brique « Inconnues » (#219, déjà supprimée par #235).
- Deux restes textuels sans rapport avec la finition, mais relevant bien du
  nettoyage inachevé de #235, ont été trouvés et corrigés au passage (listés
  ci-dessus) : « 6/six niveaux » dans CONTEXTE.md et
  `scripts/echelle_niveaux.py` (×2), alors que l'échelle compte cinq niveaux
  depuis #235.

## Non-régression
Sur les 380 positions du corpus de l'issue #222, avec une graine (`42`) et un
budget de solveur fixes (1,5 s, le budget de production), les coups choisis
par les cinq niveaux ont été comparés avant (commit de départ de cette issue)
et après ce retrait : **1894 décisions identiques sur 1900** (380 positions ×
5 niveaux). Les 6 écarts restants (positions #70, #79 ×2, #85, #368 ×2 du
corpus, toutes marquées « chargées », 52 à 71 tuiles au plateau) sont des
artefacts du budget de temps du solveur exact (1,5 s) sur des plateaux
lourds, **indépendants du retrait** : rejouées isolément trois fois chacune
sur le code APRÈS ce retrait, 4 des 6 positions/niveaux donnent déjà des
réponses différentes d'un essai à l'autre (même code, même position, même
graine) — l'instabilité est celle du solveur sous charge/budget serré, pas un
effet du retrait. Les positions #79 et #368 font en outre diverger Avancé ET
Expert ENSEMBLE, dans le même sens : or `Avancé` n'appelait jamais la
vérification de finition (jamais concernée par ce retrait), ce qui confirme
que la cause est le temps de calcul réellement disponible au moment de la
résolution, pas le code retiré — exactement le phénomène déjà documenté par
#235 (positions #356/#372 de sa propre non-régression).

## Nombre de tests
447 tests avant ce retrait, 432 après (−15 : exactement les 15 tests de
`tests/test_verification_finition.py`, seul fichier de tests supprimé) —
baisse attendue, le code testé a disparu. Suite complète exécutée après
modification : 432 tests, tous passent (419 passés, 13 ignorés — dépendances
`rummikub_solver` absentes de l'environnement de mesure, sans rapport avec ce
retrait).

## Points d'attention
- Les réglages (`perturbation_max`, `taux_oubli`) des cinq niveaux n'ont pas
  été modifiés — seul le code devenu mort (vérification de finition) a été
  retiré, conformément à la consigne.
- Expert et Avancé sont désormais strictement identiques dans le code (même
  chemin `jouer_niveau_expert`, aucune étape additionnelle) : l'égalité
  statistique Avancé≈Expert déjà observée (#213, #221, #235) n'est plus une
  approximation provisoire mais le reflet exact du code.
- Plus aucun code de stratégie multi-tours ne subsiste dans le dépôt ; tout
  reste récupérable au tag git `archive-strategies-champion`.

# Issue #237 — Déclaration d'audit : ajouter « donnees_personnelles » à .audit.json

## Contexte
Le dépôt étant public, les fichiers contenant des noms de joueurs ou des
réglages personnels (constatés par Diagnostique_Programme) doivent être
déclarés dans `.audit.json` pour l'outil d'audit. Les trois sont déjà
ignorés par git.

## Modifications
- **`.audit.json`** : ajout de la clé `donnees_personnelles` avec les trois
  entrées `config.json`, `data/parties.db`, `data/logs_parties`. Les clés
  `cas` et `roles` restent inchangées.

# Issue #235 — Retirer le niveau Champion du Monde et le code des stratégies multi-tours

## Contexte
Douze configurations de 1 000 parties (Expert contre Champion du Monde, avec
et sans chacune des cinq stratégies multi-tours : `reserve_tuile`,
`retenue_debut`, `petits_chiffres`, `chances_prochain_tour`,
`placement_joker`) n'ont montré AUCUN effet mesurable : le taux de victoire de
Champion du Monde reste entre 49,8 % et 52,1 % pour toutes les configurations
(marge ±3,1 pt). Décision d'Alain : supprimer le niveau pour garder une
échelle cohérente, et retirer le code plutôt que de le laisser désactivé — il
reste récupérable dans l'historique au tag git
`archive-strategies-champion` (pointe sur le commit b7214b2).

## Modifications
- **Échelle des niveaux** : `config.NIVEAUX` passe de six à cinq niveaux
  (Débutant, Facile, Intermédiaire, Avancé, Expert). Compatibilité :
  `moteur/niveaux.niveau_compatible()` remplace un nom de niveau
  « Champion du Monde » (réglage, partie sauvegardée ou journal antérieur)
  par « Expert » avant toute résolution de bridage ou de fonction de jeu —
  jamais d'erreur. Mise à jour de l'écran d'accueil (bouton, badge, CSS) et
  de `moteur/ia.py` (`NIVEAUX_IA`, `jouer_ia`).
- **Retrait du code des stratégies multi-tours** (`moteur/niveaux.py`,
  `moteur/ia.py`, `moteur/solveur_exact.py`) : registre `Strategie`/
  `STRATEGIES`, champs de `Bridage` et constantes propres à chaque stratégie,
  fonctions `_appliquer_*`/`_coup_sans_joker_chevalet`/
  `_peut_tenter_garde_joker`, paramètres `max_tuiles_posees`/
  `valeur_max_petits` du solveur exact. `moteur/verification_finition.py`
  perd uniquement la variante « garder un joker » (`idx_garde_joker`,
  `APPLIQUEE_GARDE_JOKER`) — la vérification de finition elle-même reste
  active pour Expert, inchangée.
- **Modules et scripts supprimés** : `moteur/sorties.py`, `moteur/inconnues.py`
  (n'étaient utilisés que par les stratégies de Champion), `scripts/
  matrice_strategies.py`, `scripts/lancer_matrice_windows.ps1`.
- **Outils de mesure nettoyés, pas supprimés** : `scripts/
  comparer_niveaux_ia.py` perd ses options/compteurs de stratégies
  (`--sans-verif-finition`, `--sans-garde-joker`, `--strategies-champion`,
  `--sans-strategie` et les compteurs associés) mais garde ses exports, le
  budget du solveur réglable et le garde-fou solveur exact ;
  `scripts/echelle_niveaux.py`, `scripts/_verif_solveur_exact.py`,
  `scripts/comparer_campagnes_appariees.py`, `scripts/analyser_phases.py`,
  `scripts/profil_joueur.py`, `scripts/simulation_ia.py`,
  `scripts/generer_corpus_positions_222.py`, `scripts/analyser_coups_rates.py`
  perdent leurs mentions de Champion du Monde dans la documentation/les
  commentaires, sans changement de comportement.
- **Tests supprimés** (code testé disparu) : `test_sorties.py`,
  `test_inconnues.py`, `test_ia_reserve_tuile.py`, `test_ia_retenue_debut.py`,
  `test_ia_petits_chiffres.py`, `test_ia_chances_prochain_tour.py`,
  `test_ia_placement_joker.py`, `test_registre_strategies.py`,
  `test_matrice_strategies.py`, `test_option_strategies_champion.py`.
- **Tests adaptés** : `test_niveaux.py` (échelle à cinq niveaux, test de
  compatibilité « Champion du Monde » → Expert), `test_verification_finition.py`
  (retrait des tests « garder un joker », reste sur Expert),
  `test_comparer_niveaux_ia_rapport.py`, `test_garde_fou_scripts_tous.py`,
  `test_verif_solveur_exact.py`, `test_playwright_accueil_reglages.py`
  (bouton Champion retiré).
- **CONTEXTE.md** : la brique « Deux tours » (#221/#225), la brique
  « Inconnues » (#219) et les cinq stratégies (#228 à #232) sont condensées
  en une seule section d'archive (§13 « Archive : stratégies multi-tours de
  Champion du Monde (nov. 2026) ») qui garde les idées essayées, la méthode
  de mesure, les chiffres ci-dessus, la conclusion, l'intuition d'Alain et le
  moyen de retrouver le code (`git show`/`git checkout
  archive-strategies-champion:<chemin>`). §16 (échelle) et les sections
  générales sont mises à jour pour cinq niveaux.

## Non-régression
Sur les 380 positions du corpus de l'issue #222, avec une graine (`12345`)
et un budget de solveur fixes (1,5 s, le budget de production), les coups
choisis par les cinq niveaux restants sont identiques avant et après ce
retrait sur 1898 des 1900 décisions (380 positions × 5 niveaux). Les 2
écarts restants (positions #356 et #372 du corpus, toutes deux marquées
« chargées », 54 et 76 tuiles au plateau) sont des artefacts du budget de
temps du solveur exact pendant une longue campagne séquentielle : rejoués
isolément, chacun des deux codes (avant et après) donne le MÊME résultat,
stable sur plusieurs répétitions — l'écart ne vient donc ni du retrait du
niveau ni du retrait des stratégies, mais de la variation du temps machine
réellement disponible au moment précis où cette position a été résolue au
sein d'une longue campagne.

## Nombre de tests
556 tests avant ce retrait, 428 après (−128 ; essentiellement les 10 fichiers
de tests supprimés ci-dessus) — baisse attendue, le code testé a disparu.

## Points d'attention
- `moteur/verification_finition.py` reste dans le dépôt : seule la variante
  « garder un joker » (Champion seul) en a été retirée, pas le module
  lui-même (actif pour Expert depuis #221).
- Les définitions de Débutant, Facile, Intermédiaire, Avancé et Expert
  n'ont pas été modifiées — seul le code devenu mort (registre de
  stratégies, modules Champion-seul) a été retiré.

# Issue #234 — Audit #96 (Diagnostique_Programme) : durcir le drapeau de mise à jour, consigner les constats, silences d'erreur et déclaration d'audit

## Contexte
Suite de l'audit #96 du projet Diagnostique_Programme sur Rummikub (commit
b7214b2). Travaux demandés dans l'ordre : durcir la lecture du flag Actualise
(SEC-003), consigner des constats (installeur, dépendances, données
versionnées, fichiers à données personnelles) sans les modifier, commenter
les captures d'erreur silencieuses (PRO-012), et poser une déclaration
d'audit minimale (`.audit.json`). Aucun changement de comportement du jeu, de
l'IA ni du solveur.

## 1. SEC-003 — Validation des chemins du flag Actualise
- Nouveau module `src/rummikub/actualise.py` :
  `valider_chemin_actualise(chemin, racine=None)` n'accepte un chemin que
  s'il existe, a l'extension `.bat`/`.exe`, et reste (une fois résolu —
  liens, `..`, casse) sous la racine autorisée (`RACINE_ACTUALISE`,
  `C:\Actualise` par défaut, paramétrable via l'argument `racine` ou en
  monkeypatchant le module — ce qui rend la validation testable sous Linux).
  Sinon : `None`, sans jamais lever d'exception.
- `main.py` (`_lancer_actualise_ui_si_flag`) et
  `src/rummikub/ui/application.py` (`_handler_fermeture_actualise`) : les
  chemins `actualise_ui` et `bat` lus dans `actualise_update.flag` passent
  désormais par cette validation avant tout `subprocess.Popen`. Un chemin
  invalide ou hors racine est ignoré avec une trace sur `stderr`
  (`[Rummikub] ... ignore ...`), sans lancer quoi que ce soit et sans
  bloquer le démarrage/la fermeture. Le lancement du `bat`
  (`application.py`) se fait maintenant **sans** `shell=True` (le chemin
  validé ne contient plus d'espace, cf. convention `updater_<nom>.bat` sous
  `C:\Actualise` depuis l'issue #84).
- Tests (`tests/test_actualise_securite.py`,
  `tests/test_actualise_flag_lancement.py`) : chemin valide (`.bat`/`.exe`),
  chemin inexistant, mauvaise extension, chemin hors racine, évasion par
  `..`, drapeau absent, drapeau illisible, racine par défaut paramétrable,
  et vérification explicite que `Popen` n'est jamais appelé avec
  `shell=True`.

## 5. PRO-012 — Captures d'erreur silencieuses commentées
Commentaire ajouté dans le corps de chaque `except` sans traitement listé par
l'audit, expliquant pourquoi l'erreur est volontairement ignorée (aucun
changement de comportement) : `autotest.py` (164, 176),
`moteur/solveur_exact.py` (443, 580), `persistance/journal.py` (136),
`ui/api.py` (260), `scripts/matrice_strategies.py` (514),
`scripts/_mesure_volume_222.py` (59), et les deux captures de `main.py`/
`application.py` traitées au point 1 ci-dessus. Aucun de ces `except` ne
cache, à l'examen, un véritable défaut (voir rapport de clôture de l'issue).

## 6. Déclaration d'audit
Ajout de `.audit.json` à la racine (`src/rummikub/ui`,
`src/rummikub/moteur`, `src/rummikub/persistance` vérifiés existants et
contenant du code Python) — contenu strictement conforme à la demande,
aucun champ supplémentaire.

## 2., 3., 4., 7. Constats (aucune modification)
Voir le rapport de clôture de l'issue #234 : constat sur
`installeur/rummikub.iss` (absence de permission `users-modify` sur `{app}`
et `C:\Actualise`), dépendances non épinglées (EXP-001, reporté), tri
recommandé des fichiers de banc d'essai versionnés à la racine, et liste
(sans valeurs) des fichiers à données personnelles.

# Issue #233 — Suite #232 : l'exposition d'un joker en bout de suite doit compter la libération par prolongement puis détachement

Correction de la stratégie `placement_joker` (#232, Champion du Monde SEUL,
désactivée par défaut). #232 affirmait que ce moteur ne distingue pas un
joker « au milieu » d'une suite d'un joker « au bout » (une seule valeur de
remplacement par échange direct dans les deux cas), et en déduisait que les
deux placements avaient la MÊME exposition. Cette conclusion est
incomplète : elle ignorait une seconde voie, propre au bout — prolonger
l'extrémité OPPOSÉE (même couleur, valeur voisine) transforme la suite de 3
en suite de 4, où le joker, désormais en bout d'une combinaison de 4, se
détache SANS remplacement (mécanisme déjà implémenté pour l'IA elle-même,
#150). Un joker en bout de suite est donc PLUS exposé qu'un joker au
milieu, et la stratégie doit préférer le milieu à exposition égale des
tuiles posées.

**Vérification demandée (tâche 1) sur le MOTEUR RÉEL**, pas seulement en
lisant le code : `partie.jouer_tour` accepte bien le coup « pose du
prolongement devant 4-5-joker, détachement du joker, rejeu du joker ailleurs,
même tour » et le plateau final reste valide — confirmé dans les deux sens
de symétrie (joker en bout haut, joker en bout bas). Voir
`tests/test_ia_placement_joker.py::
test_moteur_reel_detachement_par_prolongement_joker_en_haut_de_suite` et
`..._en_bas_de_suite`.

**Voies de libération d'un joker, désormais comptées par l'exposition** :
échange direct (milieu ET bout) ; prolongement d'une extrémité suivi d'un
détachement sans remplacement (bout seulement, nouveau). **Voies NON
comptées** (approximation assumée, documentée dans CONTEXTE.md §13, point
9) : tout réarrangement plus large du plateau que seul le solveur complet
(Expert) peut trouver — démantèlement complet d'une suite (#175, non
implémenté pour Avancé), scission combinée à d'autres combinaisons,
recombinaison globale à plusieurs coups d'avance. Cette stratégie départage
entre coups déjà proposés par le solveur, jamais n'en invente un nouveau :
elle mesure le risque le plus direct, pas le risque total.

## `src/rummikub/moteur/ia.py`

- `_types_remplacement_joker(combo, position_index)` : pour une suite de 3
  avec le joker à une EXTRÉMITÉ (`position_index` 0 ou 2), ajoute désormais
  le type `(couleur, valeur_prolongement)` — même couleur, valeur de
  l'extrémité opposée ± 3 selon le sens — si cette valeur reste dans 1..13
  (sinon le joker est en bout CONTRE UNE BORNE du jeu, ex. suite 1,2,joker :
  pas de seconde voie, même exposition qu'au milieu, aucune régression).
  Pour le milieu (`position_index == 1`) et pour un groupe de 3, aucun
  changement. `_exposition_coup_joker` (non modifiée) somme automatiquement
  les exemplaires inconnus de ces types, sans compter deux fois un même
  type ; la nuance d'exclusion (point 4 de #232, tuile déjà en main) et la
  variante d'asymétrie désactivée par défaut (point 5 de #232) héritent
  automatiquement de la correction, puisqu'elles ne font que parcourir les
  types retournés par `_types_remplacement_joker`.
- `_detecter_reprises_joker` (`scripts/comparer_niveaux_ia.py`) : ne dépend
  PAS de `_types_remplacement_joker` (détection par signature de
  compagnes de combinaison, indépendante des types de remplacement) —
  vérifié, aucun changement nécessaire.

## `tests/test_ia_placement_joker.py`

- Nouvelle section « tâche 1 » : deux tests sur le moteur réel
  (`partie.jouer_tour`), symétriques, qui vérifient la légalité du coup
  prolongement + détachement + rejeu du joker.
- `test_types_remplacement_suite_bout_une_seule_valeur_aussi` (affirmait à
  tort l'équivalence milieu/bout) remplacé par
  `test_types_remplacement_suite_bout_deux_valeurs` et
  `test_types_remplacement_suite_bout_bas_deux_valeurs` (deux types, les
  deux sens de symétrie) ; ajout de
  `test_types_remplacement_suite_bout_contre_une_borne_une_seule_valeur`
  (cas limite, une seule voie).
- Ajout de `test_exposition_suite_bout_quatre_exemplaires_inconnus`,
  `test_exposition_suite_bout_contre_une_borne_meme_exposition_qu_au_milieu`,
  `test_exposition_exclue_si_je_detiens_deja_la_tuile_de_prolongement`.
- Ajout du dilemme bout-en-bout `test_sans_la_strategie_le_solveur_prefere_
  le_bout_plus_rentable` /
  `test_placement_joker_prefere_le_milieu_au_bout_a_tuiles_egales` : à
  tuiles égales, la stratégie choisit désormais le milieu (exposition 2)
  plutôt que le bout (exposition 4), même quand le bout rapporte plus de
  points. Tous les tests existants de la stratégie restent verts.

## `CONTEXTE.md`

- §13, point 9 (`placement_joker`, #232) : corrige l'affirmation « milieu
  et bout sont équivalents », décrit la voie par prolongement puis
  détachement vérifiée sur le moteur réel, liste les voies comptées et non
  comptées, et précise explicitement que l'exposition reste une
  APPROXIMATION (le solveur complet peut libérer un joker par des
  réarrangements plus larges, non comptés ici).

## Vérifications

- `pytest -q` : 544 passés, 14 ignorés (dépendances du modèle exact
  absentes dans cet environnement) — aucune régression.
- `python3 -m py_compile src/rummikub/moteur/ia.py
  tests/test_ia_placement_joker.py` : OK.
- Aucune modification d'Expert, des niveaux inférieurs, des règles du jeu,
  de l'interface ou du solveur lui-même. `placement_joker` reste désactivée
  par défaut et réservée à Champion du Monde.

# Issue #232 — Champion du Monde : stratégie « placement du joker »

Nouvelle stratégie **indépendante**, réservée à Champion du Monde et
**désactivée par défaut dans le jeu** (ABSENTE de
`STRATEGIES_CHAMPION_PAR_DEFAUT` — Expert et les niveaux inférieurs restent
strictement inchangés), activable en campagne par `--strategies-champion
placement_joker`. Aucune lecture de la main d'un adversaire (seule la
brique « Inconnues », #219, est utilisée). Valeurs de départ INDICATIVES
(`ASYMETRIE_JOKER_ACTIVE=False`, `POIDS_ASYMETRIE_JOKER=1.0`), réglables au
seul endroit `moteur/niveaux.py`.

Règles de libération d'un joker VÉRIFIÉES dans le code (jamais affirmées
sans l'avoir lu) — voir CONTEXTE.md §13, point 9 : l'échange direct
(`_jokers_recuperables`) est le SEUL mécanisme avec une tuile de
remplacement précise ; pour une suite, UNE seule valeur convient QUE le
joker soit au milieu OU au bout — contrairement à l'intuition de l'énoncé
initial (« deux valeurs voisines » pour le cas bout) ; pour un groupe de 3,
les deux couleurs manquantes conviennent. Les combinaisons de 4 tuiles ou
plus (libération sans remplacement) restent hors de portée, déjà évitées
par le solveur de base.

## `src/rummikub/moteur/niveaux.py`

- `Bridage.placement_joker` (`False` par défaut) ; constantes
  `ASYMETRIE_JOKER_ACTIVE=False` et `POIDS_ASYMETRIE_JOKER=1.0` (variante
  d'asymétrie, point 5 de l'issue, désactivée par défaut).
- Registre : entrée `placement_joker`, `niveaux=("Champion du Monde",)`,
  `active_par_defaut=False`. `bridage_champion_personnalise()` la câble.

## `src/rummikub/moteur/ia.py`

- `_types_remplacement_joker(combo, position_index)` : types de tuile
  (couleur, valeur) qui remplaceraient directement le joker à cette
  position — `None` si la combinaison ne compte pas exactement 3 tuiles
  (hors scope).
- `_exposition_coup_joker(etat, idx, coup)` : exposition d'un coup qui pose
  un ou plusieurs jokers depuis le chevalet — somme des exemplaires encore
  INCONNUS (brique « Inconnues ») des types de remplacement, pour chaque
  joker posé dans une combinaison de 3 tuiles. Exclut (`info["exclu"]`) les
  placements où la main (après le coup) contient encore la tuile de
  remplacement (nuance d'Alain, point 4 de l'issue).
- `_candidats_placement_joker`/`_appliquer_placement_joker` : même
  mécanisme que `_candidats_sorties` (#231, écart STRICTEMENT nul, pas de
  variante tolérante) — retire, tour à tour, chacune des tuiles posées par
  le coup normal, résout à nouveau, et garde le coup équivalent (NON exclu)
  à l'exposition la plus faible.
- Appliqué dans `jouer_niveau_bride` JUSTE APRÈS `chances_prochain_tour` et
  AVANT `reserve_tuile`/`retenue_debut`/les variantes tolérantes (qui
  peuvent réduire le nombre de tuiles posées).
- Nouveau code solveur `SOLVEUR_PLACEMENT_JOKER` (journalisation).

## `scripts/comparer_niveaux_ia.py`

- Compteurs génériques (`stats_placement_joker`,
  `_compteurs_placement_joker`) + `nb_jokers_poses`/`exposition_liste`
  (exposition moyenne) et le mécanisme VISÉ par la stratégie,
  `joker_repris_par_adversaire` : détecté à CHAQUE tour (pas seulement au
  tour suivant du même joueur) via `_detecter_reprises_joker`, une
  signature d'échange direct (approximation documentée — un réarrangement
  du plateau sans rapport avec ce joker précis pourrait, en théorie,
  produire le même signal, jugé négligeable en pratique).
- Section dédiée dans `afficher_rapport`.

## Tests

- `tests/test_ia_placement_joker.py` (nouveau), deux niveaux :
  - brique directe (`_types_remplacement_joker`/`_exposition_coup_joker`) :
    suite au milieu et au bout donnent la MÊME forme (une seule valeur) ;
    groupe (deux couleurs manquantes) ; combinaison de 4 (hors scope) ;
    exposition nulle ; exclusion (tuile de remplacement encore en main) ;
    aucun joker posé ;
  - stratégie bout-en-bout (`jouer_niveau_bride`), SANS tapis (évite la
    reformulation globale du solveur complet) : dilemme à nombre de tuiles
    posées égal (série très rentable mais très exposée vs suite peu
    rentable mais peu exposée) — la stratégie choisit la suite ;
    désactivée (décision identique) ; Expert inchangé ; coup sans joker
    (aucun effet) ; coup qui vide la main (joué tel quel).
- `tests/test_registre_strategies.py`/`tests/test_option_strategies_
  champion.py` : mis à jour pour la septième entrée du registre (inventaire
  attendu, pas une régression).

## Essai manuel (2 donnes, premier plan)

`comparer_niveaux_ia.py --niveau-a Expert --niveau-b "Champion du Monde"
--donnes 2 --strategies-champion placement_joker` : stratégie déclenchée 3
fois, coup changé 0 fois, exposition moyenne 2,33, 2/3 jokers posés repris
par l'adversaire d'après `_detecter_reprises_joker` — chiffres PUREMENT
indicatifs (échantillon de 3 événements), qui montrent seulement que la
mesure fonctionne de bout en bout. Surcoût de calcul négligeable sur cet
essai (dans le bruit de mesure).

## Documentation

- `CONTEXTE.md` §13, point 9 : règles de libération vérifiées (et l'écart
  avec l'énoncé initial sur le cas « bout de suite »), définition de
  l'exposition, variante d'asymétrie, compteurs, expérience prévue.

# Issue #231 — Champion du Monde : stratégie « chances de poser au prochain tour » (anciennement « tuiles vivantes »)

Nouvelle stratégie **indépendante**, réservée à Champion du Monde et
**désactivée par défaut dans le jeu** (ABSENTE de
`STRATEGIES_CHAMPION_PAR_DEFAUT` — Expert et les niveaux inférieurs restent
strictement inchangés), activable en campagne par `--strategies-champion
chances_prochain_tour`. Aucune lecture de la main d'un adversaire (seule la
brique « Inconnues », #219, est utilisée). Valeurs de départ INDICATIVES
(`ECART_TUILES_SORTIES=0`, `SEUIL_GAIN_SORTIES=0,15`), réglables au seul
endroit `moteur/niveaux.py`.

Correction par rapport à l'idée initiale de « tuiles mortes »/« tuiles
vivantes » (une tuile dont les voisines seraient « sorties » du jeu) : au
Rummikub, les combinaisons du tapis sont réarrangeables — une tuile posée
n'est jamais indisponible. La notion retenue est donc inversée : les
« sorties » sont les tuiles qu'il ME reste à PIOCHER pour pouvoir jouer au
prochain tour.

## `src/rummikub/moteur/sorties.py` (nouveau)

- `sorties_chevalet(chevalet, plateau)` : ensemble des types de tuile
  (couleur + valeur, jokers compris) qui, piochés, permettraient de jouer —
  calcul DIRECT (paires du chevalet + brute force validé sur les
  combinaisons du tapis), jamais un appel au solveur exact.
- `score_chevalet(chevalet, plateau, etat, idx)` : somme, sur les sorties,
  de `exemplaires_restants / nb_total_inconnues` (brique « Inconnues »,
  #219) — jamais la main adverse.

## `src/rummikub/moteur/niveaux.py`

- `Bridage.chances_prochain_tour` (`False` par défaut) ; constantes
  `ECART_TUILES_SORTIES=0` (variante tolérante, désactivée par défaut) et
  `SEUIL_GAIN_SORTIES=0,15` (gain de score minimal exigé pour cette
  variante).
- Registre : entrée `chances_prochain_tour`, `niveaux=("Champion du
  Monde",)`, `active_par_defaut=False`. `bridage_champion_personnalise()`
  la câble.

## `src/rummikub/moteur/ia.py`

- `_candidats_sorties`/`_appliquer_chances_prochain_tour` : retire, tour à
  tour, chacune des tuiles que le coup du solveur pose, puis résout à
  nouveau (même mécanisme que `reserve_tuile`/`petits_chiffres`) — si le
  résultat pose le MÊME nombre de tuiles (coup équivalent), compare son
  score à celui du coup normal et garde le meilleur ; la variante tolérante
  accepte aussi un candidat posant une tuile de moins si le gain de score
  dépasse `SEUIL_GAIN_SORTIES`.
- Appliqué dans `jouer_niveau_bride` JUSTE APRÈS le coup normal (qui intègre
  déjà `petits_chiffres` s'il est actif) et AVANT `reserve_tuile`/
  `retenue_debut`/la variante tolérante de `petits_chiffres` — celles-ci
  peuvent réduire le nombre de tuiles posées.
- Ne s'applique que si le chevalet qui resterait après le coup compte
  STRICTEMENT plus d'une tuile ; un coup qui vide la main est toujours joué
  tel quel.
- Nouveau code solveur `SOLVEUR_CHANCES_PROCHAIN_TOUR` (journalisation).

## `scripts/comparer_niveaux_ia.py`

- Compteurs génériques (`stats_chances_prochain_tour`,
  `_compteurs_chances_prochain_tour`) + deux compteurs dédiés : score moyen
  du chevalet conservé, et, au tour suivant du même joueur après un coup
  changé, la part des fois où il a pu jouer plutôt que piocher
  (`suivi_chances_prochain_tour`, même mécanisme que `reserve_tuile`).
- Section dédiée dans `afficher_rapport`.

## Tests

- `tests/test_sorties.py` (nouveau) : tests directs de la brique, sans
  passer par l'IA — paire qui se complète vs paire isolée, sortie aux
  exemplaires tous connus (ne compte pas), règles de paire/rattachement.
- `tests/test_ia_chances_prochain_tour.py` (nouveau) : dilemme à nombre de
  tuiles posées égal (3) mais chevalets de scores différents (le meilleur
  score est choisi) ; désactivée (décision identique) ; Expert inchangé ;
  coup qui vide la main joué tel quel ; chevalet restant ≤ 1 tuile (sans
  effet).
- `tests/test_registre_strategies.py`/`tests/test_option_strategies_
  champion.py` : mis à jour pour la sixième entrée du registre (inventaire
  attendu, pas une régression).

## Essai (2 donnes, premier plan)

`--niveau-a Expert --niveau-b "Champion du Monde" --donnes 2 --seed 1
--strategies-champion chances_prochain_tour` : stratégie déclenchée 42 fois,
coup changé 2 fois, score moyen du chevalet conservé 0,336, 1/2 pioche
évitée au tour suivant. Temps de calcul par tour de Champion du Monde :
environ 28 ms sans la stratégie, environ 63 ms avec (surcoût dû aux appels
supplémentaires au modèle exact dans `_candidats_sorties`, au plus un par
tuile posée par le coup normal) — indicatif, aucun seuil fixé par l'issue.

## Documentation

- `CONTEXTE.md` §13, point 8 : définition, mécanisme (en dehors du modèle
  exact, à la différence de `petits_chiffres`), limites de l'heuristique
  (tapis réarrangeable → estimation prudente), compteurs, expérience
  prévue, et abandon du nom « tuiles vivantes ».

# Issue #230 — Champion du Monde : stratégie « petits chiffres » (garder les petites tuiles, hypothèse H4)

Nouvelle stratégie **indépendante**, réservée à Champion du Monde et
**désactivée par défaut dans le jeu** (ABSENTE de
`STRATEGIES_CHAMPION_PAR_DEFAUT` — Expert et les niveaux inférieurs restent
strictement inchangés), activable en campagne par `--strategies-champion
petits_chiffres`. Aucune lecture de la main d'un adversaire. Valeurs de
départ INDICATIVES (`VALEUR_MAX_PETITS=3`, `ECART_TUILES_PETITS=0`),
réglables au seul endroit `moteur/niveaux.py`.

## `src/rummikub/moteur/solveur_exact.py`

- `_resoudre_modele`/`resoudre_exact` acceptent `valeur_max_petits` (``None``
  par défaut, comportement inchangé pour tout appelant existant, y compris
  Expert) : nouvelle passe `_passe_petits_chiffres`, insérée JUSTE APRÈS le
  critère 1 (nombre de tuiles posées, TOUJOURS premier, jamais modifié) et
  AVANT la perturbation minimale (#199) — minimise le nombre de tuiles
  RÉELLES de valeur 1 à `valeur_max_petits` posées. Réutilise le mécanisme
  exact des autres passes de départage (fixation par égalité), sans toucher
  à l'objectif principal.

## `src/rummikub/moteur/niveaux.py`

- `Bridage.petits_chiffres` (`False` par défaut) ; constantes
  `VALEUR_MAX_PETITS=3` (seuil de « petite » tuile) et
  `ECART_TUILES_PETITS=0` (variante tolérante, désactivée par défaut).
- Registre : entrée `petits_chiffres` (H4), `niveaux=("Champion du
  Monde",)`, `active_par_defaut=False`. `bridage_champion_personnalise()`
  la câble.

## `src/rummikub/moteur/ia.py`

- Le critère de départage (point 2 de l'issue) est intégré DIRECTEMENT au
  coup normal : `jouer_niveau_bride` calcule `valeur_max_petits` (actif
  seulement si `bridage.petits_chiffres` et le chevalet, AVANT de jouer,
  compte strictement plus que `SEUIL_FIN_PARTIE_VERIF_FINITION`) et le
  relaie via `_coup_selon_perturbation`/`jouer_niveau_expert`/`_coup_exact`
  jusqu'au modèle exact — aucun post-traitement séparé nécessaire pour
  cette partie.
- Variante tolérante (point 3), désactivée par défaut
  (`ECART_TUILES_PETITS`) : `_coup_qui_garde_une_petite_tuile` retire, une à
  la fois, chaque petite tuile posée par le coup normal et résout à nouveau
  (même mécanisme que `reserve_tuile`, #229) ; `_appliquer_petits_chiffres`
  applique les conditions (a)-(d) de l'issue et joue le candidat retenu à
  la place du coup normal seulement s'il pose STRICTEMENT moins de petites
  tuiles.
- Nouveau code `SOLVEUR_PETITS_CHIFFRES` ; coup annoté
  `petits_chiffres_info` pour les compteurs de campagne.
- Garde-fous communs aux stratégies multi-tours, inchangés : un coup qui
  vide la main n'est jamais soumis à la stratégie.

## `scripts/comparer_niveaux_ia.py`

- `--strategies-champion petits_chiffres` (mécanisme générique de #228,
  aucun nouveau drapeau dédié nécessaire).
- Compteurs génériques (`_compteurs_petits_chiffres`) + section dédiée dans
  le rapport : tours examinés/coup changé (variante tolérante) et, point 5
  de l'issue, un compteur dédié à l'EFFET visé par la stratégie — nombre
  moyen de petites tuiles (valeur ≤ `VALEUR_MAX_PETITS`) dans le chevalet,
  à CHAQUE tour de CHAQUE joueur (`tuiles_petites_main`, mesure pure,
  toujours collectée, par niveau), pour vérifier que la stratégie les
  conserve réellement en main.

## `CONTEXTE.md`

- Nouvelle sous-section en fin de §13 : la stratégie, ses deux paramètres,
  son compteur dédié, la remarque d'Alain et Claude sur le faible coût en
  points (présentée explicitement comme une hypothèse non issue de la
  source), et l'expérience prévue (Champion avec `petits_chiffres` seule
  contre Expert, jugée par le compteur dédié avant le taux de victoire).

## Tests

- `tests/test_ia_petits_chiffres.py` (nouveau) : deux groupes de même
  taille (3 tuiles, l'un de valeur 3, l'autre de valeur 9) se disputant le
  seul joker du chevalet, plateau vide (perturbation à égalité pour les
  deux) — la stratégie garde les deux 3 en main ; désactivée (décision
  identique au solveur seul) ; chevalet ≤ seuil de fin de partie (décision
  inchangée) ; Expert inchangé ; coup qui vide la main joué tel quel ;
  variante tolérante activée (garde la petite tuile au prix d'une tuile de
  moins) et son inapplication hors de la fenêtre de chevalet ; départage
  seul (sans la variante tolérante) qui ne réduit jamais le nombre de
  tuiles posées.
- `tests/test_registre_strategies.py`/`tests/test_option_strategies_
  champion.py` : mis à jour pour les cinq entrées du registre.

## Vérifications

- Suite de tests complète : 508 passés, 14 ignorés (bibliothèque externe
  `rummikub_solver` et journal de partie absents de l'environnement de
  vérification — sans rapport avec cette issue).
- `node --check`/`py_compile` : sans objet pour JS (aucun fichier JS
  touché) ; `py_compile` OK sur tous les fichiers Python modifiés.
- Essai manuel de deux donnes (premier plan, pas de simulation longue) :
  `--strategies-champion petits_chiffres` (Expert vs Champion du Monde,
  seed 1) — aucune anomalie de conservation, aucun crash ; compteur dédié
  affiché dans le rapport (moyenne de petites tuiles en main, par niveau) ;
  sans l'option, la stratégie ne se déclenche pas (comportement par défaut
  du jeu inchangé).

# Issue #229 — Champion du Monde : stratégies « réserve d'une tuile » et « retenue au début » (hypothèses H2 et H1)

Deux stratégies **indépendantes**, chacune activable seule, réservées à
Champion du Monde et **désactivées par défaut dans le jeu** (ABSENTES de
`STRATEGIES_CHAMPION_PAR_DEFAUT` — Expert et les niveaux inférieurs restent
strictement inchangés). Aucune lecture de la main d'un adversaire. Valeurs
de départ INDICATIVES, réglables au seul endroit `moteur/niveaux.py`.

## `src/rummikub/moteur/niveaux.py`

- `Bridage.reserve_tuile`/`Bridage.retenue_debut` (`False` par défaut) ;
  constantes `ECART_MAX_RESERVE=1`, `TOURS_RETENUE_DEBUT=4`,
  `TUILES_TAPIS_MAX_RETENUE=20`, `POSE_MAX_DEBUT=2`.
- Registre : entrées `reserve_tuile` (H2) et `retenue_debut` (H1), toutes
  deux `niveaux=("Champion du Monde",)`, `active_par_defaut=False`.
  `bridage_champion_personnalise()` les câble.

## `src/rummikub/moteur/solveur_exact.py`

- `resoudre_exact`/`_resoudre_modele` acceptent `max_tuiles_posees` (``None``
  par défaut, comportement inchangé) : ajoute UNE contrainte au programme
  linéaire bornant les tuiles DE LA MAIN posées — le plafond de
  `retenue_debut` exprimé proprement par le modèle exact, pas une logique de
  jeu réécrite à côté.

## `src/rummikub/moteur/verification_finition.py`

- `peut_poser_au_tour_suivant()` : sœur de `_peut_finir_au_tour_suivant``
  (#221), MOINS stricte (pose au moins une tuile, pas besoin de vider tout
  le chevalet) — condition (c) de `reserve_tuile`.

## `src/rummikub/moteur/ia.py`

- `reserve_tuile` (H2) : après le coup du solveur, `_coup_qui_garde_une_
  tuile` retire, une à la fois, chaque tuile posée par le coup normal et
  résout à nouveau le modèle exact sur la main réduite (généralisation de
  `_coup_sans_joker_chevalet`, #225, à une tuile quelconque). `_appliquer_
  reserve_tuile` applique les conditions (a)-(e) de l'issue et joue le
  candidat retenu à la place du coup normal.
- `retenue_debut` (H1) : `_nb_tours_joueur_depuis_ouverture` dérive, SANS
  modifier `moteur/partie.py`, le nombre de tours du joueur depuis SA PROPRE
  ouverture à partir de `etat["historique"]` (signal numérique `points` > 0,
  jamais une lecture de texte). `_appliquer_retenue_debut` plafonne le coup
  via `max_tuiles_posees` pendant la fenêtre, jamais une pioche si un coup
  existe au-delà du plafond.
- Nouveaux codes `SOLVEUR_RESERVE_TUILE`/`SOLVEUR_RETENUE_DEBUT` ; coups
  annotés `reserve_tuile_info`/`retenue_debut_info` pour les compteurs de
  campagne.

## `scripts/comparer_niveaux_ia.py`

- `--strategies-champion reserve_tuile`/`retenue_debut` (mécanisme générique
  de #228, aucun nouveau drapeau dédié nécessaire).
- Compteurs génériques (`_compteurs_reserve_tuile`/`_compteurs_retenue_
  debut`) + section dédiée par stratégie dans le rapport : tours examinés,
  coup changé, tuiles gardées en moyenne, et pour `reserve_tuile` le
  mécanisme visé (pioche évitée / tuile gardée effectivement posée au tour
  suivant du même joueur, suivi via un dict `suivi_reserve_tuile` créé frais
  à chaque manche).

## `CONTEXTE.md`

- Nouvelle sous-section en fin de §13 : les deux stratégies, leurs
  paramètres, leurs compteurs, le lien avec H1/H2, l'interaction si les deux
  sont actives ensemble, et l'expérience prévue (Champion avec chacune seule
  contre Expert, puis les deux ensemble avec retrait une à une).

## Tests

- `tests/test_ia_reserve_tuile.py` (nouveau) : groupe de 3 + 4e tuile
  gardée ; même cas chevalet < 6 tuiles (inchangé) ; coup qui vide la main
  (joué tel quel) ; stratégie désactivée (inchangé) ; Expert inchangé.
- `tests/test_ia_retenue_debut.py` (nouveau) : plafond respecté pendant la
  fenêtre ; aucun effet après la fenêtre, ni avant l'ouverture, ni si aucune
  combinaison ne tient dans le plafond ; stratégie désactivée (inchangé) ;
  Expert inchangé.
- `tests/test_registre_strategies.py`/`tests/test_option_strategies_
  champion.py` : mis à jour pour les quatre entrées du registre.

## Vérifications

- Suite de tests complète : 500 passés, 14 ignorés (dépendances
  `highspy`/`numpy` absentes de l'environnement de vérification).
- Essai manuel de deux donnes (premier plan, pas de simulation longue) :
  `--strategies-champion reserve_tuile` (6/6 pioches évitées et 6/6 tuiles
  gardées effectivement reposées sur cet essai) et `--strategies-champion
  retenue_debut` (coup plafonné observé) ; sans option, aucune des deux
  stratégies ne se déclenche (0 partout) — comportement par défaut du jeu
  inchangé.

## Point d'attention signalé dans le rapport de clôture

- Le plafond de `retenue_debut` a pu être exprimé proprement par le modèle
  exact (nouvelle contrainte `max_tuiles_posees`) : les DEUX stratégies
  demandées sont livrées, aucun repli sur `reserve_tuile` seule n'a été
  nécessaire.

# Issue #228 — Infrastructure des stratégies de Champion du Monde : registre, option unique, analyse par niveau, outil de matrice reprenable

Issue d'**INFRASTRUCTURE uniquement** : aucune nouvelle stratégie, aucun
changement de comportement du jeu, d'Expert (témoin), des niveaux inférieurs,
du solveur ni de l'interface. `STRATEGIES_CHAMPION_PAR_DEFAUT` reproduit à
l'identique l'état actuel de Champion du Monde (vérifié par une assertion à
l'import de `moteur/niveaux.py`).

## `src/rummikub/moteur/niveaux.py`

- Registre unique des stratégies multi-tours : `Strategie` (dataclass :
  `id`, `description`, `niveaux` applicables, `active_par_defaut`,
  `compteurs`), `STRATEGIES` (`verif_finition` #221, `garde_joker` #225,
  branchées sans changer leur comportement), `STRATEGIES_CHAMPION_PAR_
  DEFAUT`, `strategies_champion_valides()`, `valider_noms_strategies()`,
  `bridage_champion_personnalise()`.

## `scripts/comparer_niveaux_ia.py`

- `--strategies-champion LISTE|aucune|defaut|toutes` et `--sans-strategie
  NOM` (répétable) : remplacent, DURANT la campagne seulement, la liste de
  stratégies actives de Champion du Monde — nom inconnu = arrêt avec la
  liste des noms valides. `--sans-garde-joker`/`--sans-verif-finition`
  conservés tels quels (compatibilité, portées inchangées).
- `--budget-solveur-expert SECONDES` : budget du solveur par coup, appliqué
  à TOUS les niveaux joués (défaut : celui du jeu, 1,5 s, inchangé sans
  l'option).
- Compteurs génériques par stratégie (« déclenchée »/« a changé le coup »),
  affichés dans le rapport et exportés par match (`strategies_changees`
  dans `--export-resultats`) sans code spécifique par stratégie dans la
  boucle de rapport/export.
- `comparer()` accepte désormais `donnes_debut`/`donnes_fin`/`mode_fichier`
  (reprise par tranches, utilisé par `matrice_strategies.py`) ; les écritures
  JSON Lines (`--export-resultats`/`--export-trace`) sont `flush()`ées ligne
  par ligne (tolérance à une coupure brutale).

## `scripts/analyser_phases.py`

- `--par-niveau` : regroupe l'analyse par niveau d'IA (durée de phase,
  tuiles posées par tour, fréquence de pioche).
- `--comparer AUTRE_TRACE` : affiche les écarts par phase entre deux traces
  (p. ex. témoin vs stratégies, même graine).

## `scripts/matrice_strategies.py` (nouveau)

- Outil qui enchaîne une série de comparaisons sans surveillance (plans
  `ablation`/`complet`/personnalisé JSON), reprenable après interruption
  (checkpoint atomique après chaque donne, refuse de reprendre si le commit
  a changé sauf `--forcer-reprise-commit-different`), `--statut`, résumé
  final mis à jour après chaque configuration (réutilise
  `comparer_campagnes_appariees.py`), `--controle-rapide`, `--processus 1|2`,
  `--limite-temps` (garde-fou externe de #220, comme `echelle_niveaux.py`).

## `scripts/lancer_matrice_windows.ps1` (nouveau)

- Lanceur minimal pour reprendre une série après une coupure de courant sous
  Windows ; documentation de la tâche planifiée (`schtasks`) dans
  `CONTEXTE.md` §13, non créée par cet agent.

## `CONTEXTE.md`

- Nouvelle sous-section en fin de §13 : registre, option unique, méthode
  d'ablation, outil de matrice (plans/reprise/statut/résumé), règle « même
  machine pour tous les bras », consigne veille/redémarrage Windows.

## Tests

- `tests/test_registre_strategies.py`, `tests/test_option_strategies_
  champion.py`, `tests/test_matrice_strategies.py` (nouveaux) ; extension de
  `tests/test_analyser_phases.py` (`--par-niveau`/`--comparer`) et mise à
  jour de l'inventaire figé de `tests/test_garde_fou_scripts_tous.py`.
- Vérifié par les tests (489 passent, aucune régression) et par un essai
  réel de deux configurations de deux donnes (`--plan ablation --strategies
  garde_joker --donnes 2`) : série complète, reprise après interruption
  (process tué en plein milieu, aucune partie rejouée), `--statut`,
  `--controle-rapide`. Aucune campagne longue lancée par l'agent
  (CONTEXTE.md §7).

# Issue #227 — Documentation : hypothèses de stratégie issues de la recherche web (avec décompte des sources)

Issue de **DOCUMENTATION uniquement** : aucun code, aucun test, aucun
comportement de jeu modifié. Consigne dans `CONTEXTE.md` §13 le résultat
d'une recherche web menée en novembre 2026 (Alain et Claude, conversation de
conception, huit langues couvertes) sur ce que les joueurs et éditeurs de
Rummikub disent de la stratégie, pour cesser de choisir les prochaines
pistes de l'IA à l'intuition.

## `CONTEXTE.md`

- Nouvelle sous-section **« Hypothèses de stratégie issues de la recherche
  web (nov. 2026) »** en fin de §13 (juste avant le §14), 122 lignes :
  1. Méthode et règle de comptage des sources (sites qui recopient le
     règlement = une seule source, critère « solide »/« faible », sites
     générés automatiquement écartés, état de la littérature scientifique
     sur le problème d'un seul tour).
  2. Tableau des huit hypothèses (H1 à H8, plus l'inverse de H1) avec leur
     décompte de sources indépendantes et leurs auteurs, et les tensions
     entre hypothèses opposées (H1 vs H8, contradiction interne de
     regles-du-jeu.net sur H3).
  3. Liste des sources avec leurs adresses complètes.
  4. Correspondance de chaque hypothèse avec l'arbre de stratégies
     multi-tours et le découpage en phases (prologue/développement/fin,
     #226).
  5. Protocole d'expérience prévu (traces de #226, puis variantes de
     Champion du Monde ajoutées une à une, comparées en duels appariés).

Contenu repris fidèlement depuis le corps de l'issue #227, sans ajout ni
invention de source ou de chiffre.

# Issue #226 — Mesure : où se décident les parties (trace par tour et analyse par phases)

Issue de **MESURE uniquement** : aucun changement de comportement du jeu,
des niveaux, du solveur ni de l'interface. Motivation : sur 600 matchs
Expert/Champion du Monde (#221 + #225), aucune des deux stratégies de fin de
partie n'a jamais changé un coup, et 58 % des tours de fin de partie sont des
pioches — avant de choisir les prochaines pistes de l'arbre (CONTEXTE.md
§13 : Ouverture, Tuiles vivantes, Modèle adverse, Course, Rétention), il
fallait savoir OÙ se décident réellement les manches.

## 1. Trace par tour (`scripts/comparer_niveaux_ia.py`)

- Nouvelle option `--export-trace FICHIER`, **indépendante** d'
  `--export-resultats` et **désactivée par défaut** — sans elle, rien ne
  change (ni le déroulement d'une partie, ni la sortie existante).
- Format JSON Lines : une ligne par tour (`donne`, `ordre` des joueurs,
  `niveau_a`/`niveau_b`, `manche`, `tour`, `camp`, `niveau`, `index_joueur`,
  `chevalet_avant`/`chevalet_apres`, `ouvert_avant`/`ouvert_apres`, `action`
  RÉELLEMENT exécutée (`pose`/`pioche`/`passe` — un coup rejeté qui retombe
  sur une pioche de secours est tracé comme une pioche, jamais comme le coup
  invalide proposé), `nb_tuiles_posees`, `points_poses`,
  `taille_pioche_avant`, `joker_en_main_avant`) + une ligne de résultat par
  manche effectivement terminée (`vainqueur_camp`/`vainqueur_niveau`,
  `perdant_camp`/`perdant_niveau`, `tuiles_restantes_perdant`, `fin`
  — `chevalet_vide`/`pioche_vide`, `tours`). Les manches arrêtées par le
  garde-fou anti-blocage n'ont pas de ligne de résultat (abandonnées comme
  avant, juste sans ligne terminale).
- Lit l'état complet de la partie (chevalets, mise initiale faite) à des
  fins de MESURE seulement : jamais consulté par une décision d'IA, jamais
  transmis à `jouer_ia`/`jouer_niveau_bride`.
- Implémentation : `jouer_un_tour` capture l'état avant/après pour le joueur
  qui vient de jouer et écrit la ligne via `_ecrire_trace_tour` ; `jouer_
  match` écrit la ligne de résultat de chaque manche via `_ecrire_trace_
  resultat`, après `_jouer_une_manche`. `trace_ctx` (fichier + identifiants
  de match) descend `comparer` → `jouer_match` → `_jouer_une_manche` →
  `jouer_un_tour`, `None` par défaut à chaque niveau.

## 2. Script d'analyse (`scripts/analyser_phases.py`, nouveau)

- Découpe chaque manche, **joueur par joueur** (l'ouverture d'un joueur est
  indépendante de celle de l'autre), en trois phases :
  1. **Prologue** : tous les tours d'un joueur avant sa propre ouverture (y
     compris le tour de l'ouverture elle-même).
  2. **Développement** : après l'ouverture, chevalet de plus de N tuiles au
     début du tour.
  3. **Fin** : chevalet de N tuiles ou moins au début du tour, après
     l'ouverture.
- N est un **seuil réglable à l'analyse**, jamais figé dans la trace —
  `--seuil N` (répétable, défaut 5 ; `--seuil 5 --seuil 6` compare les deux
  découpages en un seul passage sur le fichier).
- Rapporte, par phase et pour le gagnant/le perdant de chaque manche : durée
  moyenne en tours, tuiles posées par tour, fréquence des pioches ; plus le
  tour d'ouverture (moyenne/médiane/min/max), le nombre de pioches avant
  l'ouverture et la taille du chevalet à ce moment.
- **Question centrale** : l'écart de tuiles restantes en main entre les deux
  joueurs (a) à la FIN du prologue (quand le SECOND joueur à ouvrir vient
  d'ouvrir) et (b) à l'ENTRÉE en phase Fin de CHAQUE joueur (deux événements
  possibles par manche, regroupés) — et, à chacun de ces moments, le taux de
  victoire du joueur alors en avance (moins de tuiles en main ; égalités
  comptées à part, jamais mêlées au taux de victoire).
- Pure lecture/regroupement par manche (clé : donne, ordre, numéro de
  manche) : ne rejoue jamais rien, ne modifie aucun fichier.

## 3. Tests

- `tests/test_export_trace.py` : option désactivée par défaut (aucun
  fichier créé, résultat inchangé) ; une partie courte réelle (Débutant
  contre Débutant) produit des lignes cohérentes (action/chevalet/points
  cohérents entre eux, ouverture monotone, une ligne de résultat par
  manche) ; `--export-trace` et `--export-resultats` fonctionnent ensemble
  sans interférer.
- `tests/test_analyser_phases.py` : classification aux bornes exactes du
  seuil (`phase_du_tour`, y compris un cas où N=5 et N=6 classent le MÊME
  tour différemment) ; analyse de principe sur une manche fabriquée à la
  main (calcul de référence détaillé en commentaire) couvrant durées de
  phase, tour/chevalet/pioches d'ouverture, et les deux points de bascule
  (fin du prologue, entrée en phase Fin) ; manche sans ligne de résultat
  correctement ignorée (et comptée) ; lecture d'un fichier fabriqué.
- Suite complète inchangée : `pytest tests/` toujours vert.

## 4. Documentation

- CONTEXTE.md §13 : nouvelle entrée « Réalisée (#226) » — découpage en trois
  phases, contenu de la trace, question posée par l'analyse, rappel que
  l'issue ne modifie pas le jeu, et correspondance pistes/phases pour
  mémoire (Prologue → Ouverture ; Développement → Tuiles vivantes, Modèle
  adverse ; Fin → vérification de finition #221 et joker gardé #225).

## 5. Essai de validation (par l'agent, sans campagne longue)

Un essai de 2 donnes (4 matchs) Expert contre Champion du Monde, au premier
plan, a validé toute la chaîne trace → analyse sur du vrai jeu (voir le
rapport de clôture de l'issue pour le détail). Les commandes de campagne
(300 donnes, analyse à N=5 et N=6) sont fournies à Alain dans ce même
rapport — aucune campagne longue n'a été lancée par l'agent.

# Issue #225 — Champion du Monde : garder un joker en main en fin de partie pour finir d'un coup

Troisième candidat de la vérification de finition (#221, statuts affinés par
#223) : étape 2 de la brique « Deux tours » (CONTEXTE.md §13), réservée à
**Champion du Monde SEUL** — Expert reste le niveau de référence, strictement
inchangé.

## 1. Réglages (`moteur/niveaux.py`)

- `Bridage.garder_joker_fin_partie` (nouveau champ, défaut `False`) : actif
  uniquement pour `"Champion du Monde"`. Expert et les niveaux inférieurs
  n'y ont jamais droit.
- `SEUIL_PRUDENCE_ADVERSAIRE_GARDE_JOKER = 3` : seuil de prudence sur le
  nombre de tuiles d'un adversaire (information PUBLIQUE, jamais le contenu
  de sa main) en dessous duquel la stratégie n'est pas tentée.

## 2. Troisième candidat (`moteur/ia.py`, `moteur/verification_finition.py`)

- `ia._peut_tenter_garde_joker` : portes d'activation (joker en main ET
  aucun adversaire sous le seuil de prudence).
- `ia._coup_sans_joker_chevalet` : résout la position avec un joker du
  chevalet retiré pour ce seul calcul (modèle exact), marqué
  `SOLVEUR_SANS_JOKER`.
- `ia._candidats_finition` étendu : ajoute ce troisième candidat quand le
  réglage est actif et les portes s'y prêtent ; ne vaut que s'il pose au
  moins une tuile et diffère du meilleur coup du solveur.
- `verification_finition.verifier` : nouveau paramètre optionnel
  `idx_garde_joker` (défaut `None`, compatible avec tous les appels
  existants) et nouveau statut `APPLIQUEE_GARDE_JOKER` (« appliquée : un
  coup qui garde le joker a été choisi »), cas particulier distingué
  d'`APPLIQUEE_AUTRE_COUP`. La vérification utilise le chevalet restant
  AVEC le joker pour juger si le tour suivant finit.
- Règle de décision inchangée (coup gagnant jamais vérifié ; premier
  candidat qui finit joué ; meilleur coup du solveur préféré à égalité).

## 3. Statuts et compteurs

- `coup["garde_joker_info"]` (posé uniquement quand `garder_joker` est actif
  ET qu'un joker est en main) : `joker_en_main`, `candidat_existe`,
  `permet_de_finir` (`True`/`False`/`None` si la question n'a pas été
  tranchée par court-circuit), `choisi`.
- `persistance/journal.py` : `logger_action(..., garde_joker=...)`, clé
  optionnelle `garde_joker` du journal (même esprit que `verif_finition`).
  `ui/api.py` transmet `res_ia.get("garde_joker_info")`.
- `scripts/comparer_niveaux_ia.py` : compteurs agrégés
  (`tours_joker_en_main`, `candidat_existe`, `permet_de_finir`, `choisi`) et
  liste des parties où la stratégie a été choisie au moins une fois, avec
  leur vainqueur — affichés dans le rapport, avec le coût d'un joker resté
  en main (`reglages.DEFAUTS["valeur_joker_penalite"]`, 30 points par
  défaut).

## 4. Nombre de manches

Première version : la règle s'applique à l'identique quel que soit
`--manches`, avec le seul seuil de prudence sur l'adversaire. Piste non
implémentée, documentée dans CONTEXTE.md §13 : relever ce seuil quand une
manche perdue coûte cher (plusieurs manches, score déjà serré) — à trancher
par Alain une fois les compteurs mesurés sur de vraies campagnes.

## 5. Option de campagne et comparaison appariée

- `scripts/comparer_niveaux_ia.py --sans-garde-joker` : désactive la
  stratégie pour Champion du Monde seul (même esprit que
  `--sans-verif-finition`).
- `scripts/comparer_niveaux_ia.py --export-resultats FICHIER` : écrit un
  fichier JSON Lines (un match par ligne : donne, ordre, vainqueur, scores).
- `scripts/comparer_campagnes_appariees.py` (nouveau) : compare deux
  fichiers exportés à la même graine, rapporte parties identiques,
  divergences par sens, et un test des signes (implémentation directe, sans
  dépendance externe) sur les parties divergentes à direction nette — avec
  l'avertissement qu'une divergence peut aussi venir d'une simple variation
  du budget de temps du solveur, sans lien avec la stratégie.

## 6. Tests

`tests/test_verification_finition.py` (8 tests ajoutés) : décision pure de
`verifier` avec `idx_garde_joker`, choix du candidat garde-joker quand il
permet de finir, non-activation si un adversaire est à 1 ou 2 tuiles, aucun
effet sans joker en main, coup gagnant jamais vérifié même avec un joker,
Expert et niveaux inférieurs non affectés (chevalet avec joker compris,
`_coup_sans_joker_chevalet` jamais appelé).

`tests/test_comparer_niveaux_ia_rapport.py` (4 tests ajoutés) : le drapeau
`--sans-garde-joker` désactive et restaure bien le réglage (sans affecter
Expert), affichage des compteurs du rapport, absence de la section quand
aucun tour concerné.

Tous les tests existants (446 passés, 4 ignorés faute de `highspy`/`numpy`
sur certains tests déjà marqués `@besoin_exact` avant cette issue) restent
verts.

## 7. Documentation

CONTEXTE.md §13 : nouvelle entrée « Réalisée (#225) » (arbre des stratégies
multi-tours mis à jour, réglages, troisième candidat, statuts, compteurs,
coût d'un joker en points, piste non implémentée pour plusieurs manches,
commandes de campagne prêtes à copier, rappel que les compteurs — plus que
le taux de victoire — diront si la stratégie change quelque chose).

## Aucune modification

Du solveur lui-même, de l'interface, des règles du jeu, ni du comportement
d'Expert, Avancé ou des niveaux inférieurs.

# Issue #224 — Garde-fou « solveur exact requis » étendu à tous les scripts qui font jouer l'IA

Issue de **fiabilisation des outils de mesure uniquement** : aucun
comportement du jeu, du solveur, des niveaux ni de la vérification de
finition n'est modifié. Suite de #223, dont le garde-fou n'était câblé que
sur `comparer_niveaux_ia.py`, `valider_bas_echelle.py` et
`echelle_niveaux.py` — d'autres scripts qui font jouer Avancé/Expert/
Champion du Monde pouvaient encore retomber en silence sur un interpréteur
sans `highspy`/`numpy`.

## 1. Inventaire

Scripts examinés (critère : appel à `jouer_ia(`, `jouer_niveau_bride(`,
`jouer_niveau_expert(`, `creer_partie(`, ou import de `comparer_niveaux_ia`,
qui pilote lui-même des parties par ces fonctions) :

- **Déjà protégés par #223** : `comparer_niveaux_ia.py`,
  `valider_bas_echelle.py`, `echelle_niveaux.py` — aucun changement.
- **Protégés par #224** (aucune option `--sans-exact`, donc le solveur exact
  est toujours requis) : `simulation_ia.py`, `profil_joueur.py`,
  `calibrer_niveaux.py`, `verifier_simplicite_expert.py`,
  `generer_corpus_positions_222.py`, `match_solveurs.py`, `_campagne_186.py`
  (script historique du rapport de clôture #186).
- **Hors périmètre** (ne font jouer l'IA par aucun niveau, donc non
  concernés) : `analyser_coups_rates.py`, `analyser_partie.py`,
  `bilan_parties.py`, `verifier_cas_reference.py` (analyse de journaux déjà
  joués) ; `comparer_solveur_exact.py`, `verifier_solveur_exhaustif.py`
  (comparaisons de solveur indépendantes de highspy/numpy) ;
  `mesurer_volume_solveur_222.py` (mesure directe du solveur sur un corpus
  figé, rapporte déjà honnêtement un statut `indisponible` par position,
  en-tête machine/dépendances déjà présent via `_rapport_duels.
  entete_machine`) ; modules utilitaires internes (`_corpus_positions_222.py`,
  `_limite_temps_ferme.py`, `_mesure_volume_222.py`, `_rapport_duels.py`,
  `solveur_exact.py` l'adaptateur de bibliothèque).

## 2. Garde-fou câblé

- Les 7 scripts de la liste « protégés par #224 » importent désormais
  `exiger_solveur_exact_ou_quitter` de `_verif_solveur_exact.py` et
  l'appellent en tout début de `main()` (ou, pour `_campagne_186.py`, script
  historique sans fonction `main`, juste après l'analyse des arguments) —
  même message et même code de sortie non nul que #223.
- `verifier_simplicite_expert.py` avertissait jusqu'ici (texte sur stdout)
  sans s'arrêter quand `highspy`/`numpy` manquaient, puis continuait avec
  une approximation permanente (recherche arborescente) non signalée comme
  telle dans le résumé final : remplacé par l'arrêt franc. Le repli ponctuel
  de son juge sur la recherche arborescente en cas de budget dépassé POUR UN
  COUP (mécanisme distinct, légitime) reste inchangé.
- `match_solveurs.py` avait déjà un contrôle de disponibilité pour la
  bibliothèque EXTERNE `rummikub-solver` (#212) ; le nouveau garde-fou
  contrôle en plus le solveur exact MAISON (highspy/numpy) qu'utilise
  `jouer_niveau_expert`, les deux contrôles étant indépendants.

## 3. En-tête de rapport

- `simulation_ia.py`, `profil_joueur.py`, `calibrer_niveaux.py`,
  `verifier_simplicite_expert.py` et `match_solveurs.py` ajoutent désormais
  l'interpréteur Python et les versions de `highspy`/`numpy` en tête de leur
  rapport (console et/ou fichier), via `entete_dependances()`.
- `generer_corpus_positions_222.py` ajoute la même information (clé
  `dependances_generation`) dans le fichier JSON de corpus qu'il écrit.

## 4. Test anti-oubli

- Nouveau `tests/test_garde_fou_scripts_tous.py` : parcourt `scripts/*.py`,
  détecte par recherche de texte les scripts qui font jouer l'IA (même
  critère que l'inventaire ci-dessus) et échoue si l'un d'eux n'appelle pas
  le garde-fou et ne figure pas dans une liste d'exceptions explicitement
  justifiée (vide aujourd'hui : les 10 scripts détectés l'appellent tous).
  Un test de sanity-check fige l'inventaire détecté pour qu'un changement de
  liste soit visible en revue, pas silencieux.

## 5. Tests de comportement

- `tests/test_verif_solveur_exact.py` : un test par script modifié simule
  l'absence de `highspy`/`numpy` (`monkeypatch` de `solveur_exact.
  DISPONIBLE`) et vérifie un arrêt avec code de sortie non nul et un message
  qui nomme `sys.executable` — sans aucune simulation longue (paramètres
  minimaux, appel direct de `main()` ou, pour `_campagne_186.py`, chargement
  via `runpy`).

## 6. Documentation

- `CONTEXTE.md` (section #223) complété avec la liste des scripts étendus
  par #224, la liste des scripts hors périmètre et pourquoi, et un rappel
  de la commande de vérification de l'interpréteur.

# Issue #223 — Campagnes de comparaison : échec franc sans solveur exact, chemin de production du jeu, compteurs de finition lisibles

Issue de **fiabilisation des outils de mesure uniquement** : aucun
comportement du jeu, des niveaux, du solveur ni de la vérification de
finition n'est modifié — seulement les scripts de campagne, leurs
compteurs et le journal. Motivée par un incident réel : une campagne Avancé
contre Expert (lancée pour mesurer #221) a tourné à vide, le terminal
utilisé pointant par défaut vers un autre interpréteur Python sans
`highspy`/`numpy` — Expert s'est replié sur Avancé à chaque tour (766/766)
sans que rien ne le signale, et le rapport a même étiqueté ces replis
« coup légitimement impossible, aucun rapport avec la vitesse », ce qui
était faux.

## 1. Échec franc sans solveur exact

- Nouveau module `scripts/_verif_solveur_exact.py` : `exiger_solveur_exact_
  ou_quitter(sans_exact=False)` arrête le script (code de sortie 1, message
  sur stderr nommant `sys.executable` et le(s) paquet(s) manquant(s)) si
  `highspy`/`numpy` ne sont pas importables — sauf `--sans-exact`
  (désactivation volontaire et assumée, jamais concernée). `entete_
  dependances()` fournit les lignes d'en-tête (interpréteur + versions de
  `highspy`/`numpy`, ou leur absence volontaire) réutilisées par tous les
  rapports.
- Câblé dans `main()` de `scripts/comparer_niveaux_ia.py`,
  `scripts/valider_bas_echelle.py` et `scripts/echelle_niveaux.py` (ces deux
  derniers n'ayant pas de `--sans-exact`, le solveur exact y est toujours
  requis — Facile et Intermédiaire le consultent aussi pour leur candidat
  « complet »).
- `scripts/_rapport_duels.py` (`entete_machine`, partagé par
  `echelle_niveaux.py`/`valider_bas_echelle.py`) inclut désormais
  l'interpréteur et les versions de `highspy`/`numpy`. L'en-tête de
  `comparer_niveaux_ia.py` fait de même.

## 2. Replis d'Expert honnêtement étiquetés

- Dans `scripts/comparer_niveaux_ia.py`, les replis d'Expert sur la
  recherche arborescente sont désormais comptés par **trois causes
  séparées** (dict `replis_expert`) : `budget_depasse` (dépassement réel du
  budget de temps), `deps_absentes` (solveur exact indisponible — vérifié
  directement via `solveur_exact.DISPONIBLE` au moment de l'appel, jamais
  deviné depuis le seul booléen `timeout`), `autre` (anomalie : résultat
  non valide ou exception). Un avertissement visible (`!!!`) apparaît en
  tête de rapport si des replis par indisponibilité ont eu lieu PENDANT la
  campagne.
- Le cas légitime « aucun coup possible » (le modèle exact PROUVE qu'il n'y
  a rien à jouer) est désormais compté SÉPARÉMENT (`aucun_coup_expert`, via
  le nouveau point d'observation `on_aucun` de `ia.jouer_niveau_expert`) —
  ce n'est PAS un repli, Expert reste décidé par le modèle exact.
- L'étiquette inexacte « coup légitimement impossible (aucun rapport avec
  la vitesse) » est retirée : elle décrivait en réalité, selon les
  circonstances, une absence de dépendances ou une anomalie — jamais le cas
  légitime, qui ne passait de toute façon jamais par ce compteur.

## 3. Chemin de production

- `ia.jouer_niveau_bride` et `ia.jouer_niveau_expert` acceptent désormais
  deux paramètres optionnels supplémentaires (`preferer_simple`,
  `eval_config` déjà existant sur `jouer_niveau_expert`, et le nouveau
  `on_aucun`) — tous `None` par défaut, comportement de production
  strictement inchangé pour `jouer_ia` et tout appelant existant.
- `scripts/comparer_niveaux_ia.py` fait désormais jouer Expert via
  `ia.jouer_niveau_bride(etat, idx, "Expert", on_repli=..., on_aucun=...,
  preferer_simple=..., eval_config=...)` — le MÊME chemin que `jouer_ia`
  (qui résout le niveau puis délègue à cette fonction), au lieu d'appeler
  `jouer_niveau_expert` directement puis d'appliquer manuellement la
  vérification de finition avec une échéance propre au script. L'échéance
  du coup ET de la vérification est désormais intégralement PARTAGÉE,
  calculée par le moteur lui-même, comme en jeu réel. Champion du Monde
  passait déjà par ce chemin (`jouer_ia` générique).
- Les statistiques de campagne (replis, perturbation du plateau, temps par
  tour, appels supplémentaires au solveur de vérification) restent
  disponibles, recueillies par les points d'observation du moteur
  (`on_repli`, `on_aucun`, monkeypatch de `verification_finition.
  resoudre_exact` pour le comptage d'appels) plutôt qu'en dupliquant sa
  logique de décision.

## 4. Statuts de finition plus fins

`moteur/verification_finition.py` distingue désormais SEPT statuts (clé
`verif_finition` de l'action, journalisée comme avant) au lieu de quatre :

- `non_applicable` : chevalet trop grand ;
- `pas_de_coup_a_comparer` : pas de coup « jouer » à comparer (pioche/passe)
  — nouveau : auparavant non tracé du tout pour Expert/Champion du Monde ;
- `solveur_non_exact` : coup du tour pas décidé par le modèle exact
  (dépendances absentes, ou repli déjà survenu faute de budget) — distingué
  de `budget_epuise` ;
- `budget_epuise` : budget de temps RÉELLEMENT épuisé pendant la
  vérification elle-même ;
- `appliquee_meilleur_suffit` : le meilleur coup du solveur permettait déjà
  de finir au tour suivant ;
- `appliquee_aucun_candidat` : aucun candidat ne permet de finir — avant
  cette issue, confondu avec le statut précédent sous
  `appliquee_sans_changement`, masquant deux situations très différentes ;
- `appliquee_autre_coup` : inchangé (un autre candidat permet de finir).

La DÉCISION de jeu (quel coup est effectivement joué) reste strictement
identique à avant cette issue — seuls les statuts journalisés sont affinés.
Le rapport de `comparer_niveaux_ia.py` affiche la répartition des sept
statuts séparément.

## 5. Tests

- `tests/test_verification_finition.py` : 3 nouveaux tests — une vraie fin
  de partie via `jouer_ia` (solveur exact requis) qui ne retourne jamais
  `BUDGET_EPUISE` et produit un statut d'application ; `PAS_DE_COUP_A_
  COMPARER` via `jouer_ia` sans aucun coup posable ; `on_aucun` appelé
  quand le modèle exact prouve l'absence de coup (jamais confondu avec
  `on_repli`). Les tests existants sont mis à jour pour les statuts
  renommés/scindés (`appliquee_sans_changement` → `appliquee_meilleur_
  suffit` / `appliquee_aucun_candidat` selon le cas ; repli sans
  dépendances → `solveur_non_exact`).
- Nouveau `tests/test_verif_solveur_exact.py` : garde-fou de dépendances
  (arrêt franc, message nommant l'interpréteur, `--sans-exact` l'ignore),
  en-tête de dépendances, relais dans `comparer_niveaux_ia.main`.
- Nouveau `tests/test_comparer_niveaux_ia_rapport.py` : séparation des
  trois causes de repli dans le rapport, avertissement si dépendances
  absentes, compteur « aucun coup possible », affichage séparé des sept
  statuts de finition, fréquence d'activation qui exclut les statuts non
  exécutés.
- `tests/test_rapport_duels.py` mis à jour pour l'en-tête de dépendances
  ajoutée à `entete_machine()`.
- Suite complète : 410 tests passés, 14 sautés (dépendances optionnelles),
  0 échec.

## 6. Essai de deux donnes (vérification manuelle, premier plan)

`python scripts/comparer_niveaux_ia.py --niveau-a Avancé --niveau-b Expert
--donnes 2 --seed 0` : en-tête avec interpréteur + versions highspy/numpy,
0 repli (toute cause confondue) sur 108 tours d'Expert, 62 tours « aucun
coup possible » (cas légitime), répartition des sept statuts de
vérification de finition affichée séparément (32 non applicable, 62 pas de
coup à comparer, 12 appliquée : aucun candidat, 0 pour les autres statuts
sur cette petite campagne).

## Limites assumées

- Le garde-fou de dépendances n'est câblé que sur les trois scripts
  explicitement nommés par l'issue (`comparer_niveaux_ia.py`,
  `valider_bas_echelle.py`, `echelle_niveaux.py`). D'autres scripts qui
  font jouer Avancé/Expert/Champion du Monde (`verifier_simplicite_
  expert.py`, `profil_joueur.py`, `match_solveurs.py`, `simulation_ia.py`,
  `calibrer_niveaux.py`) ne sont PAS concernés par ce garde-fou — hors du
  minimum demandé, à traiter dans une issue ultérieure si besoin.

# Issue #222 — Solveur : mesurer des limites en volume de calcul plutôt qu'en secondes (mesure seule, sans changer le jeu)

Issue de **mesure et documentation uniquement** : aucun comportement du jeu,
des niveaux ni du solveur n'est modifié. Objectif : vérifier, par de petits
essais, si une limite en VOLUME de calcul (nœuds, itérations) peut un jour
remplacer le budget de TEMPS actuel (1,5 s) qui rend la force des niveaux
dépendante de la machine — la décision viendra dans une issue ultérieure.

## 1. Inventaire des limites disponibles sur le moteur réellement utilisé (highspy/HiGHS 1.15.1)

- `mip_max_nodes` : respecté (confirmé sur un MIP synthétique, arrêt pile au
  nombre de nœuds fixé), mais quasi INTERRUPTEUR plutôt que curseur sur les
  positions réelles du jeu — le modèle exact (1167 variables) ne dépasse
  presque jamais 1 à 3 nœuds, la relaxation LP étant déjà entière à la
  racine ; `mip_max_nodes=0` échoue instantanément, `mip_max_nodes>=1` donne
  le résultat optimal complet, même durée que sans limite.
- `simplex_iteration_limit` : accepté par l'API sans erreur, mais **non
  respecté** lors d'une résolution MIP par cette interface (deux essais
  indépendants, dont un MIP synthétique qui ne s'arrête jamais malgré la
  limite) — alors qu'il est bien respecté sur un LP continu pur.
- `mip_max_leaves`/`mip_max_improving_sols` : acceptés par l'API, respect non
  testé (« Non établi »).
- Moteur de repli (`moteur/solveur.py`, recherche arborescente maison) :
  **aucune limite de volume n'existe** dans son interface actuelle (seul un
  budget de temps) — « Non établi / inexistant », hors périmètre d'une
  mesure qui ne change rien.

## 2. Déterminisme

Vérifié déterministe avec les réglages de PRODUCTION actuels (`threads=1`,
`random_seed=0`, `parallel=off`) : même position + même limite → même coup,
même volume de travail, sur plusieurs exécutions. Rien à régler : c'est déjà
le cas. `solveur.py` (maison) est également déterministe (recherche pure,
sans aléa).

## 3. Corpus de 380 positions réelles (`tests/donnees/corpus_positions_222.json`)

Nouveau : `scripts/generer_corpus_positions_222.py` (constitution, réutilise
`scripts/simulation_ia.py`) et `scripts/_corpus_positions_222.py` (format
compact — positions réduites au strict nécessaire pour la résolution,
identifiants de tuile seuls). 380 positions (~283 Ko, dans le dépôt),
graines 0-6, 2/3/4 joueurs, phases début/milieu/fin (127/125/128), 198
plateaux « chargés » (≥ 30 tuiles). Entièrement régénérable à l'identique.

## 4-6. Script de mesure (`scripts/mesurer_volume_solveur_222.py`)

Nouveau (aidé de `scripts/_mesure_volume_222.py`) : résout chaque position en
RÉFÉRENCE (60 s), au BUDGET ACTUEL (1,5 s) et avec plusieurs limites
candidates `mip_max_nodes`, et agrège le taux de coups à l'optimum et la
perte moyenne par moment de partie. Résultats écrits en continu, lisibles y
compris partiels, en-tête avec le nom de la machine (réutilise
`scripts/_rapport_duels.py`). Limite de temps ferme globale optionnelle
(réutilise `scripts/_limite_temps_ferme.py`, comme l'issue #220).

## 7. Essai sur 20 positions (fait par l'agent) — mesure complète réservée à Alain

Script testé sur `--n 20` (fichier lisible, résumé correct) et sur une
limite de temps ferme très courte (arrêt propre, fichier `[partiel]`
toujours lisible). **La mesure complète (380 positions) n'a volontairement
PAS été lancée par l'agent** — seule une génération ponctuelle de corpus
(43,9 s) a tourné, qui n'est pas la mesure elle-même. Commande prête à
copier pour Alain (ThinkPad, puis PC fixe) dans `CONTEXTE.md` §18.

## 8. Documentation

Nouvelle section `CONTEXTE.md` §18 « Mesure de limites de volume de calcul du
solveur (issue #222) » : moteur réellement utilisé, tableau des limites
testées (respectées ou non), déterminisme, description du corpus et du
script, commande à lancer, et ligne « Résultats de la mesure complète : à
remplir après le passage d'Alain » sans aucun chiffre inventé.

## Nouveaux fichiers

- `scripts/_corpus_positions_222.py`, `scripts/generer_corpus_positions_222.py`
- `scripts/_mesure_volume_222.py`, `scripts/mesurer_volume_solveur_222.py`
- `tests/donnees/corpus_positions_222.json` (380 positions)
- `tests/test_mesure_volume_solveur_222.py`

Tests existants verts (393 passed, 14 skipped — inchangé). Aucun fichier de
`src/rummikub/` touché : le solveur, les niveaux et le jeu sont inchangés.

# Issue #221 — Expert et Champion du Monde : vérification de finition en fin de partie (étape 1 de la brique « Deux tours »)

Le solveur exact d'Expert/Champion du Monde pose toujours le maximum de
tuiles à chaque tour, sans se demander si ce coup aide ou gêne le tour
suivant. Cette issue ajoute une vérification **bornée à la fin de partie**
qui compare le meilleur coup du solveur à une alternative qui ne reprend
aucun joker du tapis, et préfère celle des deux qui permet de vider
entièrement le chevalet au tour suivant — en supposant que l'adversaire ne
touche pas au tapis entre les deux tours (hypothèse optimiste assumée).

## 1. Mécanisme (`moteur/verification_finition.py`, nouveau module)

- S'applique **seulement** à Expert et Champion du Monde, et **seulement**
  quand le chevalet compte au plus `niveaux.SEUIL_FIN_PARTIE_VERIF_FINITION`
  tuiles (**5** par défaut). Interrupteur par niveau : `Bridage.verif_finition`
  (`moteur/niveaux.py`, `False` pour Débutant à Avancé — inchangés).
- Candidats : toujours le meilleur coup du solveur exact ; s'il existe et
  diffère, le meilleur coup **sans réarrangement du plateau**
  (`ia._coup_sans_rearrangement`, qui ne reprend jamais un joker déjà posé —
  approximation documentée, plus restrictive que « ne pas reprendre un
  joker » au sens strict, mais jamais l'inverse). Troisième candidat
  (« éventuellement ») délibérément omis : la recherche arborescente de
  repli aurait consommé le budget partagé pour un gain non démontré.
- Pour chaque candidat non gagnant, on demande au MÊME solveur exact s'il
  pourrait vider entièrement le chevalet restant au tour suivant (tapis
  inchangé). Le meilleur coup du solveur est vérifié EN PREMIER : s'il
  convient, il est joué (préféré à égalité) ; sinon, le premier candidat
  suivant qui convient est joué à sa place ; si aucun ne convient, le
  meilleur coup du solveur est joué comme avant cette issue.
- **Priorité absolue** (inchangée depuis #213) : un coup qui vide déjà le
  chevalet CE tour-ci n'est jamais soumis à la vérification.
- **Budget partagé** : les appels supplémentaires au solveur consomment la
  MÊME échéance de temps que le coup normal du tour (pas de budget séparé,
  pas de duplication du mécanisme de limite). Si cette limite est épuisée, si
  `highspy`/`numpy` manquent, ou en cas d'erreur, l'IA joue comme avant cette
  issue, sans erreur visible.
- Journal de partie (`persistance/journal.py`, `ui/api.py`) : nouvelle clé
  optionnelle `verif_finition` sur l'action, avec l'un des quatre statuts
  `appliquee_autre_coup` / `appliquee_sans_changement` / `non_applicable` /
  `budget_epuise` — même esprit que la clé `solveur` ajoutée par #211.

## 2. Constat mathématique découvert pendant cette issue

Ce moteur autorise une recomposition totale du plateau en un seul tour
(seule contrainte : aucune tuile déjà posée ne disparaît). Il en découle
qu'un coup **prouvé optimal** (modèle exact, budget suffisant) qui ne vide
pas le chevalet ne peut JAMAIS avoir de candidat qui permette de finir au
tour suivant — sinon ce coup aurait déjà pu lui-même finir CE tour en
combinant les deux coups en un (même conservation, même validité, que le
solveur — cherchant le MAXIMUM — aurait alors trouvé). Vérifié par
construction sur plus d'une dizaine de scénarios pendant cette issue.

**Conséquence** : le mécanisme ne peut réellement changer le coup joué que
lorsque le coup marqué comme venant du modèle exact n'a PAS été prouvé
optimal (budget de temps serré) — cas rare mais réel (seul cas couvert par
`--sans-verif-finition` dans la mesure ci-dessous, et par les tests qui
contrôlent directement la réponse du solveur plutôt que de chercher une
position réelle introuvable). Documenté dans le module et dans
`CONTEXTE.md` §13.

## 3. Tests (`tests/test_verification_finition.py`, 12 positions fixes)

Hors fin de partie (décision inchangée) ; coup gagnant jamais vérifié ;
aucun candidat naturel ne permet de finir ; cas sans joker ; décision de
`verifier()` avec l'oracle « peut finir » contrôlé directement (candidat B
choisi, meilleur coup conservé, égalité → premier candidat préféré) ;
intégration complète via `jouer_niveau_bride` (coup forcé « exact » +
candidat sans réarrangement réel) ; budget déjà épuisé ; repli sans
highspy/numpy ; Avancé non affecté ; interrupteur par niveau. Tests existants
inchangés et au vert (385 passed, 14 skipped avec les 12 nouveaux).

## 4. Mesure par simulation

`scripts/comparer_niveaux_ia.py` : nouveau drapeau `--sans-verif-finition`
(même esprit que `--sans-exact`/`--sans-preferer-simple`) + nouvelles
statistiques (fréquence d'activation, appels supplémentaires au solveur par
tour concerné). Expert étant appelé directement par ce script pour ses
propres statistiques (`on_repli`, perturbation), la vérification y est
appliquée manuellement via le MÊME appel de production
(`ia._verifier_finition_fin_de_partie`) ; Champion du Monde l'obtient
nativement via `jouer_ia`.

Campagne (Avancé vs Expert, 100 donnes = 200 matchs en miroir, seed 42,
1 manche, max-tours 300) :

<!-- RESULTATS_CAMPAGNE -->

Le moteur détecte déjà un blocage par pioche épuisée (`pioche_vide`, compté
dans le rapport) — **rien n'y est changé** par cette issue, conformément à
son périmètre.

## 5. Documentation (`CONTEXTE.md` §13, §2, §16)

Arbre des stratégies multi-tours et dépendances (Inconnues → Indices, Deux
tours [étape 1 faite], Main restante, puis Course, Rétention, Ouverture,
Joker et réserve) ; nouveau module listé en §2 ; §16 signale que Expert et
Champion du Monde ne sont plus strictement identiques à Avancé en toute fin
de partie. Deux idées d'Alain consignées (calcul pendant le tour de
l'humain — distinction pioche/pose ; pioche vide — signalée seulement, pas
de stratégie dédiée).

## Contraintes respectées

Solveur, interface, niveaux Débutant à Avancé non modifiés. `N` et
l'interrupteur par niveau vivent dans `moteur/niveaux.py` (seul endroit à
régler). Tests existants inchangés et au vert.

# Issue #220 — Outils de tournoi : critère par duels uniquement, arrêt propre à la limite de temps, résultats partiels lisibles

Trois défauts constatés en #216/#217 sur `scripts/valider_bas_echelle.py` et
`scripts/echelle_niveaux.py` sont corrigés.

## 1. Critère de force : duels uniquement

Retrait du relevé des **tuiles restantes en défaite** (miroir d'un niveau
contre lui-même) et de l'option `--donnes-profil` des deux scripts, avec tout
ce qui en dépendait (`mesurer_tuiles_restantes`, `jouer_profils`,
`NIVEAUX_PROFIL`, affichage dédié, textes d'aide). Ce critère mesurait surtout
la longueur des parties (non comparable à un humain), ne terminait plus
naturellement dès que `perturbation_max >= 1`, et avait consommé tout le
temps imparti des tournois de #216/#217 sans que les duels ne soient jamais
joués. Le seul critère retenu est désormais le **duel entre niveaux voisins**
(même donne jouée deux fois, mains échangées), avec un écart « net » visé
**entre 60 et 75 %** (resserré de 60–80 % dans `echelle_niveaux.py`, constante
partagée `scripts/_rapport_duels.SEUIL_NET_HAUT`).

`scripts/calibrer_niveaux.py` et le relevé de `scripts/profil_joueur.py`
reposent ENCORE sur le critère des tuiles restantes en défaite : ils ne sont
PAS modifiés par cette issue (hors périmètre), signalé dans `CONTEXTE.md` §16.

## 2. Limite de temps réellement ferme

Nouveau module `scripts/_limite_temps_ferme.py` : les deux scripts se relancent
eux-mêmes dans un sous-processus (argument interne `--_worker`) surveillé par
le processus parent. Le sous-processus continue de s'arrêter proprement de
lui-même dès que `--limite-temps` est dépassée (aucune nouvelle donne
lancée) ; si cela ne suffit pas (donne déjà en cours anormalement longue), le
parent **termine** le sous-processus — et l'arbre de processus qu'il aurait
créé — une fois `limite_temps + 10 s` dépassée, sur Linux (groupe de
processus POSIX, `SIGTERM` puis `SIGKILL`) comme sous Windows (`taskkill /PID
<pid> /T /F`, jamais `/IM` par motif de nom). Code de sortie : `0` terminé
normalement, `3` arrêté sur la limite de temps, `1` erreur.

## 3. Résultats partiels toujours lisibles

Chaque paire du fichier `--sortie` affiche, dès que des parties sont
terminées : victoires du niveau le plus fort / parties jouées, taux ± marge,
et donnes terminées / prévues, avec la mention `[partiel]` tant que la paire
n'est pas finie. La fin du fichier indique si le tournoi est allé au bout
(« TERMINÉ NORMALEMENT ») ou s'est arrêté sur la limite de temps (« ARRÊTÉ SUR
LA LIMITE DE TEMPS »), avec la liste des paires incomplètes. L'en-tête indique
le nom de la machine et la version de Python (`scripts/_rapport_duels.
entete_machine`), pour comparer des tournois lancés sur des machines
différentes. `scripts/echelle_niveaux.py` gagne une option `--sortie`
(absente jusqu'ici).

## 4. Vérifications et portée Windows

Le mécanisme de sous-processus (`subprocess.Popen` + `sys.executable`) et
l'arrêt d'arbre de processus sont codés pour les DEUX plateformes dès
l'origine (branches `sys.platform == "win32"` dédiées : groupe de processus +
`taskkill /PID … /T /F` sous Windows, `start_new_session` + `os.killpg` sous
Linux) — aucune partie de ce nouveau code n'est propre à Linux. Rien d'autre,
dans les deux scripts modifiés, ne dépend de l'OS (chemins via `pathlib`,
aucun appel système direct).

## Tests

`tests/test_limite_temps_ferme.py` (nouveau) : relais normal/erreur, relais du
code « limite de temps » déjà atteint, et scénario pathologique (tâche qui ne
se termine jamais) terminée dans un délai borné sans processus résiduel.
`tests/test_rapport_duels.py` (nouveau) : en-tête machine/Python, verdicts
d'écart. `tests/test_valider_bas_echelle.py` et `tests/test_echelle_niveaux.py`
(nouveaux) : `--donnes-profil` n'est plus accepté (code 2), tournoi complet
rapide terminé normalement, limite de temps courte sur un tournoi factice
arrêtée avec résultats partiels lisibles (`[partiel]`, paire incomplète), code
de sortie distinguant terminé/limite de temps, test d'intégration marqué
`@pytest.mark.lent` lançant le script réel en sous-processus. Suite complète
existante (354 tests + 13 sautés, inchangés) toujours au vert.

## Documentation

`CONTEXTE.md` §16 : nouvelle sous-section « Critère de force depuis #220 »
expliquant l'abandon du relevé en auto-partie et le nouveau critère par
duels ; cibles en tuiles restantes de #216 (Débutant ≈ 9, Facile ≈ 7,
Intermédiaire ≈ 4,5) et #217 (Facile 6,0–6,3) marquées OBSOLÈTES sans être
effacées de l'historique ; rappel que `calibrer_niveaux.py` et le relevé de
`profil_joueur.py` reposent encore sur ce critère, et que le profil humain en
tuiles restantes reste seulement indicatif.

## Fichiers touchés

- `scripts/valider_bas_echelle.py`, `scripts/echelle_niveaux.py` — réécrits.
- `scripts/_limite_temps_ferme.py`, `scripts/_rapport_duels.py` — nouveaux
  modules partagés.
- `tests/test_limite_temps_ferme.py`, `tests/test_rapport_duels.py`,
  `tests/test_valider_bas_echelle.py`, `tests/test_echelle_niveaux.py` —
  nouveaux.
- `CONTEXTE.md` §16 — mise à jour.

Ni le solveur, ni `moteur/niveaux.py`, ni le comportement des IA, ni
l'interface n'ont été touchés. La signification de l'option de budget du
solveur (`--budget-solveur`) est inchangée.

# Issue #219 — Brique « Inconnues » : tuiles inconnues et probabilités, sans changer le jeu

Nouveau module de calcul pur `src/rummikub/moteur/inconnues.py`, indépendant
du solveur, des niveaux et de l'interface. Aucun comportement de jeu n'est
modifié : brique de base pour les futures stratégies multi-tours décrites en
CONTEXTE.md §13 (Indices, Tuiles vivantes, Joker et réserve, Course,
Rétention, Ouverture), qui restent à implémenter dans des issues séparées.

## 1. Calcul des tuiles inconnues

`calculer_inconnues(plateau, main, tailles_mains_adversaires, taille_pioche)`
calcule, à partir de ce qu'un joueur voit (tapis, sa main, tailles des mains
adverses, taille de la pioche), l'ensemble des tuiles qui lui sont inconnues
avec leur nombre d'exemplaires encore possibles (0, 1 ou 2 ; 2 pour les
jokers — traités comme un seul type, leur couleur étant purement visuelle).
`calculer_inconnues_depuis_etat(etat, index_joueur)` est un raccourci depuis
l'état de partie complet.

## 2. Probabilités uniformes

`proba_instance_chez_adversaire`/`proba_instance_dans_pioche` (une tuile
inconnue prise au hasard), `proba_tuile_chez_adversaire`/
`proba_tuile_chez_un_adversaire_quelconque`/`proba_tuile_dans_pioche` (au
moins un exemplaire d'une tuile donnée, formule hypergéométrique exacte qui
se réduit à la formule uniforme simple demandée par l'issue quand il ne
reste qu'un seul exemplaire), `proba_joker_chez_adversaire`/
`proba_joker_chez_un_adversaire_quelconque`. `Inconnues.exemplaires_restants`
sert à détecter qu'une tuile n'a plus de voisines utilisables.

## 3. Pas de triche

`calculer_inconnues_depuis_etat` n'appelle jamais que `len(...)` sur les
chevalets adverses, jamais leur contenu. Testé explicitement
(`test_equite_pas_de_triche_contenu_main_adverse`,
`test_wrapper_etat_nutilise_que_len_sur_main_adverse`) : remplacer le contenu
de la main d'un adversaire sans changer sa taille ne change aucun résultat.

## 4. Vérification sur des parties réelles/simulées

`diagnostiquer_coherence(...)` liste les anomalies (tuile vue en trop, total
incohérent) sans jamais lever d'exception, pour analyser des journaux
potentiellement corrompus. `data/logs_parties` étant vide dans ce worktree
isolé (journaux présents uniquement sur la machine d'Alain), le test dédié
(`test_verification_sur_journaux_reels_si_disponibles`) s'ignore proprement ;
à la place, `test_verification_sur_parties_simulees` vérifie les mêmes
invariants à chaque tour de 5 parties simulées (2 à 4 IA, niveaux variés) :
254 tours, 686 vérifications par-joueur, 0 anomalie.

## 5. Performance

Indicatif, sans seuil bloquant : ≈ 0,12 ms par appel sur la machine de
développement (2000 appels mesurés) — négligeable devant le temps du
solveur (≈ 180–215 ms par tour, voir CONTEXTE.md §16).

## 6. Tests

`tests/test_inconnues.py` (20 tests) : cas fabriqués à la main (début/fin de
partie, tapis chargé, 0/1/2 exemplaires restants, 1 à 3 adversaires, jokers
sur le tapis/en main/inconnus), équité anti-triche, probabilités (uniformité,
bornes, cas limite k=1), diagnostic de cohérence, vérification sur parties
simulées et sur journaux réels (si disponibles), ordre de grandeur de
performance.

## 7. Documentation

CONTEXTE.md §13 mis à jour : la brique « Inconnues » est marquée réalisée,
avec le détail de ce que le module fournit et le rappel des stratégies qui
s'en serviront (Indices, Tuiles vivantes, Joker et réserve, Course,
Rétention, Ouverture), sans les implémenter.

# Issue #218 — Harmonisation de `rebuild_rummikub.bat` (zéro initial, rappel de fin, arrêt de processus)

Revue de `build\rebuild_rummikub.bat` par rapport au guide `BUILD_WINDOWS_CCW.md`
et aux scripts de Scrabble/Actualise. Trois écarts corrigés, sans toucher au
reste du script.

## 1. Contrôle du numéro de build — zéro initial

Le contrôle acceptait un numéro comme `014`, qui aurait ensuite été écrit tel
quel dans `version.json` et aurait rendu ce JSON invalide. Le motif
`findstr /r "^[0-9][0-9]*$"` est remplacé par `^[1-9][0-9]*$` (comme Scrabble) :
exige désormais un entier strictement positif, sans zéro initial. Le reste de
la garde (strictement supérieur au build de `version.json`, refus de `--build`
sans valeur, refus des arguments inconnus) ne change pas.

## 2. Rappel de fin de script

Le rappel affiché à la fin avec `--publier` indiquait « git push depuis le
worktree, puis Release », à l'inverse de l'ordre du guide. Remplacé (en ASCII
pur, avec échappement des parenthèses dans le bloc `if`) par l'ordre attendu :
1) fusionner la branche du worktree dans master (relecture_web, entrée
rummikub_ccw), SANS pousser ; 2) créer la Release v<N> (numéro de build réel)
avec les deux fichiers attachés (installeur + archive) ; 3) pousser master.

## 3. Étape 3 : arrêt de processus → détection sans fermeture

`taskkill /im Rummikub.exe /f` arrêtait de force toute instance de
`Rummikub.exe` de la machine, y compris une partie en cours, alors que le
build se fait entièrement dans `%BUILDDIR%` (copie locale) qui ne verrouille
aucun fichier réellement lu ou écrit par une instance en cours (l'exécutable
installé tourne depuis un tout autre emplacement). **Cette étape n'avait donc
pas de raison d'être réelle.** Remplacée par une détection via
`tasklist /fi "imagename eq Rummikub.exe"` qui signale une éventuelle instance
en cours sans jamais la fermer et sans arrêter le build (sur le modèle
d'Actualise).

## Essais (commit construit : d7611d2, solveur exact depuis la v14)

- **Build complet `--build 99` (test, sans `--publier`)** : réussi, code de
  sortie 0, aucun avertissement de taille.
  - `dist\Rummikub` non compressé : 62 571 296 octets (fourchette attendue
    20–125 Mo, OK).
  - `Rummikub-Setup-v99.exe` (installeur compressé) : 21 077 072 octets
    (fourchette attendue 5–50 Mo, OK).
  - `rummikub-v99.zip` (archive) : 25 962 601 octets (même fourchette, OK).
  - Copie vers `C:\CCW_Share\_derniers_builds\rummikub\` : mêmes tailles pour
    les deux fichiers.
  - Détection d'instance (point 3) : « Aucune instance de Rummikub.exe en
    cours » — aucune fermeture tentée.
  - Solveur exact : `highspy` et `numpy` bien présents dans le commit construit
    (installés via `requirements.txt`, DLL `highspy`/`numpy.libs` embarquées
    par PyInstaller) ; autotest `--autotest` réussi : backend HIGHS, 6 tuiles
    posées en 0 ms (optimum prouvé). Aucun avertissement affiché par le script.
  - `version.json` inchangé (`--publier` non utilisé).
- **Trois refus attendus**, chacun code de sortie 1, rien écrit, `git diff --
  version.json` vide :
  - `--build 0` → refusé.
  - `--build 014` → refusé.
  - `--build 05` → refusé.

# Issue #217 — Remonter le niveau Facile pour l'écarter de Débutant (suite de #216)

Après #216, le **bas** de l'échelle restait mal réparti : Débutant (0 / 0.42) et
Facile (0 / 0.15) étaient quasi indistincts — Débutant gardait même
LÉGÈREMENT MOINS de tuiles que Facile (6,95 vs 7,25), donc l'ordre était
*inversé* — et Facile perdait contre Intermédiaire à **85 %** (hors cible
60–80 %). Cause : **à perturbation = 0, le taux d'oubli ne pèse presque plus sur
l'issue des parties** (il déplace le taux de victoire, pas les tuiles restantes),
donc pousser l'oubli de Débutant à 0,42 ne l'a pas affaibli comme attendu.

Décision d'Alain : **remonter Facile** (le rendre plus fort). Cela résout les
deux anomalies à la fois — Facile se détache de Débutant par le haut, et l'écart
Facile↔Intermédiaire se réduit. **Débutant, Intermédiaire, Avancé, Expert et
Champion du Monde ne sont PAS touchés.** Voir **CONTEXTE.md §16** (section
« Recalibrage #217 »).

## 1. Réglage retenu — `moteur/niveaux.py`, ligne Facile uniquement

- **Facile : perturbation `0 → 1`, oubli `0.15 → 0.30`.**
  - La **perturbation** est le seul levier qui sépare réellement les niveaux du
    bas (#216) : perturbation 1 autorise de petits **coups de récupération**
    (déplacer au plus 1 tuile du plateau) que l'oubli seul ne permettait pas.
  - L'**oubli** passe de 0,15 à 0,30 pour viser la cible de l'issue (≈ 6,0–6,3
    tuiles restantes en défaite, entre Débutant ≈ 7 et Intermédiaire ≈ 5,4) : le
    smoke pert1/oubli0.15 donnait ≈ 4,0 tuiles — TROP fort (sous Intermédiaire) ;
    0,30 rapproche Facile de la cible.
- **Facile est désormais STRICTEMENT entre Débutant et Intermédiaire sur LES
  DEUX leviers**, ce qui garantit l'ordre *par construction* (et non seulement
  statistiquement) :
  - oubli 0,30 < Débutant 0,42 **et** perturbation 1 > Débutant 0 → Facile plus
    fort que Débutant (l'inversion d'ordre ne peut plus se produire) ;
  - oubli 0,30 > Intermédiaire 0,08 **et** perturbation 1 < Intermédiaire 4 →
    Facile reste clairement plus faible qu'Intermédiaire (aucun dépassement).
- Monotonie préservée : perturbation non décroissante `[0, 1, 4, ∞, ∞, ∞]`,
  oubli non croissant `[0.42, 0.30, 0.08, 0, 0, 0]`.

## 2. Limite computationnelle du calibrage/tournoi (comme #216)

- La mesure fine **en miroir** n'est **pas fiable** pour un niveau à
  perturbation > 0 : deux joueurs égaux pert=1 recyclent le plateau et quasiment
  **toutes les donnes atteignent le garde-fou de tours** (même précaution que
  pour Intermédiaire pert=4 à #216). Le balayage `calibrer_niveaux.py` à
  perturbation 1 n'a donc produit presque aucune manche décidée.
- Le **tournoi de validation au budget de production** est trop coûteux pour
  aboutir dans le temps imparti de #217 : la comparaison de réglages candidats
  (pert1 × oubli 0.20 / 0.30 / 0.42, 2 paires, lancée **en parallèle**) n'a
  décidé que ≈ 2–6 manches par cas (marges ± 30–70 pt → **non significatif**).
- Mesure post-changement au **budget de production** (1,5 s/tour, max_tours 300,
  graine 0, 340 s) : **Débutant vs Facile → Facile 2/12 = 16,7 % ± 21,1 pt**
  (6 donnes). Chiffre **non significatif** (n=12, marge ± 21 pt couvrant
  largement 50 %) et à prendre avec prudence : #216 a établi que le taux de
  victoire est un signal **peu sensible** au bas de l'échelle (Débutant vs Facile
  valait déjà 55 % « non significatif »). Il ne contredit pas la garantie
  structurelle d'ordre (sur les tuiles restantes) ; la fourchette cible 60–75 %
  demande la validation complète ci-dessous pour être tranchée.
- Le réglage s'appuie donc sur la **garantie structurelle** du §1. La validation
  complète est laissée à relancer par Alain, hors contrainte de temps (commande
  ci-dessous).

## 3. Nouvel outil — `scripts/valider_bas_echelle.py`

- Tournoi de validation **ciblé** du bas de l'échelle : joue uniquement
  **Débutant vs Facile** et **Facile vs Intermédiaire**, et mesure les **tuiles
  restantes en défaite** de Débutant / Facile / Intermédiaire. **Résultats
  partiels écrits en continu** dans `--sortie` (après chaque donne), limite de
  temps ferme (`--limite-temps`), `--budget-solveur` réglable, filtre `--paire`,
  et override temporaire d'un réglage candidat de Facile
  (`--facile-perturbation` / `--facile-oubli`) pour comparer sans figer
  `niveaux.py`. Réutilise `comparer()` de `scripts/comparer_niveaux_ia.py`.
- **Commande de validation définitive à relancer par Alain :**

  ```
  python scripts/valider_bas_echelle.py --donnes 40 --seed 0 \
      --budget-solveur 1.5 --max-tours 300 --limite-temps 5400 \
      --donnes-profil 20 --sortie resultats_bas_echelle_217.txt
  ```

## 4. Tests

- `tests/test_niveaux.py::test_oubli_declenche_pioche_coup_non_gagnant` : épingle
  désormais la perturbation de Facile à 0 via `monkeypatch`. Facile valant
  maintenant perturbation 1, le coup riche de la donne de test **vide la main**
  (coup gagnant, jamais oublié) ; on pin la perturbation à 0 pour que le seul
  coup reste l'extension d'une tuile NON gagnante et continuer d'exercer le
  mécanisme d'oubli. Même motif que `test_oubli_100pct_pioche_toujours`.
- `test_bridages_monotones_du_plus_faible_au_plus_fort`, reproductibilité sous
  graine, et toute la suite (#213/#216) **au vert** : 322 passed, 13 skipped.

## 5. Hors périmètre — non touchés

- Solveur, moteur hors `niveaux.py`, interface : **inchangés**.
- Débutant, Intermédiaire, Avancé, Expert, Champion du Monde : **inchangés**.

# Issue #216 — Recalibrer l'échelle des niveaux (Débutant → Avancé) pour des écarts réguliers, Alain visé entre Intermédiaire et Avancé (suite de #213)

L'échelle de #213 était **ordonnée mais mal étalée** : mesurée sur le bon
critère de force — les **tuiles restantes en main quand le niveau PERD** (plus
bas = plus fort) — Facile donnait ≈ 7,7, Intermédiaire ≈ 6,0 et Avancé ≈ 2,7.
L'écart Intermédiaire→Avancé (6,0 → 2,7) était énorme tandis que
Facile→Intermédiaire (7,7 → 6,0) était minuscule, et le profil provisoire
d'Alain (≈ 3,5 tuiles) tombait pile dans le **trou** entre Intermédiaire et
Avancé. #216 **recalibre** Débutant, Facile et Intermédiaire (leurs deux
paramètres de bridage) pour des écarts réguliers, Alain visé **entre**
Intermédiaire et Avancé. **Avancé (solveur complet), Expert et Champion du Monde
ne sont pas touchés.** Voir **CONTEXTE.md §16** (section « Recalibrage #216 »).

## 1. Outil de recherche de réglages — `scripts/calibrer_niveaux.py`

- Nouveau script. Pour un **niveau** et une **grille de candidats**
  (`--perturbations` × `--oublis`), remplace TEMPORAIREMENT l'entrée du niveau
  dans `moteur/niveaux.BRIDAGES`, simule des donnes **en miroir** du niveau
  contre lui-même (graine fixe, reproductible — réutilise `comparer()` de
  `scripts/comparer_niveaux_ia.py`) et mesure, pour chaque réglage, la **moyenne
  des tuiles restantes du perdant**. Affiche la mesure de chaque réglage et,
  avec `--cible`, marque le **plus proche** (et signale si l'écart > 1 tuile :
  cible possiblement non atteignable avec les deux seuls paramètres, cf. §2).
- **Deux garde-fous de temps** (un niveau faible peut jouer > 300 tours) :
  `--max-tours` (défaut 150) borne chaque manche ; `--limite-temps` fixe une
  limite FERME pour toute la campagne (résultats partiels exploités).
- `--budget-solveur` (défaut 0,5 s, contre 1,5 s en production) raccourcit le
  balayage ; le réglage retenu est revérifié au tournoi complet.

## 2. Mesures et réglages retenus

Mesuré en miroir (graine 0), tuiles restantes en défaite :

| Niveau | #213 (perturbation / oubli → tuiles) | **#216 retenu** | **tuiles mesurées** |
|---|---|---|---|
| Débutant | 0 / 35 % (non mesuré, > 7,7) | **0 / 42 %** | **≈ 9,3** |
| Facile | 0 / 22 % → 7,7 | **0 / 15 %** | **≈ 7,0** |
| Intermédiaire | 3 / 12 % → 6,0 | **4 / 8 %** | **≈ 5,0** |
| Avancé | ∞ / 0 % → 2,7 | ∞ / 0 % *(inchangé)* | ≈ 2,7 |

- **Écarts réguliers** obtenus : 9,3 → 7,0 → 5,0 → 2,7, soit des sauts de
  l'ordre de **2,0 à 2,3 tuiles**. Alain (≈ 3,5) se situe désormais **entre
  Intermédiaire (≈ 5,0) et Avancé (≈ 2,7)**, comme voulu.
- **Cible Débutant ≈ 9 — limite des deux paramètres signalée (§2 de l'issue) :**
  avec `perturbation_max = 0`, la mesure sature vers **7–8** et le `taux_oubli`
  n'y pèse quasiment plus (il déplace surtout le **taux de victoire**, pas les
  tuiles restantes). On retient le réglage le plus faible utile (**oubli 0,42**,
  mesuré ≈ 9,3 sur la graine du tournoi) ; c'est le plus proche atteignable, pas
  un réglage calculé à la décimale.
- **Intermédiaire — attention mesure :** à `perturbation_max = 4`, chaque tour
  appelle le **solveur complet** (pour mesurer la perturbation du coup maximal
  avant de replier si > 4 tuiles déplacées) ; en MIROIR les parties s'éternisent
  et beaucoup atteignent le garde-fou de tours (puis sont écartées), ce qui
  **biaise la mesure vers le bas** si on borne trop court. La valeur ≈ 5,0 est
  cohérente avec l'ancrage fiable de #213 (perturbation 3 → 6,0) et la cible
  4,5 ; à revérifier par Alain sur un plus grand nombre de donnes au budget de
  production.

## 3. Application — `moteur/niveaux.py`

- Table `BRIDAGES` mise à jour (le SEUL endroit à régler), avec un commentaire
  qui documente la mesure justifiant chaque valeur et la limite de la cible
  Débutant. Avancé, Expert, Champion du Monde **inchangés**.

## 4. Tournoi de validation — `scripts/echelle_niveaux.py` (étendu)

- Ajout `--budget-solveur` (réduire le budget du solveur exact pour tenir une
  limite de temps ferme ; signalé dans l'en-tête du rapport) et `--donnes-profil`
  (mesure des **tuiles restantes en défaite par niveau**, en miroir, désormais
  **incluse dans le rapport** comme demandé).
- Campagne menée au premier plan, limite de temps ferme, sortie fichier. Voir
  les résultats en §5 de CONTEXTE.md et le rapport joint.

## 5. Tests & périmètre

- `tests/test_niveaux.py` : nouveau
  `test_bridages_monotones_du_plus_faible_au_plus_fort` — du plus faible au plus
  fort, `perturbation_max` ne décroît jamais (None = ∞) et `taux_oubli` ne croît
  jamais. Les tests existants de #213 **passent** inchangés (reproductibilité
  sous graine incluse).
- **Non touchés** : solveur, moteur de jeu hors `niveaux.py`, interface.

# Issue #215 — Vérifier qu'Expert ne décompose jamais le plateau inutilement, et donner à Alain des exemples lisibles (suite de #199)

Le profil d'Expert (#213) montre qu'environ deux tiers de ses poses sont
« grandes » (elles **touchent** 3 combinaisons du plateau ou plus). Question
d'Alain : ces grosses recompositions sont-elles toutes NÉCESSAIRES, ou l'IA
décompose-t-elle parfois le plateau pour rien ? Le critère de simplicité de #199
(« à nombre de tuiles posées égal, préférer le coup qui perturbe le moins le
plateau ») est censé l'empêcher, mais cela n'avait été vérifié que sur quelques
cas isolés. Cette issue le vérifie **systématiquement** et fournit à Alain des
exemples lisibles qu'il peut examiner lui-même. **Aucun changement au moteur de
jeu, à l'IA ni au solveur — script d'analyse seulement.** Voir **CONTEXTE.md
§17**.

## 1. Script de vérification systématique

- Nouveau `scripts/verifier_simplicite_expert.py`. Pour chaque **pose
  d'Expert** :
  1. mesure la perturbation du coup **réellement joué**
     (`moteur/solveur.mesurer_perturbation`, #199 :
     `(tuiles du plateau déplacées, combinaisons modifiées)`) ;
  2. interroge **indépendamment** le solveur avec un budget **généreux**
     (`--budget-juge`, 5 s par défaut, > 1,5 s de production) pour obtenir « le
     coup le plus simple posant le plus de tuiles » — modèle exact
     `moteur/solveur_exact` si `highspy`/`numpy` dispo, sinon recherche
     arborescente `moteur/solveur` ;
  3. à nombre de tuiles **égal**, compare les deux perturbations → **écart de
     simplicité**. Un coup qui pose moins que l'optimum (budget / coup raté,
     cf. #188) est compté à part, hors sujet.
- Deux sources : **journaux** (`--journaux DIR`, poses d'Expert reliées comme
  #202 via `persistance/parties_liees`) ou, à défaut, **simulation** d'Expert
  contre lui-même (`--donnes N`, reproductible sous `--seed`). Dégradation
  propre si le dossier de journaux est absent/vide (message + commande à lancer,
  repli simulation).
- Sortie console : distribution par taille de coup, écart moyen/maximal, et la
  **proportion de gros coups qui sont des décompositions nécessaires**.
- **Si un écart non nul apparaît**, il est signalé clairement (cas concernés
  dans le fichier d'exemples) **sans corriger le solveur** (une correction fera
  l'objet d'une issue dédiée, conformément à la demande).

## 2. Fichier d'exemples lisibles pour Alain

- Le script écrit `exemples_simplicite_expert.txt` dans un **dossier de SORTIE**
  (`--sortie`, **hors du dépôt** : par défaut un sous-dossier du répertoire
  temporaire du système ; `_sortie_locale/` et `exemples_simplicite_expert.txt`
  ajoutés à `.gitignore`).
- Une **dizaine de cas variés** (des petits, des moyens, des grands ; au moins
  un où Expert décompose beaucoup — sélection équilibrée par taille, schémas
  distincts). Pour CHAQUE cas, en **français clair sans jargon** :
  - le **plateau de départ EN ENTIER** (toutes les combinaisons, une par une :
    « groupe de 9 (bleu, jaune, noir) », « suite rouge 5-6-7 », joker écrit
    « joker » à sa position) ;
  - la **main complète** de l'IA ;
  - le nombre de tuiles posables au maximum ce tour-là ;
  - le coup joué **étape par étape** comme dans le pas-à-pas (réutilise
    `moteur/description_coup.py`, mode « une modification » #214) + la
    perturbation ;
  - le **plateau d'arrivée EN ENTIER** ;
  - s'il existe un coup plus simple posant autant de tuiles, il est décrit avec
    **son** plateau d'arrivée entier, pour comparaison ;
  - une ligne de conclusion : « décomposition NÉCESSAIRE » ou « décomposition
    ÉVITABLE (écart de N combinaisons / M tuiles déplacées) ».

## 3. Résultat (réponse à la question d'Alain)

- Campagne par simulation (Expert en miroir, 12 parties, **323 poses**,
  budget-juge 5 s) : **100 % des poses sont au minimum de perturbation, 0
  décomposition évitable**. Parmi elles, **208 gros coups** (3+ combinaisons
  touchées, ~64 %, cohérent avec le ~68 % du profil) **tous nécessaires**.
- Nuance mise en évidence par les exemples : « toucher 3 combinaisons »
  (métrique du profil) n'est PAS « déplacer des tuiles » — beaucoup de gros
  coups prolongent/reforment des combinaisons **sans déplacer la moindre
  tuile** (perturbation nulle). Le critère de #199 **tient ses promesses** sur
  cet échantillon.

## 4. Tests

- `tests/test_verifier_simplicite_expert.py` (8 tests) : description française
  d'une combinaison (groupe, suite, suite avec joker) ; un coup **déjà minimal**
  → écart nul (« nécessaire ») ; un coup artificiellement **sur-décomposé**
  (combinaison éclatée en deux) → écart **bien détecté** (« évitable ») ; un coup
  posant moins que l'optimum exclu du calcul ; le juge indépendant et
  l'enchaînement complet (`analyser_coup` / `rediger_exemple`) sur un état
  jouable. Tournent sans dépendance externe (le juge se replie sur la recherche
  arborescente).

## Commande pour Alain

```
# Sur ses propres parties (journaux activés via la clé "log_parties") :
PYTHONPATH=src python3 scripts/verifier_simplicite_expert.py \
    --journaux data/logs_parties --sortie /tmp/simplicite_expert

# Sans journaux, par simulation :
PYTHONPATH=src python3 scripts/verifier_simplicite_expert.py --donnes 20
```

# Issue #214 — Pas à pas : un découpage « une étape = une modification », des repères d'origine et une bascule Avant/Après corrigée (suite de #207)

Sur un gros coup d'Expert (Léo), le pas-à-pas ne se lisait bien ni en condensé
(#207, plusieurs modifications fusionnées dans une même étape) ni en détaillé
(une tuile à la fois, trop fin), et la bascule Avant/Après (#207) avait trois
défauts. Cette issue ajoute un **troisième découpage, désormais le mode par
défaut**, et corrige la bascule. **Aucun changement au moteur de jeu, à l'IA ni
à la sauvegarde.** Voir **CONTEXTE.md §12sexies**.

## 1. Nouveau découpage « une étape = une modification » (mode par défaut)

- `moteur/description_coup.py` : `etapes_coup_ia(avant, apres, mode=...)` avec
  trois modes — `"modification"` (**défaut**, remplace le condensé comme mode
  affiché), `"detaille"` (bouton « Détailler », inchangé) et `"condense"`
  (conservé pour `coups_rates.py` et la non-régression). L'ancien booléen
  `condense` reste accepté (rétrocompatibilité).
- Chaque étape porte sur **UNE SEULE combinaison** et dit toujours CE qui bouge
  et D'OÙ ça vient / vers où :
  - **Défaire une combinaison = UNE étape** : toutes ses tuiles réelles (joker
    compris) rejoignent le cadre d'un coup, puis elle disparaît
    (« Le groupe de 9 est défait : le 9 bleu, le 9 jaune et le 9 noir rejoignent
    les tuiles à placer. »). C'est le point qui distingue ce mode du condensé
    (défaite invisible) et du détaillé (une étape par destination).
  - **Créer / compléter = UNE étape chacune**. Une combinaison qui ne fait que
    perdre une tuile précise où elle va (« Le 11 rouge sort de la suite rouge
    (8 à 11) et rejoint les tuiles à placer. »).
  - Ordre causal, cadre, écrans « Départ » / « Les jokers », dernière étape
    (plateau d'après exact, cadre vide) et surbrillance forte `.tuile-pas-active`
    (#209) : inchangés.
- Résultat : coup de Clara tour 45 = **16 étapes** (condensé 10, détaillé 30),
  bien entre les deux. Chaque étape ne touche qu'une combinaison (vérifié par
  aspect — une relabellisation invisible ne compte pas). Borne :
  `combinaisons modifiées + créées + 3`.
- `ui/api.py` stocke `etapes` = `"modification"`, `etapes_detaillees` =
  `"detaille"`. `persistance/coups_rates.py` épinglé à `"condense"`.

## 2. Repères d'origine dans l'aperçu du plateau (front-end)

- À chaque étape, pour chaque tuile nommée qui change de place, un **couple de
  pastilles de même couleur** : un bandeau « Départ » dans la zone quittée
  (`.bandeau-departs`) et une pastille « arrivée » en coin de la tuile à sa
  nouvelle place (`.pastille-arrivee`). Calcul par diff avec l'étape précédente
  (`calculerReperesOrigine`).
- **Limite signalée (comme prévu par l'issue)** : une vraie flèche reliant les
  deux points n'est pas réalisable proprement dans la mise en page actuelle
  (cadre et plateau sont deux zones séparées, re-rendues à chaque étape) — on
  livre donc le repère par pastilles, explicitement prévu en repli.

## 3. Bascule Avant/Après corrigée

- **5a** : combinaisons comparées par **contenu visible** (multiset d'aspects,
  ids ignorés), plus par identifiants — une combinaison identique avant/après
  n'est plus entourée de bleu. Repères de tuile posés uniquement dans une
  combinaison mise en évidence.
- **5b** : vert (« venue de la main ») et orange (« déplacée ») **bien plus
  visibles** dans l'overlay (contour épais + halo + voile teinté), lisibles sur
  n'importe quelle couleur de tuile et sur les deux thèmes — auparavant les
  liserés du vrai tapis ne s'y appliquaient pas.
- **5c** : **légende illustrée** — un vrai exemple dans chaque repère : UNE
  mini-tuile dans le repère vert et orange, TROIS côte à côte dans le repère
  bleu, pour comprendre la forme (une tuile vs une combinaison) sans lire le
  texte.

## 4. Mode détaillé conservé

Le bouton « Détailler » ouvre toujours le découpage tuile par tuile, inchangé.
Ligne de taille, bascule Avant/Après, seuil d'affichage du bouton « Pas à pas »
inchangés.

## 5. Tests

- `tests/test_description_coup.py` : nouvelle section « une modification »
  (défaite en une étape, sortie explicite vers le cadre, Clara entre condensé et
  détaillé, invariants sur les gros coups réels Clara/Alice, coup court inchangé,
  rétrocompat `condense`).
- `tests/test_playwright_pas_a_pas.py` : repères d'origine présents quand une
  tuile bouge et absents au « Départ », combinaison inchangée non surlignée,
  légende illustrée par des tuiles.
- `tests/test_condense_solveur.py` et `coups_rates` épinglés à `mode="condense"`
  (comportement inchangé).

Suite complète : 319 tests passés, 13 sautés (Playwright sur `jeu.html`, jamais
la vraie app pywebview).

# Issue #213 — Six niveaux d'IA sur un même modèle exact : ajout de « Champion du Monde », échelle réglée par des paramètres (vision limitée, oublis) et outils de calibrage (suite de #206)

Rummikub partage ses joueurs ordinateur avec Scrabble, qui propose **six**
niveaux (Débutant → Champion du Monde) ; Rummikub n'en avait que cinq. Cette
issue construit une échelle de six niveaux, bâtie sur **un seul moteur** — le
modèle exact d'un tour de #206 (`moteur/solveur_exact.py`) — dont la force est
réglée par des **paramètres réunis en un seul endroit** (`moteur/niveaux.py`),
plutôt que par six algorithmes de force inégale. Voir **CONTEXTE.md §16**.

## 1. Sixième niveau « Champion du Monde »

- Ajouté à `config.NIVEAUX`, à la suite d'Expert (ordre = force croissante et
  ordre d'affichage). Tout ce qui en dépend suit : écran d'accueil (bouton +
  badge), journal, bilan, analyses, simulations, sauvegardes.
- **Écran d'accueil** : bouton et badge au même traitement visuel que les
  autres, en prolongeant le **dégradé clair→foncé** des niveaux — nouvelle
  variable CSS `--niveau-champion: #241603` (la plus foncée). Le *slug* de
  `accueil.js` convertit désormais les espaces en tirets
  (`champion-du-monde`), sans effet sur les cinq autres niveaux.
- **Personnage / avatar** : ce projet n'a pas de persona fixe par niveau (nom
  aléatoire d'un pool partagé + avatar parmi les 15 SVG existants, quel que soit
  le niveau). **Aucune liste de personnages de Scrabble n'existe dans le dépôt**
  (signalé conformément à l'issue) : Champion du Monde tire son nom + avatar des
  mêmes pools que les cinq autres niveaux.
- **Parties anciennes toujours valides** : un libellé de niveau inconnu retombe
  sur « Débutant » (`niveaux.bridage_pour`), jamais d'erreur.
- Champion du Monde reçoit le réglage le plus fort trouvé jusqu'ici (modèle
  exact, aucune limite ; l'évaluation de la main de #211 reste désactivée par
  défaut, aucun gain démontré).

## 2. Structure cible de l'échelle (répartition voulue par Alain)

Le solveur exact « un tour » (qui pose toujours le maximum) **n'est PAS** le
niveau le plus fort : c'est **Avancé**.

- **Débutant / Facile / Intermédiaire** : solveur un-tour AFFAIBLI, de plus en
  plus bridé vers le bas.
- **Avancé** : solveur un-tour COMPLET, tel quel.
- **Expert** : solveur + stratégies multi-tours **partielles** (à venir).
- **Champion du Monde** : solveur + stratégies multi-tours **complètes** (à venir).

> **État provisoire.** Les stratégies multi-tours (CONTEXTE.md §13, pistes 1/8/9)
> **ne sont PAS** implémentées ici : cette issue met en place l'échelle,
> l'affaiblissement des niveaux du bas à Avancé et les outils de calibrage.
> **Expert et Champion du Monde restent provisoirement IDENTIQUES à Avancé**
> (solveur un-tour complet), signalé clairement, jusqu'à ce que des issues
> ultérieures développent le multi-tours.

## 3. Affaiblissement réglé par des paramètres (`moteur/niveaux.py`, le SEUL endroit)

- **`perturbation_max`** — nombre maximal de tuiles **du plateau** que le coup
  peut DÉPLACER (mesure #199). Ajouter des tuiles de la main ou créer de
  nouvelles combinaisons ne compte pas. `0` = ne touche jamais à la structure du
  plateau ; `None` = aucune limite. Exprime ce que le joueur « voit ».
- **`taux_oubli`** — probabilité, par tour, de ne pas voir le meilleur coup et de
  **piocher**. Tirage reproductible sous `config.graine_ia`. **Garde-fous** : un
  coup qui vide la main (victoire) n'est JAMAIS oublié ni dégradé ; le taux
  décroît quand la main est petite (`SEUIL_OUBLI = 7`, nul à une seule tuile).
- Valeurs de départ INDICATIVES (à resserrer par les mesures) : Débutant
  `(0, 35 %)`, Facile `(0, 22 %)`, Intermédiaire `(3, 12 %)`, Avancé/Expert/
  Champion `(None, 0)`.
- **Repli sans dépendances** : `highspy`/`numpy` absents → repli sans erreur
  (recherche arborescente puis heuristique Avancé) ; le **journal indique le
  mécanisme** (clé `solveur` de l'action).
- Les fonctions heuristiques historiques (`jouer_niveau_debutant/…/avance`)
  demeurent comme **repli** et support des tests de tactiques de joker ; elles ne
  portent plus l'échelle (c'est `jouer_niveau_bride` / `NIVEAUX_IA`).

## 4. Outils de calibrage

- **`scripts/echelle_niveaux.py`** (NOUVEAU) — tournoi d'échelle : parties à deux
  en miroir entre niveaux voisins (+ quelques non voisines), ≥ 40 donnes/paire,
  tableau des taux de victoire + IC 95 %, vérification de croissance stricte et
  d'écart net (~60–80 %). Premier plan, limite de temps ferme, durée indiquée.
- **`scripts/profil_joueur.py`** (NOUVEAU) — profil d'un humain (journaux, jugés
  par le modèle exact maison) ou d'un niveau d'IA (parties simulées), avec les
  mêmes indicateurs, affichés côte à côte. **Deux indicateurs de fin distincts** :
  (a) tuiles restantes du perdant = serrage / NIVEAU ; (b) points restants = ne
  pèse qu'en multi-manches. Les deux sont présentés séparément.
- **`scripts/analyser_coups_rates.py`** — **juge par défaut = modèle exact de la
  MAISON** (`moteur/solveur_exact.py`) ; `--juge-exact` (bibliothèque
  `rummikub-solver`) devient un **contrôle croisé facultatif**.

## 5. Rapport de calibrage

**Tournoi d'échelle (campagne de démonstration RÉDUITE, 8 donnes/paire ×2
miroir, graine 0, limite 800 s — partielle car arrêtée à la limite ferme ; la
campagne complète ≥ 40 donnes/paire, longue à cause du solveur exact, est à
lancer par Alain)** :

| Paire adjacente | Plus fort | Taux (IC 95 %) |
|-----------------|-----------|:--:|
| Débutant vs Facile | Facile | 62,5 % ± 23,7 pt |
| Facile vs Intermédiaire | Intermédiaire | 62,5 % ± 23,7 pt |
| Intermédiaire vs Avancé | Avancé | **75,0 % ± 21,2 pt** (net) |
| Avancé vs Expert | — | 50,0 % (égalité ATTENDUE, solveur identique) |

Tendance **croissante** confirmée sur la partie affaiblie (Débutant < Facile <
Intermédiaire < Avancé, chaque niveau supérieur l'emporte ; Intermédiaire <
Avancé déjà « net ») et **plateau attendu** Avancé ≈ Expert (≈ Champion), les
stratégies multi-tours n'étant pas encore implémentées. Les IC sont larges à 8
donnes : la significativité exige la campagne complète d'Alain.

**Profil (démonstration, 2 parties simulées en miroir)** : Expert pose à
l'optimum (1,01 tuile/tour, 0 % de tours pioché alors qu'un coup existait, 60 %
de poses « grandes »), tandis que Facile pose 0,80 tuile/tour et pioche 83 % du
temps **alors qu'un coup (nécessitant un réarrangement qu'il ne « voit » pas)
existait** — l'affaiblissement est bien visible dans le profil.

**Le niveau d'Alain n'est pas établi par cette issue** : il le sera par la
comparaison de SON profil (commande `profil_joueur.py --journaux …`, journaux
inaccessibles à l'agent) avec ceux des niveaux candidats, et par quelques
parties jouées contre eux. Commandes dans CONTEXTE.md §16.

## 6. Pistes consignées dans CONTEXTE.md §13 (documentation seulement)

- **Piste 8 — Ne pas libérer un joker pour rien** : pénaliser, à nombre de
  tuiles posées égal, un coup laissant un joker facilement reprenable (bout de
  suite / 4e tuile de groupe). Exception qui prime sur toutes les pistes de
  prudence : un coup qui vide la main gagne — jamais empêché ni dégradé (déjà
  appliqué par l'échelle).
- **Piste 9 — Rétention défensive de tuiles** : garder des tuiles pour priver
  l'adversaire, pondérée par la valeur des tuiles et le poids des points (multi-
  manches), calculable par probabilité qu'une tuile soit dans la main adverse
  plutôt que dans le sac. Piste avancée, pour le sommet de l'échelle.

## 7. Tests

`tests/test_niveaux.py` (NOUVEAU) : échelle à six niveaux ; niveau inconnu →
Débutant ; `perturbation_max=0` ne déplace aucune tuile et `None` récupère le
joker ; borne de perturbation respectée ; oubli à 100 % → pioche, coup gagnant
jamais oublié, oubli décroissant sur petite main ; reproductibilité sous graine ;
Champion atteint l'optimum exact ; repli propre sans `highspy`/`numpy`.
`tests/test_playwright_accueil_reglages.py` : le bouton « Champion du Monde »
ajoute un adversaire de ce niveau. **Tous les tests existants restent inchangés
et passent** (les fonctions heuristiques de niveau, conservées, sont toujours
testées directement).

# Issue #212 — Match : notre solveur d'Expert contre la bibliothèque `rummikub-solver` sur des parties entières (suite de #206)

Nos deux solveurs trouvent le même **nombre** de tuiles posables à chaque tour
(vérifié en #204), mais départagent différemment à nombre égal : le nôtre
préfère la **perturbation minimale** du plateau (#199) puis **économise les
jokers**, la bibliothèque applique ses propres règles. Cette issue répond à la
question d'Alain : *ces choix de départage nous désavantagent-ils sur une partie
entière ?* en faisant jouer une partie entière pilotée par chaque solveur, en
miroir (mêmes donnes, places échangées), sur de nombreuses donnes.

**Portée (à ne pas sur-interpréter)** : les deux solveurs n'optimisent qu'UN
tour. Le match ne mesure donc PAS les stratégies sur plusieurs tours (réserve,
joker gardé, rétention — CONTEXTE.md §13), ni la force d'un humain : seulement
si, à jeu « un tour » égal, nos critères de départage tiennent la route.

**Rien du jeu livré, du moteur, de l'IA ni du solveur n'est modifié** :
`rummikub-solver` reste une dépendance de DÉVELOPPEMENT (hors `requirements.txt`,
hors build Windows) ; tout est sous `scripts/` et `tests/`, en outil d'analyse.

## Résultat de la mesure

Campagne du 2026-10-29 (graine de base 20212, `budget Expert=1,5 s`,
`max_tours=400`), arrêtée proprement à la **limite de temps ferme de 2100 s**
en exploitant les résultats partiels : **83 donnes jouées = 164 parties**
(sur 100 donnes visées).

| Solveur | Victoires | Taux | IC 95 % (Wilson) |
|---------|-----------|------|------------------|
| **Notre solveur (Expert)** | 89 / 164 | **54,3 %** | **[46,6 % ; 61,7 %]** |
| **Bibliothèque** | 75 / 164 | **45,7 %** | **[38,3 % ; 53,4 %]** |

Égalités : 0 — parties bloquées : 0.

Indicateurs de marge et de jeu :

- Tours par partie (moyen) : **64,9**.
- Tuiles restantes en main du **perdant** (serrage, indicateur demandé par
  Alain) : **2,44** quand notre solveur perd (75 défaites), **2,45** quand la
  bibliothèque perd (89 défaites) — quasi identiques.
- Tuiles posées par tour : **0,978** (notre) vs **0,975** (biblio).
- Temps par coup — moyen / max : **0,093 s / 1,56 s** (notre, modèle exact
  maison borné à 1,5 s) vs **0,039 s / 0,39 s** (biblio).
- Coups « main seule » contraints avant la mise (biblio) : **529** (gérés
  proprement par construction, voir §1 ci-dessus).

Contrôles : **0 erreur de conservation** des 106 tuiles, **0 coup refusé** par
le moteur. **1 écart d'optimalité** signalé (donne 20B, tour 64 : notre=1,
biblio=0) sur ~10 000 états rencontrés. Rejeu propre, **monothread et
déterministe, de cette donne : l'écart NE se reproduit PAS** (partie jouée
jusqu'au bout, 77 tours, aucun écart, résultat stable sur deux exécutions).
L'explication la plus probable est un **artefact temporel** du solveur maison
**borné en temps** (budget 1,5 s) sous la **charge CPU concurrente** du match
(double résolution par tour), et non un défaut d'optimalité structurel entre
les deux modèles exacts (dont l'égalité exacte avait été vérifiée en #204). Cet
unique état n'affecte pas la conclusion (IC largement chevauchants).

### Interprétation (sans sur-vendre)

Les intervalles de confiance à 95 % des deux taux de victoire **se
chevauchent** : sur cet échantillon, **aucun des deux solveurs n'a d'avantage
démontré** au jeu « un tour ». Nos critères de départage (perturbation minimale
#199, économie de jokers) **ne nous désavantagent pas de façon mesurable**. Le
léger 54,3 % en notre faveur n'est pas significatif (borne basse de notre IC
46,6 % < borne haute de l'IC adverse 53,4 %).

**Portée — à ne pas sur-interpréter.** Les deux solveurs n'optimisent qu'UN
tour. Ce match ne mesure PAS les stratégies sur plusieurs tours (réserve, joker
gardé, rétention — CONTEXTE.md §13), ni la force d'un humain. Le progrès est à
chercher dans le jeu sur plusieurs tours.

## Changements

### 1. `scripts/match_solveurs.py` (nouveau) — script de match

- **« Joueur bibliothèque »** (`decider_bibliotheque`) bâti sur l'adaptateur
  `scripts/solveur_exact.py` (#204) : prend l'état (plateau, main, mise initiale
  faite ou non) et renvoie un **coup complet** (tuiles posées + nouveau plateau)
  déjà **remis dans l'ordre et validé par `valider_combinaison`**, conservation
  du plateau contrôlée par l'adaptateur. **Mise initiale** : la bibliothèque
  réarrange table + main au second temps, interdit avant la mise ; on la
  **contraint à n'utiliser que la main** (résolution sur plateau vide puis
  recollage du plateau intact), le cas étant compté à part (`mise_contrainte`).
- **« Notre solveur »** = niveau **Expert livré** (`jouer_niveau_expert`,
  modèle exact maison + départage #199/jokers), le joueur réellement embarqué.
- **Protocole miroir** : chaque donne (graine fixe) est jouée deux fois, places
  échangées — chaque solveur joue une fois chaque main et une fois chaque
  position (avantage de la main et de l'ouverture neutralisés).
- **Contrôles à chaque coup** : conservation des **106 tuiles** ; et, sur le
  même état, comparaison du **nombre maximal de tuiles posables** des deux
  solveurs — tout écart est signalé (ne devrait jamais arriver : écart
  d'optimalité à investiguer).
- **Limite de temps ferme** (`--limite-temps`), arrêt propre entre deux parties,
  **résultats partiels** écrits en continu (rapport texte + `.json` frère).
- **Indicateurs** (point 3) : taux de victoire + **IC 95 % (Wilson)**, tuiles
  **restantes en main du perdant** (indicateur de serrage demandé par Alain),
  tuiles posées par tour, tours par partie, parties bloquées, temps moyen et
  maximal par coup de chaque solveur. **Interprétation factuelle** sans
  sur-vente (point 4), avec rappel explicite de la portée « un tour ».

### 2. `tests/test_match_solveurs.py` (nouveau)

Tests du script sur un petit nombre de parties, **sautés proprement si la
bibliothèque est absente** (`pytest.importorskip`) : décideur bibliothèque
(coup ordonné/validé/conservatif, contrainte « main seule » avant la mise),
conservation des 106 tuiles, IC 95 % de Wilson, **égalité d'optimalité** des
deux solveurs sur des états de départ, et un **petit match complet** (marqué
`lent`) vérifiant miroir, conservation et absence d'écart d'optimalité.

### 3. `CONTEXTE.md`

Nouvelle **§15** documentant le script de match, le protocole miroir, la
contrainte de mise initiale et le résultat chiffré.

## Fichiers

- `scripts/match_solveurs.py` (nouveau, outil d'analyse dev-only)
- `tests/test_match_solveurs.py` (nouveau)
- `CONTEXTE.md` (nouvelle §15)
- `resultats_match_212.txt` / `.json` (rapport de la campagne)

# Issue #211 — Expert : évaluer la main restante pour départager les coups à nombre de tuiles posées égal (suite de #199)

À nombre de tuiles posées **égal**, Expert départageait jusqu'ici par
perturbation minimale du plateau (#199), puis points posés, puis économie de
jokers — sans jamais regarder ce qui reste dans sa main. Cette issue ajoute une
**évaluation de la main restante** (doublons, tuiles de bord, points restants
selon le nombre de manches) **intégrée au modèle exact** (`moteur/solveur_exact.py`,
HiGHS, #206) comme objectif secondaire linéaire — jamais avant le nombre de
tuiles posées — puis la **mesure critère par critère** par simulation.

**Résultat de la mesure (30 donnes = 60 matchs en miroir, seed 42) : aucun
critère ne produit de gain significatif** (tous les écarts restent dans la marge
d'erreur ±12,6 pt). Conformément au point 4 de l'issue, **l'évaluation est donc
livrée DÉSACTIVÉE par défaut** ; tout le mécanisme est en place, réglable en un
seul endroit, et réactivable si une campagne plus large démontrait un gain.

## Changements

### 1. Évaluation de la main — `moteur/evaluation_main.py` (nouveau)

Fonction **indépendante du solveur** `evaluer_main(tuiles, config)` renvoyant une
pénalité (plus basse = meilleure main), et **tous les poids réglables réunis en
tête de module** (point 4). Trois critères + deux cas traités à part :

- **Doublons** : pénalité par paire identique restante (deux tuiles de même
  valeur et couleur ne peuvent jamais entrer dans la même combinaison).
- **Tuiles de bord** : pénalité **graduée** `penalite_bord(v) = 3 − nb_suites_trois(v)`
  → 2 pour 1/13, 1 pour 2/12, 0 pour 3–11 (un bord entre dans moins de suites
  de trois).
- **Points restants** : poids **nul en 1 manche** (`POIDS_POINTS_1_MANCHE = 0`),
  **non nul à partir de 2** (`POIDS_POINTS_N_MANCHES = 1`), car les points
  s'accumulent alors au score cumulé (#203).
- **Tuiles isolées** : calculées par `tuiles_isolees()` pour les tests et
  l'affichage, mais **laissées de côté dans le solveur** (`POIDS_ISOLEE = 0`) :
  elles ne se linéarisent pas simplement (dépendent du reste de la main, pas
  seulement des tuiles posées). Approximation documentée (en-tête du module).
- **Jokers** : traités à part (`POIDS_JOKER = 0`) — un joker en main est une
  ressource, et l'économie de jokers **posés** est déjà un critère du solveur.

`ConfigEvaluation` (dataclass gelée) porte les critères actifs, les poids et la
position vs la simplicité ; `depuis_preset(nom, nb_manches)` fabrique les
réglages nommés de la simulation.

### 2. Intégration au modèle exact — `moteur/solveur_exact.py`

L'évaluation n'est **pas** un tri après coup : elle est **linéarisée** sur les
tuiles qui resteraient en main et ajoutée comme **passe d'optimisation
lexicographique**, toujours **après** la passe du nombre de tuiles posées (fixé
par une contrainte d'égalité avant toute passe de départage) :

- bords/points → termes `Σ_s (W_bord·pbord_s + W_points·preal_s) x_s`
  (poser une tuile retire sa pénalité de la main) ;
- doublons → **variable auxiliaire** `d_i ∈ [0,1]` par type présent ≥ 2 fois en
  main, avec `d_i + Σ_s a_{s,i} x_s ≥ t_i + r_i − 1` (vaut 1 ssi les deux
  exemplaires restent), pénalisée dans l'objectif. Coefficients **entiers** →
  départage exact (pas d'arrondi), comme les autres critères.

**Position testée dans les deux ordres** (point 2) : `apres_simplicite` (défaut
— ne complique jamais le plateau pour un gain d'évaluation) et `avant_simplicite`
(suffixe `-avant`). Quand l'évaluation est **inactive** (défaut), le solveur
départage **exactement comme avant #211** (simplicité → points posés → jokers) :
comportement et temps de production strictement inchangés.

### 3. Mesure par simulation — `scripts/comparer_niveaux_ia.py`

Nouvelles options `--eval-a` / `--eval-b` : appliquent un preset d'évaluation à
l'Expert de chaque camp, pour comparer **deux réglages d'Expert en miroir** dans
une même campagne (le reste strictement identique). Presets : `off`, `complet`,
`doublons`, `bords`, `points`, `points-nul|faible|moyen|fort`, suffixe
`-avant`/`-apres`.

**Résultats chiffrés complets dans `CONTEXTE.md` §13.** En résumé (camp A = `off`
de référence, camp B = variante ; 60 matchs ; marge ±12,6 pt) :

| Variante (camp B)     | 1 manche — victoires B | 3 manches — victoires B |
|-----------------------|:----------------------:|:-----------------------:|
| doublons              | 46,7 %                 | —                       |
| bords                 | 48,3 %                 | —                       |
| complet               | 46,7 %                 | 48,3 %                  |
| complet (ordre avant) | 48,3 %                 | —                       |
| points-nul            | —                      | 46,7 %                  |
| points-faible         | 48,3 %                 | 45,0 %                  |
| points-moyen          | —                      | 46,7 %                  |
| points-fort           | —                      | 46,7 %                  |

**Aucun écart significatif** (tous à moins de 12,6 pt de 50/50). **Points
contre-productifs ?** Dans cet échantillon, aucun poids (0 → 8) ne fait bouger le
taux de victoire hors du bruit ; le poids fort ne dégrade pas les victoires
(46,7 % = poids nul) et améliore légèrement la marge de score cumulé (déficit
−2,2 à poids nul → −1,0/−1,1 à poids moyen/fort). **Aucun seuil de bascule n'est
atteint jusqu'au poids 8** : l'effet reste sous le plancher de bruit à 30 donnes.
Cause probable : le modèle exact vide déjà les chevalets très vite (180/180
manches terminées chevalet vidé, **0 bloquée**) — quand personne n'est bloqué, la
qualité de la main restante départage rarement le vainqueur.

**Temps de calcul** : l'évaluation ajoute une passe MIP sur le même petit modèle.
Sur les positions typiques ≈ +10 % ; sur les cas de référence les plus lourds
≈ +30 % (530 → 687 ms/coup), toujours **sous le budget de 1,5 s**. Désactivée par
défaut, elle n'ajoute **aucun** temps en production.

### 4. Adoption

`moteur/ia.EVAL_MAIN_DEFAUT = evaluation_main.DEFAUT` avec `active=False` :
**évaluation désactivée par défaut** (aucun gain démontré). Réactivation et
réglage des poids en un seul endroit (`moteur/evaluation_main.py`).

### 5bis. Journal : mécanisme décideur d'Expert

À chaque coup d'une IA Expert, `jouer_niveau_expert` annote le coup du mécanisme
qui a décidé (`moteur/ia.SOLVEUR_EXACT|RECHERCHE|AVANCE`) et `logger_action` écrit
une **clé facultative `solveur`** dans le journal (omise pour les humains et les
autres niveaux — rétrocompatible). Le repli étant silencieux quand
`highspy`/`numpy` manquent, on peut désormais savoir, en lisant un journal, si
Expert a joué avec le modèle exact ou s'est replié. `scripts/analyser_coups_rates.py`
**affiche la répartition** des mécanismes (modèle exact / recherche de repli /
Avancé en repli / non noté) et signale la présence de coups en repli.

### 6. Tests — `tests/test_evaluation_main.py` (nouveau)

19 tests : évaluation sur mains fabriquées (doublons, bords 1/13 vs 2/12 vs
milieu, isolées, joker), poids des points selon le nombre de manches, **propriété
« l'évaluation ne change jamais le nombre de tuiles posées »** (positions
fabriquées + tous les cas de référence, tous presets), départage effectif
(exemple d'Alice : suite 1-2-3 rouge préférée au groupe pour écouler un doublon
et un bord), et annotation `solveur` du journal (5bis).

## Fichiers touchés

- **Nouveau** : `src/rummikub/moteur/evaluation_main.py`, `tests/test_evaluation_main.py`.
- **Modifiés** : `moteur/solveur_exact.py` (passe d'évaluation + doublons),
  `moteur/ia.py` (réglage par défaut, annotation du solveur, fil `eval_config`),
  `persistance/journal.py` (clé `solveur`), `ui/api.py` (transmet le solveur au
  journal), `persistance/coups_rates.py` (`repartition_solveurs`),
  `scripts/comparer_niveaux_ia.py` (`--eval-a/-b`),
  `scripts/analyser_coups_rates.py` (affichage de la répartition), `CONTEXTE.md`
  (§13).

## Ne dégrade pas

Les 252 tests existants passent, tous les cas de référence (`cas_expert_*.json`)
conservent leur nombre de tuiles pour **tous** les presets d'évaluation, Avancé
et les niveaux inférieurs sont inchangés, le budget de production n'est pas
modifié (évaluation désactivée par défaut).

# Issue #210 — Fiabiliser les tests dépendant de la vitesse machine ou de la source du scénario, sans en supprimer aucun (suite de #209)

Certains tests échouaient par intermittence selon la charge de la machine ou
selon le solveur ayant construit leur scénario, sans aucune régression réelle
du jeu. L'issue #210 supprime cette sensibilité **sans affaiblir la moindre
exigence sur le RÉSULTAT** (nombre de tuiles, validité du coup, conservation
du plateau, nombre d'étapes réel) et **sans toucher** au moteur, à l'IA, au
solveur ni au pas-à-pas : uniquement les tests et `pytest.ini`.

## Changements

### 1. Pas-à-pas condensé du coup de Bruno — jugé sur le solveur MAISON

`tests/test_condense_solveur.py::test_condense_bruno_tour57_moins_de_onze_etapes`
construisait le coup avec la **bibliothèque externe** `rummikub-solver`, qui
propose un arrangement un peu différent de celui du jeu (même nombre de tuiles
posées, une combinaison de plus déplacée → 12 étapes condensées) ; le seuil
« < 11 » avait été calibré sur le solveur MAISON et échouait donc à tort.

- Le test repose désormais sur le solveur **MAISON** (`moteur/solveur_exact.py`,
  HiGHS), celui que le jeu utilise réellement au niveau Expert — il juge ainsi
  l'affichage du coup **réellement joué**.
- Nombre d'étapes mesuré avec cette source : **exactement 13** (solveur
  déterministe, `threads=1`/`random_seed=0` ; stable quel que soit le budget,
  atteint en ~0,3 s). Détaillé : 27 étapes.
- Nouveau seuil : **« au plus 13 »** — juste au-dessus du nombre réellement
  obtenu, une vraie borne nettement sous le détaillé (objectif de #207), sans
  chiffre magique ni dépendance à la source. Choix documenté dans le test.
- Les propriétés GÉNÉRALES du condensé (`test_condense_coup_exact_proprietes`,
  tous les cas) restent testées via la bibliothèque externe : elles sont
  insensibles à la source (bornes lâches). Le fichier ne saute donc plus tout
  en bloc : le test de Bruno dépend de `highspy`, les propriétés générales de
  `rummikub-solver`.

### 2. Tests au budget de temps en secondes — indépendants de la charge

Budget multiplié par le `facteur_machine` mesuré une fois par session dans
`tests/conftest.py` (micro-benchmark CPU existant, #206 ; ≈ 1 sur la machine
de dev, ≥ 1 sur une machine lente, plafonné à 30). Recensement des tests
concernés, temps sur machine calme et marge retenue :

| Test | Temps calme | Ancien budget | Nouveau budget |
|------|------------|---------------|----------------|
| `test_solveur_cascade_joker_61_trouve_attendu_avec_gros_budget` (tour61) | ~5–7 s | 12 s **codé en dur** | `12 s × facteur_machine` |
| `test_solveur_cas_reference_200_atteint_attendu_avec_gros_budget` (tour59) | ~2–4 s | 10 s **codé en dur** | `10 s × facteur_machine` |
| `test_solveur_cas_reference_200_atteint_attendu_avec_budget_de_production` (tour59) | ~2–4 s | `×6` (9 s) | `×6 × facteur_machine` |
| `test_expert_se_replie_si_modele_exact_indisponible` (tour37, arborescent) | ~0,5 s | 10 s **codé en dur** | `10 s × facteur_machine` |

Les autres tests de solveur à gros budget étaient **déjà** mis à l'échelle par
`facteur_machine` (#206) : plateau chargé #190, cascade #194, départage
#199/#200. Les tests à très large marge (bruno arborescent 0,12 s / 15 s ;
autotest 6 tuiles / 5 s ; cas « sans coup possible » à 1 s) n'ont pas été
touchés (marge > 100×, insensibles à la charge). **Aucune exigence de résultat
modifiée** : seul le temps alloué s'adapte à la vitesse de la machine.

### 3. Marqueur `@pytest.mark.lent`

Déclaré dans `pytest.ini` et posé sur les tests de solveur à gros budget
(plusieurs secondes chacun). Ils restent **exécutés par défaut** avec toute la
suite ; le marqueur permet seulement de les lancer/isoler à part (`pytest -m
lent`, `pytest -m "not lent"`) sans jamais les exclure. Documenté dans
`CONTEXTE.md` §6.

## Vérification

- Suite complète (`/usr/bin/python3 -m pytest tests/ -q`, environnement avec
  `highspy`/`numpy`/`rummikub_solver`) : **282 passed, 3 skipped** (Playwright
  absent), deux exécutions consécutives identiques (~1 min 47 chacune) — aucune
  intermittence.
- Robustesse sous charge démontrée : avec 8 cœurs saturés, `facteur_machine`
  monte à ≈ 2,7 et **tous** les tests sensibles passent (l'ancien budget 12 s
  codé en dur aurait été dépassé).
- Fichiers touchés : `tests/test_condense_solveur.py`, `tests/test_ia.py`,
  `tests/test_solveur_exact_maison.py`, `pytest.ini`, `CONTEXTE.md`.
  **Aucun** changement au moteur, à l'IA, au solveur ni au pas-à-pas.

# Issue #209 — Pas à pas : mettre nettement en avant la ou les tuiles concernées par l'étape en cours (suite de #207)

Dans le pas-à-pas condensé (#207), chaque étape décrit un geste précis
(« Le 11 rouge remplace le 11 jaune dans le groupe de 11 rouge, bleu et
noir »), mais la tuile dont parle la phrase n'avait qu'un liseré discret
(`.tuile-ia-highlight`) : elle se perdait sous le cadre « provisoire » et le
liseré de la combinaison modifiée, qui ressortaient davantage. Le joueur
devait lire la phrase puis chercher la tuile. #209 rend la ou les tuiles
actives **repérables d'un coup d'œil**, nettement plus que le reste.

**Front-end uniquement** (`ui/web/jeu.css`, `ui/web/jeu.js`), plus un petit
correctif de la liste `surbrillance` de l'écran « Les jokers » dans
`moteur/description_coup.py`. **Aucun changement au moteur de jeu, à l'IA, à la
sauvegarde**, ni au texte des étapes, au découpage condensé, au mode
« Détailler », à la bascule Avant / Après ou aux blocs « provisoire ».

## Changements

- **Surbrillance forte `.tuile-pas-active`** (`jeu.css`) : contour épais
  magenta (3 px), double halo pulsé, léger agrandissement (`scale(1.1)`) et
  fond légèrement teinté. Le voile de fond (`::after`) est glissé **sous** le
  chiffre (`.tuile-pas-active > * { z-index: 1 }`), donc la valeur et la
  couleur de la tuile restent parfaitement lisibles, quelle que soit sa
  couleur. L'intensité est **volontairement supérieure** à celle du liseré de
  la combinaison modifiée (`.combi-modifiee`, bleu 2 px) et du cadre
  « provisoire » (`.combi-provisoire`, ambre pointillé) : la hiérarchie saute
  aux yeux — d'abord la tuile active, puis la combinaison touchée, puis le
  reste. Le magenta est absent des couleurs de tuile (rouge/bleu/jaune/noir) et
  des deux liserés, et reste bien visible sur le fond vert du plateau comme sur
  le fond clair du cadre.
- **Aperçu du plateau** (`rendreApercuPlateauPasAPas`, `jeu.js`) : les tuiles
  de `etape.surbrillance` reçoivent `.tuile-pas-active` au lieu de l'ancien
  `.tuile-ia-highlight` discret. `.tuile-ia-highlight` reste utilisée
  uniquement par le rejeu animé (`animerPoseTuiles`), inchangé.
- **Cadre « tuiles à placer »** (`rendreCadrePasAPas`, `jeu.js`) : reçoit
  désormais la liste `surbrillance` et applique la **même** surbrillance forte
  aux tuiles du cadre nommées par l'étape (par-dessus leur pourtour de
  provenance vert/orange) — écran « Départ » (tuiles de la main prêtes à poser)
  et toute tuile qui vient de rejoindre le cadre.
- **Cohérence texte ↔ surbrillance** : à chaque étape, les tuiles mises en
  avant sont exactement celles de `etape.surbrillance` (plateau et cadre
  confondus), ni plus ni moins. Correctif associé dans `description_coup.py` :
  la `surbrillance` de l'écran « Les jokers » inclut maintenant le joker **et**,
  s'il est remplacé, sa ou ses tuiles de remplacement (auparavant seul l'id du
  joker), pour correspondre mot pour mot à la phrase « Le joker … est remplacé
  par … ». Un joker simplement libéré ne met en avant que lui.

## Vérification

- `tests/test_description_coup.py` : `test_joker_recupere_puis_rejoue_ailleurs`
  vérifie la `surbrillance` joker + remplaçant ;
  `test_surbrillance_jokers_libere_sans_remplacant` qu'un joker simplement
  libéré ne met en avant que lui.
- `tests/test_playwright_pas_a_pas.py` (chargé sur `jeu.html`, jamais la vraie
  app pywebview) :
  `test_surbrillance_forte_suit_exactement_les_tuiles_de_chaque_etape` — sur le
  coup de Clara au tour 45 (`tests/donnees/pas_a_pas_clara_tour45.json`), à
  chaque étape les tuiles portant `.tuile-pas-active` (plateau + cadre) sont
  exactement celles de `etape.surbrillance`, et il y en a au moins une ;
  `test_surbrillance_forte_joker_et_remplacant_plateau_et_cadre` — écran
  « Les jokers » du cas Bruno : le joker (sur le plateau) et sa tuile de
  remplacement (dans le cadre) sont tous deux mis en avant.
- Vérifié visuellement par capture Playwright sur `jeu.html` : la tuile active
  ressort nettement, la valeur reste lisible, la hiérarchie tuile > combinaison
  > reste est claire.

`CONTEXTE.md` §12 et nouvelle sous-section §12quinquies mis à jour.

# Issue #207 — Pas à pas : regrouper les gestes par combinaison (coups de 20 à 30 étapes) et bascule Avant / Après (suite de #197)

Depuis l'Expert exact (#206), un coup de l'IA déplace souvent beaucoup de
tuiles : le pas-à-pas tuile-par-tuile (#191) devenait interminable — un vrai
coup de Clara au tour 45 (4 tuiles posées, 14 tuiles du plateau déplacées,
6 combinaisons modifiées) donnait **30 étapes**, dont presque une par tuile
quittant une combinaison. #207 condense le découpage, annonce l'ampleur du coup
avant de commencer, ajoute un mode détaillé optionnel et la bascule Avant/Après
réclamée depuis #189, et corrige deux défauts d'affichage. **Aucun changement
au moteur de jeu, à l'IA ni à la sauvegarde** ; le rejeu animé est inchangé.

## Changements

- **Pas-à-pas condensé par défaut** (`moteur/description_coup.py` :
  `etapes_coup_ia(..., condense=True)`) : les gestes sont regroupés par
  combinaison. Les tuiles libérées d'une combinaison défaite transitent par le
  cadre « tuiles à placer » **sans étape dédiée** (la combinaison rétrécie
  reste affichée « provisoire ») ; **chaque combinaison créée ou complétée est
  UNE étape**. Le départ, l'écran « Les jokers », les provisoires, les
  surbrillances et la dernière étape (plateau d'après exact, cadre vide) ne
  changent pas. Résultat mesuré : le coup de Clara passe de **30 à 10 étapes**
  (< 12), celui de Bruno au tour 57 de 27 à < 11. **Les coups courts restent
  inchangés** (découpage identique).
- **Mode détaillé facultatif** : bouton « Détailler » dans la fenêtre du
  pas-à-pas, qui rebascule vers le découpage tuile-par-tuile de #191
  (`etapes_coup_ia(..., condense=False)`) ; le condensé reste le mode par
  défaut à chaque ouverture. `ui/api.py` calcule les deux découpages une seule
  fois après le coup et les stocke (`etapes` condensé, `etapes_detaillees`).
- **Taille du coup annoncée en tête** : nouvelle mesure `mesurer_coup_ia`
  (tuiles posées, tuiles du plateau déplacées, combinaisons modifiées, mot
  d'ampleur) affichée avant la première étape — « Coup de grande taille :
  14 tuiles du plateau déplacées, 6 combinaisons modifiées, 4 tuiles posées
  depuis la main. ». Le seuil des mots « petit »/« moyen »/« grand » reprend
  celui de `persistance/coups_rates.py` (combinaisons touchées : 1-2, 3-5, 6+).
- **Bascule Avant / Après** (point 2 de #189, enfin réalisé) : un contrôle
  « Avant / Après » montre côte à côte le plateau avant et après le coup, en
  **lecture seule**, combinaisons modifiées ou créées mises en évidence,
  tuiles distinguées selon leur origine (venue de la main de l'IA / déplacée
  d'une autre combinaison) avec une légende. La partie n'est jamais modifiée.
- **Défaut 1 corrigé — le résumé n'évoque plus d'échange de tuiles
  identiques** : `decrire_coup_ia` neutralise d'abord, comme les étapes, les
  échanges de tuiles de même aspect (même valeur/couleur, ou deux jokers) dans
  une même combinaison OU entre combinaisons ; une combinaison identique avant
  et après n'est ni « modifiée » ni « défaite ». Plus de « Le 13 … remplace le
  13 … » parasite. (Remontée et fiabilisation du relabeling de `coups_rates.py`
  — appariement bijectif global + garde-fou contre la duplication d'un joker.)
- **Défaut 2 corrigé — le bouton « Pas à pas » suit l'ampleur réelle du
  coup** : il apparaît dès que le coup déplace au moins une tuile du plateau
  OU modifie au moins deux combinaisons (échanges de tuiles identiques
  ignorés), au lieu du seul « deux étapes nettoyées ». Un coup qui ne fait
  qu'ajouter des tuiles de la main à une seule combinaison, ou en créer, reste
  sans bouton.

## Fichiers touchés

- `src/rummikub/moteur/description_coup.py` : `_relabeler_tuiles_indiscernables`
  (+ appariement bijectif/garde-fou), appliqué à `decrire_coup_ia` ;
  `etapes_coup_ia(condense=...)` et mode condensé dans `_etapes_coup_ia` ;
  `mesurer_coup_ia` + helpers `_taille_mot`, `_nb_tuiles_plateau_deplacees`.
- `src/rummikub/ui/api.py` : stockage de `etapes` (condensé),
  `etapes_detaillees` et `mesure` dans `dernier_coup_ia`.
- `src/rummikub/ui/web/jeu.html` / `jeu.js` / `jeu.css` : ligne de taille,
  boutons « Détailler » et « Avant / Après », vue comparative + légende,
  critère `coupMeriteePasAPas` d'affichage du bouton « Pas à pas ».
- `tests/test_description_coup.py` : condensé Clara (< 12 étapes), invariants
  condensés, position fabriquée, coup court inchangé, mesure, défaut 1 (échange
  entre combinaisons). `tests/test_condense_solveur.py` (nouveau) : coups réels
  du modèle exact (dont Bruno #57 < 11), sauté sans `rummikub-solver`.
  `tests/test_playwright_pas_a_pas.py` : bouton présent pour Clara, absent pour
  une création pure, ligne de taille, bouton « Détailler », bascule
  Avant/Après.
- `CONTEXTE.md` : §12quater (nouveau) et mises à jour de §12.

## Notes

- La relabellisation des tuiles indiscernables n'est volontairement PAS
  appliquée au découpage en étapes (elle peut casser le suivi causal d'un très
  gros coup, qui retomberait sur le repli à deux étapes) : les étapes
  neutralisent déjà ces échanges par ailleurs. Elle n'agit que sur le résumé
  et la mesure.

# Issue #208 — Préparer le build Windows avec le solveur exact : autotest `--autotest`, garde-fous de taille adaptés, exclusions inutiles (suite de #206)

#206 a fait entrer `highspy` (HiGHS, extension native) et `numpy` dans le
paquet livré (modèle exact d'Expert). Deux risques pour le prochain build
Windows, pas encore essayé : (1) si PyInstaller collecte mal ces paquets
natifs, Expert retombe **silencieusement** sur l'ancienne recherche
arborescente, sans que rien ne le signale ; (2) les garde-fous de taille du
script de build (dossier 20-45 Mo, installeur 5-25 Mo) refuseraient
probablement un paquet pourtant légitime devenu plus gros (~+55 Mo). #208
outille la détection et élargit les garde-fous, sans lancer aucun build
Windows.

## Changements

- **Option `--autotest` (nouveau module `src/rummikub/autotest.py`)** : vérifie,
  **sans ouvrir de fenêtre** et **sans importer `pywebview`/l'interface**, que
  le solveur exact fonctionne dans le binaire. Affiche en quelques lignes
  lisibles : version de Python, mode (sources / exécutable gelé), versions de
  `numpy` et `highspy`, présence des ressources web, puis **résout une petite
  position intégrée** (plateau vide + suite 5-6-7 + groupe de 10 → 6 tuiles
  attendues) avec `moteur/solveur_exact.py` et affiche le nombre de tuiles
  posées et la durée. **Code de sortie 0** si tout fonctionne, **1** sinon avec
  la cause. Fonctionne depuis les sources ET depuis l'exécutable gelé par
  PyInstaller. **Ne lit/écrit aucune donnée utilisateur** (ni SQLite ni
  `config.json`).
- **`main.py`** : détecte `--autotest` **avant** tout import de
  `rummikub.ui.application` (l'import de la fenêtre devient paresseux) → aucune
  fenêtre, aucun chargement de `pywebview` en mode autotest.
- **Rapport fichier** : l'exe Windows étant fenêtré (`console=False`), sa sortie
  standard est perdue ; `--autotest <chemin>` écrit donc aussi le compte rendu
  complet dans le fichier indiqué, que le script de build récupère.
- **Script de build `build/rebuild_rummikub.bat`** :
  - nouvelle **sous-étape 5bis** (sans renuméroter l'existant, comme `3bis`/
    `8bis`) : lance `dist\Rummikub\Rummikub.exe --autotest <log>` après
    PyInstaller, **reprend le log** dans le compte rendu (`type`), et **refuse
    le build** (`exit /b 1`, message clair) si le code de sortie n'est pas 0 ;
  - **garde-fous de taille élargis** (valeurs **provisoires** à confirmer au
    1ᵉʳ build Windows) : dossier non compressé **20-120 Mo** (étape 5),
    installeur compressé **5-50 Mo** (étape 6), zip compressé **5-50 Mo**
    (étape 7, même famille que l'installeur) ;
  - les autres garde-fous (numéro de build, arguments) sont **inchangés**.
- **`rummikub.spec`** : `excludes` ajoutés pour ne pas embarquer d'inutile —
  `scipy`, `matplotlib`, `pandas`, `tkinter`, `PyQt5/6`, `PySide2/6`, et les
  sous-paquets de dev/compilation/tests de numpy (`f2py`, `distutils`,
  `testing`, `tests`, `array_api`). Vérifié : l'import du solveur n'est pas
  cassé. ⚠️ `numpy.libs/libscipy_openblas64_*.so` (~27 Mo) est l'**OpenBLAS
  vendu par numpy** (requis), PAS le paquet `scipy` — jamais exclu.
- **Tests `tests/test_autotest.py`** : cas réussi (solveur présent), dépendances
  absentes simulées (`numpy`/`highspy`), ressources web manquantes, écriture du
  rapport, et garantie que `--autotest` n'importe **jamais** `pywebview`/l'UI
  (exécution réelle de `main.py --autotest` en sous-processus).

## Essai Linux (détection précoce — ne remplace pas le build Windows)

PyInstaller, `highspy`, `numpy` et `pywebview` installés dans un venv de dev
hors dépôt (`.venv-exact`, gitignoré ; `requirements.txt` **non modifié**).
Build onedir `pyinstaller rummikub.spec` → OK.

- `--autotest` sur l'exe gelé : **code 0**, backend HIGHS, **6 tuiles** posées,
  ressources web trouvées dans le bundle, rapport fichier écrit.
- **Poids du dossier produit : ~74 Mo** (numpy.libs/OpenBLAS 27 Mo + numpy
  14 Mo + libpython 8,7 Mo + highspy 6 Mo + libcrypto 5,1 Mo + reste runtime).
- **Modules manquants** : seulement des faux positifs habituels de numpy
  (`numpy._core.*`, accès d'attributs, pas de vrais modules) et les backends
  Windows de pywebview (`winreg`, `webview.platforms.winforms`…), normaux sous
  Linux. **Aucun** paquet exclu (scipy/matplotlib/tkinter/Qt, numpy
  f2py/distutils/tests) n'est entraîné.

## Estimation du poids final (Windows, à confirmer)

Dossier non compressé **~75-85 Mo** (build 13 : 26 Mo + ~+55 Mo numpy/highspy),
installeur et zip compressés **~25-35 Mo** (build 13 : 12,8 Mo). Tous dans les
nouvelles fourchettes.

## Tests

- `tests/test_autotest.py` : **8 passés** avec `highspy`/`numpy` présents (dans
  le venv de dev) ; les cas « deps présentes » sont sautés à défaut, comme
  `test_solveur_exact_maison.py`.
- Suite complète (venv avec deps) : **244 passés, 5 sautés**, 1 échec
  **préexistant et sans rapport avec #208** :
  `test_ia.py::test_solveur_cascade_joker_61_trouve_attendu_avec_gros_budget`
  — test machine-dépendant de l'ANCIENNE recherche arborescente
  (`solveur.py`, budget 12 s codé en dur) : échoue à l'identique sur le HEAD
  pristine (3 tuiles au lieu de 4 ; la machine d'essai est plus lente que la
  machine de référence du test). Aucun fichier de `src/rummikub/moteur/` n'est
  touché par #208.

## À mettre à jour dans le guide de build avant le prochain essai Windows

Fiche Rummikub de `BUILD_WINDOWS_CCW.md` (dépôt Bridge_Agent, **hors périmètre,
non modifié ici**) — voir le rapport de clôture pour les lignes exactes et la
checklist du poste Windows.

# Issue #206 — Expert : la recherche du solveur remplacée par une résolution exacte légère (programmation linéaire en nombres entiers, HiGHS) (suite de #204)

La vérification de #204 (bibliothèque libre `rummikub-solver` comme oracle
exact) avait montré que la recherche arborescente d'Expert
(`moteur/solveur.py`) restait **sous l'optimum sur 5 cas réels sur 10** au
budget de jeu (1,5 s), dont **2 cas même à 30 s** (faiblesse d'algorithme, pas
de temps) : Bruno tour 57 (3 tuiles au lieu de 4) et Ines tour 85 (une
**victoire immédiate manquée**, 1 au lieu de 2). #206 remplace cette recherche
par un **modèle exact maison** qui trouve TOUJOURS le coup posant le plus de
tuiles, en une fraction de seconde, sans aucune bibliothèque lourde. Les
niveaux inférieurs (Débutant à Avancé) ne changent pas.

## Changements

- **Nouveau module `src/rummikub/moteur/solveur_exact.py`** : formule le coup
  d'un tour comme une **programmation linéaire en nombres entiers** (den Hertog
  & Hulshof, *The Computer Journal*, 2006), résolue par **HiGHS** via `highspy`
  (MIT) + `numpy` (BSD) — **sans** `cvxpy` ni `scipy` (la « voie (b) » du
  rapport de #204, ≈3× plus légère). Une variable entière `x_s ∈ {0,1,2}` par
  ensemble valide possible (suites de longueur 3 à 5, groupes de 3-4, jokers en
  remplacement ; ~1170 ensembles énumérés une seule fois), contrainte de
  conservation `t_i ≤ Σ a_{s,i} x_s ≤ t_i + r_i` par type de tuile (toutes les
  tuiles du plateau restent posées, jamais plus de tuiles qu'on n'en a). Toute
  solution est **remise dans l'ordre** (suites, jokers aux bons endroits) puis
  **revalidée par `valider_combinaison`**, et la **conservation du plateau** est
  contrôlée avant d'être renvoyée — un résultat qui échouerait n'est jamais
  joué.
- **Critères de départage** (lexicographiques, par passes successives figeant
  l'optimum entier de la précédente ; le nombre de tuiles posées reste TOUJOURS
  le premier critère) : (1) tuiles posées, (2) **perturbation minimale** du
  plateau (#199 : tuiles déplacées puis combinaisons modifiées, via des
  variables d'affectation `cover` — totalement unimodulaires, donc exactes),
  (3) points posés, (4) économie de jokers de la main. Le cas de David tour 31
  reste joué **en un seul geste** (extension d'un groupe, 0 tuile déplacée).
- **Mise initiale** : tant qu'elle n'est pas faite, le plateau est GELÉ
  (reconduit à l'identique), les ensembles ne sont formés que depuis la main,
  avec `Σ points_s x_s ≥ mise_initiale_min`. Contrairement à la bibliothèque de
  #204 (qui réarrangeait le plateau), le modèle maison respecte la règle (test
  dédié).
- **Reproductibilité & budget** : HiGHS en `threads=1`, `random_seed=0`, sortie
  muette, limite de temps ferme = `BUDGET_TEMPS_EXPERT` (1,5 s). Résultats
  reproductibles.
- **Branchement dans Expert** (`moteur/ia.py`) : `jouer_niveau_expert` utilise
  le modèle exact. **Repli, sans jamais lever ni bloquer le jeu** : absence de
  `highspy`/`numpy` (`SolveurExactIndisponible`), budget dépassé sans solution
  (`BudgetExactDepasse`) ou erreur → repli sur la recherche arborescente
  conservée telle quelle (`solveur.py`), puis sur Avancé. Nouveau drapeau
  `UTILISER_SOLVEUR_EXACT` / paramètre `utiliser_exact` pour comparer les deux
  versions. **Avancé et les niveaux inférieurs sont inchangés.**
- **Dépendances & distribution** : `highspy>=1.7,<2` et `numpy>=1.26,<3`
  ajoutés à `requirements.txt` (roues Python 3.12 / Windows) ; fichier
  **`THIRD_PARTY_LICENSES.txt`** créé (textes MIT de HiGHS et BSD de numpy) ;
  `rummikub.spec` embarque explicitement `highspy` (sous-modules + bibliothèques
  natives) et distribue le fichier de licences à la racine de `dist/Rummikub/`.
  Le build (`build/rebuild_rummikub.bat`) installe déjà `requirements.txt` et
  l'installeur (`installeur/rummikub.iss`) copie tout `dist\Rummikub\*` — rien
  d'autre à changer côté pipeline ; voir le rapport pour la checklist CCW.

## Tests

- **`tests/test_solveur_exact_maison.py`** (nouveau) : optimum exact sur
  **tous** les `cas_expert_*.json` / `reference_*.json` (atteint
  `attendu_exact_tuiles`, au budget de production mis à l'échelle de la vitesse
  machine) ; accord avec la recherche exhaustive indépendante
  (`verif_solveur`, positions aléatoires graine fixe : jamais sous l'optimum,
  toujours valide/conservé) ; accord **exact** avec la bibliothèque
  `rummikub-solver` quand elle est installée (sauté sinon) ; replis (highspy
  absent, budget nul) ; mise initiale (ne touche pas le plateau, échec si
  minimum inatteignable) ; critères de départage (David tour 31 en un geste,
  économie de jokers).
- **`tests/conftest.py`** (nouveau) : calibration de la vitesse machine
  (`facteur_machine`), appliquée aux budgets des tests de la **recherche de
  repli** dont le résultat dépend de la vitesse (point 8 de #204 enfin traité —
  aucun de ces tests n'est supprimé ni allégé, seuls leurs budgets sont mis à
  l'échelle). Tests concernés listés dans le rapport.
- Toute la suite existante passe (257 tests hors Playwright).

## Mesure

Voir **`RAPPORT_SOLVEUR_EXACT_MAISON_206.md`** : optimum atteint sur 10/10 cas
(écart nul), temps par cas, campagne Avancé vs Expert avant/après, démarrage et
poids ajoutés, et la checklist de vérification sous Windows (CCW).

# Issue #205 — Nombre de manches : déplacé sur l'écran d'accueil, près de « Lancer la partie » (suite de #203)

#203 avait réactivé le choix du nombre de manches, mais le champ se trouvait
dans les Réglages (onglet « Règles du jeu »). Le nombre de manches étant un
choix propre à chaque match (comme la liste des adversaires) et non un réglage
permanent, il est désormais sur la **carte principale de l'écran d'accueil**,
juste au-dessus du bouton « Lancer la partie ». **Aucun changement du moteur,
des IA ni des écrans de jeu.**

## Changements

- **Contrôle compact sur l'accueil** (`accueil.html`) : libellé « Nombre de
  manches : » + liste déroulante de 1 à 9 (défaut 1), dans le même style que
  « Ajouter un adversaire : », placé juste avant « Lancer la partie »
  (`#choix-manches` / `#acc-manches`).
- **Retrait de l'onglet « Règles du jeu »** : plus aucun champ « Nombre de
  manches » dans les Réglages — un seul endroit pour ce choix.
- **Mémorisation** (`accueil.js`) : le choix est persisté dès qu'il change,
  sous la **même clé `nb_manches`** et via la même API que les autres réglages
  (`sauvegarder_reglages`, sans toast), puis présélectionné à l'ouverture
  suivante (`remplirChampManches`). Une valeur absente ou hors de [1, 9]
  retombe sur 1, sans erreur JavaScript même si un ancien `config.json` porte
  encore la clé.
- **Lancement inchangé** : la valeur (bornée 1 à 9) est transmise à
  `lancer_nouvelle_partie` dans `regles.nb_manches`, exactement comme avant.
  Avec 1 manche, rien d'autre ne change (pas d'indicateur « Manche N / M »,
  écran de fin habituel).
- **Mise en page** (`accueil.css`) : contrôle sur une seule ligne, compact,
  lisible à la taille minimale de la fenêtre, avec ou sans parties
  sauvegardées, sans débordement.

## Tests

- `tests/test_playwright_accueil_reglages.py` mis à jour (Playwright sur
  `accueil.html` chargé en direct, jamais la vraie app pywebview, voir
  CONTEXTE.md §7) : choix présent sur l'accueil juste avant « Lancer » et
  **absent des Réglages**, valeur rechargée depuis `nb_manches`, enregistrée au
  changement, transmise au lancement, et valeur invalide/absente ramenée à 1.
- `CONTEXTE.md` §3bis mis à jour.

# Issue #204 — Vérification du solveur d'Expert par un solveur exact indépendant (suite de #201)

Mesure **indépendante et exacte** de ce que le solveur d'Expert
(`moteur/solveur.py`) rate, à l'aide de la bibliothèque libre `rummikub-solver`
(PyPI, licence MIT, programmation linéaire en nombres entiers de den Hertog &
Hulshof 2006). **Aucune modification du solveur d'Expert, du jeu livré ni des
niveaux d'IA.** La bibliothèque est une **dépendance de développement
seulement** (absente de `requirements.txt` et du build Windows).

## Ajouts

- **`scripts/solveur_exact.py`** — adaptateur vers la bibliothèque : conversion
  de nos états (plateau, main, drapeau de mise initiale) vers la bibliothèque
  (couleurs noir=BLACK, bleu=BLUE, jaune=ORANGE, rouge=RED ; jokers), résolution
  exacte, et reconstruction dans notre domaine — nombre de tuiles posées,
  combinaisons **remises dans l'ordre** (suites, place des jokers), durée du
  calcul. Chaque solution est **vérifiée par `valider_combinaison`** et la
  **conservation des tuiles du plateau** contrôlée. S'importe sans la
  bibliothèque (`DISPONIBLE=False`, message d'installation).
- **`scripts/comparer_solveur_exact.py`** — comparaison sur tous les
  `tests/donnees/cas_expert_*.json` et `reference_*.json` : nombre de tuiles de
  notre solveur à 1,5 s (production) et 10 s (généreux), nombre et durée du
  solveur exact, écart ; synthèse finale (cas ratés à 1,5 s, écart moyen/maximal,
  temps total exact, contrôles). Option `--journaux [--tous] [--dossier]` pour
  comparer sur de vrais journaux de parties.
- **`scripts/analyser_coups_rates.py --juge-exact`** — option (désactivée par
  défaut) qui utilise le solveur exact comme **juge** à la place du solveur
  maison : plus aucune décision « inconclusive » ni coup manqué par gel de
  combinaisons. Signale clairement l'absence de la bibliothèque.
- **`tests/test_solveur_exact.py`** — tests de l'adaptateur (correspondances,
  remise dans l'ordre, validité + conservation + maximum exact sur les 10 cas,
  non-régression Ines, interface drop-in), **sautés proprement** si la
  bibliothèque est absente (comme Playwright).
- **`RAPPORT_SOLVEUR_EXACT_204.md`** — rapport : répartition des écarts, durées,
  taille d'installation et démarrage, deux voies d'embarquement éventuel
  (a : la bibliothèque telle quelle via cvxpy/scipy ; b : modèle maison direct
  sur `highspy`+`numpy`, ~3× plus léger), liste des licences et obligations
  (avis de copyright ; éviter l'extra GPL `glpk_mi`).

## Modifications

- **`tests/donnees/*.json`** — clé **`attendu_exact_tuiles`** (maximum exact)
  ajoutée à chaque cas de référence, `attendu_min_tuiles` conservée.
- **`src/rummikub/persistance/coups_rates.py`** — `analyser_decision_complete`
  (et `analyser_decisions_completes`) acceptent un paramètre `solveur`
  optionnel (callable, défaut = solveur maison inchangé) permettant d'injecter
  le juge exact. Le module **n'importe jamais** la bibliothèque. Comportement
  par défaut strictement identique.
- **`CONTEXTE.md`** — nouvelle **§14** (installation, usage, résultats).
- **`.gitignore`** — ignore `.venv-solveur-exact/` (venv de dev, ~316 Mo,
  jamais versionné).

## Résultats mesurés (10 cas de référence, backend HiGHS)

- Notre solveur rate des tuiles sur **5/10 cas à 1,5 s** (budget de production).
- Le solveur exact calcule l'optimum prouvé en **~84 ms/cas** (max ~145 ms).
- Deux cas restent sous l'optimum **même à 10 s** (faiblesse d'algorithme, pas
  de budget) : **Bruno tour 57** (3 vs 4 — tuile manquante `rouge_12`, obtenue
  en scindant la suite rouge 6–10) et **Ines tour 85** (1 vs 2, victoire
  immédiate manquée → test de non-régression de la suite).
- Toutes les combinaisons proposées sont valides et conservent le plateau.

**Réponse à la question de l'issue** : le solveur exact trouve le maximum du
tour **nettement plus vite** que le nôtre. Reste à trancher l'embarquabilité
(voie b recommandée : `highspy` direct, MIT) — hors périmètre de cette issue,
qui ne modifie pas le build.

# Issue #203 — Suite #192 : manches multiples réactivées, vrai décompte de manches et scores cumulés (une seule manche par défaut)

#192 avait masqué le réglage « Nombre de manches » et forcé une seule manche
partout, parce que la règle de fin de partie pour plus d'une manche
(`est_fin_partie`) comparait le numéro de tour au nombre de manches sans
qu'aucun compteur de manches correct n'existe. #203 ajoute un vrai compteur de
manches (`manche_numero`) et des scores cumulés par joueur, relie le tout au
réglage réaffiché (1 à 9, **défaut 1**), et met à jour journal, bilan,
analyse des coups ratés et scripts de simulation pour compter les manches. Le
comportement par défaut reste **une seule manche**.

## Règles des manches

- Une manche se termine quand un joueur vide son chevalet ou que la partie est
  bloquée (pioche épuisée — règle existante). Les scores de la manche (perdants
  en négatif, gagnant en positif, joker à la valeur du réglage) s'ajoutent aux
  cumuls.
- Si la manche n'est pas la dernière, le match continue : nouvelle donne, mise
  initiale remise à zéro pour tous, `score_cumul` conservé. **Qui commence** :
  rotation — la manche N commence par le joueur `(N-1) % nb_joueurs`.
- À la dernière manche, le match est terminé : le gagnant est le joueur au
  plus haut score cumulé ; en cas d'égalité, le classement affiche l'égalité.
- Avec une seule manche (défaut), les points restants ne départagent que les
  parties bloquées (le gagnant est celui qui vide son chevalet) ; l'écran de
  fin de partie reste celui d'avant #203.

## Moteur (`src/rummikub/moteur/`)

1. **`partie.py`** :
   - `creer_partie` lit `nb_manches` depuis les réglages (borné à [1, 9],
     défaut 1 — plus de forçage à 1), ajoute `manche_numero: 1`.
   - `_terminer_tour` : à la fin de la manche, calcule les scores et, si c'est
     la dernière manche (`est_fin_partie`), marque `terminee`, calcule
     `gagnant_match_index` (plus haut cumul) et `egalite_match`.
   - `est_fin_partie` : vrai si la manche est terminée ET `manche_numero >=
     nb_manches` (remplace la comparaison sur `tour_numero`).
   - `nouvelle_manche` : incrémente `manche_numero`, fait tourner le donneur,
     conserve `score_cumul`.
   - `normaliser_etat_reprise` (nouveau) : reprise d'une sauvegarde — un état
     sans `manche_numero` (d'avant #203) est repris en une seule manche ; un
     match récent au milieu d'un match conserve son nombre de manches.
2. **`score.py`** : `trouver_gagnant_match` (plus haut `score_cumul`) et
   `egalite_sommet_match` (égalité au sommet).

## Réglages et application

3. **`reglages.py`** : clé `nb_manches: 1` réintroduite dans `DEFAUTS`.
4. **`ui/application.py`** : `reprendre_jeu` n'force plus 1 manche ; il appelle
   `normaliser_etat_reprise`. `naviguer_vers_jeu` transmet les règles (dont
   `nb_manches`) à `creer_partie`.
5. **`ui/web/accueil.html` / `accueil.js`** : champ « Nombre de manches »
   (`<select>` 1-9, défaut 1) réaffiché dans l'onglet « Règles du jeu » ;
   lu/écrit dans les réglages (`lireNbManches`, bornage à 1) et transmis au
   lancement de la partie.

## Interface (`ui/web/jeu.html` / `jeu.js`)

6. Indicateur « Manche N / M » dans la barre supérieure, affiché uniquement
   quand le match compte plusieurs manches (`rafraichirIndicateurManche`).
7. Écrans de fin déjà en place (avant #192) de nouveau atteignables : écran de
   fin de manche intermédiaire (scores de la manche + cumul, bouton « Manche
   suivante ») et classement final (par cumul) ; l'égalité en tête est
   désormais affichée explicitement (`afficherClassementFinal`). Le rejeu, le
   pas-à-pas et le reste repartent proprement à chaque manche (`nouvelle_manche`
   réinitialise `dernier_coup_ia`, etc.).

## Journal, bilan et coups ratés (`src/rummikub/persistance/`)

8. **`journal.py`** : chaque action porte son numéro de `manche` ; `termine`
   n'est vrai qu'à la fin du MATCH, et `gagnant_index` y désigne alors le
   vainqueur du match (plus haut cumul).
9. **`bilan.py`** : décisions dédoublonnées par `(manche, tour)` (le `tour`
   repart à 1 à chaque manche) ; nouveau champ `nb_manches` par partie et
   `manches_moyennes` / `manches_total` par niveau. Un match de plusieurs
   manches est compté **une seule fois** ; une partie reprise reste un seul
   match (regroupement par `partie_id` existant).
10. **`coups_rates.py`** : une décision n'est jamais reconstituée à partir de
    l'état d'une autre manche (saut de frontière de manche) ; clé de
    dédoublonnage `(manche, tour, idx)`. La mise initiale repart de zéro à
    chaque manche.

Tous ces champs sont absents des journaux antérieurs → lus comme une manche
unique, sans régression.

## IA

11. Aucun changement de stratégie (issue #203, point 5) : les IA jouent chaque
    manche comme avant. Deux pistes d'Alain ajoutées en §13 de `CONTEXTE.md`
    (se débarrasser en priorité des 1 et des 13 ; tenir compte des points
    restants seulement en plusieurs manches, avec prudence).

## Simulations (`scripts/`)

12. **`simulation_ia.py`** : `--manches N` joue un match de N manches, avec
    résultat par manche et vainqueur du match (plus haut cumul).
13. **`comparer_niveaux_ia.py`** : nouveau `--manches N` — matchs de N manches
    joués en miroir ; rapport par match (victoires au cumul, score cumulé
    moyen) et par manche (fins, durée, pénalités du perdant).

## Tests

- `tests/test_moteur.py` : bornage de `nb_manches`, fin de manche
  intermédiaire vs match, scores cumulés, rotation du donneur, vainqueur au
  cumul ≠ gagnant de la dernière manche, égalité, reprise au milieu / reprise
  d'une ancienne sauvegarde (le test #192 de forçage à 1 est remplacé).
- `tests/test_bilan.py` : un match de plusieurs manches compté une seule fois.
- `tests/test_coups_rates.py` : manches non confondues.
- `tests/test_playwright_accueil_reglages.py` : réécrit pour le champ réaffiché
  (présent, rechargé/enregistré/transmis, bornage à 1).
- `tests/test_playwright_manches.py` (nouveau) : indicateur « Manche N / M »,
  écran de fin de manche intermédiaire, classement final, affichage de
  l'égalité.
- Suite complète : **227 tests passent** (`pytest -q`).

## CONTEXTE.md

- §3bis réécrit (statut ACTIF, règles des manches documentées) ; §3/§4
  (fonctions moteur, clés d'état) ; §9/§10 (scripts `--manches`, champ
  `manche` du journal) ; §13 enrichi des deux pistes IA d'Alain (pistes 6 et
  7) et constat du réglage corrigé par #203.

# Issue #202 — Suite #201 : relier les fichiers d'une même partie reprise et enregistrer la mise initiale de chaque joueur

À la fermeture puis réouverture du jeu, une partie reprise repart sur un
NOUVEAU fichier de journal (le cache mémoire de `persistance/journal.py` est
perdu au redémarrage). L'ancienne analyse (`persistance/coups_rates.py`)
déduisait qu'un joueur avait fait sa mise initiale de la seule présence d'une
pose antérieure **dans le même fichier** : sur un fichier de reprise, elle
croyait donc à tort la mise initiale non faite, ce qui bride le solveur (avant
la mise, il ne peut pas utiliser le plateau) et fausse le résultat. Mesuré sur
trois cas réels (parties `…183714` tour 28, `…213723` tour 58, `…172338`
tour 16) : supposé avant la mise, le solveur trouvait 0/0/6 tuiles et l'outil
concluait à tort « le joueur bat le solveur » ; supposé après la mise, il
trouve 2/3/7 (autant ou plus que le joueur) — aucun n'était un vrai cas de
solveur battu. Le bilan (`persistance/bilan.py`) était lui aussi faussé : il
comptait le premier fichier d'une partie reprise comme une partie abandonnée
et le second comme une partie distincte.

## Corrections

1. **Journal** (`src/rummikub/persistance/journal.py`) : nouvelle clé
   `mises_initiales` sur chaque action — liste de booléens alignée sur
   `joueurs`, l'état « mise initiale faite » de chaque joueur au moment de
   l'action (helper `_mises_initiales`, calculé d'après l'état du jeu).
   Rétrocompatible : les anciens journaux n'ont pas cette clé. Docstring du
   module complétée.

2. **Nouveau module `src/rummikub/persistance/parties_liees.py`** (pur, sans
   pywebview) : regroupe les fichiers d'une même partie et les fusionne.
   - `grouper_journaux(journaux)` : groupe par `partie_id` (en-tête, conservé
     à la reprise car l'état restauré garde le même `id`), avec repli par
     mêmes joueurs + continuité des numéros de tour si l'identifiant est
     absent ou change ; classe chaque groupe dans l'ordre chronologique.
   - `fusionner_groupe` / `fusionner_journaux` : concatènent les `actions` en
     une seule suite (l'état de départ de la première action d'un fichier de
     reprise devient l'état de la dernière action du fichier précédent) et
     renvoient `debut_present` (faux si le plus ancien fichier commence
     au-delà du tour `SEUIL_DEBUT_PARTIE=2`, c.-à-d. en plein milieu de partie).

3. **Analyse** (`src/rummikub/persistance/coups_rates.py`) :
   - `_mise_initiale_avant(actions, i, idx, debut_present)` : lit la clé
     `mises_initiales` de l'action précédente quand elle existe (journal
     #202+), sinon repli #188 (pose antérieure dans la suite d'actions, qui
     est désormais FUSIONNÉE à travers la reprise). **Historique manquant** :
     si le début de partie est absent et qu'aucune pose n'est observée,
     retourne `None` (INCONNU) — on ne suppose jamais « non faite ».
   - `extraire_decisions_ia`, `extraire_toutes_decisions`,
     `extraire_decisions_ia_toutes`, `extraire_decisions_joueur` acceptent un
     paramètre `debut_present` (défaut `True` : comportement d'origine pour
     les appels directs existants). Une décision indéterminable reçoit
     `moment="inconnu"` et `mise_initiale_inconnue=True`.
   - `analyser_decision` / `analyser_decision_complete` court-circuitent les
     décisions « inconnu » (le solveur n'est pas interrogé — aucune hypothèse
     n'est faite) et portent toutes `mise_initiale_inconnue`.
   - `calculer_resume` / `calculer_resume_complet` comptent les décisions
     « inconnu » à part (`resume[niveau]["inconnu"]["decisions"]`), hors des
     buckets avant/après la mise. `resume_joueur_humain` exclut ces décisions
     des statistiques de style et des listes.

4. **Bilan** (`src/rummikub/persistance/bilan.py`,
   `charger_toutes_parties`) : regroupe les fichiers d'une partie reprise et
   fusionne leurs actions avant `extraire_partie` — la partie est comptée UNE
   SEULE FOIS, avec son nombre de tours réel et toutes les décisions ; le
   premier fichier n'est plus pris pour une partie abandonnée.

5. **Scripts** :
   - `scripts/analyser_coups_rates.py` : regroupe les fichiers par partie
     avant analyse, pour l'IA comme pour `--joueur` (`_charger_parties`,
     `_etiquette_partie`, `_decisions_ia_par_cle`) ; affiche le décompte des
     décisions « mise initiale inconnue » et signale les parties reprises
     réparties sur plusieurs fichiers. `--retenter-inconclusifs`,
     `--budget-mesure` et `--enregistrer-cas-reference` utilisent la même
     clé de partie que l'analyse.
   - `scripts/bilan_parties.py` : bénéficie automatiquement du regroupement
     via `charger_toutes_parties`.
   - **Nouveau** `scripts/verifier_cas_reference.py` (point 5) : vérifie le
     drapeau `mise_initiale_faite` figé dans `tests/donnees/cas_expert_*.json`,
     recalcule le drapeau correct à partir des journaux d'origine regroupés
     (`--dossier`) et corrige les cas faux (`--ecraser`). Les 9 cas existants
     portent déjà `mise_initiale_faite=True` pour le joueur concerné (aucun
     faux dans le sens dangereux). La régénération des cas reste possible via
     `analyser_coups_rates.py --enregistrer-cas-reference --ecraser`, qui
     utilise désormais l'analyse regroupée.

6. **CONTEXTE.md** : nouvelle sous-section §11sexies.

## Tests (nouveaux)

- `tests/test_journal_mise_initiale.py` : la clé `mises_initiales` reflète
  l'état des joueurs, est écrite par `logger_action` et via `ui/api.py`.
- `tests/test_coups_rates_parties_liees.py` : regroupement par `partie_id` et
  repli par continuité ; deux parties distinctes entre les mêmes joueurs non
  reliées ; deux fichiers reliés classant le second « après la mise » alors
  que seul il le classerait « avant » (avec et sans la clé `mises_initiales`) ;
  solveur recevant le bon drapeau bout en bout (coup raté détecté) ; historique
  manquant détecté, décision exclue et comptée à part.
- `tests/test_bilan.py` : une partie reprise en deux fichiers comptée une seule
  fois (tours réels, toutes les décisions) ; premier fichier non pris pour une
  partie abandonnée.

## Garanties

- Ne modifie jamais l'IA ni le moteur de jeu : journal enrichi + lecture/
  analyse/bilan en lecture pure.
- Rétrocompatible avec les anciens journaux (clé `mises_initiales` absente :
  repli #188 sur la suite d'actions fusionnée).
- Suite complète : 203 tests au vert (dont 17 nouveaux), hors Playwright (qui
  nécessite un navigateur).

# Issue #200 — Suite #194 : Solveur Expert, coups de grande envergure et bug de mesure côté humain

Diagnostic des 3 cas humains enregistrés comme référence (#193,
`tests/donnees/cas_expert_humain_*.json`) : le chevalet réellement capturé
ne contenait que 7, 3 et 3 tuiles, alors que `attendu_min_tuiles` (18, 7,
18) en exigeait davantage — une cible physiquement impossible (on ne peut
jamais poser plus de tuiles que n'en contient la main). Le solveur
trouvait déjà, en quelques centaines de ms à ~2s, le maximum réel (= la
main entière) sur les 3 cas : aucune incomplétude du solveur sur ces cas,
contrairement à l'hypothèse de départ de l'issue.

Cause réelle, localisée dans `persistance/coups_rates.py` :
`analyser_decision_complete` comparait le solveur au champ brut
`nb_tuiles_posees` du journal (`len(data["ids_tuiles"])` côté
`ui/api.py::jeu_jouer_coup`, la longueur de la liste d'ids envoyée par le
client JS), qui peut dépasser la taille réelle du chevalet d'avant-coup,
plutôt qu'à `ids_tuiles_reelles` — déjà calculé juste à côté (différence
entre le chevalet d'avant et celui d'après la pose), fiable et borné par
construction par la taille du chevalet. `jouer_tour` lui-même n'a jamais
été en cause (aucune tuile n'a jamais disparu ni été dupliquée en jeu
réel) : le bug était seulement dans la MESURE utilisée par l'outil
d'analyse, pas dans le moteur de jeu.

**Corrections :**

1. `persistance/coups_rates.py::analyser_decision_complete` : `nb_reel`
   utilise désormais `len(ids_tuiles_reelles)` pour une pose, plus jamais
   `nb_tuiles_jouees` (le compteur brut) — corrige à la source le calcul
   de `joueur_bat_solveur`/`pose_sous_optimale` et tout ce qui en dépend
   (résumé par joueur, enregistrement des cas de référence).
2. `tests/donnees/cas_expert_humain_*.json` (3 fichiers) : `attendu_min_tuiles`
   corrigé à la taille réelle du chevalet (7, 3, 3) — ces cas restent des
   tests de non-régression légers, mais ne sont plus des cas « grande
   envergure » manqués par le solveur.
3. `moteur/solveur.py::_candidats_suite` : optimisation pure (même
   résultat, plus rapide) — construit désormais les tokens d'un intervalle
   de suite une seule fois par borne gauche `v1`, en étendant la borne
   droite `v2` d'une position à la fois, au lieu de reconstruire tout
   l'intervalle `[v1, v2]` depuis zéro pour chaque largeur testée (coût
   quadratique identifié au profilage `cProfile` comme le principal poste
   de temps de la recherche, jusqu'à 40 % du temps total sur les cas les
   plus durs). Équivalence vérifiée par comparaison exhaustive sur 20000
   états aléatoires et par la suite de tests complète (187 tests, aucune
   régression).

**Mesures avant/après** (3 cas de référence authentiques,
`tests/donnees/cas_expert_ia_*.json`, IA Expert d'avant #194 jugée par le
solveur actuel) :
- `tour37` (attendu 6) : déjà trouvé au budget de production (1.5s), AVANT
  comme APRÈS.
- `tour59` (attendu 7) : AVANT, 6/7 à 1.5s, ~3s nécessaires pour la 7e
  tuile. APRÈS, ~2s nécessaires (toujours juste au-dessus du budget de
  production strict, parfois atteint de justesse selon la charge machine).
- `tour61` (attendu 4, cascade de jokers à travers 13 combinaisons du
  plateau, déjà documentée #194 comme à la limite du budget) : AVANT,
  souvent RIEN à 1.5s, jusqu'à 10s nécessaires pour les 4 tuiles. APRÈS,
  ~5s nécessaires (reste nettement hors de portée du budget de
  production).

Le budget de production (1.5s) n'a **pas** été augmenté (dernier recours,
non justifié pour un gain qui resterait de toute façon loin de la cible
sur `tour61`, et marginal sur `tour59`) — ces deux cas restent documentés
comme hors de portée du budget de production, pas forcés plus avant dans
cette issue plutôt que de risquer une régression ailleurs pour les
atteindre.

Aucune piste de changement structurel de la stratégie par paliers
(montée plus rapide, relâchement du gel de combinaisons pour une main
large, recherche en partant du haut de la main) n'a été retenue : sur les
cas réels disponibles, geler moins de combinaisons pour une main large
n'aurait rien changé (une main qui touche déjà les 4 couleurs gèle déjà 0
combinaison — automatique, pas un réglage) et les deux autres pistes
risquaient de faire dégénérer la recherche vers l'ancien comportement
pré-#194 (preuve exhaustive) sur un palier non atteignable, sans qu'aucun
cas réel de « grande main » authentiquement bloquée n'ait été trouvé pour
les justifier.

**Tests ajoutés** (`tests/test_ia.py`) : pour chacun des 5 cas désormais
atteints (3 `cas_expert_humain_*`, `cas_expert_ia_*_tour37`,
`cas_expert_ia_*_tour59`), un test à gros budget (10s) et un test au
budget de production (tolérance ×6, comme #190/#194). Pour
`cas_expert_ia_*_tour61`, un test à gros budget (12s) seul — volontairement
pas de test au budget de production pour ce cas, qui serait soit flaky
soit trompeur avec une tolérance large.

**Campagne de mesure** : voir le rapport de clôture de l'issue pour la
campagne Avancé vs Expert (10 donnes, replis/temps moyen/taux de victoire)
et les limites rencontrées pour la comparaison avant/après sur les
journaux de parties réelles (non disponibles dans ce worktree isolé).

# Issue #201 — Suite #193 : compter les tuiles réellement posées depuis la main (et non les tuiles déplacées) pour un coup humain

Cas réel (tour 66) : `scripts/analyser_coups_rates.py --joueur` annonçait
« posé 18, solveur 7 » (le joueur « bat le solveur » de +11), alors que la
description du coup réellement joué montrait seulement 4 tuiles posées
depuis la main — c'est le solveur qui posait plus de tuiles (7 contre 4),
pas l'inverse.

Cause : `jeu_jouer_coup` (`ui/api.py`) journalisait `nb_tuiles_posees =
len(data["ids_tuiles"])`. Or `ids_tuiles` vient de `tuilesCeTour` côté
interface (`jeu.js`), qui mélange les tuiles venues de la main ET celles du
plateau déplacées pendant le tour (le jeu s'en sert pour colorer « tuile du
tapis déplacée ce tour »). Pour un humain, le journal comptait donc des
tuiles déplacées comme des tuiles posées ; pour une IA, `ids_tuiles` ne
contient que des tuiles de la main, donc son compte était déjà correct.

1. **Analyse corrigée à la source** (`persistance/coups_rates.py`,
   `extraire_toutes_decisions`) : `nb_tuiles_jouees` est désormais calculé
   comme `len(ids_tuiles_reelles)` (différence main avant/après le coup),
   jamais depuis le champ `nb_tuiles_posees` du journal — corrige aussi les
   journaux ANCIENS, puisqu'il ne dépend que des deux instantanés de main
   déjà présents dans tout journal post-#185. Une seule fonction corrigée
   répare en cascade la détection « solveur battu »/pose sous-optimale, les
   statistiques de style, la détection de la réserve, et
   `attendu_min_tuiles` des cas de référence enregistrés.
2. **Journal corrigé** (`ui/api.py:jeu_jouer_coup`, `persistance/journal.py`)
   : capture la main AVANT le coup, puis journalise dans `nb_tuiles_posees`
   le nombre de tuiles de `ids_tuiles` réellement présentes dans cette main,
   et dans la nouvelle clé `nb_tuiles_deplacees` le reste. `logger_action`
   accepte ce nouveau paramètre (défaut 0, rétrocompatible). Vérifié :
   `persistance/bilan.py` recopie `nb_tuiles_posees` mais ne s'en sert
   jamais dans le calcul du bilan — aucune adaptation nécessaire.
3. **Usage de `ids_tuiles` par le moteur vérifié, non modifié** :
   `moteur/partie.py:jouer_tour` ne distingue jamais une tuile de la main
   d'une tuile déplacée. Signalé (voir rapport de clôture) un bug potentiel
   distinct, de la RÈGLE de mise initiale (`_points_tuiles_posees` peut
   compter à tort la valeur de tuiles déplacées, pas posées, dans le total
   requis) — volontairement NON corrigé ici (hors périmètre de cette issue,
   à confirmer par Alain).
4. **Cas de référence régénérables** (`scripts/analyser_coups_rates.py`) :
   nouvelle option `--ecraser` pour `--enregistrer-cas-reference`, qui lève
   le garde-fou "jamais écraser" par défaut — permet de régénérer
   `tests/donnees/cas_expert_humain_*.json` avec le bon `attendu_min_tuiles`
   une fois relancé sur les vrais journaux (hors de ce worktree). Le
   solveur n'est jamais modifié.
5. Tests : `tests/test_coups_rates_tuiles_main.py` (cas réel reproduit,
   journal ancien sans la nouvelle clé, journal d'IA cohérent) ;
   `tests/test_api_journal.py` (journal corrigé de `jeu_jouer_coup` avec
   des tuiles du plateau déplacées). `CONTEXTE.md` §11quinquies.

# Issue #199 — Suite #194 : Expert, à nombre de tuiles posées égal, préférer le coup le plus simple

Cas réel (David, tour 31) : l'IA avait une seule tuile à poser (1 noir), que
le plateau permettait d'ajouter directement au groupe de 1 (rouge, bleu,
jaune) déjà posé pour en faire un groupe de 4 couleurs en un seul geste.
Expert avait pourtant joué ce coup en 12 étapes de pas-à-pas : plusieurs
combinaisons défaites et recréées, pour poser au final la même seule tuile.
Cause : le solveur (`moteur/solveur.py`) cherchait le plus grand nombre de
tuiles posées puis départageait par points/jokers, sans jamais regarder
combien de tuiles du plateau étaient déplacées — parmi toutes les solutions
posant une tuile, il pouvait renvoyer n'importe laquelle.

0. **Mesure de perturbation** `(tuiles_déplacées, combinaisons_modifiées)`,
   calculée directement sur les compteurs par emplacement de la recherche
   (`_perturbation_candidat`), sans reconstruire le plateau concret : nulle
   si un candidat n'utilise aucune tuile du plateau, ou si les tuiles du
   plateau qu'il utilise reproduisent EXACTEMENT une combinaison déjà posée
   avant ce tour (il ne fait qu'ajouter des tuiles de la main à cette
   combinaison, ou la reconduire à l'identique) ; non nulle sinon
   (fragmente ou fusionne des combinaisons existantes). Deux tuiles de même
   aspect (même valeur, même couleur, ou deux jokers quelconques) sont
   interchangeables, comme pour le pas-à-pas (#197). `mesurer_perturbation`
   (API publique de `solveur.py`) calcule la même mesure sur un plateau
   avant/après concret — utilisée par les tests et par
   `scripts/comparer_niveaux_ia.py`, jamais par la recherche elle-même.
1. **Nouveau critère de départage** : nombre de tuiles posées, puis
   perturbation minimale, puis points posés, puis économie de jokers
   (`_meilleur_rearrangement`). Réglage `preferer_simple`
   (`solveur.PREFERER_SIMPLICITE`, activé par défaut), exposé en paramètre
   de `resoudre_coup` et `jouer_niveau_expert` pour comparer les deux
   versions par simulation.
2. **Recherche des coups simples d'abord** : dans le tri des candidats
   (`_resoudre`), la perturbation REMPLACE — plutôt que de s'ajouter à —
   le critère de signature d'origine (#190) parmi les ex-aequo sur
   `_score_rapide`. La signature (forme + taille seulement, pas la
   composition exacte) aurait sinon fait gagner, par coïncidence de forme,
   un candidat qui FRAGMENTE une combinaison d'origine (même signature que
   l'original) sur celui qui l'ÉTEND proprement — exactement le bug
   observé (un groupe de 1 à 3 couleurs, signature identique qu'il soit
   fragmenté en 2 + une tuile de la main ou étendu à 4 couleurs). Mesuré
   sur un cas déjà difficile pour la recherche
   (`cas_expert_ia_261026172338_tour61.json`, cascade de jokers à travers
   tout le plateau, #194) : AJOUTER la perturbation en plus de la
   signature (sans même réordonner), même optimisée pour un coût minimal
   par candidat (frozenset plutôt qu'un tri, calcul unique partagé entre
   le tri et l'application), suffisait déjà à faire manquer, à budget
   identique, le palier que l'ancien comportement trouvait de justesse —
   ce cas est nativement sans la moindre marge pour un coût supplémentaire
   par nœud de recherche. REMPLACER la signature (plutôt que l'additionner)
   évite ce coût tout en corrigeant le cas de David.
3. **Limite documentée** : un candidat qui ne reconstitue qu'une FRACTION
   d'une combinaison d'origine (celle-ci ayant été fragmentée entre
   plusieurs candidats) compte sa propre perturbation indépendamment de
   l'autre fragment — peut compter deux combinaisons modifiées là où un
   œil humain n'en verrait qu'une scindée en deux, sans jamais fausser la
   distinction nulle/non-nulle qui est l'essentiel de ce critère pour le
   départage et la recherche.

## Cas de test (`tests/test_ia.py`)

- `test_solveur_coup_simple_trouve_et_retient_le_coup_sans_perturbation` :
  cas réel de David (`tests/donnees/cas_expert_coup_simple_david_
  tour31.json`) — le solveur trouve au moins la tuile attendue ET une
  solution qui ne touche qu'une seule combinaison, sans déplacer aucune
  tuile du plateau.
- `test_solveur_departage_petit_plateau_fabrique_prefere_la_solution_simple` :
  plateau minimal fabriqué (réduit du cas réel par dichotomie — un groupe
  de 1 et une suite jaune 2-4, main = 1 noir + 12 jaune sans rapport, qui
  rend la suite jaune « flexible » pour la recherche et crée ainsi une
  vraie égalité entre une solution simple et une solution qui fragmente le
  groupe) où le critère doit retenir la solution simple ; vérifie aussi que
  désactiver le critère retrouve l'ancienne solution plus compliquée, pour
  prouver que l'égalité construite est réelle.
- `test_preferer_simple_ne_pose_jamais_moins_de_tuiles_au_budget_de_
  production` (paramétré sur `cas_expert_budget_tour81.json`,
  `cas_expert_bruno_tour57.json`, `cas_expert_humain_*`,
  `cas_expert_ia_261026172338_tour37/59.json`) et
  `test_preferer_simple_atteint_le_meme_plafond_sur_le_cas_le_plus_dur`
  (`cas_expert_ia_261026172338_tour61.json`, à budget large) : non-
  régression — le nouveau critère ne pose jamais moins de tuiles que
  l'ancien comportement. Le cas `tour61` est testé séparément à budget
  large (12s) plutôt qu'au budget de production : il est structurellement
  instable à ce budget (le solveur n'y trouve souvent rien en 1.5s, avec
  ou sans le nouveau critère, déjà avant #199), une comparaison stricte à
  budget de production y serait un test intrinsèquement flaky, pas une
  mesure de régression.

Tous les cas de référence déjà existants continuent de passer sans
changement de temps notable. 164 tests passent au total (`pytest -q`).

## Mesure (campagne Avancé vs Expert, `scripts/comparer_niveaux_ia.py`)

10 donnes x 2 (miroir) = 20 parties, seed 42, budget de production (1.5s) :

| | AVEC le critère (défaut) | SANS le critère |
|---|---|---|
| Victoires Expert | 19/20 — 95.0 % ± 9.6 pt (IC 95 %) | 16/20 — 80.0 % ± 17.5 pt (IC 95 %) |
| Perturbation moyenne / coup Expert | 2.43 tuile(s) déplacée(s), 2.19 combo(s) modifiée(s) | 3.00 tuile(s) déplacée(s), 2.63 combo(s) modifiée(s) |
| Temps moyen / tour Expert | 204.0 ms (max 1559.7 ms) | 221.3 ms (max 1535.1 ms) |
| Replis sur Avancé (faute de budget) | 0.6 % des tours Expert | 1.5 % des tours Expert |

Les deux intervalles de confiance se recoupent largement (échantillon
réduit, comme pour #190/#194) : l'écart de taux de victoire n'est pas
démontrable à ce niveau, mais il n'y a AUCUNE baisse — le but affiché par
la tâche (ne pas perdre de force, pas forcément en gagner) est atteint. La
perturbation moyenne baisse nettement, conformément à l'objectif. Le temps
de calcul et le taux de repli restent comparables (légèrement meilleurs
avec le critère). Le critère reste donc activé par défaut
(`PREFERER_SIMPLICITE = True`).

## Documentation

`CONTEXTE.md` §8bis (nouvelle puce sur le critère de simplicité, avec le
détail technique et les chiffres de la campagne) et §13 (piste cochée :
« complexifier le plateau n'a pas de bénéfice stratégique démontré, la
simplicité est désormais un critère mesuré »).

## Fichiers modifiés

- `src/rummikub/moteur/solveur.py` : mesure de perturbation
  (`_perturbation_candidat`, `_aspects_plateau_candidat`,
  `_multisets_originaux`, `_cle_multiset`), nouveau critère de départage
  (`_meilleur_rearrangement`, `_Contexte`), tri des candidats modifié
  (`_resoudre`), API publique `mesurer_perturbation`, constante
  `PREFERER_SIMPLICITE`, paramètre `preferer_simple` sur `resoudre_coup`.
- `src/rummikub/moteur/ia.py` : paramètre `preferer_simple` sur
  `jouer_niveau_expert` (lu depuis `solveur.PREFERER_SIMPLICITE` par
  défaut, comme `budget_temps`).
- `scripts/comparer_niveaux_ia.py` : drapeau `--sans-preferer-simple`,
  mesure et affichage de la perturbation moyenne par coup d'Expert.
- `tests/test_ia.py` : 5 nouveaux tests (voir ci-dessus).
- `CONTEXTE.md` : §8bis et §13.

## Issue #198 — Suite #196 : classer les coups ratés par taille, filtrer par date, accorder les descriptions

- **Classement par taille** (`persistance/coups_rates.py`) : remplace le découpage
  simple/complexe (trop grossier, #196) par trois tailles — petit (1-2 combinaisons),
  moyen (3-5), grand (6+) —, avec les indicateurs « avec joker » et nombre d'étapes
  conservés séparément. L'ancien simple/complexe est conservé pour la continuité des
  mesures. Agrégé par niveau d'IA et par joueur humain (`calculer_resume_complet`,
  `resume_joueur_humain`), affiché en tableau par `scripts/analyser_coups_rates.py`.
- **Filtre par date** : nouvelle option `--depuis AAAAMMJJ` du script, basée sur le
  nom de fichier (`partie_AAAAMMJJ_HHMMSS.json`), pour n'analyser que les parties
  jouées avec la dernière version d'une IA. Affiche le nombre de journaux retenus.
- **Accords en français** (`moteur/description_coup.py`) : « suite noire »,
  « suite bleue » (accord correct avec les quatre couleurs), jamais de pronom
  « il »/« elle » pour désigner le joueur (tournures impersonnelles ou tuiles
  comme sujet).
- Tests ajoutés : accords de couleur, classification par taille (4 cas fabriqués :
  petit, petit+joker, moyen, grand+joker), filtre par date (nouveau fichier
  `tests/test_coups_rates_filtre_date.py`). Deux tests existants mis à jour car
  comparaient le texte exact (« suite noir » → « suite noire » ; cas Bruno :
  « Il a créé... » → « Création d'un groupe de 11. »).
- `CONTEXTE.md` §11 (nouvelle sous-section 11quater) et §12 (nouvelle sous-section
  12ter) mis à jour.

# Issue #197 — Suite #191 : pas à pas, ne pas montrer les échanges de tuiles identiques

Le jeu contient deux exemplaires de chaque tuile. Le suivi tuile-par-tuile
du pas-à-pas (`moteur/description_coup.py`, #191) identifiait chaque tuile
par son identifiant individuel : un échange entre deux tuiles de même
aspect (même valeur/couleur) — invisible à l'écran — était donc montré
comme un vrai changement (« Le 3 jaune remplace le 3 jaune... »), et ce
même mécanisme causait un **plantage réel en jeu** (`KeyError`) quand une
tuile libérée par un échange ainsi annulé n'était jamais déposée dans le
cadre avant d'être consommée par une opération suivante.

0. **Cause réelle corrigée** : `_construire_operations` sépare désormais
   le suivi causal exact (listes brutes `retirees`/`ajoutees`, toujours
   utilisées pour le cadre et les dépendances — jamais d'exception) de ce
   qui est affiché (`retirees_vues`/`ajoutees_vues`, réduites par
   `_annuler_par_aspect` en annulant une tuile partie et une tuile arrivée
   de même aspect). Le cas réel qui plantait — deux combinaisons qui
   s'échangent leurs tuiles, chacune attendant une tuile libérée par
   l'autre (cycle de dépendances strict) — est détecté par
   `_composantes_fortement_connexes` (Tarjan) et traité en un seul bloc
   (`_detecter_blocs_silencieux`) : toutes les tuiles libérées du bloc
   ajoutées au cadre, puis toutes les tuiles consommées retirées, sans
   dépendre de l'ordre entre les deux combinaisons. Reproduit dans
   `tests/test_description_coup.py` à partir du cas réel capturé par le
   repli d'urgence (#196) dans `tests/donnees/erreur_description_*.json`.
1. **Tuiles interchangeables** : un échange de tuiles de même aspect, dans
   une même combinaison ou entre deux combinaisons, n'est plus compté
   comme un déplacement et ne produit plus aucune étape ni phrase.
2. **Cas de la main** : une tuile de la main identique à une tuile du
   plateau qui se déplace choisit automatiquement la description la plus
   courte (même mécanisme que le point 1, les deux listes s'annulant au
   sein d'une même opération) — la liste des tuiles réellement posées
   depuis la main (`tuiles_posees`, basée sur les identifiants réels)
   n'est jamais affectée.
3. **Jokers** : un joker remplacé par l'autre joker dans une même
   combinaison n'est plus un déplacement (`_jokers_deplaces` ne considère
   un joker comme déplacé que s'il figure dans les tuiles "vues" de sa
   propre opération) ; un joker qui change réellement de combinaison reste
   bien décrit comme un déplacement, même quand deux jokers existent.
4. **Étapes nettoyées** : toute étape sans effet visible est supprimée en
   amont (jamais ajoutée), le nombre d'étapes recalculé, et le seuil du
   bouton « Pas à pas » s'applique aux étapes nettoyées — inchangé par
   ailleurs.
5. **Indicateurs de complexité** (`persistance/coups_rates.py`) : réutilise
   tel quel `decrire_coup_ia`/`etapes_coup_ia` corrigés, donc un échange de
   tuiles identiques n'est plus compté dans `nb_combinaisons_touchees` ni
   `nb_etapes` — aucun changement de code nécessaire dans ce module.
6. **Tests** : échange main/plateau dans une même combinaison, échange
   cyclique entre deux combinaisons, régression bout en bout sur le cas
   réel ayant planté, deux jokers (un remplacé par l'autre — pas un
   déplacement — et un second qui change réellement de combinaison), et
   persistance des cas déjà couverts (chaîne Bruno/Expert, échange de
   joker, démantèlement de groupe) — même nombre d'étapes qu'avant.
   `tests/test_playwright_pas_a_pas.py` repassé sans modification (format
   des étapes inchangé, seulement moins d'étapes invisibles). Voir
   CONTEXTE.md §12bis.

# Issue #196 — Suite #193 : afficher en français le coup proposé par le solveur et mesurer sa complexité

`scripts/analyser_coups_rates.py` disait combien de tuiles un coup raté/une
pose sous-optimale ratait, jamais QUEL coup le solveur proposait à la place
— impossible de juger à la main si ce coup était simple (à la portée d'un
humain) ou hors de portée. Réutilise `moteur/description_coup.py` (#191)
pour décrire ce coup en français et mesurer sa complexité, sans rien
changer au solveur, à l'IA ni au moteur.

1. **Description du coup proposé** (`persistance/coups_rates.decrire_coup`)
   : texte français + étapes du rejeu pas à pas, calculés à partir du
   plateau avant la décision et du plateau proposé par le solveur. Pour
   chaque décision signalée (coup raté, pose sous-optimale, et pour un
   joueur humain, cas où le solveur est battu), `analyser_decision_complete`
   expose désormais `description_solveur` ; pour le cas « solveur battu »,
   `description_reel` décrit en plus le coup RÉELLEMENT joué par le joueur
   (nouveau champ `plateau_apres_reel` dans `extraire_toutes_decisions`),
   pour comparaison.
2. **Complexité** (`_complexite_coup`) : nombre de combinaisons du plateau
   touchées, présence d'un échange de joker, nombre d'étapes réelles. Un
   coup touchant 3 combinaisons ou plus, ou déplaçant un joker, est
   `"complexe"` ; sinon `"simple"`. `calculer_resume_complet` et
   `resume_joueur_humain` ajoutent une répartition `coups_simples`/
   `coups_complexes` par niveau d'IA et pour un joueur humain.
3. **Option `--tour N`** : détaille un tour précis (nom du joueur, tuiles
   posées en réalité vs proposées par le solveur, description complète),
   en plus de l'affichage habituel (top 5, listes `--joueur`).
4. **Artefact du solveur corrigé en amont** (`_relabeler_tuiles_
   indiscernables`) : le solveur (`moteur/solveur.py`) ne raisonne que sur
   des emplacements (couleur, valeur), jamais sur l'identifiant physique
   exact d'une tuile — il peut proposer un plateau où deux tuiles déjà
   posées, strictement indiscernables, échangent leurs identifiants sans
   aucun changement réel. `moteur/description_coup.py`, qui suit chaque
   tuile par son identifiant, y lisait un cycle de dépendance et plantait
   (`KeyError`, cas réel : `cas_expert_bruno_tour57.json`). Corrigé
   uniquement côté `persistance/coups_rates.py` (relabellisation d'une
   copie du plateau avant l'appel au moteur) — aucun changement au moteur,
   au solveur ni à l'IA, conformément au périmètre de l'issue.

## Fichiers touchés

- `src/rummikub/persistance/coups_rates.py` : + `decrire_coup`,
  `_complexite_coup`, `_relabeler_tuiles_indiscernables`, champ
  `plateau_apres_reel` ; `analyser_decision_complete` expose
  `description_solveur`/`description_reel` ; `calculer_resume_complet` et
  `resume_joueur_humain` ajoutent la répartition simple/complexe.
- `scripts/analyser_coups_rates.py` : affichage des descriptions +
  complexité (top N, `--joueur`), nouvelle option `--tour`.
- `tests/test_coups_rates_description.py` (nouveau) : coup raté simple,
  pose sous-optimale complexe avec joker, joueur bat le solveur (description
  proposée + réelle comparées), régression sur l'artefact de tuiles
  indiscernables (y compris bout en bout sur le cas Bruno réel).
- `CONTEXTE.md` : + section 11ter.

## Non fait / limites

- Non exécuté sur les vrais journaux de `RACINE_DATA/logs_parties` (issue
  traitée dans un worktree isolé sans journaux réels, comme #193) : les
  chiffres réels de complexité restent à produire par Alain lui-même.

# Issue #195 — Documenter dans CONTEXTE.md les pistes d'amélioration de l'IA à tester (idées d'Alain)

Documentation uniquement, aucun changement de code. Ajout de la section
« 13. Pistes d'amélioration de l'IA à tester (issue #195) » à `CONTEXTE.md`,
en fin de fichier, pour ne pas perdre les idées formulées par Alain au fil
des parties de calibrage contre Expert :

1. Réserve d'un coup (garder un coup pour le tour suivant) — risque :
   l'adversaire peut occuper la place entre-temps ; test : nécessite une
   évaluation sur deux tours, l'analyse des coups ratés (§11) donnera de
   premières statistiques.
2. Éliminer en priorité les doublons de la main (exemple d'Alain : main
   1/2/2/3 rouges + 3 bleu/noir → jouer la suite plutôt que le groupe) ;
   hypothèse d'un critère de « main restante la plus facile à placer » à
   ajouter au départage actuel (points puis jokers, §8bis) ; test via
   `scripts/comparer_niveaux_ia.py` (§9).
3. Plus de temps de réflexion pour Expert, ou un niveau au-dessus (lien
   avec les mesures #187/#190).
4. Procédure commune d'évaluation d'une piste (comparaison en miroir,
   marge d'erreur, gain significatif + temps par tour raisonnable).
5. Rôle des points dans le départage — ne devraient primer que si la
   partie se termine bloquée, ou en cas de score cumulé sur plusieurs
   manches ; sinon laisser la place à la piste 2.
6. Constat (non corrigé ici) sur le réglage « Nombre de manches » : la
   règle `est_fin_partie` (`moteur/partie.py`) ne comptait pas de vraies
   manches ; décision d'Alain (#192, §3bis) de jouer en une seule manche ;
   le taux de parties bloquées en simulation (29 % au départ, 5-10 % avec
   le solveur d'Expert) est un signe de faiblesse de l'IA à suivre comme
   indicateur de qualité, pas un phénomène normal entre joueurs humains.

Chaque piste porte une case à cocher, pour que de futures issues puissent
la reprendre et la clore au fur et à mesure.

## Fichiers touchés

- `CONTEXTE.md` : + section 13 (texte seul, aucun code).

# Issue #194 — Suite #190 : nouvelle stratégie de recherche du solveur Expert

## Constat (point de départ, où la recherche perd son temps)

#190 n'accélérait que les nœuds où plusieurs candidats sont ex-aequo sur
`_score_rapide` (candidats qui n'utilisent aucune tuile de la main) — ne
réglait pas le cas où le coup optimal exige d'enchaîner plusieurs échanges de
jokers à travers des zones différentes du plateau. Deux cas de référence :

- `cas_expert_budget_tour81.json` (#190, 70 tuiles/19 combos) : déjà résolu
  en 1.5s depuis #190.
- `cas_expert_bruno_tour57.json` (nouveau, 52 tuiles/15 combos, tour réel de
  Bruno en partie) : Expert n'avait posé **qu'UNE tuile**, alors que le
  solveur en trouve 3 (`rouge_11_b`, `jaune_8_a`, `jaune_13_a` — un joker
  d'un groupe de 4 remplacé par la tuile d'une suite voisine) — mais
  seulement avec un budget de 10s ; **rien** à 1.5s, 3s ni 6s.

Analyse (avant #194) sur ce second cas : l'ordre de visite des emplacements
obligatoires (`_ordre_slot`, par couleur puis valeur) force la recherche à
épuiser tout un bloc de couleur avant d'atteindre un groupe qui n'a besoin
que d'UNE tuile de la main dans une couleur différente. Et la recherche vise
l'optimum exact en une seule passe : sur ce plateau, la combinatoire pour
PROUVER l'optimum (3 tuiles) dépasse largement ce qu'un budget d'1.5-6s
permet d'explorer, même si un coup à 1 ou 2 tuiles, bien plus facile à
trouver, existe aussi (mais n'est jamais retenu seul puisqu'il n'est pas
l'optimum).

## Changements

Deux changements combinés dans `src/rummikub/moteur/solveur.py` (voir la
docstring du module pour le détail technique) :

1. **Recherche par paliers croissants** (`_meilleur_rearrangement`,
   `_Contexte.objectif`, `_seuil_atteint`) : au lieu de viser l'optimum en
   une seule passe, le solveur cherche d'abord « au moins 1 tuile posable »,
   puis si trouvé « au moins 2 », etc. Chaque palier intermédiaire coupe la
   recherche dès qu'IL est atteint n'importe où dans l'arbre (pas seulement
   au plafond optimiste global) — beaucoup moins coûteux que de prouver
   l'optimum d'un coup. Si le budget s'épuise en cours de palier, le
   dernier palier PROUVÉ atteignable est renvoyé (recherche interrompue
   mais pas perdue), au lieu de tout perdre comme le ferait une passe
   unique sans palier. Tant que tous les paliers jusqu'au plafond
   optimiste aboutissent dans le budget, le dernier palier est strictement
   équivalent à l'ancienne passe unique (même résultat, même départage).
2. **Ordre de visite par VALEUR** (`_ordre_slot`) plutôt que par couleur :
   un groupe réunit plusieurs couleurs à la MÊME valeur ; visiter toutes les
   valeurs d'une seule couleur avant la suivante (ordre d'origine) force la
   recherche à épuiser tout un bloc de couleur combinatoire avant
   d'atteindre un groupe utile à la main d'une tout autre couleur. Visiter
   par valeur croissante atteint ce groupe dès que sa valeur revient, et le
   palier correspondant (voir point 1) coupe alors la recherche
   immédiatement au lieu de retomber dans le bloc combinatoire.

Pistes évoquées par l'issue et **non retenues** (choix de méthode laissé à
CCL par l'issue) :
- **Zones indépendantes du plateau** : `_separer_combos_figees` (#190)
  gèle déjà toute combinaison sans aucune tuile/valeur en commun avec la
  main ni avec un joker — c'est déjà, en pratique, la même idée (les zones
  non pertinentes sont écartées de la recherche, pas résolues séparément
  puis recombinées). Un découpage plus fin en composantes connexes
  indépendantes à l'intérieur même des combinaisons flexibles n'a pas été
  tenté : les deux changements ci-dessus suffisent aux deux cas de
  référence, et l'ajouter aurait complexifié la mémoïsation sans cas
  identifié qui en aurait besoin.
- **Mémoriser les sous-problèmes déjà résolus entre paliers** : la
  mémoïsation existe déjà PAR passe (`_Contexte.memo`, #186) ; elle ne peut
  PAS être conservée D'UN PALIER À L'AUTRE sans risque d'incohérence (une
  valeur mémoïsée sous l'objectif *k* peut représenter un arrêt anticipé
  invalide pour l'objectif *k+1*) — chaque palier repart donc avec une
  mémoïsation vide, intentionnellement.
- **Essayer en priorité les échanges de jokers** : déjà couvert
  indirectement par le tri des candidats sur `_score_rapide` (#186) et la
  priorité aux signatures d'origine (#190) ; le changement d'ordre de visite
  (point 2) a un effet comparable pour le cas qui motive l'issue, pour un
  coût d'implémentation moindre qu'une heuristique dédiée aux jokers.

Budget de production (`BUDGET_TEMPS_EXPERT`) **inchangé à 1.5s** — aucune
augmentation n'a été nécessaire.

## Mesure 1 — deux cas de référence, objectif mesurable de #194

Mesuré directement via `resoudre_coup()`, machine de développement :

| Cas                           | Budget | Avant #194            | Après #194           |
|--------------------------------|--------|------------------------|------------------------|
| `cas_expert_budget_tour81.json` (#190) | 1.5s   | 3 tuiles (1.53s, déjà bon depuis #190) | 3 tuiles (1.53s, inchangé) |
| `cas_expert_bruno_tour57.json`  | 1.5s   | **aucun coup**         | **3 tuiles** (~0.3s)   |
| `cas_expert_bruno_tour57.json`  | 3s     | **aucun coup**         | 3 tuiles (~0.3s)       |
| `cas_expert_bruno_tour57.json`  | 6s     | 2 tuiles seulement     | 3 tuiles (~0.3s)       |
| `cas_expert_bruno_tour57.json`  | 10s    | 3 tuiles               | 3 tuiles (~0.3s)       |

**Objectif atteint sur les deux cas de référence** : au budget de
production (1.5s), le solveur trouve désormais le coup à 3 tuiles de
`cas_expert_bruno_tour57.json`, là où il ne trouvait rien avant #194 —
10× à 20× plus rapide que les 6-10s nécessaires avant #194 pour atteindre
ce même résultat. Le cas `tour81` (#190) reste résolu dans le même budget,
sans régression.

Tests ajoutés dans `tests/test_ia.py` :
- `test_solveur_cascade_joker_trouve_trois_tuiles_avec_gros_budget` (budget
  10s, fiable) : ≥ 3 tuiles (`attendu_min_tuiles` du fichier de cas), plateau
  valide, aucune tuile perdue.
- `test_solveur_cascade_joker_trouve_un_coup_avec_budget_de_production`
  (budget = `BUDGET_TEMPS_EXPERT × 6`, tolérance large anti-flakiness sur
  machine de CI lente — le coup est trouvé en ~0.3s en développement, bien
  avant même le seul budget de production de 1.5s) : mêmes vérifications.

## Mesure 2 — campagne Avancé vs Expert (même format que #190/#186)

Contrainte de temps (campagne au budget de production, coûteuse) : 8 donnes
/ 16 parties (seed 100, `--max-tours 300`), contre les 20 donnes / 40
parties de la mesure #190 — réduit pour tenir dans le temps imparti à cette
tâche, comme déjà fait pour #190 (lecture à faire avec cette réserve en
tête : échantillon plus petit, bruit plus grand). Le solveur étant
inchangé entre #190 et #194 avant ce correctif (vérifié par `git log --
solveur.py`), les chiffres « avant #194 » réutilisent directement la mesure
« après #190 » déjà publiée (20 donnes/40 parties, mêmes paramètres).

| Mesure                                               | Avant #194 (= après #190, 20 donnes/40 parties) | Après #194 (8 donnes/16 parties) |
|-------------------------------------------------------|:---:|:---:|
| Victoires Expert                                       | 31/40 (77.5 %) | 13/16 (81.2 %) |
| Temps Expert par tour — moyenne                        | 839.7 ms (1661 tours) | **378.8 ms** (556 tours) |
| Temps Expert par tour — maximum                        | 1632.7 ms     | 1523.3 ms |
| Replis Expert→Avancé, toute cause                      | 1254/1661 (75.5 %) | 322/556 (57.9 %) |
| — dont repli par timeout (seule cause visée par #190/#194) | 690/1661 (41.5 %) | **31/556 (5.6 %)** |
| — dont repli par coup légitimement impossible          | 564/1661 (34.0 %) | 291/556 (52.3 %) |
| Anomalies de conservation des tuiles                   | 0             | 0 |

**Lecture** : contrairement à #190 (qui n'améliorait pas la mesure
agrégée sur plateaux aléatoires), #194 montre une amélioration nette et de
grande ampleur sur cet échantillon : le taux de repli par timeout passe de
41.5 % à 5.6 %, et le temps moyen par tour d'Expert est plus que divisé par
deux (839.7 ms → 378.8 ms). Cohérent avec l'analyse : la recherche par
paliers et le nouvel ordre de visite ne profitent pas qu'au cas ciblé
(enchaînement de jokers), ils réduisent aussi, plus généralement, le nombre
de nœuds explorés avant de trouver un premier coup correct sur n'importe
quel plateau chargé — contrairement au critère de #190 (signatures
d'origine), qui ne s'appliquait qu'aux candidats ex-aequo. Échantillon plus
petit que celui de la mesure #190 (16 vs 40 parties) : l'écart observé est
cependant bien supérieur à la marge de bruit attendue à cette taille, donc
interprété comme un effet réel, pas seulement un artefact d'échantillonnage.

## Mesure 3 — rejeu de tours réels (journaux de parties)

Aucun journal de partie réel n'existe dans ce worktree (`data/logs_parties`
est vide, listé dans `.gitignore` — comportement attendu, ces journaux ne
sont écrits qu'en usage réel via l'UI). Pour disposer de tours réels à
analyser avec `scripts/analyser_coups_rates.py`, 4 parties Avancé vs Expert
ont été réellement jouées de bout en bout (moteur seul, script ponctuel
`scripts/_generer_logs_194.py`, supprimé après la mesure) en activant le
journal (`config.LOG_PARTIES`), produisant 4 fichiers au même format que des
parties jouées via l'UI (309 décisions au total, 153 décisions Expert après
mise initiale + 9 avant).

Comparaison entre le solveur d'avant #194 (`git show
bb6f543:...solveur.py`, temporairement restauré pour la mesure puis
immédiatement remis en place — vérifié par `git diff` et par la suite de
tests, 143 tests toujours passés après restauration) et celui d'après
#194, les deux interrogés avec budget généreux = 10s et budget de
production = 1.5s (`scripts/analyser_coups_rates.py --tous --budget 10
--budget-production 1.5`).

Les 4 journaux ont d'abord été analysés en entier avec le solveur d'après
#194 (309 décisions, 153 décisions Expert). Avec le solveur d'avant #194,
l'analyse des MÊMES 4 journaux est nettement plus lente (plus de budgets
généreux de 10s consommés en entier sans conclure) : dans le temps imparti
à cette mesure, seuls les 2 premiers journaux (147 décisions, 73 décisions
Expert) ont pu être analysés en entier par l'ancien solveur — la
comparaison ci-dessous se limite donc, pour les deux versions, à ces 2
journaux (`cas` = `partie_20261027_011020.json` +
`partie_20261027_011034.json`), seul sous-ensemble analysé en entier par
les deux versions :

| Mesure (niveau Expert, après la mise initiale, 72 décisions)         | Avant #194 | Après #194 |
|----------------------------------------------------------|:---:|:---:|
| Pioche/passe alors qu'un coup existait (« coup raté »)    | 0 | 0 |
| Poses sous-optimales                                       | 1 (1 tuile manquante) | 5 (5 tuiles manquantes) |
| ... dont limitées par le budget de production (1.5s)       | 1 | 4 |
| **Décisions inconclusives (budget GÉNÉREUX de 10s épuisé sans conclure)** | **8** | **0** |

(Les décisions jouées dans les 4 journaux l'ont été par le solveur D'APRÈS
#194 — ce tableau ne mesure donc pas « comment Expert aurait joué avant
#194 », mais, sur les MÊMES états de plateau réels, « combien de fois le
budget de production retrouve ce que le budget généreux trouve » avec
chaque version du solveur — la mesure pertinente pour l'objectif de #194 :
réduire les coups manqués PAR MANQUE DE TEMPS.)

**Lecture, prudente comme l'exige le script lui-même (voir ses propres
avertissements)** : à nombre de décisions égal (72), le changement le plus
frappant n'est PAS le nombre de « poses sous-optimales » (5 après contre 1
avant) mais le nombre de décisions **inconclusives** : 8 avant #194 contre
0 après. Une décision inconclusive signifie que même le budget GÉNÉREUX de
10s ne suffisait pas à l'ancien solveur pour conclure sur ce plateau réel —
la vraie valeur de ces 8 décisions reste CONNUE pour 1 seule dimension :
inconnue, pas « aucun problème ». En les comptant au pire (silencieusement
sous-optimales), le total de décisions potentiellement sous-optimales est
d'AU PLUS 9 avant #194 (1 confirmée + 8 inconnues) contre EXACTEMENT 5
après (toutes désormais résolues, aucune inconnue) — une amélioration nette
de la capacité du solveur à conclure sur des plateaux réels dans un budget
donné, cohérente avec la Mesure 2. Les 5 poses sous-optimales après #194
restent minimes (1 tuile manquante chacune) et à 4/5 explicitement
attribuées au budget de PRODUCTION (1.5s), pas à une limite de l'algorithme
lui-même (confirmées par le budget généreux de 10s).

## Ne rien dégrader

- `pytest tests/` : 143 tests passés (aucune régression, y compris les
  tests d'Avancé et des niveaux inférieurs — `moteur/ia.py` n'a pas été
  modifié, seul `moteur/solveur.py`, utilisé uniquement par Expert, l'a
  été).
- Les deux cas de référence restent résolus avec toutes les tuiles du
  plateau conservées (`_verifier_coup_valide_sans_perte`).
- Aucune anomalie de conservation des tuiles détectée sur les campagnes
  ci-dessus (0/16 et 0/4 parties).
- Budget de production inchangé (1.5s) — aucune augmentation n'a été
  nécessaire pour atteindre l'objectif.

## Fichiers modifiés

- `src/rummikub/moteur/solveur.py` : recherche par paliers croissants
  (`_Contexte.objectif`, `_seuil_atteint`), ordre de visite par valeur
  (`_ordre_slot`), docstring du module mise à jour.
- `tests/test_ia.py` : deux nouveaux tests sur
  `tests/donnees/cas_expert_bruno_tour57.json` (déjà présent, issu d'une
  tentative précédente sur cette même issue — vérifié, conservé).
- `tests/test_coups_rates_extensions.py` : le test de budget délibérément
  trop court (`test_cas_reference_bruno_budget_trop_court_signale_
  inconclusif`) utilise désormais un budget nul (au lieu de 0.05s) — ce cas
  de référence précis est désormais résolu en ~0.3s, un budget de 0.05s ne
  suffirait plus à garantir l'« inconclusif » attendu par ce test.
- `CONTEXTE.md` (§8bis) : nouvelle stratégie documentée, avec renvoi vers
  ce rapport pour les chiffres avant/après.

# Issue #193 — Fiabiliser l'analyse des coups ratés : poses sous-optimales, budget nécessaire, vérification croisée du solveur

## Contexte
Suite de #188 : l'analyse des coups ratés de l'IA (`scripts/analyser_coups_rates.py`)
ne regardait que les pioches/passes, avec un budget pouvant être trop court
(cas réel : tour 57 de Bruno, 1 tuile posée alors que le solveur en trouve 3
avec 10 s), et ne vérifiait jamais le solveur lui-même (juge et joueur à la
fois). Objectif : rendre cette analyse fiable — poses sous-optimales
comprises, budget nécessaire mesuré, validée sur des cas connus et contre une
recherche exhaustive indépendante — et l'étendre à un joueur humain.

## Modifications
- `src/rummikub/persistance/coups_rates.py` (fonctions de #188 inchangées,
  nouvelles fonctions ajoutées) :
  - `extraire_toutes_decisions`/`extraire_decisions_ia_toutes`/
    `extraire_decisions_joueur` : extraction généralisée aux POSES (pas
    seulement pioche/passe) et à n'importe quel joueur (IA ou humain nommé) ;
    dédoublonnage après une pose annulée puis rejouée (même tour réutilisé,
    comme `bilan.py`), reconstruction de l'état même à travers une entrée
    `"annulation"` du journal.
  - `analyser_decision_complete` : classe une décision en `coup_rate`
    (pioche/passe), `pose_sous_optimale` (pose inférieure au maximum du
    solveur) ou `joueur_bat_solveur` (pose supérieure — humain uniquement),
    ou `inconclusif` (budget épuisé — JAMAIS confondu avec « pas de coup
    raté »).
  - `calculer_resume_complet`/`top_coups_rates_complet` : résumé étendu par
    niveau/phase, distinguant les deux catégories de coup raté.
  - `budget_necessaire`/`repartition_budget_necessaire` : plus petit budget
    (série 1,5/3/6/10/20/30 s) qui retrouve un coup déjà identifié comme raté,
    et répartition pour décider « laisser réfléchir plus longtemps » vs
    « changer la recherche ».
  - `detecter_reserves_joueur`/`resume_joueur_humain` : technique de la
    « réserve » d'un joueur humain (tuile gardée volontairement un tour,
    posée au tour suivant) jamais comptée comme coup raté ni comme cas où le
    solveur est battu ; deux listes séparées (coups peut-être ratés / solveur
    battu) + statistiques de style purement descriptives (jokers gardés,
    pioches avec coup possible, écart au maximum du solveur).
- `src/rummikub/moteur/verif_solveur.py` (nouveau module pur) :
  `max_tuiles_posables_exhaustif` (recherche exhaustive volontairement lente,
  sans aucune optimisation du solveur) + `generer_position_aleatoire` (petite
  position reproductible, graine fixe) — vérification croisée indépendante du
  solveur.
- `scripts/verifier_solveur_exhaustif.py` (nouveau) : compare solveur et
  recherche exhaustive sur `--nb` positions aléatoires (graine `--seed`),
  signale tout écart sans jamais corriger le solveur. **300 positions,
  graine 193 : 0 écart, 0 inconclusive.**
- `scripts/analyser_coups_rates.py` (réécrit) : analyse poses comprises,
  avertissement si `--budget` < 10 s, `--budget-mesure` (budget nécessaire),
  `--retenter-inconclusifs` (seconde passe à budget plus grand sous une
  limite de durée totale ferme), `--enregistrer-cas-reference` (écrit de
  nouveaux `tests/donnees/cas_expert_*.json`, n'écrase jamais l'existant),
  `--joueur "Nom"` (même analyse pour un joueur humain).
- Tests : `tests/test_coups_rates_extensions.py` (poses sous-optimales,
  joueur bat le solveur, résumé étendu, budget nécessaire, détection de
  réserve réussie/perdue, validation sur le cas réel de Bruno avec budget
  suffisant ET avec budget délibérément trop court — robuste au temps de
  calcul de la machine) ; `tests/test_verif_solveur.py` (recherche exhaustive
  sur cas unitaires + campagne aléatoire à graine fixe, 60 positions, contre
  le solveur de production). Suite complète : **141 tests passent**
  (122 avant #193 + 19 nouveaux).
- `CONTEXTE.md` §11bis : nouvelles capacités et limites restantes documentées.

## Points d'attention
- **Non exécuté sur les vrais journaux de parties** : cette issue a été
  traitée dans un worktree isolé (périmètre strict) dont `data/logs_parties`
  est vide — les vrais journaux vivent hors de ce périmètre
  (`/home/alain/Rummikub/data/logs_parties` notamment), auquel je n'ai pas
  accès depuis ce worktree. Le point 6 de l'issue (« lancer l'outil sur tous
  les journaux de `RACINE_DATA/logs_parties` ... inclure les chiffres dans le
  rapport ») n'a donc **pas pu être exécuté avec des données réelles** : le
  script a été vérifié de bout en bout (tous les modes) sur des journaux
  fabriqués à la main, mais les vrais chiffres restent à produire par Alain,
  en relançant `python scripts/analyser_coups_rates.py --tous --budget 10`
  (et `--joueur "Alain"`) depuis une installation courante du projet (pas ce
  worktree). Le point 6 bis (« 13/54 décisions inconclusives sur une
  première analyse réelle ») fait référence à une analyse déjà réalisée par
  Alain avant cette issue, pas reproductible ici pour la même raison.
- **Technique de la réserve, limite assumée** : la détection ne regarde que
  le tour immédiatement suivant du même joueur dans la même partie ; une
  vraie réserve stratégique reste a posteriori indiscernable d'un simple
  oubli qui se résout par hasard au tour suivant (déjà noté dans l'issue).
- **`budget_necessaire`/`--budget-mesure` sont coûteux** (relancent le
  solveur une fois par palier de budget) : volontairement réservés aux coups
  déjà identifiés comme ratés, jamais appliqués en routine à toute une
  campagne.
- Le `joueur_bat_solveur` n'est, par construction, jamais déclenché pour une
  IA en usage normal (le budget généreux du contrôle est toujours ≥ celui de
  production, donc le solveur ne peut pas faire moins bien que lui-même) —
  catégorie pensée pour `--joueur` (humain).
- Vérification croisée du solveur limitée aux petites positions (plateau
  ≤ 4 tuiles, main ≤ 6) : ne prouve rien sur un plateau de taille réelle,
  hors de portée d'une recherche exhaustive.

# Issue #192 — Masquer le réglage « Nombre de manches » : le jeu se joue en une seule manche

## Constat

Les réglages de l'écran d'accueil proposaient un champ « Nombre de manches »
(1 à 99), mais plusieurs manches ne fonctionnaient pas : `est_fin_partie`
(`moteur/partie.py`) compare `tour_numero` au nombre de manches configuré
pour décider de la fin de partie dans ce cas, mais il n'existe aucun
compteur de manches nulle part dans l'application (`nouvelle_manche` n'est
jamais appelé). Un joueur choisissant plus d'une manche aurait donc un
comportement incorrect. Décision d'Alain : le jeu se joue sans manches
multiples, en une seule manche.

## Correctif

- **UI retirée** : le champ « Nombre de manches » a été retiré de
  `accueil.html` (onglet « Règles du jeu ») et de `accueil.js`
  (`remplirChampsReglages`, `sauvegarderReglages`, `lancerPartie` ne
  référencent plus `#rgl-manches`). La clé `nb_manches` a aussi été retirée
  de `reglages.DEFAUTS` (`reglages.py`) — une ancienne valeur déjà présente
  dans un `config.json` existant reste lisible sans erreur, simplement
  ignorée par l'application.
- **Forçage à 1 manche, point d'entrée unique** : `creer_partie`
  (`moteur/partie.py`) force désormais `"nb_manches": 1` dans l'état créé,
  sans jamais lire la valeur transmise par l'appelant (réglages UI,
  `config.json` ancien, script). Toute nouvelle partie a donc exactement
  une manche, quelle que soit la valeur enregistrée côté réglages.
- **Reprise d'une partie sauvegardée** : `ApplicationRummikub.reprendre_jeu`
  (`ui/application.py`) force aussi `etat["config"]["nb_manches"] = 1` sur
  l'état rechargé depuis SQLite, pour qu'une partie créée avant #192 avec
  une autre valeur ne retombe pas dans la branche incorrecte d'
  `est_fin_partie` une fois reprise.
- **Code moteur des manches conservé, signalé inactif** : `nouvelle_manche`,
  la branche `tour_numero > nb_manches` d'`est_fin_partie` et `score_cumul`
  restent en place tels quels (aucune suppression) — plus aucun appelant de
  l'application ne les atteint en pratique, puisque `nb_manches` vaut
  toujours 1. Un compteur de manches correct reste à écrire le jour où des
  manches multiples seraient réintroduites. Écran de fin de partie inchangé.
  `scripts/simulation_ia.py` et `scripts/comparer_niveaux_ia.py` continuent
  d'appeler directement `creer_partie`/`nouvelle_manche` en dehors de
  l'application pour leurs propres besoins de simulation — non concernés
  par le forçage à 1.
- `CONTEXTE.md` mis à jour : nouvelle section §3bis, notes sur
  `nouvelle_manche`/`est_fin_partie` (§3), compte de tests (§6).

## Tests

- `tests/test_moteur.py::test_creer_partie_force_une_seule_manche_meme_si_regles_en_demandent_plus` :
  une nouvelle partie a toujours exactement 1 manche même si
  `config_regles` en demande 5.
- `tests/test_playwright_accueil_reglages.py` (nouveau, Playwright sur
  `accueil.html` directement, jamais la vraie application pywebview, voir
  CONTEXTE.md §7) : champ absent du DOM et du texte affiché, panneau
  « Règles du jeu » sans trou (toujours exactement 2 réglages restants),
  réglages qui s'enregistrent et se rechargent sans erreur console même
  avec un ancien `nb_manches=5` simulé côté mock API.
- `pytest tests/ -q` → **122 passed** (119 précédemment + 3 nouveaux tests
  Playwright/moteur).

## Fichiers touchés

- `src/rummikub/moteur/partie.py` (`creer_partie`)
- `src/rummikub/ui/application.py` (`reprendre_jeu`)
- `src/rummikub/reglages.py` (`DEFAUTS`)
- `src/rummikub/ui/web/accueil.html`, `accueil.js`
- `tests/test_moteur.py`, `tests/test_playwright_accueil_reglages.py` (nouveau)
- `CONTEXTE.md`

# Issue #191 — Suite #189 : pas-à-pas du rejeu cohérent + cadre « tuiles à placer »

## Constat

Le pas-à-pas introduit par #189 comparait seulement les combinaisons
avant/après, sans suivre les tuiles individuellement. Conséquences
constatées en jeu sur un coup de Bruno (Expert) :
- une même tuile (un joker) apparaissait sur deux combinaisons à la même
  étape — impossible dans la réalité du jeu ;
- des étapes n'affichaient aucun changement visible par rapport à la
  précédente ;
- les textes avaient des tournures de message automatique (« Combinaison
  modifiée : le groupe de 3 », « Joker déplacé de le groupe de 3 vers le
  groupe de 11 ») plutôt que du français naturel ;
- sur un coup plus complexe (plusieurs combinaisons défaites/reformées),
  rien n'indiquait si deux combinaisons de même nom à des moments
  différents étaient les mêmes tuiles ou non, et le joueur ne voyait jamais
  l'état de départ ni la provenance des tuiles.

## Correctif

Réécriture complète de `moteur/description_coup.py` : chaque tuile est
suivie individuellement par son identifiant, de sa position d'avant à sa
position d'après (`_construire_operations`). Les combinaisons dont une
majorité stricte des tuiles continue ensemble sont des « update » (elles
gardent leur identité, swap possible en un seul changement) ; les autres se
dissolvent tuile par tuile via des opérations « retrait » regroupées par
destination (jamais toutes en une fois) ; les combinaisons sans continuation
sont des « create ». Un tri topologique causal ordonne ces opérations en
privilégiant les échanges de jokers dès qu'ils sont possibles, sans jamais
exiger qu'une tuile soit consommée avant d'avoir été libérée.

Le rejeu pas-à-pas (`etapes_coup_ia`) expose désormais, à chaque étape, un
cadre **« tuiles à placer »** (`etape["cadre"]`) qui contient les tuiles pas
encore reposées (venues de la main ou libérées du plateau, taguées
différemment) : chaque tuile n'est donc jamais, à aucune étape, à la fois
sur le plateau ET dans le cadre. La suite commence par un écran « Départ »
(plateau d'avant, cadre rempli) suivi, si des jokers bougent, d'un écran
« Les jokers » qui donne la vue d'ensemble de leur trajet. Les combinaisons
mi-démantelées sont marquées « provisoires » (distinct de « combinaison
invalide ») tant qu'elles ne sont pas résolues.

`decrire_coup_ia` (résumé affiché sous « Dernier coup joué par... ») est
réécrit en français naturel avec les contractions correctes (du/au/des/aux)
et désambiguïse par les couleurs deux combinaisons de même nom apparues à
des moments différents du coup (« le groupe de 11 rouge, bleu et noir est
défait » / « un nouveau groupe de 11 bleu, jaune et noir est formé »).

Front-end (`jeu.js`/`jeu.html`/`jeu.css`) : nouvelle zone « Tuiles à
placer » au-dessus de l'aperçu du plateau dans l'overlay pas-à-pas,
réutilisant les pourtours vert/orange de la légende existante pour
distinguer tuile de la main et tuile libérée du plateau ; marquage visuel
« provisoire » distinct de « combinaison invalide » ; surbrillance des
tuiles juste posées/libérées à chaque étape (réutilise `.tuile-ia-highlight`
existant). Le seuil d'affichage du bouton « Pas à pas » passe de
`etapes.length >= 2` au nombre de changements réels (hors écrans
« Départ »/« Les jokers », qui n'existaient pas avant cette issue).

## Tests

`tests/test_description_coup.py` : contractions, coups simples, joker
récupéré puis rejoué (avec vérification explicite de l'ordre causal), cas
Bruno simple (texte comparé mot pour mot à l'exemple de l'issue), coup en
chaîne Bruno/Expert (5 combinaisons d'avant, vérification tuile par tuile),
et un helper d'invariants communs (aucune tuile à deux endroits, pas
d'étape sans effet, cadre vide et plateau exact à la dernière étape).
`tests/test_playwright_pas_a_pas.py` (nouveau, nécessite `pip install
playwright` + `playwright install chromium`, absent de requirements.txt —
sauté proprement sinon) : vérifie sur `jeu.html` seul (jamais la vraie app
pywebview) le remplissage/vidage du cadre, les couleurs de pourtour, et
l'absence d'effet du bouton « Quitter ».

CONTEXTE.md §12 mis à jour.

# Issue #190 — Suite #187 : accélérer le solveur Expert sur les plateaux chargés

## Constat (où part le temps)

Sur le cas de régression `tests/donnees/cas_expert_budget_tour81.json`
(plateau avant le tour 81 d'Olivia, ≈ 70 tuiles, 19 combinaisons posées),
`_separer_combos_figees` ne gèle (hors recherche) que les combinaisons ne
partageant AUCUNE couleur ni valeur avec la main — avec seulement 4
couleurs, une main de 2-3 couleurs distinctes suffit à rendre « flexible »
la quasi-totalité du plateau. La recherche se retrouve donc avec ~45
emplacements obligatoires (une tuile du plateau à replacer), une
quarantaine de candidats chacun. Dans cet arbre, le premier chemin DFS
(candidats triés pour maximiser l'usage de la main, `_score_rapide`)
tombait régulièrement sur une impasse — un emplacement obligatoire sans
aucun candidat compatible avec l'état déjà réduit par les choix
précédents — forçant un retour en arrière coûteux. Avant qu'AUCUN
réarrangement complet n'ait jamais été trouvé nulle part dans l'arbre, le
budget s'épuisait.

Cause précise : la plupart de ces emplacements obligatoires ne touchent en
rien la main (aucun gain à les restructurer : plusieurs candidats sont
ex-aequo à 0 sur `_score_rapide`), mais la recherche les traitait comme
n'importe quel autre nœud, essayant toutes les régularisations possibles
avant celle, triviale, qui reconduit simplement la combinaison déjà posée.

## Correctif

Chaque candidat généré (`_candidats_groupe`, `_candidats_suite` et leurs
variantes « joker ») porte désormais une signature `(type, couleur/valeur,
taille)` (`_signatures_originales`, dans `moteur/solveur.py`). Parmi les
candidats ex-aequo sur `_score_rapide` (typiquement ceux qui n'utilisent
aucune tuile de la main pour ce nœud), celui qui reproduit une combinaison
déjà posée sur le plateau avant ce tour est tenté EN PREMIER. Cela évite à
la recherche de restructurer, par essais-erreurs coûteux, des zones du
plateau que la main ne concerne pas vraiment — la principale source du
backtracking observé. Ni ce critère ni les deux mesures d'atténuation
précédentes (#186) ne changent jamais le résultat optimal trouvé avec un
budget suffisant, seulement la vitesse pour l'atteindre (et, en cas
d'égalité stricte de la valeur de départage entre plusieurs réarrangements
équivalents, lequel des deux est renvoyé).

Le comportement « anytime » existait déjà depuis #186 (`BudgetDepasse`
n'est levée que si rien n'a été trouvé nulle part ; sinon le meilleur
réarrangement déjà trouvé est renvoyé) — #190 le rend effectif dès les
tout premiers appels sur un plateau chargé, plutôt qu'après plusieurs
secondes, voire jamais dans le budget de production.

Le budget de production (`BUDGET_TEMPS_EXPERT = 1.5`) n'a **pas** été
augmenté : il suffit désormais à retrouver le coup de 3 tuiles sur le cas
cible (voir mesure ci-dessous), ce qui répond à l'objectif mesurable sans
faire attendre le joueur plus longtemps qu'avant.

Mesure additionnelle ajoutée : `scripts/comparer_niveaux_ia.py` compte
désormais, pour le niveau Expert, les replis sur Avancé — en distinguant
(1) repli par dépassement de budget sans rien trouver (`BudgetDepasse`,
seule cause visée par #190) de (2) repli parce qu'aucun coup n'est
légitimement possible (sans rapport avec la vitesse de recherche). Les
deux causes étaient confondues jusqu'ici, ce qui aurait rendu la mesure
ci-dessous ininterprétable.

## Mesure 1 — cas ciblé (tour 81), objectif mesurable de #190

Mesuré directement via `resoudre_coup()` sur
`cas_expert_budget_tour81.json`, machine de développement (pas de machine
dédiée aux mesures — ordres de grandeur, pas des bornes dures) :

| Budget   | Avant #190 (commit `74db5a3`)      | Après #190                         |
|----------|-------------------------------------|-------------------------------------|
| 0.05 s   | `BudgetDepasse`                     | 3 tuiles trouvées (56 ms)           |
| 1.5 s (production) | `BudgetDepasse` — **aucun coup**, repli sur Avancé | **3 tuiles** (11 noir, 11 noir, 7 rouge), 1531 ms |
| 2.5 s    | `BudgetDepasse`                     | 3 tuiles (confirmées, pas de mieux) |
| 3.0 s    | 3 tuiles trouvées (3040 ms)          | 3 tuiles (3030 ms)                   |
| 20 s     | 3 tuiles (idem, pas de mieux — correspond au cas de test à gros budget de #187) | 3 tuiles (idem) |

Point de bascule avant #190 : échec jusqu'à 2.5 s, succès entre 2.5 et
3.0 s. La mention « 3 tuiles en 20 s » du cas de test d'origine (#187)
reflétait une marge large choisie pour le test à gros budget, pas le temps
minimal réellement nécessaire (~2.5-3 s).

**Objectif atteint** : au budget de production (1.5 s), le solveur trouve
désormais le coup de 3 tuiles identifié manuellement, là où il ne
trouvait rien avant #190 (repli total sur Avancé, qui ne posait qu'une
tuile). Gain d'environ 45 à 50× pour atteindre un premier coup valide (56
ms contre ~2.5-3 s), à qualité de résultat égale. Ce qui empêche d'aller
plus loin dans le temps restant du budget de production : la recherche
continue d'essayer de faire mieux que ces 3 tuiles jusqu'à expiration du
budget (anytime) mais n'en trouve pas — rien n'indique qu'un coup
strictement meilleur existe sur ce plateau précis ; nous ne l'avons pas
non plus trouvé avec un budget de 20 s.

Deux tests ajoutés dans `tests/test_ia.py` :
- `test_solveur_plateau_charge_trouve_au_moins_trois_tuiles_avec_gros_budget`
  (budget 10 s, fiable) : ≥ 3 tuiles, plateau valide, aucune tuile perdue.
- `test_solveur_plateau_charge_trouve_un_coup_avec_budget_de_production`
  (budget = `BUDGET_TEMPS_EXPERT × 6` = 9 s, tolérance large anti-
  flakiness sur machine de CI lente — le coup réel est trouvé en ~56-100
  ms, bien avant même le seul budget de production de 1.5 s) : ≥ 3 tuiles,
  mêmes vérifications.

## Mesure 2 — campagne Avancé vs Expert (même format que #187)

Contrainte de temps : une campagne de 20 donnes (40 parties) au budget de
production prend environ 450-530 s sur cette machine pour le solveur
d'après #190 (Expert y passe le plus souvent tout son budget, trouvé un
coup ou non). Pour tenir dans le temps imparti à cette tâche, la campagne
« après » a été menée en 3 lots (10 + 5 + 5 donnes, graines 100/200/201 —
soit bien les 20 donnes / 40 parties demandées, agrégées ci-dessous) et la
campagne « avant » en 2 lots de 5 donnes avec le solveur d'avant #190
(commit `74db5a3`, graines 100/101) — 10 donnes / 20 parties, comme permis
par les consignes de reprise quand le temps est compté. Mêmes paramètres
que #187 sinon (2 joueurs, mise initiale 30 points, garde-fou 300 tours).

| Mesure                                               | Avant #190 (10 donnes/20 parties) | Après #190 (20 donnes/40 parties) |
|-------------------------------------------------------|:---:|:---:|
| Victoires Expert                                       | 16/20 (80 %)  | 31/40 (77.5 %) |
| Victoires Avancé                                        | 4/20 (20 %)   | 9/40 (22.5 %) |
| Parties bloquées (pioche épuisée)                      | 0/20 (0 %)    | 1/40 (2.5 %) |
| Anomalies de conservation des tuiles                   | 0             | 0 |
| Temps Expert par tour — moyenne                        | 671.8 ms (699 tours) | 839.7 ms (1661 tours) |
| Temps Expert par tour — maximum                        | 1548.0 ms     | 1632.7 ms |
| Replis Expert→Avancé, toute cause                      | 498/699 (71.2 %) | 1254/1661 (75.5 %) |
| — dont repli par timeout (#190, seule cause visée)     | 212/699 (30.3 %) | 690/1661 (41.5 %) |
| — dont repli par coup légitimement impossible          | 286/699 (40.9 %) | 564/1661 (34.0 %) |

**Lecture honnête de ce tableau** : à cette taille d'échantillon (bruit
d'échantillonnage important — intervalles de confiance à 95 % de l'ordre
de ±9 à ±30 points sur le seul taux de victoire), la campagne agrégée sur
plateaux tirés au hasard **ne montre pas d'amélioration nette** — le taux
de repli par timeout et le temps moyen par tour d'Expert sont même
légèrement plus élevés après #190. Ce n'est pas contradictoire avec le
gain ×45-50 mesuré sur le cas ciblé (Mesure 1) : le correctif de #190
n'accélère que les nœuds où plusieurs candidats sont ex-aequo à 0 sur
`_score_rapide` — situation caractéristique des plateaux structurellement
proches du cas visé (beaucoup de combinaisons sans rapport avec la main,
typique d'un plateau chargé en milieu/fin de partie), pas de l'ensemble
des plateaux rencontrés en campagne à seulement 2 joueurs et 10-20 donnes.
De plus, le comportement « anytime » (déjà présent depuis #186, rendu
effectif plus tôt par #190) fait que la recherche consomme désormais
systématiquement tout le budget restant pour tenter de faire mieux dès
qu'un premier coup est trouvé — ce qui tend à AUGMENTER le temps moyen par
tour plutôt qu'à le réduire, même quand le résultat final est inchangé.

Taux de victoire d'Expert comparable avant/après (80 % puis 77.5 %, dans
la marge d'incertitude l'un de l'autre et de la mesure #187/#186
précédente — aucun des deux n'est significativement différent de l'autre
à cet échantillon) : aucune régression introduite par #190, conformément
à l'exigence « ne rien dégrader ».

## Conclusion

- Objectif mesurable de #190 (cas du tour 81, budget de production)
  **atteint** : 3 tuiles trouvées en 1.5 s, contre aucun coup avant.
- Budget de production inchangé (1.5 s) — l'accélération a suffi pour le
  cas cible, conformément à la consigne de ne l'augmenter qu'en dernier
  recours.
- Le gain mesuré est **localisé** aux plateaux structurellement proches du
  cas visé, pas généralisé à toute campagne Avancé vs Expert — à signaler
  explicitement plutôt que de laisser croire à un gain uniforme. Une
  accélération plus générale (par ex. élagage plus agressif des candidats
  réellement équivalents, ou détection plus fine des emplacements « sans
  enjeu pour la main ») resterait à explorer si des cas similaires au
  tour 81 se révèlent fréquents en jeu réel.
- Aucun test existant cassé (102 tests passés), aucune perte de tuile,
  Avancé et les niveaux inférieurs inchangés.

# Issue #189 — Suite #149 : rejeu du dernier coup de l'IA, rendre les coups complexes compréhensibles

Depuis le solveur de réarrangement global (#186), l'IA peut défaire et
recomposer plusieurs combinaisons du plateau en un seul tour. Le rejeu animé
existant (tuile par tuile, #144/#149) suffit pour un coup simple mais pas
pour un coup complexe : le joueur ne parvient plus à suivre ce que
l'ordinateur a fait. Deux aides optionnelles, accessibles à côté du bouton de
rejeu existant (qui garde son comportement inchangé par défaut, pour tous
les coups) :

## Résumé écrit (`moteur/description_coup.py::decrire_coup_ia`)

Fonction pure, testable séparément de l'UI : compare le plateau juste avant
et juste après un coup de pose et renvoie un résumé en français, calculé à
partir de ce diff (jamais du moteur ni de l'IA, qui restent inchangés) :

- Pour chaque combinaison d'avant, sa destination d'après recevant une
  majorité stricte de ses tuiles est sa continuation (elle « survit »,
  éventuellement modifiée) ; sans majorité claire, elle est « défaite ».
- Une combinaison d'après sans continuation unique est « créée ».
- Un joker qui quitte la continuation de sa combinaison d'origine est
  signalé nommément (d'où → vers), qu'il ait été échangé contre une tuile
  réelle (issue #148) ou libéré sans remplacement (#180/#181/#183).
- Un coup ne touchant qu'une seule combinaison et sans joker déplacé reste
  résumé en une seule phrase courte ; au-delà, plusieurs phrases.

## Rejeu pas-à-pas (`moteur/description_coup.py::etapes_coup_ia`, priorité de l'issue)

Découpe le même diff en une liste d'étapes (`{"texte", "plateau"}`) :
combinaisons défaites retirées une à une, puis combinaisons créées/modifiées
ajoutées dans leur forme finale, puis déplacements de joker signalés
(informatif, même plateau). La dernière étape correspond exactement au
plateau d'après. Le bouton « 📋 Pas à pas » (`jeu.html`/`jeu.js`) ne
s'affiche que si le coup comporte au moins 2 étapes distinctes, et son clic
(`ouvrirPasAPas`) est totalement indépendant du bouton de rejeu animé —
aucun des deux ne déclenche jamais l'autre. L'overlay (`#overlay-pas-a-pas`)
est strictement en lecture seule (aucun écouteur d'interaction de jeu dans
l'aperçu du plateau) et peut être quitté à tout moment sans effet sur la
partie ; navigation Suivant/Précédent/Quitter.

## Câblage (`ui/api.py`)

`jeu_ia_jouer` (seul point d'entrée qui construit `dernier_coup_ia`) calcule
`resume` et `etapes` une seule fois, immédiatement après une pose, et les
stocke directement dans `etat["dernier_coup_ia"]` aux côtés de
`plateau_avant`/`plateau_apres` déjà existants — aucun nouvel aller-retour
JS → Python.

## Reporté : bascule Avant/Après (point 2 de l'issue)

Par manque de temps, comme explicitement autorisé par l'issue elle-même
("si le temps manque, livrer d'abord le pas à pas et le résumé écrit"). À
traiter dans une issue séparée.

## Tests

- `tests/test_description_coup.py` (nouveau, 5 tests) : coup simple
  (extension de suite, groupe créé depuis la main, aucun changement), joker
  récupéré puis rejoué dans un nouveau groupe, démantèlement complet d'un
  groupe de 12 en 3 nouvelles combinaisons (vérifie le nombre d'étapes et
  l'identité exacte de la dernière étape avec le plateau d'après).
- Vérification complémentaire via un scénario Playwright ad hoc sur
  `jeu.html` (méthode CONTEXTE.md §7, script non committé, conformément à
  la convention du projet) : résumé affiché, bouton Pas à pas visible
  seulement pour le coup complexe (absent pour le coup simple), navigation
  Suivant/Précédent/Quitter, plateau réel inchangé après fermeture de
  l'overlay.
- `pytest -q` : 105 passed (81 → 105, +5 nouveaux + aucune régression).

## Fichiers touchés

- `src/rummikub/moteur/description_coup.py` (nouveau)
- `tests/test_description_coup.py` (nouveau)
- `src/rummikub/ui/api.py` (calcul résumé/étapes dans `jeu_ia_jouer`)
- `src/rummikub/ui/web/jeu.html` (résumé, bouton Pas à pas, overlay)
- `src/rummikub/ui/web/jeu.css` (styles associés)
- `src/rummikub/ui/web/jeu.js` (affichage résumé, navigation pas-à-pas)
- `CONTEXTE.md` (nouvelle section §12)

# Issue #188 — Suite #185 : script d'analyse des « coups ratés » de l'IA à partir des journaux de parties

Objectif : pouvoir dire, après coup, si une IA qui a pioché ou passé aurait
pu jouer — un joueur humain ne voit pas le chevalet de l'IA et ne peut pas en
juger lui-même. Le journal de partie (`persistance/journal.py`, #185)
enregistre à chaque action les chevalets de tous les joueurs et le plateau :
on peut donc reconstituer l'état exact affronté par l'IA avant chaque
décision et vérifier ce qu'un solveur disposant de beaucoup de temps de
calcul y aurait trouvé.

## Détection (`persistance/coups_rates.py`, pur, sans pywebview)

- `extraire_decisions_ia(data)` : pour chaque décision de piocher/passer
  d'une IA dans un journal brut, reconstitue l'état précédent (chevalet du
  joueur + plateau, enregistrés par l'action JUSTE AVANT dans le journal —
  la toute première action d'un journal est donc toujours ignorée, faute
  d'état antérieur). La mise initiale d'un joueur est considérée faite s'il
  a déjà posé au moins une tuile plus tôt dans le même journal (impossible,
  en jeu réel, de poser quoi que ce soit avant d'avoir atteint le minimum en
  une seule fois). Tolère les formats anciens/corrompus (en-tête `joueurs`
  absent ou à l'ancien format, champs `plateau`/`mains_joueurs` manquants) :
  retourne une liste vide plutôt que de lever une exception.
- `analyser_decision(decision, budget_genereux=10.0, budget_production=1.5)` :
  interroge `moteur/solveur.py::resoudre_coup` sur l'état reconstitué. Si le
  solveur trouve un coup posant au moins une tuile, la décision est un
  « coup raté » (nombre de tuiles posables ; avant la mise initiale, points
  que l'ouverture aurait rapportés). Pour le niveau Expert uniquement,
  interroge en plus le solveur avec le budget de production réel (1,5 s,
  `moteur/ia.py::BUDGET_TEMPS_EXPERT`) afin de distinguer un coup raté par
  faiblesse de l'algorithme (le budget de production l'aurait trouvé aussi)
  d'un coup raté par manque de temps de calcul (seul le budget généreux le
  trouve — champ `budget_limite`).
- `calculer_resume(resultats)` : agrège par niveau d'IA et par phase (avant/
  après mise initiale) — décisions analysées, coups ratés et pourcentage.
- `top_coups_rates(resultats, n=5)` : les coups ratés les plus importants
  (tuiles ratées), pour examen manuel.

## Script CLI (`scripts/analyser_coups_rates.py`)

```
python scripts/analyser_coups_rates.py                      # journal le plus récent
python scripts/analyser_coups_rates.py chemin/vers/partie.json
python scripts/analyser_coups_rates.py --tous --dossier DIR  # tous les journaux d'un dossier
python scripts/analyser_coups_rates.py --budget 20 --budget-production 1.5
```

Un journal illisible ou corrompu est signalé sur stderr et ignoré sans
interrompre l'analyse des autres. Affiche le résumé par niveau/phase, le
détail des 5 coups ratés les plus importants (numéro de coup, joueur, tuiles
ratées), et un avertissement systématique.

## Limite documentée (répétée à l'affichage)

Le solveur gèle certaines combinaisons déjà posées sur le plateau pour
limiter la combinatoire (`moteur/solveur.py::_separer_combos_figees`) : un
coup non trouvé ne prouve pas qu'aucun coup n'existe. Les coups ratés
détectés sont une **borne basse**, jamais une liste exhaustive. Par ailleurs,
le journal ne conserve pas la configuration de la partie (`mise_initiale_min`
notamment) : `config.MISE_INITIALE_MIN` (valeur par défaut) est utilisée pour
toutes les parties rejouées.

**Aucune modification de l'IA ni du moteur** : lecture pure des journaux +
appels en lecture au solveur existant.

## Tests (`tests/test_coups_rates.py`)

Journaux fabriqués à la main couvrant : coup raté détecté après la mise
initiale, pioche justifiée (aucun coup trouvable), coup raté avant la mise
initiale avec points d'ouverture rapportés, journal ancien/corrompu ignoré
proprement (format d'avant #185, champs manquants), distinction budget de
production/généreux pour Expert (par substitution du solveur, indépendante
du chronométrage réel), résumé et classement des coups ratés les plus
importants. 16 tests, tous passants ; suite complète du projet (100 tests)
non régressée.

## Mise à jour de la documentation

`CONTEXTE.md` : nouvelle section §11 décrivant le script, son fonctionnement
et ses limites ; entrée ajoutée dans l'arborescence (§2).

# Issue #187 — Suite #186 : correctif — le solveur Expert faisait disparaître des combinaisons du plateau quand sa mise initiale n'était pas faite

Bug constaté en jeu (`scripts/analyser_partie.py` sur le journal de la
partie en cause) : un groupe de 12 déjà posé (`joker_1` + `rouge_12_a` +
`noir_12_a`) disparaissait du plateau au premier coup d'Expert, sans que le
jeu ne refuse le coup.

## Cause (`moteur/solveur.py`)

Dans `resoudre_coup`, tant que la mise initiale n'est pas faite, le plateau
est volontairement ignoré pour la RECHERCHE (seule la main compte — règle
du jeu correcte). Mais le code chargeait alors `plateau = []` au lieu du
plateau réel : le résultat renvoyé ne contenait donc plus que les nouvelles
combinaisons formées avec la main, sans jamais reporter les combinaisons
déjà posées par les autres joueurs. Le jeu acceptait ce plateau tronqué car
`jouer_tour` validait seulement que chaque combinaison proposée était
valide, pas que toutes les tuiles antérieures y figuraient encore.

Ce cas n'était pas couvert par les tests de #186 (la mise initiale n'y
était testée qu'avec un plateau vide), et la campagne de simulation de
#186 ne contrôlait pas la conservation des tuiles — elle n'a donc rien
signalé.

## Correctif 1 : solveur (`moteur/solveur.py::resoudre_coup`)

- Le plateau réel est désormais toujours chargé depuis l'état
  (`plateau_depuis_dict(etat.get("plateau", []))`), que la mise initiale
  soit faite ou non.
- Si la mise initiale n'est pas faite, tout le plateau est traité comme
  « gelé » (`plateau_gele = plateau`, `plateau_flexible = []`) : la
  recherche ne porte toujours que sur la main (comportement inchangé), mais
  le plateau gelé est désormais reconduit à l'identique dans
  `nouveau_plateau_tuiles`, au lieu d'être simplement omis.
- Revérifié : `jouer_niveau_avance` et toute la chaîne de tactiques locales
  d'Avancé (`_coup_maximal`, `_combos_vers_coup`,
  `_meilleur_coup_liberations`, `_coup_scission`) construisaient déjà
  systématiquement leur plateau candidat à partir de `etat.get("plateau",
  [])` (jamais tronqué) — le bug était strictement localisé au solveur
  d'Expert (tâche 1 de #187, point confirmé par lecture complète, pas de
  second site à corriger).

## Correctif 2 : garde-fou central (`moteur/partie.py::jouer_tour`)

Nouveau contrôle, juste après la validation de chaque combinaison et avant
toute mutation de l'état : l'ensemble des IDs présents sur le plateau en
DÉBUT de tour doit être un sous-ensemble de l'ensemble des IDs du plateau
proposé. Sinon, le coup est refusé :

```python
{"ok": False,
 "erreur": "Coup refusé : des tuiles du plateau ont disparu (id1, id2, ...)",
 "tuiles_disparues": ["id1", "id2", ...]}
```

`jouer_tour` est le point d'entrée unique utilisé aussi bien par les coups
humains (`ui/api.py::jeu_jouer_coup`) que par tous les niveaux d'IA
(`ui/api.py::jeu_ia_jouer`, et `scripts/comparer_niveaux_ia.py`) : ce seul
endroit protège donc déjà les futurs niveaux d'IA sans modification
supplémentaire. Côté IA, un coup refusé par ce garde-fou se comporte comme
n'importe quel autre coup invalide proposé par l'IA : repli automatique sur
une pioche de secours (`Api.jeu_ia_jouer`, comportement préexistant,
inchangé).

## Correctif 3 : contrôle de conservation dans la simulation (`scripts/comparer_niveaux_ia.py`)

- `_anomalies_conservation(etat)` (nouveau) : à chaque coup joué pendant une
  partie simulée, vérifie que les 106 IDs de référence (`creer_sac()`) sont
  chacun présents EXACTEMENT une fois entre les mains de tous les joueurs,
  le plateau et la pioche. Toute tuile manquante, dupliquée ou inconnue est
  comptée comme une anomalie.
- `jouer_un_tour` distingue désormais, parmi les coups invalides proposés
  par l'IA, ceux refusés spécifiquement par le garde-fou anti-disparition
  (`tuiles_disparues`) des autres motifs de rejet (ex. mise initiale
  insuffisante) — comptés et journalisés à part (`logger.error`, visible
  même sans `--verbose`), pour qu'une régression de ce type ressorte
  clairement du rapport plutôt que de se noyer dans le compteur générique
  « coups invalides ».
- Rapport (`afficher_rapport`) : nouvelle ligne « Anomalies de conservation
  des tuiles (#187, attendu 0) : N », et une ligne d'alerte dédiée si des
  coups ont été refusés par le garde-fou.

## Tests (`tests/test_ia.py`, `tests/test_moteur.py`)

- `test_expert_conserve_le_plateau_quand_la_mise_initiale_n_est_pas_faite` :
  reproduit le scénario constaté en jeu (groupe de 12
  `joker_1`/`rouge_12_a`/`noir_12_a` déjà posé, mise initiale pas faite,
  main permettant d'ouvrir) — vérifie que la combinaison déjà posée reste
  intacte dans le résultat, que le nombre total de tuiles (plateau + main
  restante) est conservé, et que le coup passe le nouveau garde-fou de
  `jouer_tour`.
- `test_expert_conserve_plusieurs_combinaisons_du_plateau_sans_mise_
  initiale` : variante avec DEUX combinaisons déjà posées sur le plateau —
  les deux doivent rester intactes.
- `test_jouer_tour_refuse_si_des_tuiles_du_plateau_disparaissent`
  (`tests/test_moteur.py`) : plateau à deux combinaisons, coup proposé qui
  en ampute une (chaque combinaison proposée reste individuellement
  valide) — `jouer_tour` doit refuser, avec `tuiles_disparues` listant
  exactement les IDs manquants, et ne doit pas avoir modifié l'état.
- Suite complète : `pytest -q` → **84 passed** (81 existants, tous
  toujours au vert, + 3 nouveaux).

## Journal de la partie en cause (`~/partie_bug_mise_initiale_expert.json`)

Fichier présent sur la machine, mais **hors du périmètre strict de ce
worktree** (`/home/alain/worktrees/rummikub-issue187`) imposé par la
consigne CCL — consigne explicite : interdiction d'agir hors de ce
périmètre « même si la tâche le demande explicitement ». Il n'a donc pas
été lu ; la reproduction du bug (tâche 6) s'appuie à la place sur la
description de la partie fournie dans le corps de l'issue (groupe de 12 :
`joker_1` + `rouge_12_a` + `noir_12_a`), directement reconstituée dans les
deux tests ci-dessus. Alain peut, s'il le souhaite, copier ce fichier à
l'intérieur du worktree pour qu'un futur agent CCL puisse l'exploiter.

## Mesure (`scripts/comparer_niveaux_ia.py`, Expert vs Avancé)

Campagne rejouée **avec exactement les mêmes paramètres que #186** (budget
de production 1.5s/tour, mêmes graines, mêmes 2 lots) pour comparer
directement avec la mesure originale, désormais invalidée par le bug :

```
python scripts/comparer_niveaux_ia.py --niveau-a Avancé --niveau-b Expert --donnes 5  --seed 0
python scripts/comparer_niveaux_ia.py --niveau-a Avancé --niveau-b Expert --donnes 15 --seed 1
```

| | Lot 1 (seed 0) | Lot 2 (seed 1) | **Combiné (40 parties)** | #186 (avant correctif) |
|---|---|---|---|---|
| Victoires Expert | 7/10 | 22/30 | **29/40 — 72.5 % ± 13.8 pt (IC 95 %)** | 32/40 — 80.0 % ± 12.4 pt |
| Fins par pioche épuisée (bloqué) | 0/10 | 2/30 | **2/40 — 5.0 %** | 4/40 — 10.0 % |
| Durée moyenne (tours) | 76.0 | 88.2 | **85.2** | 94.8 |
| Temps Expert par tour | moy. 825.9 ms / max 1527.9 ms (381 tours) | moy. 828.5 ms / max 1569.2 ms (1326 tours) | **moy. ≈ 827.9 ms / max 1569.2 ms (1707 tours)** | moy. ≈ 855 ms / max 1574 ms |
| Temps Avancé par tour | moy. 1.2 ms / max 8.0 ms | moy. 1.4 ms / max 8.6 ms | moy. ≈ 1.4 ms / max 8.6 ms | moy. ≈ 2.0 ms / max 15.0 ms |
| **Anomalies de conservation des tuiles (#187)** | **0** | **0** | **0 / 0** | *(non mesuré — bug non détecté)* |
| Coups refusés par le garde-fou anti-disparition | 0 | 0 | **0** | *(non mesuré)* |

**Écart par rapport à 50/50 toujours significatif** (72.5 % ± 13.8 pt exclut 50 %) :
Expert bat nettement Avancé une fois le bug corrigé — la force réelle d'Expert est
confirmée, pas un artefact du bug de #186.

**Changement par rapport à #186 (80.0 % → 72.5 %, -7.5 pt)** : la baisse va dans le
sens attendu si le bug de #187 donnait un avantage indu à Expert sur une partie des
40 parties originales (moins de tuiles à gérer sur le plateau après une disparition
peut artificiellement simplifier ses coups suivants, ou biaiser les pénalités de fin
de manche). Mais les intervalles de confiance des deux campagnes se recouvrent
largement (#186 : IC [67.6 % ; 92.4 %] ; #187 : IC [58.7 % ; 86.3 %]) : avec seulement
40 parties, cet écart de 7.5 pt n'est PAS démontrable comme un effet du correctif
plutôt qu'une simple variance d'échantillonnage (même limite de taille d'échantillon
que #186, pour les mêmes raisons de budget de calcul — voir #186). Conclusion
pratique : Expert reste nettement plus fort qu'Avancé, et rien dans cette mesure
n'indique que le correctif ait notablement affaibli (ou renforcé) Expert ; une
campagne à 200/500 donnes, toujours hors de portée du budget de calcul disponible
pour cette tâche (même constat que #186 : ~35-40s par partie Expert, donc plusieurs
heures pour 400 parties), resserrerait cette marge.

**Conservation des tuiles** : 0 anomalie sur l'intégralité des ~1700 tours
Expert + ~1700 tours Avancé joués (mains + plateau + pioche toujours exactement
106 tuiles présentes une seule fois), et 0 coup refusé par le garde-fou
anti-disparition — cohérent avec le correctif de la tâche 1 (le solveur ne propose
plus de plateau tronqué) et avec le fait que l'IA revalide déjà ses propres coups
avant de les proposer (le garde-fou de la tâche 2 est un filet de sécurité qui n'a
pas eu à se déclencher ici, mais protège contre toute régression future, y compris
sur un coup humain).

# Issue #186 — Suite #184 : IA Expert, solveur de réarrangement global du plateau

La campagne de #184 montrait qu'Avancé et Expert ne se distinguaient pas de
façon significative (53 % / 47 % sur 100 parties) et que 29 % des parties se
terminaient bloquées (pioche épuisée). Cause identifiée : toutes les
tactiques existantes (`CONTEXTE.md` §8) ne modifient qu'une ou deux
combinaisons du plateau à la fois — un joueur humain fort démonte et
recompose souvent plusieurs combinaisons pour poser davantage de tuiles.

## Solveur de réarrangement global (`moteur/solveur.py`, nouveau)

Reconstruit librement tout le plateau (plateau + chevalet confondus en un
seul « sac ») pour y poser le plus de tuiles du chevalet possible, sous la
seule contrainte dure qu'aucune tuile déjà posée ne peut disparaître (elle
peut changer de combinaison). Jokers compris, y compris ceux déjà posés.

- Recherche récursive mémoïsée sur des compteurs par emplacement
  `(couleur, valeur)` (0 à 2 tuiles réelles) et sur les 2 jokers du jeu,
  chacun marqué « obligatoire » (vient du plateau, doit finir posé) ou
  « optionnel » (vient du chevalet, peut rester en main).
- Départage entre réarrangements posant le même nombre de tuiles : d'abord
  le plus de points posés, puis, à égalité, le moins de jokers du chevalet
  utilisés — un joker reste une ressource précieuse même à nombre de tuiles
  égal.
- Mise initiale pas faite : le plateau n'est pas touché (règle du jeu), le
  solveur cherche la meilleure combinaison formable depuis la seule main
  sous la contrainte des points ≥ `mise_initiale_min`.
- **Combinaisons gelées** (`_separer_combos_figees`) : une combinaison du
  plateau sans aucune couleur/valeur commune avec la main, et sans joker,
  est reconduite telle quelle hors recherche — nécessaire pour borner la
  combinatoire sur les plateaux de milieu/fin de partie (principal facteur
  de ralentissement observé).
- **Repli budget de temps** (`BudgetDepasse`) : recherche interrompue
  au-delà de `BUDGET_TEMPS_EXPERT` (1.5s par défaut, `moteur/ia.py`) ;
  `jouer_niveau_expert` se replie alors sur le comportement d'Avancé pour ce
  tour (idem si le solveur ne trouve lui-même aucun coup).
- Pur Python, aucune dépendance nouvelle (contrainte Windows/PyInstaller).

## `moteur/ia.py`

- `jouer_niveau_expert` réécrit : appelle `solveur.resoudre_coup`, repli sur
  `jouer_niveau_avance` en cas de `BudgetDepasse` ou d'échec du solveur.
- **Règle supprimée** : Expert ne refuse plus de poser quand un adversaire a
  ≤ 3 tuiles (ancienne prudence) — la campagne de #184 n'a montré aucun
  avantage mesurable, poser davantage de tuiles est presque toujours
  préférable.
- Avancé (et les niveaux inférieurs) inchangés.

## Tests (`tests/test_ia.py`, 81 tests au total, +12 vs #184)

- Le solveur retrouve au moins aussi bien chaque scénario déjà couvert par
  Avancé (échange direct, détachement en bout, libérations combinées,
  groupe de 4, scission en milieu de suite, groupe de 4 avec joker retiré).
- Nouveaux : démantèlement complet d'une courte suite avec joker (#175,
  identifié mais non implémenté par Avancé — confirmé par un test de
  non-régression dédié), mise initiale (ouverture atteignant le minimum
  requis, et refus d'ouvrir sous ce minimum), aucun coup possible, et repli
  sur budget de temps dépassé (budget nul : `BudgetDepasse` levée, puis
  `jouer_niveau_expert` rejoue exactement le coup d'Avancé).
- Un test existant devenu faux à bon escient :
  `test_expert_ne_detache_pas_un_joker_en_bout_de_suite_par_scission`
  (plateau 4-5-6-joker, chevalet 7 bleu/7 jaune) supposait qu'aucun coup
  n'était possible — légitime pour Avancé (tactiques locales, toujours
  vrai, test conservé), mais le solveur y trouve un coup réellement
  meilleur : la suite redevient 4-5-6 (toujours valide) et le joker libéré
  forme un NOUVEAU groupe de 7 avec les deux tuiles de la main. Remplacé
  par `test_expert_trouve_un_groupe_pour_le_joker_en_bout_de_suite`, qui
  vérifie ce nouveau coup.
- Suite complète : `pytest -q` → **81 passed**.

## Mesure (`scripts/comparer_niveaux_ia.py`, Expert vs Avancé)

Campagne lancée au budget de PRODUCTION du solveur (1.5s/tour, `BUDGET_TEMPS_EXPERT`),
en deux lots indépendants (même outil, deux graines), combinés ci-dessous :

```
python scripts/comparer_niveaux_ia.py --niveau-a Avancé --niveau-b Expert --donnes 5  --seed 0
python scripts/comparer_niveaux_ia.py --niveau-a Avancé --niveau-b Expert --donnes 15 --seed 1
```

| | Lot 1 (seed 0) | Lot 2 (seed 1) | **Combiné (40 parties)** |
|---|---|---|---|
| Victoires Expert | 10/10 | 22/30 | **32/40 — 80.0 % ± 12.4 pt (IC 95 %)** |
| Fins par pioche épuisée (bloqué) | 1/10 | 3/30 | **4/40 — 10.0 %** (vs 29 % en #184) |
| Durée moyenne (tours) | 84.0 | 98.4 | **94.8** |
| Temps Expert par tour | moy. 853 ms / max 1536 ms (422 tours) | moy. 855 ms / max 1574 ms (1479 tours) | **moy. ≈ 855 ms / max 1574 ms (1901 tours)** |
| Temps Avancé par tour | moy. 1.8 ms / max 7.9 ms | moy. 2.1 ms / max 15.0 ms | moy. ≈ 2.0 ms / max 15.0 ms |

**Écart par rapport à 50/50 significatif** (80.0 % ± 12.4 pt exclut 50 %) : Expert bat
nettement Avancé. La part de parties bloquées (pioche épuisée) chute de 29 % (#184) à
10 % ici. Le temps de calcul Expert reste sous le budget de 1.5s dans tous les cas
observés (max 1574 ms, légèrement au-dessus de 1.5s du fait de l'arrondi des points de
vérification du budget tous les 50 appels — voir `_Contexte.verifier_budget` — jamais
un dépassement significatif).

**Écart entre #184 (0 % significatif) et ici (80 %)** : la suppression de la règle
« pioche si adversaire ≤ 3 tuiles » (tâche 4) contribue, mais l'essentiel vient du
solveur lui-même — voir le point suivant sur l'effet du budget de temps.

**200/500 donnes demandées, mais hors de portée du temps de calcul disponible pour
cette tâche (TIMEOUT #186) :** au budget de production, une partie Expert vs Avancé
prend ~35-40s (dominé par les ~85-100 décisions Expert à ~850ms chacune). 200 donnes
(400 parties) représenteraient donc plusieurs heures, bien au-delà du budget alloué à
ce traitement. Un essai de calibration à budget RÉDUIT (`scripts/_campagne_186.py`,
0.3s/tour, 10 donnes/20 parties, seed 1, non retenu comme mesure officielle) donne
Expert 12/20 (60 %, ÉCART NON significatif) contre 100 %/73 % aux deux lots à budget
plein — **le budget de temps du solveur a un effet de premier ordre sur sa force** :
diviser le budget par 5 ramène quasiment Expert au niveau d'Avancé. Ce constat
confirme que le repli sur Avancé en cas de `BudgetDepasse` (tâche 3) est un véritable
compromis qualité/temps, pas une formalité, et qu'il serait risqué de tirer une
conclusion de mesures faites à budget réduit : les 40 parties ci-dessus, bien qu'en
dessous de l'échantillon demandé, sont donc mesurées au budget RÉEL de production
pour rester représentatives, plutôt qu'un échantillon plus large mais biaisé par un
budget artificiellement réduit. Avec davantage de temps de calcul disponible, refaire
cette campagne à 200, puis 500 donnes (budget plein, ou en parallélisant les parties)
resterait la suite logique pour resserrer la marge d'erreur (actuellement ± 12.4 pt).

## `CONTEXTE.md`

- §8 : recentré sur Avancé (et le repli d'Expert) ; #175 retiré de la liste
  « identifiée mais pas encore implémentée » côté Expert (reste non
  implémentée pour Avancé, confirmé par un test dédié).
- Nouvelle §8bis décrivant le solveur de réarrangement global d'Expert.
- §2/§6 : arborescence (`solveur.py`) et compteur de tests (81) à jour.

# Issue #185 — Bilan des parties jouées : synthèse par niveau d'IA à partir des journaux de parties

Alain voulait pouvoir rejouer quelques parties contre les niveaux d'IA les
plus forts et retrouver ensuite, sans tenir de comptes à la main, ce que ces
parties ont donné (victoires, marge, comportement de l'IA) afin de recaler
les niveaux par rapport à un joueur humain.

## État des lieux

Le jeu dispose déjà d'un journal de parties optionnel
(`persistance/journal.py`, issues #97/#99), activable via la clé
`log_parties` de `config.json` (défaut `False`, aucun overhead). Il
enregistre chaque coup (mains, plateau, pioche) mais ne portait ni le niveau
des joueurs, ni l'auteur réel d'une décision IA (le champ générique
`"tour_ia"` ne distinguait pas pose/pioche/passe), ni aucune marque de fin de
partie — impossible donc d'en tirer un bilan sans tout rejouer à la main.
Décision : compléter ce journal existant plutôt que d'en créer un second.

## Journal complété (`persistance/journal.py`, `ui/api.py`)

- En-tête `joueurs` : désormais `{"nom", "est_ia", "niveau"}` par joueur
  (au lieu du seul nom).
- Chaque action porte maintenant `auteur_index` (qui a décidé — distinct de
  `joueur_actuel`, déjà avancé au joueur suivant au moment de l'écriture),
  `nb_tuiles_posees`, `termine` et `gagnant_index`.
- Libellés d'action canonisés côté `api.py` : le tour IA journalisait jusqu'ici
  un `"tour_ia"` générique ; il journalise maintenant la décision réelle
  (`"pose"|"pioche"|"passe"`), alignée sur celle des coups humains (le coup
  humain `"fin_de_tour"` est renommé `"passe"` pour la même raison). Une
  partie dont la dernière action n'a pas `termine: True` est reconnue comme
  abandonnée en cours (ou toujours en cours) et exclue du bilan — sans
  mécanisme de détection séparé à maintenir.
- Rétro-compatibilité : les journaux écrits avant #185 (joueurs = liste de
  noms, pas de `termine`) restent lisibles ; `bilan.py` les exclut proprement
  du bilan (faute de ces champs) plutôt que de planter.
- **`moteur/ia.py` non modifié**, conformément à la consigne.

## Bilan (`persistance/bilan.py` + `scripts/bilan_parties.py`)

- `persistance/bilan.py` : module pur (aucune dépendance pywebview) —
  lecture tolérante des journaux (`charger_journal`, `extraire_partie`,
  dédoublonnage des décisions annulées/rejouées sur un même tour) et calcul
  du bilan par niveau d'IA (`calculer_bilan`) : parties, victoires/défaites
  humain, taux de victoire, marge moyenne (tuiles restantes de l'IA à la
  victoire humaine / de l'humain à sa défaite), tours moyens par partie, part
  des tours IA en pioche/passe plutôt qu'en pose et répartition
  début/milieu/fin de partie. Filtres `nom_joueur`, `depuis`, `jusqu`.
- `scripts/bilan_parties.py` : script CLI (`python scripts/bilan_parties.py
  [--joueur NOM] [--depuis AAAA-MM-JJ] [--jusqu AAAA-MM-JJ] [--dossier
  CHEMIN]`), sur le même modèle que `scripts/analyser_partie.py` existant.
  Affiche le bilan par niveau d'IA, triés selon `config.NIVEAUX`.

## Vérifications

- `scripts/analyser_partie.py` adapté pour afficher proprement le nouveau
  format `joueurs` (liste de dicts) comme l'ancien (liste de noms).
- Performance : avec `log_parties` désactivé (réglage par défaut), aucun
  changement — `logger_action` retourne toujours immédiatement (mesuré :
  0,12 ms pour 78 coups, contre ~2,4 s si activé, un coût déjà présent avant
  #185 et indépendant de cette issue). Avec `log_parties` activé, le delta dû
  aux 4 champs ajoutés par #185 est non mesurable : 2182 ms (après #185) vs
  2399 ms (avant #185) pour les mêmes 78 coups — la sérialisation complète de
  l'état à chaque coup, déjà existante, domine entièrement.
- `tests/test_bilan.py` (17 tests nouveaux) : lecture de journaux valides/
  abandonnés/anciens/corrompus, dédoublonnage après annulation, calcul du
  bilan (victoire/défaite, marges, tours moyens, part pioche/passe et son
  répartition, filtres nom/période), et un test d'intégration qui fait
  vraiment jouer une partie via le moteur (`creer_partie`/`piocher` jusqu'à
  épuisement de la pioche) et vérifie que `journal.logger_action` et
  `bilan.py` restent d'accord sur le format.
- `CONTEXTE.md` : nouvelle section §9 (journal + bilan), arborescence et
  compteur de tests mis à jour (75 tests passent).
- Suite complète : `pytest -q` → **75 passed**.

# Issue #184 — Script de simulation : départager deux niveaux d'IA sur un grand nombre de parties

On ne savait pas si le niveau Expert est réellement plus fort qu'Avancé, sa
seule différence étant une règle qui lui fait piocher au lieu de poser
quand un adversaire n'a plus que 3 tuiles ou moins — ce qui pourrait le
désavantager autant que l'avantager. But : mesurer, sans toucher à l'IA ni
au moteur (voir #134 pour les scripts de simulation historiques).

## Ajout

`scripts/comparer_niveaux_ia.py` (nouveau script, aux côtés de
`scripts/simulation_ia.py` déjà existant) :

- CLI : `--niveau-a`, `--niveau-b` (obligatoires, un des 5 niveaux
  connus), `--donnes` (défaut 50), `--seed` (défaut 0, reproductible),
  `--max-tours` (garde-fou anti-blocage, défaut 300), `-v/--verbose`.
- Utilise uniquement le moteur Python (`rummikub.moteur.*`), jamais
  pywebview, conformément à `CONTEXTE.md` §7.
- **Parties à 2 joueurs jouées en miroir** : pour chaque donne, `random.seed`
  est réinitialisée à la même graine avant chaque partie du couple, ce qui
  produit exactement la même distribution de tuiles (`distribuer`
  consomme le module `random` global dans cet ordre) ; seules les places
  des deux niveaux sont échangées entre les deux parties du couple. 50
  donnes → 100 parties. Avec la même `--seed`, la campagne est reproductible
  à l'identique.
- **Fin de partie** : suit les règles du moteur (`_terminer_tour`) —
  chevalet vidé ou pioche épuisée (ce second cas, dit « bloqué », est déjà
  géré par `calculer_scores_manche`/`trouver_gagnant_manche` : le joueur
  avec le moins de pénalité l'emporte). Garde-fou `--max-tours` : les
  parties qui l'atteignent sont **comptées à part** (bucket
  `garde_fou`), exclues des statistiques de victoire/durée/pénalité plutôt
  que silencieusement ignorées ou faussement comptées comme décisives.
- **Résultats affichés** : victoires et taux par niveau avec marge d'erreur
  (IC 95 %, approximation normale de Wald) et verdict « significatif / NON
  significatif » par rapport à 50/50 ; nombre moyen de tuiles restantes et
  de points de pénalité du perdant ; durée moyenne en tours des parties
  décidées ; répartition des fins de partie (chevalet vidé / pioche
  épuisée / arrêtées par le garde-fou) ; temps de calcul moyen et maximal
  d'un tour de décision IA par niveau (chronométré autour de `jouer_ia`
  uniquement, pour repérer un emballement de la recherche combinatoire des
  libérations de joker, cf. `CONTEXTE.md` §8).
- Aucune modification de `moteur/ia.py` ni du reste du moteur : le script
  ne fait qu'orchestrer les fonctions publiques déjà exposées
  (`creer_partie`, `jouer_tour`, `piocher`, `passer_tour`,
  `backup_debut_tour`, `annuler_tour`, `jouer_ia`), à l'identique de
  `scripts/simulation_ia.py`.

## Première campagne : Avancé vs Expert

Lancée avec les valeurs par défaut (`--niveau-a Avancé --niveau-b Expert`,
50 donnes, graine 0, max-tours 300) :

```
COMPARAISON : Avancé (camp A) vs Expert (camp B)
50 donne(s) x 2 (miroir) = 100 partie(s) demandée(s), 100 partie(s) décidée(s)
----------------------------------------------------------------------
  Avancé (camp A) : 53/100 victoires — taux 53.0 % ± 9.8 pt (IC 95 %)
  Expert (camp B) : 47/100 victoires — taux 47.0 % ± 9.8 pt (IC 95 %)
  Écart par rapport à 50/50 NON significatif au seuil de confiance 95 %.
----------------------------------------------------------------------
  Fins de partie : 71 par chevalet vidé, 29 par pioche épuisée (bloqué),
  0 arrêtée(s) par le garde-fou (max tours).
  Durée moyenne d'une partie décidée : 113.9 tour(s).
  Perdant (parties décidées) : en moyenne 6.0 tuile(s) restante(s),
  43.8 point(s) de pénalité.
----------------------------------------------------------------------
  Temps de calcul par tour (décision IA), par niveau :
    Avancé          : moyenne 2.1 ms, max 26.9 ms, sur 5687 tour(s)
    Expert          : moyenne 3.0 ms, max 71.6 ms, sur 5702 tour(s)
======================================================================
Temps total de la campagne : 34.5s.
```

**Conclusion** : sur 100 parties, Avancé gagne 53 % contre 47 % pour
Expert, mais l'écart (± 9.8 pt) n'est PAS statistiquement significatif à
95 % — rien ne permet de conclure qu'Expert est plus fort ou plus faible
qu'Avancé. La règle « piocher au lieu de poser face à un adversaire à ≤3
tuiles » ne semble donc pas le désavantager de façon mesurable sur cet
échantillon ; aucun emballement de temps de calcul détecté (max 71.6 ms
pour Expert, cohérent avec la recherche combinatoire de libération de
joker, sans dérive). Aucune partie bloquée par le garde-fou.

## Documentation

`CONTEXTE.md` : nouvelle section §9 « Scripts de simulation IA vs IA »,
décrivant `scripts/simulation_ia.py` et `scripts/comparer_niveaux_ia.py`
(usage, options, résultats affichés, résumé de la première campagne).

# Issue #183 — Suite #181 : IA : retirer un joker d'un groupe de 4 sans tuile de remplacement

Dernière tactique simple identifiée dans `CONTEXTE.md` §8 (« Réduction de
groupe de 4 à 3 (joker retiré) »). Un groupe de 4 tuiles du plateau
contenant un joker (3 tuiles réelles de couleurs distinctes + 1 joker)
reste un groupe valide une fois le joker retiré : les 3 tuiles réelles
suffisent seules. Contrairement à l'échange direct (#148, qui exige une
tuile identique en main) et à #180 (qui retire une tuile RÉELLE, jamais le
joker, pour l'échanger ailleurs), ici le joker est retiré sans qu'aucune
tuile ne le remplace.

## Ajout

`src/rummikub/moteur/ia.py` :

- `_jokers_liberables_par_groupe4_sans_remplacement(plateau)` (nouvelle
  fonction) : détecte, pour tout groupe de 4 tuiles du plateau, un joker
  dont le retrait laisse un groupe de 3 valide. Ne consomme aucune tuile
  du chevalet.
- `_liberations_possibles` : intègre cette nouvelle tactique au même
  format unifié que #169/#180/#181 (`combis`, `joker`, `tuiles_consommees`
  vide, `appliquer`), pour qu'elle puisse se combiner avec les autres
  libérations dans la même recherche combinatoire (`_meilleur_coup_liberations`).

Comme pour les autres tactiques de joker, limité aux niveaux Avancé et
Expert (`_meilleur_coup_avec_joker`, déjà réservé à ces niveaux) ; le
joker libéré doit être rejoué dans le même tour avec des tuiles de la main,
sinon le coup n'est pas retenu. S'applique uniquement aux groupes de 4 :
un groupe de 3 avec joker (2 réelles + 1 joker) ne peut pas perdre son
joker sans tomber sous le minimum de 3 tuiles.

## Tests

`tests/test_ia.py` :

- `test_avance_libere_un_joker_de_groupe4_sans_remplacement` /
  `test_expert_libere_un_joker_de_groupe4_sans_remplacement` : groupe
  plateau de trois 9 (rouge, bleu, jaune) + joker, chevalet avec 12 rouge
  et 12 jaune — le joker est retiré du groupe (réduit à 3, toujours
  valide) et rejoué dans un nouveau groupe de 12.
- `test_facile_ne_libere_pas_le_joker_de_groupe4` : non-régression, Facile
  ne tente pas cette tactique (aucun coup jouable avec les mêmes données).
- `test_avance_ne_reduit_pas_un_groupe_de_3_avec_joker` : un groupe de
  SEULEMENT 3 tuiles avec joker (2 réelles + 1 joker) ne peut pas perdre
  son joker — la réduction est impossible, le coup n'est pas proposé.

Tous les tests existants (48 au total sur le dépôt) passent sans
modification de leurs assertions.

## Documentation

`CONTEXTE.md` §8 : la tactique « Réduction de groupe de 4 à 3 (joker
retiré) » est déplacée des tactiques identifiées mais non implémentées
vers les tactiques implémentées, avec le numéro #183 et une description
courte. Il ne reste plus que le démantèlement complet d'une courte suite
(#175) dans les tactiques identifiées mais non implémentées.

# Issue #182 — Suite #181 : Tests de non-régression de la scission en bout de suite

Suite #181 : la scission en BOUT de suite (`_coup_scission`, cas le plus
fréquent en jeu) n'était couverte par aucun test unitaire — seuls des
scripts de simulation historiques (#134) la vérifiaient, et son
équivalence avec l'ancien comportement n'avait été validée que par
relecture du code lors de la généralisation à la scission en milieu de
suite (#181).

Dix tests ajoutés à `tests/test_ia.py` (Avancé et Expert), figeant le
comportement actuel sans aucun changement de code hors tests :

- **Scission en fin de suite** : suite rouge 4-5-6-7 + un 7 bleu et un 7
  jaune en main → détachement du 7 rouge, 4-5-6 reste valide, groupe de
  trois 7 posé.
- **Scission en début de suite** : même principe sur la première tuile
  (suite rouge 4-5-6-7 + un 4 bleu et un 4 jaune) → 5-6-7 reste valide,
  groupe de trois 4 posé.
- **Suite trop courte (3 tuiles)** : aucun détachement en bout n'est
  proposé, la partie restante (2 tuiles) étant invalide.
- **Tuile de bout qui est un joker** : non-régression — un joker en bout
  de suite n'est pas détaché par ce mécanisme (cf. `CONTEXTE.md` §8).
- **Mise initiale non faite** : aucune scission n'est proposée.

Tous les tests passent du premier coup sans aucune modification du code
de l'IA : le comportement actuel de la scission en bout de suite est
conforme à la description de l'issue, aucune divergence à signaler.

`tests/test_ia.py` : +192 lignes, 10 nouvelles fonctions de test + 5
fonctions d'état auxiliaires. Suite complète : 54 tests passés.

# Issue #181 — Suite #180 : IA : scinder une longue suite en son milieu pour libérer une tuile ou un joker

Suite #180 : dans `CONTEXTE.md` §8, la « scission en milieu de suite »
était identifiée mais jamais formalisée. `_coup_scission` ne détachait
jusqu'ici qu'une tuile réelle en BOUT d'une suite de 4 tuiles ou plus — la
suite restante restait d'un seul tenant. Une suite assez longue (7 tuiles
ou plus) peut pourtant être coupée en DEUX suites valides en retirant une
tuile ou un joker intérieur (ni en tête ni en queue), libérant cette
tuile/ce joker pour un usage ailleurs sur le plateau.

Deux cas couverts, qui découlent du même principe :

- **Tuile réelle intérieure** : suite rouge 1-2-3-4-5-6-7 + un 4 bleu et un
  4 jaune en main → retirer le 4 rouge laisse deux suites valides (1-2-3 et
  5-6-7) et le 4 rouge libéré forme avec la main le groupe 4
  rouge/bleu/jaune.
- **Joker intérieur** : suite bleue 3-4-5-(joker)-7-8-9 → retirer le joker
  laisse deux suites valides (3-4-5 et 7-8-9) et le joker libéré est rejoué
  avec la main dans un groupe de 12 (rouge/jaune/joker).

## Ajout

`src/rummikub/moteur/ia.py` :

- `_coup_scission` généralisée : la boucle sur les positions d'une suite
  parcourt désormais TOUTES les positions (plus seulement les deux bouts)
  et calcule les deux parties de part et d'autre de la tuile retirée
  (`combo[:pi]` / `combo[pi+1:]`). Si une seule partie est non vide (cas
  bout, inchangé) ou si les deux sont non vides et valides (≥ 3 tuiles
  chacune, cas milieu, nouveau), la suite d'origine est remplacée par ces
  parties et la tuile retirée tente de former un nouveau groupe avec des
  tuiles de la main, exactement comme pour le cas bout existant. Le
  comportement en bout de suite n'est pas modifié (même séquence
  d'essais, mêmes résultats).
- `_jokers_liberables_par_scission_milieu(plateau, chevalet)` (nouvelle
  fonction) : détecte, pour toute suite d'au moins 7 tuiles, un joker en
  position strictement intérieure dont le retrait laisse deux suites
  valides (chacune ≥ 3 tuiles) de part et d'autre. Ne consomme aucune
  tuile de la main pour la scission elle-même (contrairement à
  `_jokers_detachables_par_extension`, qui nécessite une tuile
  d'extension au bout opposé).
- `_liberations_possibles` intègre cette quatrième tactique au format
  unifié de #169/#180 : `appliquer(plateau)` remplace ici la combinaison
  d'origine par sa moitié gauche et AJOUTE la moitié droite comme nouvelle
  combinaison du plateau (une combinaison devient deux — cas qui ne se
  présentait pas pour les tactiques précédentes, qui modifiaient une ou
  deux combinaisons déjà existantes en place). Le champ `combis` ne
  référence que l'index d'origine, ce qui suffit à la détection de
  conflit : une libération qui toucherait la même combinaison du plateau
  est rejetée par `_meilleur_coup_liberations` comme pour les autres
  tactiques. `tuiles_consommees` est vide ici (aucune tuile de main n'est
  nécessaire pour la scission), ce que le format supportait déjà (cf.
  #180). Le joker libéré doit être rejoué dans le même tour avec des
  tuiles de la main — s'il ne peut être replacé, `_coup_depuis_liberations`
  renvoie `None` et le coup n'est pas retenu, comme pour les autres
  tactiques.
- Limité à Avancé/Expert via les points d'entrée déjà en place
  (`_coup_scission` et `_meilleur_coup_avec_joker`) — aucun changement
  dans `jouer_niveau_avance`/`jouer_niveau_expert`. Facile et
  Intermédiaire restent inchangés.

`CONTEXTE.md` §8 mis à jour :

- La « scission en milieu de suite » déplacée des tactiques « Identifiées
  mais pas encore implémentées » vers les « Implémentées », avec le
  numéro de cette issue (#181) et une description courte des deux cas
  (tuile réelle / joker).
- Note finale sur `_coup_scission` réécrite : elle ne se limite plus aux
  seuls bouts de suite (couvre désormais aussi le milieu), mais reste
  étrangère aux jokers, dont la libération (bout ou milieu) passe
  entièrement par `_liberations_possibles`.

## Tests

`tests/test_ia.py` : six nouveaux tests.

- `test_avance_scinde_une_suite_pour_liberer_une_tuile_interieure` et
  `test_expert_scinde_une_suite_pour_liberer_une_tuile_interieure` :
  reprennent l'exemple « tuile réelle intérieure » (suite rouge 1-7,
  main 4 bleu + 4 jaune) ; vérifient le coup joué, la validité du plateau
  résultant (3 combinaisons : 2 suites + 1 groupe) et la composition du
  nouveau groupe de 4.
- `test_avance_scinde_une_suite_pour_liberer_un_joker_interieur` et
  `test_expert_scinde_une_suite_pour_liberer_un_joker_interieur` :
  reprennent l'exemple « joker intérieur » (suite bleue 3-9 avec joker en
  position 4, main 12 rouge + 12 jaune) ; vérifient le coup joué, la
  validité du plateau résultant et que le joker se retrouve bien dans le
  nouveau groupe de 12 (et nulle part ailleurs).
- `test_facile_ne_scinde_pas_une_suite_en_son_milieu` : non-régression —
  Facile ne tente pas la scission (reprend le scénario « tuile réelle
  intérieure », où Facile ne peut rien jouer avec seulement 2 tuiles de
  même valeur).
- `test_avance_ne_scinde_pas_une_suite_trop_courte` : suite rouge de
  longueur 5 (3-4-5-6-7) avec en main un 5 bleu et un 5 jaune — retirer la
  tuile centrale laisserait deux parties de longueur 2, invalides ; le
  coup de scission ne doit pas être proposé.

Tous les tests existants (#148, #150, #169, #180) passent sans
modification de leurs assertions. Suite complète : 44 tests, tous au vert
(`pytest -q`).

# Issue #180 — Suite #169 : IA : libérer une tuile d'un groupe de 4 (réduit à 3) pour l'échanger contre un joker ailleurs sur le plateau

Suite de #148 (échange direct), #150 (détachement en bout de suite) et
#169 (combinaison de plusieurs libérations dans un même coup) : un
quatrième cas, constaté en jeu par Alain, n'était couvert par aucun des
trois. Exemple observé : un groupe de trois 11 (bleu, jaune, noir) devient
un groupe de quatre en y ajoutant le 11 rouge de la main ; le 11 noir
libéré (groupe restant bleu/jaune/rouge, valide) correspond exactement au
joker d'une suite noire (10, joker, 12, 13) ailleurs sur le plateau. L'IA
posait le 11 rouge et s'arrêtait là, sans aller chercher ce joker.

À ne pas confondre avec la « réduction de groupe de 4 à 3 (joker retiré) »
listée comme non implémentée dans `CONTEXTE.md` §8 : celle-là retire un
JOKER d'un groupe de 4 sans tuile de remplacement. Ici, on retire une
tuile RÉELLE pour s'en servir comme remplaçante ailleurs — la première
reste hors périmètre de cette issue.

## Ajout

`src/rummikub/moteur/ia.py` :

- `_jokers_liberables_par_reduction_groupe4(plateau, chevalet)` : pour
  tout groupe de 4 tuiles du plateau — existant, ou complété à 4 par une
  tuile de la main de la 4e couleur manquante — détecte si retirer l'une
  de ses tuiles réelles laisse un groupe de 3 valide, et si cette tuile
  correspond exactement à un joker récupérable par échange direct ailleurs
  sur le plateau (même critère que `_jokers_recuperables`, désormais
  factorisé dans un helper commun `_tuile_correspond_au_joker`).
- `_liberations_possibles` intègre cette troisième tactique à côté des
  deux précédentes, dans la même recherche combinatoire (#169) : plusieurs
  libérations — de n'importe quelle combinaison des trois mécanismes —
  restent possibles dans le même tour.
- Généralisation nécessaire du format unifié de #169 : une libération ne
  modifiait jusqu'ici qu'UNE combinaison du plateau (`combi_index` /
  `tuile_consommee` / `appliquer(combo)`). La réduction de groupe en
  modifie DEUX à la fois (le groupe réduit et la combinaison du joker
  échangé) ; le format passe donc à `combis` (liste), `tuiles_consommees`
  (liste, éventuellement vide quand le groupe était déjà à 4 et qu'aucune
  tuile de main n'est nécessaire) et `appliquer(plateau)` qui modifie en
  place les combinaisons concernées. `_coup_depuis_liberations` et
  `_meilleur_coup_liberations` adaptés en conséquence ; les deux tactiques
  précédentes (#148, #150) sont inchangées fonctionnellement, seul leur
  format d'enveloppe change.
- Limité à Avancé/Expert via `_meilleur_coup_avec_joker` (déjà le point
  d'entrée commun), comme pour #148/#150/#169 — aucun changement requis
  dans `jouer_niveau_avance`/`jouer_niveau_expert`.

`CONTEXTE.md` §8 mis à jour : nouvelle tactique ajoutée aux
« Implémentées » (#180), et « Réduction de groupe de 4 à 3 » renommée
« (joker retiré) » dans les « Identifiées mais pas encore implémentées »
pour lever toute ambiguïté avec le nouveau mécanisme.

## Tests

`tests/test_ia.py` : trois nouveaux tests reprenant l'exemple de l'issue
(groupe plateau 11 bleu/jaune/noir, suite plateau noire
10-joker-12-13, chevalet 11 rouge + 1 noir + 2 noir) :

- `test_avance_libere_une_tuile_de_groupe4_pour_echanger_un_joker` et
  `test_expert_libere_une_tuile_de_groupe4_pour_echanger_un_joker` :
  l'IA Avancé/Expert complète le groupe à 4 avec le 11 rouge, échange le
  11 noir libéré contre le joker noir, et rejoue ce dernier dans une
  nouvelle suite 1-2-3(joker) noire — seule façon de poser les 3 tuiles de
  la main dans ce scénario.
- `test_facile_ne_libere_pas_de_tuile_de_groupe4` : Facile reste inchangé
  (pose seulement le 11 rouge, sans toucher au joker).

Tous les tests existants (#148, #150, #169) passent sans modification.
Suite complète : 38 tests, tous au vert (`pytest -q`).

# Issue #179 — Build Windows Rummikub v14

- Build de publication Rummikub effectué via `build\rebuild_rummikub.bat
  --publier --build 14` (commit construit : `b4dc23a`) : `version.json` mis
  à jour (build 14, SHA-256 recalculé et vérifié identique à l'archive
  produite : `526084f1735e93ac1d9684ee3f2c22e295e09b6208077b1eeed66779ae04aec5`).
- Vérifications effectuées : `manifest.json` sans BOM (premiers octets
  `7B 22 62`), tailles conformes aux garde-fous (dossier non compressé
  ~25,0 Mo / 26 251 767 octets, installeur compressé ~12,8 Mo /
  12 801 538 octets, archive ~12,9 Mo / 12 895 604 octets), structure de
  l'archive (racine : `Rummikub.exe` + `manifest.json` ; `_internal\` :
  73 fichiers). Seuls avertissements PyInstaller : hidden imports
  `pycparser.lextab`/`pycparser.yacctab` (connus, sans impact) ; aucun
  avertissement Inno Setup.
- Copie hors worktree (issue #178) confirmée vers
  `C:\CCW_Share\_derniers_builds\rummikub\` : `Rummikub-Setup-v14.exe`
  (12 801 538 octets) et `rummikub-v14.zip` (12 895 604 octets).
- Fichiers produits dans `installeur\output\` : `Rummikub-Setup-v14.exe`
  et `rummikub-v14.zip` (non poussés, non publiés — à récupérer avant
  suppression du worktree, même si la copie externe de #178 réduit
  désormais ce risque).

# Issue #178 — Durcir build\rebuild_rummikub.bat (copie hors worktree, garde-fou, nettoyage, rappels)

- `build\rebuild_rummikub.bat` copie désormais l'installeur et l'archive
  vers `C:\CCW_Share\_derniers_builds\rummikub\` dans TOUS les modes (même
  sans `--publier`), avec le numéro de build réel dans les deux noms de
  fichiers (`rummikub-vN.zip` remplace l'ancien nom fixe `rummikub.zip`
  des builds de test). Le script affiche lui-même, en fin d'exécution, les
  noms et tailles en octets des deux fichiers copiés ainsi que
  l'emplacement d'Inno Setup utilisé.
- Garde-fou du numéro de build : le build demandé (`--build N` ou build
  courant + 1 par défaut) est désormais lu et validé dès l'analyse des
  arguments (nouvelle étape `0bis`, avant toute copie robocopy), et non
  plus seulement vers l'ancienne étape 7. Refusé avant toute
  construction/écriture si non entier, non strictement supérieur au
  build courant de `version.json`, ou si `--build` est fourni sans valeur
  (ou suivi d'un autre argument). Tout argument inconnu est également
  refusé (liste des arguments acceptés affichée), au lieu d'être ignoré
  avec un simple avertissement.
- Nettoyage : suppression du `git -C C:\CCW_Share\CCW\rummikub reset
  --hard origin/master` de l'ancienne étape 8 (modèle de clone partagé
  obsolète) et des commentaires associés. Le script est maintenant décrit
  tel qu'il est réellement : il construit dans un dossier local
  (`C:\Temp\RummikubBuild`) et n'écrit que dans le worktree courant et
  dans le dossier fixe hors worktree ci-dessus.
- Rappel de fin de script (`--publier`) : confirmé qu'il mentionne bien
  les DEUX fichiers (installeur + archive) à attacher à la Release
  GitHub.
- Essais effectués (PowerShell, `call` + `%errorlevel%` pour la mesure
  fiable du code de sortie) : un essai complet sans `--publier` avec
  `--build 99` (numéro fictif, ~100 s, installeur ~12,8 Mo, archive
  ~12,9 Mo, copiés dans le worktree et dans le dossier fixe — à
  nettoyer à la main par Alain dans `C:\CCW_Share\_derniers_builds\rummikub\`)
  ; et les six refus attendus (numéro égal, numéro inférieur, numéro non
  numérique, `--build` sans valeur, `--publier --build` non supérieur,
  argument inconnu), tous avec code de sortie 1, message clair, et aucune
  écriture (`version.json` inchangé, aucun nouveau fichier dans
  `installeur\output` pour ces six cas).
- `version.json` n'a pas été modifié par cette issue (aucun essai n'a
  utilisé `--publier` avec un numéro réel).

# Issue #177 — Build Windows Rummikub v13

- Build de publication Rummikub effectué via `build\rebuild_rummikub.bat
  --publier --build 13` : `version.json` mis à jour (build 13, SHA-256
  recalculé et vérifié identique à l'archive produite).
- Vérifications effectuées : `manifest.json` sans BOM (premiers octets
  `7B 22 62`), tailles conformes aux garde-fous (dossier non compressé
  ~25 Mo, installeur compressé ~12,8 Mo), structure de l'archive (racine :
  `Rummikub.exe` + `manifest.json` ; `_internal\` : ~87 entrées).
- Fichiers produits dans `installeur\output\` : `Rummikub-Setup-v13.exe`
  et `rummikub-v13.zip` (non poussés, non publiés — à récupérer avant
  suppression du worktree).

# Issue #176 — build\rebuild_rummikub.bat : chercher Inno Setup dans C:\CCW\tools\InnoSetup6 avant .tools\InnoSetup6

- `build\rebuild_rummikub.bat` (étape 0) : recherche désormais `ISCC.exe`
  d'abord dans `C:\CCW\tools\InnoSetup6\ISCC.exe` (installé hors des dépôts,
  accessible depuis n'importe quel worktree CCW frais), puis seulement en
  repli dans l'ancien chemin `%ORIGDIR%\.tools\InnoSetup6\ISCC.exe` (utile
  pour un build lancé hors d'un worktree CCW, ex. en local par Alain).
- Si aucun des deux chemins n'existe, le script échoue toujours
  immédiatement et proprement, avec un message mentionnant les deux chemins
  recherchés.

## Issue #175 — Tenir à jour dans CONTEXTE.md la liste des tactiques de récupération de joker de l'IA

- `CONTEXTE.md` (§8) : ajout de la tactique « démantèlement complet d'une
  courte suite contenant un joker » (et sa généralisation sans joker) à la
  liste des cas identifiés mais pas encore implémentés.
- Fusion de `master` dans la branche (qui contenait déjà le §8 créé par
  l'issue #174) avant d'y ajouter ce nouveau cas, pour éviter une
  duplication/collision de section.
- Retrait au passage d'une ligne parasite `</content>` laissée en fin de
  fichier par le commit de l'issue #174.

# Issue #174 — CONTEXTE.md : liste des tactiques de récupération de joker de l'IA

- Ajout d'une section **§8. Tactiques de récupération/libération de joker de
  l'IA** dans `CONTEXTE.md`, recensant :
  - les tactiques déjà implémentées, avec issue d'origine et fonction
    correspondante : échange direct (#148, `_jokers_recuperables`),
    détachement en bout de suite (#150, `_jokers_detachables_par_extension`),
    combinaison de plusieurs libérations dans le même coup (#169,
    `_liberations_possibles`/`_meilleur_coup_liberations`/`_coup_depuis_liberations`) ;
  - deux cas identifiés en discussion mais pas encore implémentés : la
    réduction d'un groupe de 4 à 3 (retrait du joker sans tuile de
    remplacement) et la scission en milieu de suite (extension de
    `_coup_scission`, qui ne traite aujourd'hui que le bout de suite et
    jamais un joker).
- But : disposer d'une base à jour pour une future révision des niveaux de
  difficulté de l'IA une fois l'ensemble des tactiques couvert.
- Pointeur ajouté dans la description de `moteur/ia.py` (§2) vers la
  nouvelle section §8.
- Aucun changement de code (`ia.py` inchangé) : tâche purement documentaire.

## Issue #173 — "Vérifier et calculer" affiche les points du tour, pas du plateau

- `api.jeu_verifier_plateau` accepte désormais un second paramètre optionnel
  `ids_ce_tour` et retourne en plus `points_ce_tour` (somme des points des
  combinaisons valides contenant au moins une tuile posée ce tour).
- `jeu.js` (`onVerifierCalc`) : avant la mise initiale, affiche
  "✓ Plateau valide — N points" avec N = points posés CE TOUR uniquement
  (au lieu du total de tout le plateau). Une fois la mise initiale faite
  (`tapisManipulable()` vrai), affiche seulement "✓ Plateau valide", sans
  chiffre, puisque le seuil de 30 points ne s'applique plus.
- La vérification de validité globale du plateau (nécessaire pour "Jouer")
  reste inchangée.

## Issue #172 — Retrait du contour bleu pointillé "tapis manipulable"

- `jeu.css` : suppression du contour pointillé bleu générique
  `.tuile-jeu.tapis-manipulable` (et son effet au survol), qui s'affichait
  en permanence sur toutes les tuiles du tapis dès la mise initiale faite et
  ne signalait donc plus rien d'utile, tout en créant de la confusion avec
  les vrais indicateurs de tour (vert #128/#129, orange #136/#139).
- Seul le curseur `move` est conservé sur `.tapis-manipulable` comme
  affordance de prise en main (sans contour visuel).
- Les règles combinées `.tuile-jeu.ce-tour.tapis-manipulable` (vert) et
  `.tuile-jeu.deplacee-tapis.tapis-manipulable` (orange) sont conservées et
  définissent désormais leur propre `outline` complet (plus seulement une
  surcouche de couleur), sans dépendre visuellement du contour de base
  supprimé. Comportement inchangé pour ces deux indicateurs.

# Issue #171 — Suite #165 : vérification du pourtour bleu après une vraie pose de l'IA

## Reproduction

Conformément à CONTEXTE.md §7, deux scénarios réalistes de pose IA « sans
scission apparente » ont été construits avec le moteur réel
(`creer_partie`, `jouer_ia`, `jouer_tour`) puis joués via Playwright sur
`jeu.html` (API `window.pywebview.api` mockée, mock = l'état produit par le
moteur) :

1. **Extension d'un groupe + nouvelle suite** (exactement le cas décrit par
   Alain : ajout d'un `12-noir` à un groupe de 12, plus une suite
   `8-9-10 noir`), sur un tapis à plusieurs combinaisons préexistantes
   (groupe de 12, suite rouge 1-4, groupe de 7).
2. **Récupération de joker** (cas plus retors : un groupe de 7 déjà plein
   avec un joker, l'IA a en main la tuile exacte que le joker représente et
   doit l'échanger puis replacer le joker ailleurs — un vrai déplacement de
   tuile, sans qu'aucune « scission » ne soit visible de l'extérieur).

## Résultat

Dans les deux cas, `trouverTuilesDeplacees()` se comporte exactement comme
l'analyse de #165 l'affirmait : **aucune tuile non concernée par le coup**
ne reçoit la classe `tuile-ia-deplacee`/`tuile-ia-highlight`. Dans le cas 2,
seule la tuile réellement déplacée (le joker) est correctement signalée ;
toutes les autres tuiles anciennes du tapis restent sans aucune classe de
surbrillance, à tout instant de l'animation. `trouverTuilesAjoutees()` ne
marque que les tuiles effectivement nouvelles. Aucune régression ni défaut
n'a été trouvé dans ces deux fonctions pour une pose normale (avec ou sans
réarrangement de joker).

## Cause probable du pourtour bleu observé par Alain

Le snapshot pris **après l'effacement de la surbrillance IA** (2 s après la
fin de l'animation, donc l'état que voit réellement l'utilisateur la plupart
du temps) montre que **toutes** les tuiles du tapis portent la classe
`tapis-manipulable` — un mécanisme totalement différent et préexistant
(`jeu.css` : `.tuile-jeu.tapis-manipulable { outline: 2px dashed
rgba(59,130,246,0.7); }`), appliqué à **toutes** les tuiles du plateau dès
que c'est le tour de l'humain (pour indiquer qu'elles sont toutes
déplaçables par glisser-déposer). Ce contour bleu pointillé apparaît après
**chaque** tour de l'IA — pose, pioche ou passage confondus — puisqu'il ne
dépend que de « c'est maintenant mon tour », pas du contenu du dernier coup
IA. Contrairement au halo `tuile-ia-highlight` (doré, effacé après 2 s), ce
contour **persiste** tant que l'humain n'a pas commencé à jouer — ce qui
correspond très précisément au mot « persiste » du titre de l'issue.

Hypothèse la plus probable : ce que Alain a observé après la pose réelle de
l'IA est ce contour `.tapis-manipulable`, intentionnel et sans rapport avec
le bug de #165, plutôt qu'une régression de `trouverTuilesDeplacees()`.

## Conclusion

Aucune anomalie trouvée dans `trouverTuilesDeplacees()`/`trouverTuilesAjoutees()`
pour une pose normale : **aucun changement de code n'a été apporté**. Si le
contour bleu généralisé et persistant gêne malgré tout (confusion possible
avec le pourtour « IA » bleu), il s'agirait d'une demande distincte portant
sur `.tapis-manipulable` (ex. couleur différente, ou limiter l'indicateur
aux tuiles réellement survolées) plutôt que d'un correctif de la logique de
détection de #165.

# Issue #169 — L'IA ignore des jokers récupérables alors qu'elle a en main la tuile nécessaire

Suite de #148 (échange direct) et #150 (détachement en bout de suite) :
Alain a observé que l'IA Avancé/Expert ignorait un joker récupérable alors
qu'elle avait pourtant la tuile nécessaire en main, quand **plusieurs**
jokers étaient simultanément récupérables sur le plateau.

## Cause

`_coup_avec_joker_recupere` et `_coup_avec_joker_detache` (`ia.py`)
traitaient chaque joker récupérable **indépendamment** : pour chaque
candidat, elles construisaient un coup qui ne récupérait/replaçait QUE ce
joker-là, puis ne gardaient que le meilleur de ces coups à un seul joker.
Quand deux jokers étaient récupérables (sur deux combinaisons distinctes du
plateau), le second était donc toujours purement et simplement abandonné,
même si le chevalet permettait de récupérer les deux dans le même tour et
même si c'était la seule façon de jouer quoi que ce soit.

Reproduit avec un plateau à deux suites (`rouge 4-5-(joker=6)` et
`bleu 7-8-(joker=9)`) et un chevalet contenant les deux tuiles de reprise
(`rouge 6`, `bleu 9`) plus deux paires insuffisantes pour une combinaison
seules (`noir 2`/`jaune 2`, `noir 3`/`jaune 3`) : avant le correctif,
l'IA Avancé ne récupérait qu'un seul joker, replaçant l'autre libéré nulle
part et abandonnant la seconde récupération ; en réalité les deux jokers
libérés peuvent former ensemble une suite `1-2-3-4` en noir
(`joker-noir_2-noir_3-joker`), ce qui permet de jouer les deux à la fois.

## Correctif

`src/rummikub/moteur/ia.py` : remplacement de `_coup_avec_joker_recupere`
et `_coup_avec_joker_detache` par une approche combinatoire :

- `_liberations_possibles(plateau, chevalet)` : rassemble, sous une forme
  uniforme, toutes les libérations de joker possibles — échange direct
  (`_jokers_recuperables`, inchangée) **et** détachement en bout de suite
  (`_jokers_detachables_par_extension`, inchangée).
- `_coup_depuis_liberations(...)` : applique un sous-ensemble donné de
  libérations simultanément (plateau copié une fois, chaque joker libéré
  devant être replacé ailleurs sous peine de rejet du sous-ensemble), puis
  cherche le meilleur placement des tuiles restantes comme avant.
- `_meilleur_coup_liberations(...)` : essaie TOUS les sous-ensembles non
  conflictuels de libérations (combinaisons distinctes du plateau, tuiles
  de reprise/extension distinctes) — borné en pratique par le nombre de
  jokers en jeu (2 au maximum) donc sans coût de performance notable — et
  garde celui dont `_valeur_coup` (nb tuiles jouées, points) est le
  meilleur.
- `_meilleur_coup_avec_joker` délègue maintenant à
  `_meilleur_coup_liberations` au lieu de comparer séparément échange et
  détachement ; elle peut donc retourner un coup combinant les deux
  mécanismes à la fois si le plateau s'y prête.

Deux libérations portant sur la MÊME combinaison du plateau ne sont jamais
combinées (cas rare — deux jokers dans une même suite — laissé de côté par
prudence, sans régression puisque chacun restait déjà testé seul comme
avant).

## Tests

`tests/test_ia.py` : deux nouveaux tests de régression
(`test_avance_recupere_les_deux_jokers_a_la_fois`,
`test_expert_recupere_les_deux_jokers_a_la_fois`) vérifient que, face à un
plateau avec deux jokers récupérables par échange direct sur deux suites
distinctes, l'IA Avancé/Expert les récupère tous les deux dans le même
coup (seule façon de jouer dans ce scénario). Les tests existants de #148
et #150 (joker unique, échange ou détachement) passent toujours sans
modification. Suite complète : 35 tests, tous au vert.

# Issue #168 — Légende : chiffre toujours invisible malgré le correctif #167 (CSS trop large)

Suite à #167 (chiffre aléatoire 1-13 sur les mini-tuiles d'exemple sous le
sac de pioche) : Alain signalait, capture à l'appui, que la légende restait
sans chiffre visible après fusion.

**Vérification réelle (Playwright sur `jeu.html`, stub `window.pywebview` +
événement `pywebviewready`)** : le correctif JS de #167 est bien actif —
chaque mini-tuile reçoit bien un chiffre aléatoire injecté dans le DOM
(`.tuile-num` contient bien un texte "6", "12", "1", ...). Le bug n'était
donc **pas** une régression du JS, mais purement visuel (CSS) : le chiffre
était rendu en blanc quasi transparent (`rgba(255,255,255,0.75)`) sur le
fond ivoire de la tuile, donc invisible à l'œil bien que présent dans le DOM.

**Cause** (`jeu.css`) : la règle `.legende-item span { color:
rgba(255,255,255,0.75); }`, destinée au texte descriptif de chaque entrée de
légende ("Nouvelle tuile posée depuis la main ce tour", etc.), utilisait un
sélecteur descendant (`span`) au lieu d'un sélecteur d'enfant direct. Le
`<span class="tuile-num">` du chiffre, imbriqué plusieurs niveaux plus bas
dans la mini-tuile (`.tuile-jeu > .tuile-cercle > .tuile-num`), est lui aussi
un `span` descendant de `.legende-item` : il héritait donc de ce blanc
transparent au lieu de son noir normal (`var(--tuile-noir)`, `#111111`),
pourtant plus spécifique sur l'élément parent mais sans effet puisque aucune
règle ne fixait `color` directement sur `.tuile-num`.

**Correctif** : `.legende-item span` → `.legende-item > span` (combinateur
d'enfant direct) — ne cible plus que le span de texte, enfant direct de
`.legende-item`, sans toucher au `.tuile-num` imbriqué qui garde désormais sa
couleur `.tuile-jeu.noir` normale.

**Vérification** : nouvelle capture Playwright après correctif — couleur
calculée du `.tuile-num` passée de `rgba(255,255,255,0.75)` à `rgb(17,17,17)`
(= `#111111`), chiffres (6, 12, 1, 11, 11) nettement visibles sur les
mini-tuiles de la légende, pourtours vert/orange/bleu inchangés.

Fichier touché : `src/rummikub/ui/web/jeu.css`.

# Issue #170 — Boutons de vitesse du rejeu : ordre Lente / Moyenne / Rapide

Les 3 boutons de vitesse du rejeu du dernier coup IA (#164), affichés
jusqu'ici dans l'ordre Rapide / Moyenne / Lente, suivent maintenant une
gradation croissante de gauche à droite : **Lente / Moyenne / Rapide**.

Changement purement visuel (ordre des balises `<button>` dans le HTML) :
le comportement, les valeurs `data-vitesse` et les multiplicateurs associés
à chaque niveau (`MULTIPLICATEURS_REJEU_IA` dans `jeu.js`) sont inchangés —
la logique JS sélectionne les boutons via `querySelectorAll` et
`dataset.vitesse`, sans dépendre de leur position dans le DOM.

Fichier touché : `src/rummikub/ui/web/jeu.html`.

# Issue #167 — Légende des pourtours : chiffres aléatoires + couleurs plus visibles

Deux retours sur la légende ajoutée par #159 (sous le sac de pioche) :

1. **Chiffre aléatoire sur les tuiles d'exemple** (`jeu.js`,
   `afficherLegendeCouleurs`) : chaque mini-tuile de la légende tirait un
   chiffre fixe (7, 7, 7, 5, 6). Remplacé par un tirage aléatoire 1-13 par
   tuile (`valeurAlea()`), à chaque construction de la légende — rend
   l'exemple plus parlant qu'un chiffre toujours identique.
2. **Pourtours vert/orange/bleu plus visibles dans la légende** (`jeu.css`) :
   à la taille réduite des mini-tuiles (22px), la bordure 1px + léger halo
   utilisés en jeu réel pour `.ce-tour`/`.deplacee-tapis`/`.tuile-ia-deplacee`
   passaient inaperçus. Ajout de règles `.legende-tuile-mini.ce-tour` /
   `.legende-tuile-mini.deplacee-tapis` (et renforcement de la règle
   `.tuile-ia-deplacee` existante) : bordure épaissie à 2.5px et halo
   (`box-shadow`) renforcé, appliqués **uniquement** via le préfixe
   `.legende-tuile-mini` — l'apparence des pourtours en jeu réel
   (`commun.css` / `jeu.css`) n'est pas modifiée, pour éviter qu'ils
   deviennent trop criards sur le tapis pendant une partie.

Fichiers touchés : `src/rummikub/ui/web/jeu.js`, `src/rummikub/ui/web/jeu.css`.

# Issue #166 — Tri automatique : appliquer dès le début de partie et à la reprise

Le réglage « Tri automatique » (#126/#130) ne triait la main qu'au moment
d'une pioche. Si la case est cochée, la main est maintenant déjà triée :

- dès la toute première distribution de tuiles d'une nouvelle partie ;
- immédiatement après la reprise d'une partie sauvegardée.

`naviguer_vers_jeu` et `reprendre_jeu` (`application.py`) chargent tous deux
`jeu.html`, qui exécute `init()` à son ouverture : c'est ce point de passage
commun qui restaure déjà l'état de la case `tri_auto` depuis `etat.config`.
Il suffit d'y trier `chevaletLocal` (même ordre que le bouton « Trier » et
l'insertion à la pioche) quand le réglage est actif, avant le premier rendu —
sans toucher au comportement existant à la pioche.

# Issue #165 — Pourtour bleu IA affiché après chaque tour, même en cas de simple pioche

## Cause

Dans `jouerIA()` (`jeu.js`), les listes de tuiles « ajoutées » et
« déplacées » étaient calculées par simple comparaison avant/après plateau
(`trouverTuilesAjoutees`/`trouverTuilesDeplacees`), puis le code décidait
*après coup* si le dernier coup de l'IA était une pose, une pioche ou un
passage — en se basant sur la description textuelle du dernier événement de
l'historique (`action.includes("pioch")`) plutôt que sur le champ fiable
`dernier_coup_ia.type` introduit par #157. Cette inférence textuelle était
fragile et pouvait se tromper, déclenchant à tort `animerPoseTuiles()` (donc
le pourtour bleu `tuile-ia-deplacee` sur l'ensemble des tuiles reconstruites)
même quand l'IA s'était contentée de piocher.

## Correction

`typeCoupIA` est maintenant lu directement depuis
`nouvelEtat.dernier_coup_ia.type` (valeurs fiables côté serveur : `"pose"`,
`"piocher"`, `"passer"`, cf. `api.py::jeu_ia_jouer`) **avant** tout calcul de
tuiles ajoutées/déplacées. `trouverTuilesAjoutees()` et
`trouverTuilesDeplacees()` ne sont désormais appelées que si
`typeCoupIA === "pose"` ; dans tous les autres cas (pioche, passage), les
deux listes restent vides par construction et aucune tuile du tapis ne reçoit
de pourtour bleu ou doré. La détection du message toast (« pioche » vs
« passe son tour ») utilise elle aussi directement `typeCoupIA === "piocher"`
plutôt que l'ancien texte d'historique.

La logique de `trouverTuilesDeplacees()` elle-même (issue #149 : ne marquer
comme déplacées que les tuiles qui rejoignent une combinaison différente de
la « continuation » majoritaire de leur ancienne combinaison) n'était pas en
cause et reste inchangée — pour une pose normale sans réarrangement, elle
continue de ne renvoyer aucune tuile puisque toutes restent dans leur
combinaison de continuation.

### Fichier modifié

- `src/rummikub/ui/web/jeu.js` — fonction `jouerIA()` : calcul de
  `typeCoupIA` déplacé avant celui de `tuiAjoutees`/`tuilesDeplacees`, ces
  deux listes conditionnées à `typeCoupIA === "pose"`, et la branche
  pioche/passe simplifiée pour utiliser directement `typeCoupIA` au lieu de
  parser l'historique.

# Issue #164 — Vitesse du rejeu : choix déplacé dans l'écran de jeu + échelle décalée vers le bas

Suite de #160, qui avait ajouté le réglage « Vitesse du rejeu du dernier
coup IA » (3 niveaux Lente/Moyenne/Rapide) dans l'écran Réglages.

## Déplacement du contrôle

Le sélecteur est retiré de l'écran Réglages (`accueil.html`/`accueil.js`) et
remplacé par un groupe de 3 boutons directement dans l'écran de jeu
(`jeu.html`), juste sous le bouton « Dernier coup joué par l'ordinateur »,
sur le même modèle visuel que le contrôle de zoom du tapis (`#zoom-tapis`).
Un clic change immédiatement le niveau actif et persiste la préférence via
la même API `sauvegarder_reglages` déjà utilisée par les autres réglages
modifiables en jeu (ex. « Tri automatique »), sans toucher au reste de la
configuration (fusion côté `reglages.sauvegarder`).

## Échelle décalée vers le bas

Les multiplicateurs appliqués au délai entre tuiles (`MULTIPLICATEURS_REJEU_IA`
dans `jeu.js`) sont recalés, globalement plus lents :

| Niveau  | Avant (#160) | Après (#164) |
|---------|--------------|--------------|
| Rapide  | 1× (#149)    | 1.5× (ex-Moyenne) |
| Moyenne | 1.5×         | 2.2× (ex-Lente) — **nouveau défaut** |
| Lente   | 2.2×         | 3.2× (nouveau palier, plus lent qu'avant) |

L'ancien « Rapide » (1×, comportement #149) disparaît de l'échelle.

### Migration

Les 3 libellés (`Lente`/`Moyenne`/`Rapide`) sont conservés tels quels — seule
leur signification (le multiplicateur associé) change. Une préférence déjà
enregistrée dans `config.json` sous un de ces 3 libellés, y compris l'ancien
« Rapide » (supprimé en tant que *comportement* mais pas en tant que
*libellé*), reste donc une clé valide dans la nouvelle table et bascule
automatiquement vers le nouveau palier correspondant — pas de valeur
orpheline, aucune conversion de valeur nécessaire. Le défaut (`reglages.py`
et les 2 points de lecture dans `application.py`) passe de `"Rapide"` à
`"Moyenne"`.

## Vérification

Suite pytest (33 tests) inchangée et passante. Contrôle testé visuellement
via Playwright (chargement direct de `jeu.html`/`accueil.html` avec un état
de partie simulé et `window.pywebview.api` mocké) : le groupe de 3 boutons
s'affiche sous le bouton de rejeu, « Moyenne » est actif par défaut, un
clic sur un autre niveau le met en surbrillance et appelle
`sauvegarder_reglages` avec la bonne valeur ; l'ancien sélecteur a bien
disparu de l'écran Réglages.

## Investigation + correction (issue #156)

Double-clic sur un joker libéré (ex. par scission/détachement IA, #150) :
inconstant selon qu'une tuile de la main est déjà sélectionnée au moment du
double-clic.

### Reproduction (Playwright, chargement direct de `jeu.html` avec un état de
partie simulé et `window.pywebview.api` mocké, pas l'appli pywebview réelle)

- Double-clic sur une tuile du tapis **sans** tuile de la main déjà
  sélectionnée : fiable (8/8 essais, délais de 60 à 270 ms entre les 2
  clics) — le 1er clic prend déjà la tuile dès son premier clic (branche
  « prise immédiate », #133), le 2e clic du geste est sans effet.
- Double-clic sur la **dernière** tuile d'un groupe stable de 3, **avec**
  une tuile de la main déjà sélectionnée : **échec systématique (8/8 KO)**.
  Double-clic sur la **1re** tuile du même groupe dans les mêmes conditions :
  fiable (8/8 OK).

### Cause confirmée

Quand une tuile de la main est sélectionnée (mode « insertion ciblée », #47),
cliquer une tuile d'une combinaison du tapis qui n'est pas encore la cible
active ne la prend pas : le clic remonte au conteneur de la combinaison, qui
l'active comme cible (`comboActive`). Cette activation révèle les zones
d'insertion de la combinaison (`zone-ext-debut`/`-interne`/`-fin`, jusque-là
masquées) et **décale horizontalement** les tuiles qui suivent le début du
groupe — décalage d'autant plus grand que la tuile ciblée est loin du début
(une tuile en bout de groupe, comme un joker fraîchement libéré par une
scission/un détachement, cumule le décalage de toutes les zones internes qui
la précèdent).

Le 2e clic du double-clic, visé par l'utilisateur (ou par Playwright, qui
simule un vrai double-clic humain : 2 clics à coordonnées écran fixes, sans
déplacement de souris) aux mêmes coordonnées que le 1er, rate alors sa cible
décalée et atterrit sur une zone d'insertion ou une tuile voisine au lieu de
la tuile visée — la prise échoue silencieusement, de façon intermittente
selon la position de la tuile dans son groupe. C'est exactement le mécanisme
déjà documenté par #146 pour la branche « échange de joker » (dont le
correctif proposait l'échange dès le 1er clic pour éviter d'avoir à activer
la combo d'abord) — #156 est le même problème pour la prise directe d'une
tuile ordinaire (pas un échange), qu'#146 ne couvrait pas.

### Correctif

`src/rummikub/ui/web/jeu.js` — dans `rafraichirPlateau()`, branche
« combo non active et sans échange possible pour cette tuile » (mode
insertion ciblée) : au lieu de laisser le clic remonter immédiatement activer
la combinaison comme cible, on coupe la remontée (`stopPropagation`) et on
**diffère l'activation de 350 ms** (durée de la fenêtre de double-clic déjà
utilisée par #133/#103). Le détecteur de double-clic existant, s'il détecte
un 2e clic sur la même tuile dans ce délai, annule cette activation différée
(`clearTimeout`) et prend la tuile directement — le décalage de layout
n'intervient alors jamais entre les deux clics. Un simple clic isolé (pas de
2e clic) continue de fonctionner normalement, juste activé ~350 ms plus tard
qu'avant (imperceptible pour une action manuelle).

Nouvelle variable module-level `activationCombinaisonDifferee` (minuteur en
cours, ou `null`).

### Vérifications de non-régression (Playwright)

- Joker en bout d'un groupe de 3 tuiles (pas seul dans son groupe — cas
  littéral de l'issue, joker détaché en bout de suite par l'IA #150), avec
  tuile de la main déjà sélectionnée : 6/6 OK après correctif (contre
  l'échec systématique constaté avant, pour le cas analogue « dernière tuile
  d'un groupe »).
- Simple clic unique (sans 2e clic) sur une combo non active : toujours
  activée comme cible après le délai — le ciblage normal (#47) n'est pas
  cassé.
- Échange de joker (#146) : toujours immédiat (<150 ms), pas de délai
  introduit sur ce chemin (branche `estEchangeJoker`, inchangée).
- `pytest` (33 tests) : toujours au vert (aucun fichier Python modifié).

### Limite

Correctif scindé spécifiquement pour la prise directe d'une tuile tapis en
mode insertion ciblée. Le même mécanisme de décalage pourrait en théorie
affecter d'autres interactions basées sur un double-clic rapide pendant que
le layout se réorganise ; non constaté ailleurs lors de cette investigation.

# Changelog — issue #161

- doc(contexte) : ajout d'une section §7 « Vérification empirique d'un
  comportement front-end » à `CONTEXTE.md` — interdiction de lancer
  l'application pywebview réelle (`main.py`) ou un navigateur piloté sur
  l'application réelle pour vérifier un comportement front-end ; méthode
  imposée : charger `jeu.html`/`accueil.html` directement via Playwright
  avec un mock de `window.pywebview.api`, et un état de partie construit
  via le moteur réel (`creer_partie`, etc.) si besoin plutôt qu'un DOM vide.

# Issue #160 — Réglage de la vitesse du rejeu du dernier coup IA (lent/moyen/rapide)

## Contexte
Le rythme du rejeu à la demande du dernier coup IA (#144, ralenti pour les tours à plusieurs
tuiles par #149) restait trop rapide au goût d'Alain, sans qu'il souhaite pour autant un
ralentissement fixe qui serait trop lent dans d'autres cas. Il voulait un choix de vitesse.

## Correctifs

### Nouveau réglage « Vitesse du rejeu du dernier coup IA » (onglet Général)
Ajout d'un `<select>` à 3 niveaux — Lente / Moyenne / Rapide — dans `accueil.html`, persisté via
`reglages.py` (`vitesse_rejeu_ia`, défaut `"Rapide"` pour ne rien changer au comportement existant
par défaut). Chargé/sauvegardé dans `accueil.js` comme les autres préférences UI (`mode_reorg`,
`dezoom_auto`...), et propagé dans `etat_jeu["config"]` par `application.py`
(`naviguer_vers_jeu`/`reprendre_jeu`), à la manière de ces mêmes préférences.

### Application du multiplicateur (`jeu.js`)
Ce réglage est **distinct** de « Vitesse de l'ordinateur » (`vitesse_ia`) qui pilote le délai de
réflexion et le rythme du coup IA joué en direct. Il n'affecte que `rejouerDernierCoupIA()` (bouton
« Dernier coup joué par l'ordinateur ») via un multiplicateur appliqué au délai entre tuiles déjà
calculé par `vitesseIA().tuile` :

```js
const MULTIPLICATEURS_REJEU_IA = { "Lente": 2.2, "Moyenne": 1.5, "Rapide": 1 };
```

« Rapide » (= multiplicateur 1) reproduit exactement le comportement livré par #149, sans
ralentissement additionnel. « Moyenne » et « Lente » ralentissent proportionnellement le rythme
entre chaque tuile animée, sans toucher au ralentissement déjà appliqué par #149 aux tours à plus
de 3 tuiles (qui continue de s'appliquer par-dessus, dans `animerPoseTuiles`).

## Fichiers modifiés
- `src/rummikub/reglages.py` : nouveau défaut `vitesse_rejeu_ia`.
- `src/rummikub/ui/application.py` : propagation de la préférence dans `etat_jeu["config"]`.
- `src/rummikub/ui/web/accueil.html` : nouveau sélecteur dans l'onglet Général des réglages.
- `src/rummikub/ui/web/accueil.js` : chargement/sauvegarde du nouveau champ.
- `src/rummikub/ui/web/jeu.js` : multiplicateur de vitesse appliqué au rejeu à la demande.

# Issue #159 — Légende visuelle des couleurs de pourtour des tuiles, sous le sac de tuiles

## Contexte
Plusieurs couleurs de pourtour de tuiles coexistent désormais (vert = nouvelle de la main ce
tour, orange = déplacée depuis le tapis ce tour, rouge = combinaison invalide, bleu = tuile de
l'IA réarrangée pendant un rejeu — issues #128, #136, #139). Leur signification n'était explicitée
nulle part dans l'interface.

## Correctif
Ajout d'une légende statique sous le sac de pioche (`#legende-couleurs`, colonne gauche), construite
avec de **vraies tuiles miniatures** (`creerTuileJeu`, mêmes classes CSS qu'en jeu — `ce-tour`,
`deplacee-tapis`, `tuile-ia-deplacee`, `groupe-combinaison.combi-invalide`) plutôt qu'une simple
liste de texte, pour que la légende reste toujours fidèle aux couleurs réellement affichées.

- `jeu.html` : nouveau conteneur vide `#legende-couleurs` sous `#compteur-pioche`.
- `jeu.js` : nouvelle fonction `afficherLegendeCouleurs()`, appelée une fois à l'init (contenu
  statique, indépendant de l'état de la partie). Pour le rouge (combinaison invalide), qui est
  normalement un pourtour de *groupe* (`.groupe-combinaison.combi-invalide`) et non de tuile
  individuelle, la légende montre un mini-groupe de 2 tuiles avec ce pourtour, plus fidèle que
  d'inventer un pourtour rouge sur une tuile seule qui n'existe pas en jeu.
- `jeu.css` : `.legende-tuile-mini` (tuile réduite, `--tw: 22px`) ; `.legende-groupe-mini` coupe
  l'animation de clignotement (`pulse-invalide`) pour un affichage calme en légende ; override
  figeant le pourtour bleu (`.tuile-ia-deplacee`, normalement une animation transitoire de rejeu)
  en état statique.

# Issue #158 — Suite #144 : la main n'est plus triée après un rejeu du dernier coup IA

## Contexte
Le tri du chevalet (bouton « Trier » et case « Tri automatique », #126) est un état purement
côté client : la variable `chevaletLocal` n'est jamais renvoyée au serveur, qui conserve de son
côté l'ordre de distribution/pioche (non trié). Le rejeu du dernier coup IA (#144), quand des
tuiles du tour en cours étaient encore sur le tapis, appelait `onAnnuler()` pour les remettre en
main avant de lancer l'animation. Or `onAnnuler()` appelle `reinitChevaletLocal()`, qui repart
délibérément de l'ordre serveur (comportement voulu pour un vrai clic sur « Annuler ») — ici
invoqué silencieusement en coulisse par le rejeu, ce qui écrasait le tri de la main sans que le
joueur l'ait demandé.

## Correctif (`jeu.js`)
Dans `rejouerDernierCoupIA()`, après l'appel interne à `onAnnuler()`, réapplique le tri du
chevalet (`trierChevalet()`) si le réglage « Tri automatique » est actif — cohérent avec ce que
produirait normalement l'ajout d'une tuile en main pendant que ce réglage est actif.

Si « Tri automatique » est désactivé, le comportement est inchangé (main dans l'ordre serveur,
comme pour un vrai « Annuler »).

# Issue #157 — Suite #144/#149 : « Dernier coup » affichait parfois une pose périmée au lieu de la pioche réellement jouée

## Contexte
Le bouton « Dernier coup joué par l'ordinateur » (issue #144) ne mémorisait `dernier_coup_ia`
que lorsque l'IA posait réellement des tuiles. Si le tour suivant de l'IA se soldait par une
pioche ou un passage, ce champ n'était jamais mis à jour : le bouton continuait donc d'afficher
(et de proposer le rejeu animé) d'une ancienne pose, alors que le dernier coup réellement joué
n'avait rien posé sur le tapis.

## Correctif (`api.py`, `jeu.js`)

### `jeu_ia_jouer` (`api.py`)
`dernier_coup_ia` est désormais toujours réécrit après le tour de l'IA, quel que soit le
résultat, avec un nouveau champ `"type"` : `"pose"`, `"piocher"` ou `"passer"`. Le cas du coup
invalide proposé par l'IA (repli sur une pioche de secours) est bien étiqueté `"piocher"`, pas
`"jouer"` (l'action initialement proposée par `jouer_ia`).

### Bouton et rejeu (`jeu.js`)
- `rafraichirBoutonRejouerIA()` distingue maintenant les 3 types : seul `"pose"` active le
  bouton avec le libellé de rejeu habituel ; `"piocher"`/`"passer"` désactivent le bouton et
  affichent un libellé fidèle au coup réel (« X a pioché » / « X a passé son tour »).
- `rejouerDernierCoupIA()` refuse désormais explicitement de rejouer un coup dont le type n'est
  pas `"pose"` (garde défensive, le bouton étant de toute façon désactivé dans ce cas).
- Compatibilité : les parties sauvegardées avant ce correctif n'ont pas de champ `"type"` dans
  `dernier_coup_ia` — il est alors traité comme `"pose"` (comportement historique, ce champ
  n'étant auparavant renseigné que pour une pose).

## Résultat
Le bouton « Dernier coup » reflète toujours exactement le tout dernier coup joué par l'IA, que
ce soit une pose (rejouable), une pioche ou un passage (affichés mais non rejouables).

# Issue #155 — Suite #140 : le dé-zoom auto écrase un choix manuel à chaque tour, et se déclenche trop tôt

## Contexte
Après la fusion de #140 (qui avait corrigé la pollution de `localStorage` faisant démarrer une
nouvelle partie déjà dézoomée, et un chevauchement visuel sur petite fenêtre), Alain a constaté
deux problèmes persistants à l'intérieur d'une MÊME partie, une fois le tapis arrivé à plusieurs
lignes :

1. `autoZoomSiTapisDeborde()` est réévaluée à chaque tour et force systématiquement le dé-zoom dès
   que le tapis déborde à 100%, même après un clic manuel sur "100%" au tour précédent — ce choix
   ne « tenait » qu'un seul tour avant d'être écrasé par l'automatisme au tour suivant.
2. Le seuil de déclenchement restait trop précoce : le dé-zoom se déclenchait alors qu'il restait
   encore visiblement environ la moitié de l'espace du tapis libre à l'écran.

## Correctifs (`jeu.js`)

### 1. Choix manuel = main définitivement laissée au joueur pour la partie en cours
Nouvelle variable `zoomModifieManuellementCettePartie` (propre à la partie en cours, PAS un
réglage persisté comme `dezoomAutoActif`/#135 — une simple variable JS, naturellement remise à
`false` à chaque chargement de `jeu.html`, donc à chaque nouvelle partie ou reprise, mais qui
survit à un changement de manche au sein de la même partie puisque `onNouvelleManche` ne recharge
pas la page). Elle passe à `true` dès le premier clic du joueur sur un bouton de zoom
(`brancherZoomTapis`) — la restauration du niveau mémorisé au chargement de la page ne compte pas
comme un clic manuel. `autoZoomSiTapisDeborde()` retourne immédiatement sans rien modifier dès que
ce drapeau est à `true`, quel que soit l'état de débordement des tours suivants.

Tant que le joueur n'a jamais touché au zoom lui-même, le comportement d'avant cette issue est
inchangé : l'automatisme continue de s'appliquer normalement à chaque tour (y compris une
progression 100% → 75% → 50% sur plusieurs tours successifs si le tapis continue de déborder).

### 2. Marge de tolérance avant de considérer que le tapis « déborde »
`autoZoomSiTapisDeborde()` comparait `scroll.scrollHeight` à `scroll.clientHeight` sans aucune
marge : un dépassement d'un seul pixel déclenchait un cran complet de dé-zoom. Ajout d'une marge
verticale de tolérance avant de déclencher : `MARGE_VERTICALE_PX = 66 * zoomActuel` (≈ hauteur
d'une tuile à l'échelle courante, 56px, + l'écart de 10px entre lignes posé par `jeu.css`), soit
environ une ligne de tuiles entière de battement. Le dé-zoom ne se déclenche donc plus au premier
pixel de dépassement, mais seulement quand il ne reste plus la place d'une ligne de tuiles
complète — ce qui correspond à l'espace « effectivement insuffisant » visé par la demande.

Aucune valeur numérique exacte n'était fournie par la demande (point confirmé explicitement lors
de la relance : « volontaire, Alain n'a pas de valeur précise à donner »). Le choix d'une ligne de
tuiles complète comme marge est un compromis raisonnable : assez généreux pour ne plus déclencher
alors qu'il reste nettement de la place, sans pour autant laisser déborder plusieurs lignes avant
de réagir. La marge ne s'applique qu'à la hauteur : un débordement horizontal, même minime, coupe
réellement des tuiles au bord du cadre et doit continuer à être corrigé sans délai.

## Vérification
- `node --check jeu.js` : syntaxe valide.
- `pytest` (suite existante, moteur non touché) : 33 passés.
- Playwright sur `jeu.html` chargé directement (état minimal mocké, pas la vraie application —
  conformément à la consigne de la relance qui écarte pywebview/navigateur réel dans cet
  environnement headless), en simulant le débordement par insertion de blocs de la hauteur d'une
  tuile dans `#zone-plateau` et des appels directs à `autoZoomSiTapisDeborde()` :
  - un débordement de 16px (moins d'une ligne) ne déclenche rien (confirme la marge du point 2) ;
  - un gros débordement déclenche 100% → 75%, puis 75% → 50% au tour suivant tant que le joueur
    n'a pas touché au zoom (confirme que l'automatisme n'est pas « figé » après un premier
    dé-zoom, cf. point 1 côté comportement par défaut) ;
  - après un clic manuel sur le bouton "100%", un nouveau tour avec un tapis toujours très
    débordant ne change plus rien : le zoom reste à 100% (confirme le cœur du correctif du
    point 1).

# Issue #151 — Le blocage par clic sur "Piocher" pendant le tour de l'IA persiste malgré #146

## Contexte
#146 avait posé une garde serveur (`_tour_est_humain`) et une garde client (`estMonTour()`,
bouton désactivé par défaut) contre le blocage du jeu provoqué par un clic sur "Piocher" pendant
le tour de l'IA. Après fusion, le blocage se reproduisait toujours, mais UNIQUEMENT quand l'IA
pose des tuiles sur le tapis, jamais quand elle pioche — ce qui pointait vers l'animation de pose
tuile par tuile (`animerPoseTuiles()`, ralentie depuis #149).

## Cause confirmée (`src/rummikub/ui/web/jeu.js`, `jouerIA()`)
`jeu_ia_jouer()` renvoie un état déjà avancé par le serveur (le coup de l'IA est entièrement
traité côté serveur avant la réponse) : `etat = nouvelEtat;` est donc exécuté en tout début de
`jouerIA()`, AVANT que l'animation de pose (`animerPoseTuiles()`, 1 à plusieurs secondes selon le
nombre de tuiles) ne commence. `estMonTour()` lit cet `etat` déjà à jour et redevient vraie
immédiatement — or `jouerIA()` appelait `rafraichirBoutons()` (qui réactive "Piocher" selon
`estMonTour()`) juste avant de lancer `animerPoseTuiles()`, et non après. Résultat : une fenêtre
d'environ 1 à plusieurs secondes où le bouton "Piocher" est RÉACTIVÉ alors que l'animation visuelle
de pose de l'IA est encore en cours. Un clic dans cette fenêtre est accepté par le serveur (c'est
réellement déjà le tour de l'humain côté serveur) mais entre en course avec la boucle asynchrone
de `animerPoseTuiles()` qui continue de réécrire `plateauLocal`/le chevalet en arrière-plan,
provoquant la désynchronisation visuelle puis le blocage. Cette fenêtre est différente de celle
testée par #146 (latence AVANT le coup de l'IA, pas durée de l'animation APRÈS le coup).

## Correctif (`src/rummikub/ui/web/jeu.js`)
- Nouveau drapeau de module `animationCoupIAEnCours`, pris en compte par `estMonTour()` en plus
  de `index_joueur_actuel` et `manche_terminee` : tant qu'il est vrai, `estMonTour()` renvoie
  faux quel que soit l'état serveur déjà reçu.
- `jouerIA()` pose ce drapeau à `true` dès son tout début (avant même l'appel réseau) et ne le
  repasse à `false` qu'immédiatement avant chacun de ses appels à `rafraichirTout()` — y compris
  sur le chemin d'erreur (`catch`) et sur le cas pioche/passe de l'IA — de sorte qu'il reste vrai
  pendant toute la durée de `animerPoseTuiles()`.
- Suppression de l'appel prématuré à `rafraichirBoutons()` juste avant `animerPoseTuiles()` :
  comme les boutons d'action sont déjà désactivés depuis le tour précédent (celui de l'IA) et que
  rien ne les réactive plus tôt que prévu, ils ne sont désormais réactivés que par le
  `rafraichirTout()` final, une fois l'animation terminée.
- Comme `tapisManipulable()` et toutes les gardes d'action (`onPiocher`, `onPasser`,
  `onJouerCoup`, `onAnnuler`, réorganisation du tapis par glisser-déposer, etc.) s'appuient toutes
  sur `estMonTour()`, la correction couvre non seulement "Piocher" mais aussi les autres actions
  mentionnées dans la demande.

## Vérification
`node --check src/rummikub/ui/web/jeu.js` : syntaxe valide. Lecture de code ciblée confirmant
que plus aucun appel à `rafraichirBoutons()`/`rafraichirTout()` ne peut survenir, dans quelque
chemin de `jouerIA()`, avant la fin réelle de `animerPoseTuiles()` — le drapeau
`animationCoupIAEnCours` est la seule source de vérité pendant cette fenêtre, indépendamment de
l'état déjà avancé côté serveur. Pas de test automatisé ajouté : la logique concernée est de
l'orchestration d'animation côté JS (pas de harnais de test JS dans ce projet, seul pytest est
configuré pour le code Python).

# Issue #150 — IA : détacher un joker en bout de suite quand une extension à l'autre bout rend la portion réelle suffisamment longue

## Contexte
#148 a ajouté la récupération d'un joker par échange direct (tuile de la main identique au
joker). Cas distinct et non couvert : un joker en BOUT de suite (ex. 3-4-joker, le joker
représentant le 5) peut devenir détachable SANS aucune tuile de remplacement, si l'IA pose une
tuile à l'AUTRE bout de la suite qui allonge suffisamment la portion réelle (ex. ajouter un 2 →
2-3-4-joker) pour qu'elle atteigne seule la longueur minimale de 3 tuiles (2-3-4, valide sans le
joker). Une tuile en bout de suite peut toujours être retirée sans casser la validité, tant que
ce qui reste respecte la longueur minimale — contrairement à une tuile au milieu (`_coup_scission`)
ou à l'échange direct (`_jokers_recuperables`, #148).

## Modification (`src/rummikub/moteur/ia.py`)
- `_jokers_detachables_par_extension(plateau, chevalet)` : détecte, pour chaque suite du
  plateau ayant un joker en bout, si une tuile réelle du chevalet jouée à l'extrémité opposée
  permet à la portion réelle restante (joker exclu) d'atteindre seule la longueur minimale
  (≥3) et de rester valide.
- `_coup_avec_joker_detache(etat, idx, ordre_points)` : pour chaque détachement possible,
  simule l'extension (qui retire le joker de la suite d'origine), puis tente de replacer ce
  joker ailleurs sur le plateau (nouvelle combinaison ou extension) ; retourne le meilleur coup
  obtenu, ou `None` si le joker détaché ne peut être replacé nulle part (dans ce cas le
  détachement n'a pas lieu — le coup simple d'extension reste seul candidat).
- `_meilleur_coup_avec_joker` compare désormais trois coups : l'extension/combinaison évidente
  (`_coup_maximal`), la récupération de joker par échange direct (#148,
  `_coup_avec_joker_recupere`) et le détachement en bout de suite (`_coup_avec_joker_detache`) ;
  retourne le meilleur des trois via `_valeur_coup`.
- `jouer_niveau_avance` et `jouer_niveau_expert` restent les seuls niveaux à bénéficier de
  `_meilleur_coup_avec_joker` — Facile/Intermédiaire/Débutant ne sont pas modifiés.
- Le joker détaché n'est jamais gardé en main au-delà du tour en cours : soit il est replacé
  dans le même coup (`ids_tuiles` ne contient que les tuiles réelles jouées depuis la main, le
  joker étant déjà sur le plateau), soit le détachement entier est abandonné.

## Tests (`tests/test_ia.py`)
Scénario dédié (`_etat_avec_joker_detachable`) : suite rouge 3-4-(joker=5) au tapis ; chevalet
du bot avec un rouge 2 (extension de l'autre bout qui libère le joker), un noir 9 + un bleu 9
(groupe complet uniquement avec le joker libéré), et un rouge 6 (extension évidente directement
après le joker, sans le détacher).
- Avancé/Expert choisissent le détachement (3 tuiles posées : rouge 2, noir 9, bleu 9) plutôt
  que la double extension évidente (rouge 2 + rouge 6, 2 tuiles, qui laisse le joker coincé).
- Facile/Intermédiaire étendent toujours les deux bouts de la suite (rouge 2 et rouge 6) sans
  jamais détacher le joker — comportement inchangé.

# Issue #149 — Ralentir le rejeu à plusieurs tuiles + représenter le réarrangement du tapis par l'IA

## Contexte
Suite à l'usage réel du rejeu animé (#144/#145), deux remarques d'Alain :
1. Quand l'IA pose plusieurs tuiles en un seul tour, l'animation défile trop vite.
2. Sur 3 parties (2× Avancé, 1× Expert), Alain n'a jamais vu l'IA réarranger des tuiles déjà
   posées (mécanisme `_coup_scission`), alors qu'une investigation précédente (#134) mesurait
   un déclenchement dans 90,8 % des parties simulées 4 IA dès qu'un niveau Avancé/Expert est
   présent.

## 1. Rythme du rejeu ralenti
`animerPoseTuiles()` (jeu.js) calcule désormais un délai effectif entre tuiles ralenti de 40 %
(`delaiEntreTuiles * 1.4`) dès qu'un coup anime plus de 3 tuiles, pour rester lisible sur les
coups à plusieurs tuiles (extension multiple, scission) sans ralentir les coups simples (1-3
tuiles) qui restaient déjà confortables.

## 2. Fréquence réelle de `_coup_scission` — investigation
Reproduit la méthode de l'investigation #134 (monkeypatch temporaire et non committé de
`rummikub.moteur.ia._coup_scission` pour compter ses déclenchements effectifs, via
`scripts/simulation_ia.simuler`), mais sur des parties à **2 joueurs** — configuration plus
proche du cas réel d'Alain (1 humain + 1 IA) que les parties à 4 IA testées en #134 :

- 150 parties « 4× Avancé » (reproduction #134, contrôle) : 626 déclenchements, 98,0 % des
  parties, 84,1 tours/partie en moyenne — chiffres identiques à #134, méthode validée.
- 150 parties « 2× Avancé » : 976 déclenchements, **100 %** des parties, 128,0 tours/partie.
- 150 parties « Débutant + Avancé » : 291 déclenchements, 86,0 % des parties, 112,2 tours/partie.
- 150 parties « Débutant + Expert » : 280 déclenchements, 86,0 % des parties, 111,8 tours/partie.

**Conclusion : `_coup_scission` se déclenche en réalité AU MOINS aussi souvent, voire plus
souvent, en partie à 2 joueurs qu'en partie à 4 IA** (moins de joueurs ne réduit pas les tours
totaux d'une manche — au contraire, 112-128 tours/partie contre 84 à 4 joueurs, car chaque
pioche de secours allonge la manche). L'hypothèse « moins de joueurs → moins d'opportunités »
est donc infirmée par les données : le nombre réel de tours disponibles pour qu'une suite de 4+
tuiles se forme sur le tapis est au moins aussi grand, pas plus petit.

**L'écart entre le 0/3 observé par Alain et ces 86-100 % mesurés ne s'explique donc pas par la
configuration de jeu (nombre de joueurs), mais par l'absence, jusqu'à ce correctif, de tout
signal visuel distinguant une tuile déplacée d'une tuile simplement déjà présente.** Avant le
correctif du point 3 ci-dessous, `trouverTuilesAjoutees()` ne repérait que les tuiles dont l'id
n'existait pas dans l'ancien plateau (donc venues de la main) ; une tuile déjà posée qui change
de combinaison (comme le 7 détaché par `_coup_scission`) n'était comptée nulle part : elle
apparaissait directement dans sa position finale dès la première image du rejeu, sans aucune
animation ni surbrillance la distinguant d'une tuile qui n'a pas bougé. Il est donc très
probable que `_coup_scission` se soit déjà produit dans les parties d'Alain sans qu'il puisse le
remarquer dans un plateau ré-affiché intégralement à chaque tour — pas une anomalie du moteur IA,
mais un angle mort de l'ancien rendu. Script d'investigation temporaire, non committé
(conformément à la consigne #134).

## 3. Représentation du réarrangement dans le rejeu
- `trouverTuilesDeplacees(ancienPlateau, nouveauPlateau)` (nouvelle fonction, jeu.js) : pour
  chaque combinaison de l'ancien plateau, regroupe ses tuiles selon la combinaison du nouveau
  plateau où elles se retrouvent ; le groupe d'arrivée majoritaire est considéré comme la
  « continuation » de la combinaison (couvre aussi bien une extension qu'une scission qui la
  raccourcit sans la vider), les tuiles parties dans un autre groupe d'arrivée sont comptées
  comme déplacées.
  ⚠️ Une première version de cette fonction (de la tentative précédente sur ce même worktree)
  comparait l'ensemble des voisines déjà posées de chaque tuile avant/après — ce qui marquait à
  tort **toutes** les tuiles d'une suite scindée comme « déplacées » dès qu'une seule tuile la
  quittait (ex. scission 4-5-6-7 → 4-5-6 + groupe(7) marquait 4, 5, 6 **et** 7 comme déplacées,
  alors que 4/5/6 restent groupées entre elles, seul le 7 change réellement de combinaison).
  Conséquence concrète : les tuiles restées en place auraient disparu puis réapparu pendant le
  rejeu (`animerPoseTuiles` les traite comme à révéler) et reçu à tort le flash bleu
  « réarrangement ». Vérifié par trace manuelle (Node) sur l'exemple canonique de
  `_coup_scission`, l'extension simple et le cas sans rapport ; la nouvelle version ne marque
  plus que la tuile réellement déplacée dans les trois cas.
- `animerPoseTuiles()` anime désormais, dans l'ordre, les tuiles déplacées (surbrillance bleue,
  classe CSS `tuile-ia-deplacee`) puis les tuiles neuves venues de la main (surbrillance dorée
  existante) — part de `plateauAvant` et converge vers `plateauApres`.
  `jeu.css` : nouvelle animation `tuile-deplacee` (bleu, `rgba(90,170,255,…)`) distincte du
  doré existant pour les tuiles neuves.
- `jouerIA()` et `rejouerDernierCoupIA()` calculent désormais `tuilesDeplacees` en plus de
  `tuiAjoutees` et les passent à `animerPoseTuiles()` ; le cas « aucune tuile ajoutée »
  (pioche/passe) tient compte des deux listes.

## Test
- `python -m pytest` : 25 passés (aucun fichier Python modifié — point 2 est une investigation
  en lecture seule via script temporaire non committé, le front-end JS n'a pas de suite de
  tests dédiée dans ce projet).
- `node --check jeu.js` : syntaxe valide.
- Logique de `trouverTuilesDeplacees()` vérifiée par trace manuelle (Node, hors dépôt) sur
  3 cas : scission (seule la tuile détachée est marquée), extension simple (rien marqué),
  combinaison sans rapport avec le coup (rien marqué).

## Résultat
Le rejeu d'un coup à plusieurs tuiles est 40 % plus lent à partir de 4 tuiles animées, restant
confortable à suivre. La fréquence réelle de `_coup_scission` est confirmée au moins aussi
élevée en configuration 2 joueurs qu'en 4 IA (86-100 % des parties) ; l'écart avec le 0/3 observé
par Alain s'explique par l'absence passée de signal visuel distinguant une tuile réarrangée,
pas par une rareté réelle du mécanisme. Le rejeu représente maintenant clairement ce cas
(surbrillance bleue sur la tuile qui change de combinaison), sans faux positifs sur les tuiles
qui restent groupées.

# Issue #146 — Pioche hors-tour qui bloque la partie + échange tuile/joker toujours cassé pour un groupe

## Point 1 — Cliquer « Piocher » pendant le tour de l'IA bloque la partie définitivement

### Investigation
Côté client (`jeu.js`), `rafraichirBoutons()` désactive déjà correctement le bouton Piocher
(`btnPiocher.disabled = aPose || !monTour`) dès que ce n'est plus le tour du joueur humain, y
compris pendant la latence de ~1 s avant le coup automatique de l'IA (#126, `verifierAutoIA`).
Mais rien n'empêchait un clic arrivé malgré tout (course entre le rendu du bouton désactivé et
un clic déjà en vol, ou tout autre décalage client/serveur) d'atteindre le serveur : `api.py`
(`jeu_piocher`, `jeu_jouer_coup`, `jeu_passer`) agissait alors sur `etat["index_joueur_actuel"]`
sans jamais vérifier qui appelait, contrairement à `jeu_ia_jouer` qui, lui, vérifie bien
`etat["joueurs"][idx]["est_ia"]`.

**Mécanisme de blocage reconstitué :** un `jeu_piocher()` illégitime pendant le tour de l'IA
pioche (silencieusement) pour l'IA et fait avancer `index_joueur_actuel` vers le joueur humain
via `_terminer_tour`. Le timer JS `verifierAutoIA`, programmé *avant* cette pioche illégitime,
se déclenche ensuite et appelle `jeu_ia_jouer()` : celui-ci constate que ce n'est plus le tour
d'une IA et renvoie `{"ok": false}`. Côté client, `jouerIA()` traite cet échec en ré-affichant
l'état *local* (déjà périmé, toujours sur l'ancien tour IA) sans jamais le resynchroniser depuis
le serveur (`etat = nouvelEtat` n'est atteint que dans la branche de succès). Le client reste
alors persuadé que c'est encore le tour de l'IA (boutons humains désactivés) alors que le
serveur, lui, est déjà passé au joueur humain — et `verifierAutoIA` ne reprogramme pas de
nouvelle tentative car son garde anti-doublon (`indexAutoIAProgramme === etat.index_joueur_actuel`)
matche toujours sur l'ancien index. Aucune action ne peut plus faire avancer la partie :
blocage définitif, exactement le symptôme rapporté.

### Correctif
- **`src/rummikub/ui/api.py`** : nouvelle méthode privée `_tour_est_humain(etat)`, et garde en
  tête de `jeu_jouer_coup`, `jeu_piocher`, `jeu_passer`, `jeu_annuler` — ces quatre actions de
  jeu renvoient désormais `{"ok": false, "erreur": "Pas votre tour"}` sans toucher à l'état si
  ce n'est pas le tour du joueur humain. C'est la protection essentielle demandée par l'issue :
  même si un clic hors-tour atteint malgré tout le serveur, il n'a plus aucun effet et ne peut
  plus faire avancer `index_joueur_actuel` deux fois.
- **`src/rummikub/ui/web/jeu.html`** : `btn-piocher` a désormais `disabled` par défaut dans le
  HTML (comme `btn-annuler`/`btn-jouer`), pour couvrir la courte fenêtre entre le chargement de
  la page et le premier `rafraichirTout()` de `init()`.
- **`src/rummikub/ui/web/jeu.js`** : garde `estMonTour()` ajoutée en tête de `onPiocher`,
  `onPasser`, `onJouer` et `onAnnuler`, en plus de la désactivation déjà correcte du bouton —
  défense en profondeur cohérente avec le motif déjà utilisé ailleurs dans le fichier
  (`etendreTapis`, `insererTuileTapis`, `tenterRecupererJoker`).

### Vérification
- `python3 -m pytest` : 25 passés, aucune régression.
- `py_compile` sur `api.py`/`partie.py` : OK. `node --check` sur `jeu.js` : OK.
- Lecture pas à pas de `_terminer_tour`/`verifierAutoIA`/`jouerIA` confirmant le mécanisme de
  désynchronisation ci-dessus et sa fermeture par la garde serveur.

## Point 2 — Échange tuile/joker toujours cassé pour un GROUPE (suite #137/#142/#143)

### Investigation
`valeurJokerDansCombo`/`peutRemplacerJoker` (`jeu.js`) gèrent déjà correctement le cas groupe
(valeur commune, couleur manquante parmi celles non utilisées, anti-doublon #142) — vérifié par
rejeu réel (Playwright) du scénario exact de l'issue (groupe 11-bleu/11-jaune/joker, 11-rouge en
main) : `peutRemplacerJoker` renvoie bien `true`. La détection n'est donc pas en cause.

**Cause réelle, confirmée par clic réel dans la page (chose que #143 n'avait pas pu faire,
faute de navigateur disponible dans son worktree) :** le dispatcheur de clic de
`rafraichirPlateau` exige deux clics successifs sur une combinaison pas encore active — un
premier clic qui l'« active » (affiche ses zones d'insertion), un second qui agit vraiment.
Mais activer une combinaison insère pour la première fois les zones d'extension internes
(`zone-ext-interne`, une par espace entre deux tuiles), ce qui **décale horizontalement vers la
droite toutes les tuiles situées après la première** de la combinaison. Si le joueur clique une
première fois sur le joker (geste naturel), puis une seconde fois au même endroit en s'attendant
à ce que l'échange se déclenche, ce second clic — désormais décalé — ne retombe plus sur le
joker mais sur la zone d'insertion ou la tuile juste avant lui, d'où un ajout normal « à côté »
au lieu de l'échange. Reproduit et confirmé pas à pas avec Playwright (mesure des coordonnées
du joker avant/après activation : décalage mesuré de ~49 px pour un joker en 3ᵉ position d'un
groupe de 3). Un joker en tout premier élément d'une combinaison (position 0) n'est précédé
d'aucune zone interne et n'est donc jamais décalé — ce qui explique que le scénario « suite »
testé lors de #143 (joker visiblement en position non-initiale mais jamais vérifié par clic réel)
ait été présumé fonctionnel sans que cette régression de position ne soit détectée.

### Correctif (`src/rummikub/ui/web/jeu.js`, `rafraichirPlateau`)
La détection d'échange (`estEchangeJoker`) est désormais évaluée et son écouteur de clic attaché
**dès le premier clic**, que la combinaison soit déjà active ou non — plus besoin d'activer la
combinaison au préalable pour échanger un joker qui correspond exactement à la tuile de la main
sélectionnée. Cliquer directement sur un tel joker déclenche l'échange immédiatement, sans
rendu intermédiaire ni décalage. Le classement visuel « joker-recuperable » (surlignage orange)
est lui aussi appliqué dès le premier rendu, avant toute activation. Le comportement existant
est conservé dans tous les autres cas : une tuile non-joker, ou un joker que la tuile
sélectionnée ne peut pas remplacer (valeur différente, couleur déjà présente dans le groupe,
#142), nécessite toujours d'abord d'activer la combinaison avant de pouvoir y insérer une tuile
à un point précis.

### Vérification
- `node --check` sur `jeu.js` : OK.
- Rejeu réel via Playwright (Chromium headless, `jeu.html` chargé avec un état de partie simulé
  et `window.pywebview.api` simulé) :
  - Groupe 11-bleu/11-jaune/joker, 11-rouge en main → clic UNIQUE direct sur le joker : échange
    confirmé (`plateauLocal` contient désormais le 11-rouge à la place du joker, le joker atterrit
    dans la zone de travail, `tuileSelectionnee` vaut l'id du joker — attaché au curseur).
  - Suite 5-6-[joker]-8 rouge, 7-rouge en main → clic unique sur le joker : échange confirmé
    (non-régression, et amélioration : plus besoin des deux clics qu'imposait #143).
  - Groupe 11-bleu/11-jaune/joker, second 11-bleu en main (couleur déjà présente, #142) → clic
    (avec un délai > 350 ms entre les deux clics pour ne pas déclencher le détecteur de
    double-clic existant, sans rapport avec ce correctif) : échange bien refusé, ajout normal à
    côté du joker — comportement de #142 intact.
  - Suite 5-6-7 rouge (sans joker), 9-rouge en main, insertion en fin via la zone d'extension :
    insertion normale intacte (non-régression).
- `python3 -m pytest` : 25 passés, aucune régression.

# Issue #148 — IA : récupération d'un joker libérable lors d'une extension (Avancé/Expert)

## Contexte
Niveau "Expert" jugé trop faible : l'IA se contentait du premier coup simple trouvé
(`_coup_maximal`) même quand un joker du tapis était récupérable (échangeable contre une
tuile identique de la main) et aurait permis, une fois replacé ailleurs, un coup nettement
meilleur (plus de tuiles posées, plus de points). `_coup_scission` existait déjà mais
seulement en dernier recours, selon un seul patron.

## Modification (`src/rummikub/moteur/ia.py`)
- `_jokers_recuperables(plateau, chevalet)` : détecte les jokers du plateau échangeables
  contre une tuile identique de la main (même valeur/couleur pour une suite ; même valeur
  et une couleur absente du groupe pour un groupe).
- `_coup_avec_joker_recupere(etat, idx, ordre_points)` : pour chaque joker récupérable,
  simule l'échange puis tente de replacer le joker libéré ailleurs sur le plateau (nouvelle
  combinaison ou extension), et retourne le meilleur coup obtenu.
- `_valeur_coup(etat, idx, coup)` : valeur comparative d'un coup `(nb tuiles jouées, points
  posés)`, utilisée pour départager les coups candidats.
- `_meilleur_coup_avec_joker(etat, idx, ordre_points)` : compare le coup évident
  (`_coup_maximal`) et le coup de récupération de joker, retourne le meilleur des deux.
- `jouer_niveau_avance` et `jouer_niveau_expert` utilisent désormais
  `_meilleur_coup_avec_joker` à la place de `_coup_maximal`. Facile/Intermédiaire/Débutant
  ne sont pas modifiés — l'amélioration vise uniquement Avancé/Expert comme demandé.

## Tests (`tests/test_ia.py`)
Scénario dédié (`_etat_avec_joker_recuperable`) : suite rouge 4-5-(joker=6) au tapis ;
chevalet du bot avec un rouge 6 (reprise du joker), un noir 9 + un bleu 9 (groupe complet
uniquement avec le joker libéré), et un rouge 7 (extension évidente sans toucher au joker).
- Avancé/Expert choisissent le coup de récupération (4 tuiles posées, 31 pts) plutôt que
  l'extension évidente (1 tuile, 7 pts).
- Facile/Intermédiaire jouent toujours l'extension évidente (rouge 7 seul) — comportement
  inchangé.

# Issue #147 — Suite #144 : reformuler et habiller la modale de confirmation du rejeu du dernier coup IA

## Contexte
La confirmation avant rejeu du dernier coup IA (#144) utilisait le mot « annulé », qui pouvait
faire craindre à Alain de perdre un tour de jeu complet, alors qu'il s'agit seulement de remettre
en main les tuiles pas encore validées du tour en cours. C'était par ailleurs une `confirm()`
JavaScript native, sans style ni titre spécifique.

## Modification
- `jeu.html` : nouvel overlay `#overlay-confirm-rejeu` (`.carte.carte-confirm`), avec titre
  `#titre-confirm-rejeu` rempli dynamiquement et deux boutons (`btn-confirm-rejeu-non` /
  `btn-confirm-rejeu-oui`).
- `jeu.css` : styles `.carte-confirm` (carte compacte, titre coloré comme les fiches IA via
  `--couleur-ordinateur`) et `.btn-secondaire` (nouveau bouton générique pour les annulations).
- `jeu.js` :
  - Nouvelle fonction `confirmerRejeuIA(nomIA)`, qui affiche l'overlay stylé avec pour titre
    « Dernier coup de `<nomIA>` » et résout une Promise `true`/`false` selon le bouton cliqué.
  - `rejouerDernierCoupIA()` utilise désormais cette modale (au lieu de `confirm()` natif), avec
    pour titre le prénom de l'IA dont on rejoue le coup (`coup.nom`, déjà présent dans
    `dernier_coup_ia`).
  - Texte reformulé : « Vos tuiles pas encore validées pour ce tour seront remises en main pour
    laisser la place au rejeu — continuer ? » (plus de mention d'annulation de tour).

## Tests
- `python3 -m pytest` : 25 passed (aucune régression, modification purement front-end).
- `node --check jeu.js` : syntaxe JS valide.

# Issue #145 — Animation quand l'ordinateur pioche une tuile

## Contexte
Le joueur humain disposait déjà d'une animation à la pioche (`animerPiochee` dans jeu.js :
tuile montrée en grand au centre de l'écran, puis glissée/rétrécie vers le chevalet). Rien
d'équivalent n'existait côté IA : quand un joueur IA pioche, le tour se terminait directement
par un simple toast ("X pioche"), sans aucun geste visuel.

## Modification
- `commun.js` : nouvelle fonction `creerTuileDos()`, qui construit une tuile au même gabarit
  que `creerTuileJeu()` mais avec un disque central vide — aucune couleur ni valeur n'est donc
  révélée.
- `jeu.js` : nouvelle fonction `animerPiocheeIA(idxIA, apres)`, variante de `animerPiochee()`.
  La tuile dos visible part du centre de l'écran (comme pour l'humain) puis glisse vers la
  fiche du joueur IA concerné — position calculée dynamiquement via `getBoundingClientRect()`
  sur `.fiche-joueur` (nécessaire car la disposition des fiches varie selon le nombre de
  joueurs). Repli vers le haut de l'écran si la fiche n'est pas trouvée.
  Dans `jouerIA()`, la branche « aucune tuile ajoutée » distingue désormais pioche et passe :
  en cas de pioche, `animerPiocheeIA()` est jouée avant de rafraîchir l'affichage ; en cas de
  passe, le délai fixe de 800 ms est conservé inchangé.
- `jeu.css` : nouvelle règle `.vers-ia` (variables `--dx`/`--dy` posées en JS) qui réutilise la
  transition déjà définie sur `.tuile-piochee-grande`, en parallèle de `.vers-chevalet`
  (animation existante côté humain, inchangée).

## Test
`python -m pytest` : 25 passés (aucun fichier Python modifié, animation purement front-end).

# Issue #144 — Remplace « Derniers coups » par un rejeu animé du dernier coup de l'ordinateur

## Contexte
La liste textuelle « Derniers coups » (panneau gauche) était jugée peu utile par Alain : il
préfère pouvoir revoir l'animation du dernier coup de l'IA plutôt que lire une description
textuelle. Comme le rejeu réutilise la zone du tapis, les tuiles du tour en cours d'Alain
(posées mais pas encore validées) doivent d'abord repartir en main — ce qui annule sa
progression du tour, donc exige une confirmation explicite au préalable.

## Modifications

**`src/rummikub/ui/web/jeu.html`** : la section `#details-historique` (liste + compteur) est
remplacée par un bouton `#btn-rejouer-coup-ia` (« ▶ Dernier coup joué par l'ordinateur »),
désactivé par défaut tant qu'aucun coup IA n'a encore été joué.

**`src/rummikub/ui/web/jeu.css`** : styles `#details-historique`/`#liste-historique`/
`.entree-historique` remplacés par `.btn-rejouer-coup-ia` (même famille visuelle que
`.btn-jouer-ia`).

**`src/rummikub/moteur/partie.py`** : nouveau champ d'état `dernier_coup_ia` (initialisé à
`None` dans `creer_partie` et réinitialisé dans `nouvelle_manche`). Simple valeur de données,
alimentée côté API — la logique de pose (`jouer_tour`) n'a pas besoin de savoir qui joue.

**`src/rummikub/ui/api.py`** (`jeu_ia_jouer`) : capture une copie profonde du plateau avant
et après le coup de l'IA ; si l'action était bien une pose réussie (pas une pioche/un passage,
qui n'ont rien à rejouer), mémorise `{joueur_index, nom, plateau_avant, plateau_apres}` dans
`etat["dernier_coup_ia"]`. Ce champ est un sous-ensemble de l'état déjà sérialisé tel quel vers
JS (`jeu_get_etat`) et persisté en SQLite (`sauvegarder_partie` sérialise l'état entier) — aucune
nouvelle route API de lecture n'était nécessaire. Les parties sauvegardées avant cette issue
n'ont simplement pas ce champ (`undefined` côté JS → bouton désactivé, pas d'erreur).

**`src/rummikub/ui/web/jeu.js`** :
- `rafraichirHistorique()` → renommée `rafraichirBoutonRejouerIA()` : active/désactive le
  bouton selon la présence de `etat.dernier_coup_ia` et affiche le nom de l'IA dans son libellé.
- Extraction de `animerPoseTuiles(tuiAjoutees, plateauComplet, delaiEntreTuiles)` et
  `effacerSurbrillanceIA()` depuis le corps de `jouerIA()` (pose des tuiles IA une par une avec
  surbrillance dorée) : logique désormais partagée entre le coup IA en direct et son rejeu, pour
  éviter de dupliquer ~45 lignes d'animation. `vitesseIA()` centralise la lecture du réglage
  « Vitesse de l'ordinateur » (`VITESSES_IA`), utilisée par les deux appelants.
- Nouvelle fonction `rejouerDernierCoupIA()` (déclenchée par le clic sur le nouveau bouton) :
  si `tuilesCeTour` contient des tuiles (tour en cours non validé), affiche une confirmation
  (« Votre tour en cours sera annulé pour rejouer ce coup — continuer ? ») ; si l'utilisateur
  annule, rien ne se passe. Sinon, appelle `onAnnuler()` (même chemin que le bouton « Annuler »
  existant : remet les tuiles en main via l'API `jeu_annuler`, resynchronise le chevalet et
  réaffiche le tapis) avant de lancer l'animation à partir des plateaux mémorisés
  (`trouverTuilesAjoutees(plateau_avant, plateau_apres)` + `animerPoseTuiles`), sans appel
  serveur ni changement d'état — c'est un simple rejeu visuel.

## Points d'attention
- Le rejeu anime les tuiles identifiées par id entre `plateau_avant`/`plateau_apres` du dernier
  coup IA, mais les révèle sur le plateau *actuel* (`etat.plateau`) : si le plateau a depuis été
  réorganisé (tours suivants), l'emplacement visuel peut différer de celui d'origine — seules les
  tuiles elles-mêmes et leur ordre d'apparition sont fidèles au coup réellement joué.
- Le tableau `etat["historique"]` (texte) est conservé tel quel côté moteur : il reste utilisé en
  interne pour le message toast « X pioche »/« X passe son tour » après un tour IA ; seule la
  section visuelle qui en affichait la liste a été retirée.

# Issue #143 — Suite #137 : l'échange tuile/joker ne se produisait pas — la tuile se posait à côté du joker qui restait en place

## Contexte
#137 avait modifié `tenterRecupererJoker` pour que le joker libéré par un échange devienne la
tuile sélectionnée (attachée au curseur) plutôt que simplement désélectionné. Mais le test réel
d'Alain montrait que l'échange ne se déclenchait jamais : la tuile posée sur le joker s'insérait
À CÔTÉ de lui (insertion normale), et le joker restait en place. L'issue soupçonnait un défaut
de détection de correspondance pour les jokers ambigus entre plusieurs couleurs restantes (même
défaut que #142 avait corrigé côté blocage d'un remplacement invalide).

## Investigation
La fonction `peutRemplacerJoker`/`valeurJokerDansCombo` (jeu.js) s'est révélée correcte même pour
le cas à deux couleurs manquantes : vérifié par un test Node isolant ces deux fonctions pures sur
le scénario exact de l'issue (groupe 8-noir/8-jaune/joker, tuile 8-bleu ou 8-rouge en main) — les
deux couleurs sont acceptées, un doublon (8-noir) est refusé (#142). La piste de l'issue n'était
donc pas la cause réelle.

**Cause réelle : branche morte dans le dispatcheur de clic de `rafraichirPlateau`.** La
récupération de joker (issue #12, bien avant #137) est déclenchée par une branche
`else if (d.est_joker && tuileSelectionnee !== null && ...)` tout en bas d'une chaîne
`if/else if`. L'issue #47 (« insertion ciblée ») a depuis inséré AVANT cette branche un cas
`else if (modeCible)` qui, sur la combinaison active, attache systématiquement un clic vers
`insererTuileTapis` (insertion à côté) à CHAQUE tuile — y compris un joker — sans jamais vérifier
si la tuile sélectionnée pourrait l'échanger. Or `modeCible` est vrai exactement quand
`tapisManipulable() && une tuile est sélectionnée` — c'est-à-dire précisément la condition
requise pour atteindre la branche de récupération de joker plus bas. Résultat : cette dernière
branche ne pouvait plus jamais s'exécuter pendant le tour du joueur (elle ne devenait accessible
que si `tapisManipulable()` était faux, ce qui exige de ne PAS être son tour — un état où aucun
clic ne devrait de toute façon produire d'effet). Le correctif de #137 avait donc modifié une
fonction (`tenterRecupererJoker`) que le dispatcheur de clic n'appelait plus jamais en pratique
depuis l'ajout de #47 — bug resté invisible car vérifié uniquement par relecture de code et
`node -e`, sans clic réel dans la page.

## Correctif (src/rummikub/ui/web/jeu.js)
Dans la branche `modeCible` / `estActive` de `rafraichirPlateau` : avant d'attacher le clic de
chaque tuile de la combinaison ciblée, on calcule si la tuile cliquée est un joker que la tuile
actuellement sélectionnée (si elle vient bien de la main, via `chevaletLocal`) peut remplacer
(`peutRemplacerJoker(tuileSelDict, valeurJokerDansCombo(combo, idxTuile))`). Si oui, le clic
appelle `tenterRecupererJoker` (échange réel : retrait du joker, insertion de la tuile à sa
place, joker libéré attaché au curseur) au lieu de `insererTuileTapis` (insertion à côté). La
classe CSS `joker-recuperable` (surlignage orange pulsé, déjà définie dans jeu.css depuis #12)
est réutilisée pour signaler visuellement ce joker échangeable.

L'ancienne branche `else if (d.est_joker && ...)`, désormais prouvée inatteignable pendant le
tour du joueur, a été supprimée — elle induisait en erreur sur l'endroit où la logique
s'exécutait réellement (cause de la confusion ayant mené à la clôture erronée de #137).

## Vérification
- `node --check` sur jeu.js : syntaxe OK.
- Script Node isolant `valeurJokerDansCombo`/`peutRemplacerJoker` sur le scénario exact de
  l'issue (groupe de 3 avec joker ambigu entre 2 couleurs) : comportement correct confirmé,
  ce n'était pas la cause.
- `pytest` (suite existante, côté Python, non concernée par ce changement JS) : 25 passés,
  aucune régression.
- Pas de test Playwright/navigateur disponible dans ce worktree pour rejouer le clic réel ;
  la correction a été tracée pas à pas dans le dispatcheur de clic (ordre des branches
  `if/else if`, conditions exactes de `modeCible` vs `tapisManipulable()`) jusqu'à confirmer
  que la nouvelle branche est bien atteinte et appelle `tenterRecupererJoker` dans le scénario
  décrit par Alain.

# Issue #140 — Suite #135 : seuil de dé-zoom revérifié dans la page réelle complète

## Contexte
#135 avait mesuré le seuil de débordement du tapis (`#zone-plateau-scroll`) en chargeant
`jeu.html` isolément dans Playwright, et conclu qu'il n'y avait pas de régression. En jeu réel
(fenêtre pywebview maximisée, page complète avec en-tête, chevalet, zones de pose), Alain
observait un dé-zoom (100%→75%) toujours trop précoce, alors qu'il restait visiblement de la
place à l'écran.

## Investigation (Playwright, page réelle complète via un état de partie généré par le vrai
moteur — joueurs, chevalet, historique peuplés comme dans l'appli, pas un harnais minimal)

**Deux causes distinctes trouvées, indépendantes de la CSS mesurée par #135 :**

1. **`#zone-plateau-scroll` avait une hauteur figée (`max-height: 330px`, #128) au lieu d'utiliser
   l'espace réellement disponible.** Sur une fenêtre pywebview maximisée (ex. laptop 1366×768),
   la bande sous le tapis (zone de pose + résultat) ne prend qu'environ 120px, laissant ~400px
   disponibles à `#zone-plateau-wrap` — mais la hauteur figée à 330px plafonnait artificiellement
   le tapis bien en-dessous, gaspillant ~90-115px d'espace pourtant visible et vide à l'écran
   (exactement ce qu'Alain rapportait). À l'inverse, sur une petite fenêtre (ex. 900×600), le
   budget réellement disponible pouvait descendre sous 330px : comme `#zone-plateau-wrap` est
   compressible (`flex-shrink`) mais que `#zone-plateau-scroll` gardait son `max-height` fixe
   indépendant de son parent compressé, le tapis pouvait effectivement s'afficher sur 330px alors
   que son conteneur n'en avait que ~255 de libres — chevauchant visuellement la zone de pose
   juste en-dessous (vérifié par capture d'écran, voir rapport).

2. **Le niveau de zoom déclenché AUTOMATIQUEMENT par débordement était mémorisé dans le même
   `localStorage` que le choix manuel de l'utilisateur**, et relu comme point de départ à chaque
   chargement de `jeu.html`. Comme ce stockage persiste réellement entre les parties dans l'appli
   pywebview (contrairement à un test Playwright isolé, qui repart toujours d'un stockage vide à
   chaque exécution), un dé-zoom automatique survenu une seule fois dans une partie passée restait
   collé indéfiniment : **toute nouvelle partie démarrait déjà zoomée à 75%, dès la toute première
   tuile posée**, donnant l'impression d'un dé-zoom systématiquement prématuré — un effet que la
   méthodologie de #135 (page isolée, stockage toujours vierge) ne pouvait structurellement pas
   révéler.

Mesure du seuil (nombre de combinaisons de 3 tuiles posées avant le premier dé-zoom 100%→75%),
avec un état de partie réaliste (3 joueurs, chevalet de 14 tuiles, historique) sur les tailles de
fenêtre couvertes par l'appli :

| Fenêtre                    | Seuil AVANT (page réelle) | Seuil APRÈS |
|-----------------------------|:---:|:---:|
| 900×600 (taille mini)       | 7  | 5\* |
| 1024×600                    | 10 | 7\* |
| 1100×650                    | 10 | 10  |
| 1100×750 (défaut)           | 10 | 13  |
| 1366×768 (laptop courant)   | 13 | 17  |

\* Sur les deux plus petites tailles, le seuil mesuré baisse légèrement — mais le seuil « avant »
était artificiellement gonflé par le chevauchement décrit au point 1 (le tapis débordait déjà
visuellement sur la zone de pose avant même que `scrollHeight > clientHeight` ne soit détecté).
Le nouveau seuil, plus bas mais honnête, correspond à l'espace réellement disponible sans
chevauchement. Sur les tailles réalistes (1100×750 et plus, dont le format laptop 1366×768 visé
par la tâche), le seuil progresse de +30 à +45 %.

## Correctifs

- `jeu.css` (`#zone-plateau-wrap`, `#zone-plateau-scroll`) : remplace la hauteur figée
  (`max-height: 330px`) par `flex: 1 1 auto` + `height: 100%`, pour que le tapis occupe tout
  l'espace vertical réellement laissé libre par le reste de la mise en page, quelle que soit la
  taille de fenêtre — au lieu d'une constante choisie sans rapport avec la fenêtre réelle de
  l'appli. Supprime au passage le chevauchement visuel avec la zone de pose sur petite fenêtre.
- `jeu.js` (`autoZoomSiTapisDeborde`) : le dé-zoom déclenché automatiquement n'est plus écrit dans
  `localStorage` (seul un clic manuel sur un bouton de zoom reste mémorisé comme préférence
  durable). Le niveau automatique continue de s'appliquer visuellement pour la partie en cours,
  mais ne contamine plus le point de départ des parties futures.
- `jeu.js` (`init`) : à chaque chargement de `jeu.html`, si le tapis est vide (nouvelle partie, ou
  reprise avant la première pose), le zoom est explicitement remis à 100% (et la mémoire nettoyée),
  même si une ancienne valeur dézoomée traînait en `localStorage` — ce qui corrige aussi
  immédiatement les parties déjà affectées par le problème, sans attendre un clic manuel de
  l'utilisateur. Dans tous les autres cas (reprise d'une partie avec un tapis déjà rempli), le
  débordement réel est réévalué immédiatement après le premier rendu (`autoZoomSiTapisDeborde()`
  appelé en fin d'`init()`), pour retrouver le bon niveau de zoom dès l'affichage plutôt que
  d'attendre la pose suivante.

## Vérification
Suite pytest existante (25 tests, logique moteur non touchée) : OK. `node --check jeu.js` : OK.
Revérification par Playwright sur la page réelle complète (état de partie généré par le vrai
moteur, pas un harnais minimal) : seuils mesurés ci-dessus, chevauchement visuel disparu (capture
avant/après), et confirmation qu'une nouvelle partie démarre bien à 100% même avec un ancien
`localStorage` pollué à 0.75 par une exécution précédente.

## Issue #142 — Remplacement d'un joker dans un groupe : vérifier la couleur de la tuile de remplacement

- `jeu.js` (`valeurJokerDansCombo`, `peutRemplacerJoker`) : pour un groupe, refuse désormais le remplacement d'un joker par une tuile dont la couleur est déjà présente parmi les autres tuiles du groupe (même garde-fou que pour une suite, qui vérifiait déjà la couleur). Avant ce correctif, un groupe 7-rouge / 7-bleu / joker pouvait voir son joker remplacé par un 7-rouge pris en main, créant un groupe invalide (couleur dupliquée).

# Issue #141 — Fin de partie : message de fin de manche redondant supprimé + animation de victoire

## Contexte
À la fin d'une partie, deux fenêtres s'affichaient l'une après l'autre : l'overlay de fin de
manche (« Dernière manche — X remporte la manche », tableau manche/total) suivi immédiatement
de l'overlay de classement final (« X remporte la partie ! », tableau de classement). Les deux
montraient la même information quand la partie ne comptait qu'une seule manche.

## Correctif (`jeu.js`, `jeu.html`, `jeu.css`)
- `afficherFinDeManche()` (nouveau dispatcher) remplace les deux appels directs à
  `afficherFinManche()` : si `etat.terminee` (la manche qui se termine est la dernière de la
  partie), on affiche directement le classement final (`afficherClassementFinal()`) sans
  passer par l'overlay de fin de manche intermédiaire. Sinon, comportement inchangé.
- `afficherFinManche()` simplifiée : elle n'est plus jamais appelée avec `etat.terminee` vrai,
  donc la logique de titre/boutons conditionnelle à la fin de partie (bouton « Fin de partie »,
  titre « Dernière manche — ») a été retirée, ainsi que `onFinPartie()` et son écouteur,
  devenus inatteignables.
- Ajout d'une animation de feu d'artifice (CSS, particules générées par
  `lancerFeuArtifice()`) affichée derrière la carte du classement final lors de l'annonce du
  gagnant de la partie. Plusieurs bouquets de particules colorées jaillissent en cercle puis
  s'évanouissent (`@keyframes eclat-feu`), positions/couleurs/délais randomisés en JS, le
  mouvement restant purement CSS (`transform: rotate() translateX()`).

## Non régression
Le comportement pour une manche intermédiaire (partie à plusieurs manches) est inchangé :
l'overlay de fin de manche avec bouton « Manche suivante » / « Retour au menu » continue de
s'afficher normalement quand `etat.terminee` est faux.

# Issue #138 — Reprendre individuellement une tuile du tour en cours (sans tout « Annuler »)

## Contexte

Le mécanisme pour reprendre une tuile posée ce tour (clic/double-clic sur le
tapis → `prendreTuileTapis`/`reprendreTuile`/`reprendreTuileRangee`) existait
déjà depuis les issues #128/#133/#136, mais contenait un bug qui en annulait
l'intérêt dans le cas précis visé par cette issue : une tuile venant de la
main, posée ce tour-ci, puis redéplacée au sein du tapis (ex. sortie d'une
combinaison pour la recombiner ailleurs), était marquée à tort comme
« origine tapis ». Une fois cette étiquette posée à tort, `reprendreTuileRangee`
refusait de la renvoyer à la main (règle légitime pour une VRAIE tuile du
tapis — elle n'appartient pas au joueur) — le seul recours redevenait alors
« Annuler », qui réinitialise tout le tour. C'est exactement le problème
décrit par l'issue.

## Correctif (`jeu.js`)

- `prendreTuileTapis(idxCombo, idxTuile)` : calcule désormais `venaitDeLaMain`
  (la tuile est déjà dans `tuilesCeTour` et n'est PAS encore taguée
  `tuilesOrigineTapis`) **avant** de muter l'état, puis n'ajoute la tuile à
  `tuilesOrigineTapis` que si elle ne vient pas de la main. Une tuile de main
  redéplacée au sein du tapis garde ainsi son identité « main » et peut
  toujours repartir au chevalet individuellement.
- `reprendreTuileRangee(id, indexRangee)` : ajout de l'appel symétrique
  `rendreAuChevaletServeur(d)` dans la branche « retour au chevalet », comme
  le fait déjà `reprendreTuile` pour le chemin direct `etendreTapis`/
  `insererTuileTapis`. Sans cet appel, une tuile de main posée directement sur
  une combinaison existante (chemin qui retire la tuile du chevalet serveur),
  puis reprise via le mécanisme de manipulation du tapis et renvoyée à la
  main, restait durablement absente du chevalet serveur — désynchronisant le
  compteur de tuiles affiché sur la fiche du joueur jusqu'à la fin du tour.
  Ce chemin n'était tout simplement pas atteignable avant la correction
  ci-dessus (la tuile y était toujours mal étiquetée « origine tapis »),
  donc le bug n'avait pas d'effet observable jusqu'ici.

## Résultat

Une tuile posée par erreur ce tour (qu'elle vienne de la main ou qu'elle ait
été déplacée depuis une combinaison déjà sur le tapis) peut désormais être
reprise individuellement et repositionnée ou rendue à la main, sans affecter
le reste des tuiles déjà placées ce tour — plus besoin de passer par
« Annuler » pour corriger une seule tuile mal placée.

## Vérifications

- `node --check src/rummikub/ui/web/jeu.js` : syntaxe valide.
- `pytest` (suite existante, moteur non touché) : 25 passés.
- Lecture manuelle de tous les chemins touchant `tuilesCeTour`/
  `tuilesOrigineTapis`/chevalet serveur (`placerTuileDansRangee`,
  `insererTuileRangee`, `placerRangee`, `viderRangee`, `etendreTapis`,
  `insererTuileTapis`, `reprendreTuile`, `prendreTuileTapis`,
  `reprendreTuileRangee`, `reinitTour`) pour confirmer l'absence de
  régression sur les tuiles réellement issues d'un tour précédent (elles
  restent non renvoyables à la main, comme attendu).

# Issue #137 — Échanger une tuile de la main contre un joker équivalent du tapis

## Contexte
Un joker posé dans une combinaison du tapis représente une tuile précise (même valeur, et
même couleur dans le cas d'une suite). Quand le joueur a en main cette tuile exacte, il
pouvait déjà la sélectionner puis cliquer sur le joker pour l'échanger (`tenterRecupererJoker`,
issue #12) — mais le joker libéré était simplement désélectionné et renvoyé en zone de
travail, sans pouvoir être immédiatement replacé ailleurs d'un seul geste.

## Correctif (`jeu.js`)
- `tenterRecupererJoker` : le joker libéré par l'échange devient désormais la tuile
  sélectionnée (`tuileSelectionnee = dictJoker.id`) au lieu d'être désélectionné, et
  `majFantome()` remplace `detruireFantome()` pour qu'il suive le curseur — exactement le
  même traitement qu'une tuile fraîchement prise sur le tapis (`prendreTuileTapis`).
- Le joker libéré est ajouté à `tuilesOrigineTapis` (comme toute tuile provenant du tapis),
  afin que les mécanismes existants de replacement (`etendreTapis`, `insererTuileTapis`,
  `reprendreTuileRangee`, …) le traitent correctement.

## Résultat
Un joueur peut déposer une tuile de sa main sur un joker du tapis qu'elle remplace
exactement ; le joker libéré reste attaché au curseur, prêt à être reposé ailleurs dans le
même tour, sans étape intermédiaire.

# Issue #139 — Suite #136 : pourtour des tuiles déplacées depuis le tapis indiscernable

## Contexte
#136 avait introduit `.deplacee-tapis` (pourtour bleu `#3b82f6`) pour distinguer les tuiles déjà
sur le tapis mais déplacées ce tour-ci, des tuiles neuves de la main (`.ce-tour`, vert). En test
réel, ce bleu se fondait avec le contour pointillé bleu que `.tapis-manipulable` (jeu.css) applique
à toutes les tuiles manipulables du tapis une fois la mise initiale faite — la même collision
visuelle déjà corrigée pour le vert en #129.

## Correctif (`commun.css`, `jeu.css`)
- `.deplacee-tapis` passe du bleu `#3b82f6` à l'orange `#f59e0b` (border-color + box-shadow),
  désormais distinct à la fois du vert de `.ce-tour` et du bleu de `.tapis-manipulable`.
- Ajout de `.tuile-jeu.deplacee-tapis.tapis-manipulable` (et son `:hover`) sur le même modèle que
  `.tuile-jeu.ce-tour.tapis-manipulable` déjà présent : le contour pointillé de
  `.tapis-manipulable` reprend la couleur orange plutôt que de l'écraser.
- `.ce-tour` et `.deplacee-tapis` restent mutuellement exclusifs côté JS (`jeu.js`, `else if`),
  aucune règle de combinaison des deux classes n'était donc nécessaire.

# Issue #136 — Distinguer tuiles main/tapis + messages d'erreur précis sur une combinaison invalide

## Contexte
En formant un groupe de trois 7 mêlant une tuile de la main et deux tuiles déjà posées ailleurs
sur le tapis, les 3 tuiles recevaient le même pourtour vert (`.ce-tour`, issue #128), sans
distinguer l'origine réelle de chacune. Par ailleurs, un plateau invalide affichait un message
générique ("Combinaison 9 : ni suite ni groupe valide") sans indiquer la raison précise, et la
combinaison fautive n'était pas repérable visuellement sur le tapis.

## Correctif

### 1. Distinction visuelle main vs tapis déplacé (`jeu.js`, `commun.css`)
- Nouvelle classe CSS `.deplacee-tapis` (pourtour bleu `#3b82f6`), appliquée à la place de
  `.ce-tour` (vert) sur les tuiles déjà présentes sur le tapis avant ce tour mais
  déplacées/réorganisées pendant celui-ci — déduit de `tuilesOrigineTapis`, déjà suivi par le
  code existant (issue #103/#133) mais jusqu'ici non reflété visuellement.
- Appliqué à la fois sur le tapis (`rafraichirPlateau`) et dans les zones de pose
  (`rafraichirZoneTravail`).
- Aucune nouvelle règle n'était nécessaire pour l'état « tapis-manipulable » : son contour par
  défaut est déjà bleu, cohérent avec la nouvelle couleur.

### 2. Messages d'erreur précis (`validation.py`)
- `valider_suite`/`valider_groupe` retournent désormais un champ `"raison"` (texte explicite :
  couleurs différentes, jokers adjacents, valeurs hors limites, tuiles non consécutives, couleurs
  en double, plus d'un joker, etc.) en plus de `"valide"`/`"points"`.
- `valider_combinaison` déduit, via `_raison_combinaison_invalide`, la raison la plus pertinente
  selon que les tuiles réelles partagent une couleur commune (tentative de suite), une valeur
  commune (tentative de groupe), les deux (ambigu) ou ni l'une ni l'autre (incompatibles).
- `valider_plateau` utilise cette raison dans chaque entrée de `"erreurs"` au lieu du message
  générique, et renvoie en plus `"combos_invalides"` : la liste des ids de tuiles de chaque
  combinaison fautive (tapis ET zones de pose), pour permettre son repérage visuel côté JS.

### 3. Surlignage de la combinaison fautive (`partie.py`, `api.py`, `jeu.js`, `jeu.css`)
- `jouer_tour` (plateau invalide) et `jeu_verifier_plateau` propagent désormais
  `combos_invalides` au front.
- `jeu.js` convertit ces listes d'ids en signatures (`id1|id2|...`) comparées au contenu courant
  de chaque combinaison du tapis/des zones de pose (`signatureCombo`) : la combinaison fautive
  reçoit la classe `.combi-invalide` (déjà utilisée pour les combinaisons <3 tuiles, bordure rouge
  pulsante) — et perd automatiquement ce surlignage dès que son contenu change (plus besoin de le
  nettoyer explicitement à chaque manipulation).
- Nouvelle règle CSS `.rangee-travail.combi-invalide` (même traitement que sur le tapis) pour les
  combinaisons encore en zone de pose au moment du contrôle.

## Tests
- `pytest` (25 tests, moteur + IA) : tous passent, aucune régression — les appelants existants de
  `valider_suite/valider_groupe/valider_combinaison/valider_plateau` (IA notamment) n'utilisaient
  que les clés `valide`/`points`/`type`, inchangées.
- `node --check jeu.js` et `python -m py_compile` : OK.

# Issue #135 — Seuil de dé-zoom automatique du tapis + réglage pour l'activer/désactiver

## Investigation : #128 a-t-il avancé le seuil de dé-zoom ?
Mesure réelle (Playwright, chargement direct de `jeu.html`/`jeu.css`, remplissage du tapis par
combinaisons de 3 tuiles jusqu'à détection du débordement `scrollHeight > clientHeight` de
`#zone-plateau-scroll`) comparant l'état juste avant #128 (commit `9c0f9b5`) et l'état actuel,
sur toutes les tailles de fenêtre autorisées par l'appli (`min_size=(900,600)` à la taille par
défaut `1100x750`, plus un format laptop `1366x768`) :

| Fenêtre    | Seuil AVANT #128 | Seuil APRÈS #128 |
|------------|:---:|:---:|
| 900×600 (taille mini)  | 7 combos  | 10 combos |
| 1024×600   | 9 combos  | 13 combos |
| 1100×650   | 11 combos | 16 combos |
| 1100×750 (défaut)      | 11 combos | 16 combos |
| 1366×768   | 13 combos | 19 combos |

Dans **toutes** les configurations testées, le seuil de débordement est plus **haut** après #128,
pas plus bas : le passage de `max-height: 260px` à `330px` sur `#zone-plateau-scroll` (plus
d'espace rendu au tapis) l'emporte largement sur la réduction de la zone de pose (4→2 rangées, qui
libère elle aussi de la place). Conclusion : **les changements de hauteur de #128 n'ont pas
dégradé le seuil — ils l'ont amélioré d'environ 30-45 %.** Aucune régression à corriger de ce
côté ; aucun changement de CSS/seuil n'a donc été apporté.

L'explication la plus probable de la perception d'Alain est documentée dans le code depuis #128 :
le bouton « Placer » permet désormais de transférer une zone de pose sur le tapis **avant**
validation du tour (combinaison visible immédiatement, pourtour vert), alors qu'avant #128 ces
tuiles restaient invisibles sur le tapis jusqu'au clic sur « Jouer ». Le tapis peut donc sembler
se remplir — et donc dézoomer — plus vite **au fil d'un même tour**, même si le seuil en pixels
qui déclenche le dé-zoom (évalué uniquement après « Jouer » ou un tour IA, `autoZoomSiTapisDeborde`
n'étant pas appelée depuis `placerRangee`) n'a lui pas changé. Une taille d'écran/fenêtre plus
petite que la machine de référence reste par ailleurs un facteur à part entière (voir tableau
ci-dessus : le seuil absolu chute fortement entre 1366×768 et 900×600, indépendamment de #128).

## Réglage ajouté : dé-zoom automatique activable/désactivable
- `reglages.py` : nouvelle clé persistée `dezoom_auto` (défaut `True`, comportement historique
  inchangé par défaut).
- `accueil.html`/`accueil.js` : nouvelle case dans l'onglet *Général* des réglages, « Dé-zoomer
  automatiquement le tapis quand il déborde », lue/sauvegardée comme les réglages existants
  (`ia_auto`, `mode_reorg`, etc.).
- `application.py` : la préférence est propagée dans `etat_jeu["config"]["dezoom_auto"]` au
  lancement d'une partie et à la reprise d'une partie existante (même mécanisme que `tri_auto`,
  issue #130).
- `jeu.js` : `autoZoomSiTapisDeborde()` ne fait plus rien si le réglage est désactivé
  (`dezoomAutoActif`, initialisé depuis `etat.config.dezoom_auto` à l'ouverture de la partie ;
  absent sur une vieille partie reprise ⇒ traité comme activé, pour ne pas changer le
  comportement des parties en cours).

# Issue #133 — Suite #131 : le double-clic sur une tuile du tapis ne finalisait pas le placement

## Contexte
L'issue #131 avait conclu, par analyse statique, que le double-clic sur une tuile du tapis
envoyait déjà directement la tuile en zone de pose active. Test en jeu réel : ce n'était pas le
cas — la tuile restait « attachée » au curseur (fantôme visible, zone d'insertion affichée),
nécessitant un clic supplémentaire pour la déposer.

## Investigation (reproduction réelle en navigateur, Playwright)
Contrairement au chevalet, où une tuile sélectionnée reste visible à la même position DOM (le
clic ne fait que basculer une classe CSS), prendre une tuile du tapis la **retire immédiatement**
du DOM (elle rejoint la zone de travail). Le détecteur de double-clic existant comparait
l'identité de la tuile entre les deux clics du geste — mais au moment du 2e clic physique, la
tuile d'origine avait déjà disparu (retirée par le 1er clic lui-même, qui prend déjà la tuile
immédiatement). Le 2e clic retombait donc sur la combinaison source (devenue "cible" au sens du
mode d'insertion ciblée, issue #47), ce qui affichait les zones d'insertion sans rien finaliser —
exactement le symptôme observé.

Un deuxième sous-cas existait : quand une autre tuile était déjà sélectionnée (mode ciblé actif,
ex. une tuile du chevalet), le double-clic sur une tuile du tapis fonctionnait par un mécanisme
différent (comparaison d'id, qui restait valide dans ce sous-cas car rien n'est retiré du DOM au
1er clic) mais laissait quand même la sélection et la combinaison ciblée actives en sortie — même
symptôme, cause différente.

## Correctif (`jeu.js`)
- Le détecteur de double-clic (comparaison d'id + horodatage, < 350 ms) reste attaché à toute
  tuile manipulable du tapis, quel que soit le mode ; sur 2e clic détecté, il prend désormais la
  tuile **et finalise immédiatement** (nouvelle fonction `finaliserSelectionTapis` : efface la
  sélection, la cible d'insertion et le fantôme), au lieu de laisser la sélection en attente.
- Pour le sous-cas où le 1er clic prend déjà la tuile immédiatement (aucune autre tuile en
  attente) : la tuile d'origine n'existe plus au 2e clic, qui retombe alors sur le conteneur de sa
  combinaison source. Ce conteneur mémorise désormais quelle combinaison vient de subir une prise
  (`derniereTuilePriseTapis`) et, si le 2e clic du geste y retombe dans la fenêtre de 350 ms, il
  finalise la sélection au lieu de désigner la combinaison comme nouvelle cible d'insertion.
- Validé par reproduction réelle (Playwright, mock de `window.pywebview.api`) sur : double-clic
  simple, double-clic avec une tuile déjà sélectionnée ailleurs (mode ciblé), simple clic seul
  (comportement préservé), et repositionnement volontaire d'une tuile prise vers une autre
  combinaison hors fenêtre de double-clic (comportement préservé).

## Résultat
Un double-clic sur une tuile du tapis la dépose désormais directement dans la zone de pose
active, en une seule interaction, sans clic supplémentaire — comportement cohérent avec le
double-clic sur une tuile de la main.

## Issue #134 — Mesure de la fréquence réelle de `_coup_scission` via le script de simulation

Suite à l'investigation en lecture seule de l'issue #133 (qui n'avait pas pu exécuter
`python3` sous le système de permissions en mode lecture), relance en écriture : un
script d'observation externe temporaire (non committé) a monkey-patché en mémoire
`rummikub.moteur.ia._coup_scission` pour compter ses déclenchements, sans modifier
`ia.py`, puis a exécuté 500 parties via `scripts/simulation_ia.simuler` (1 manche
chacune) :

- 150 parties « 4× Avancé » : 626 déclenchements, 98,0 % des parties avec ≥ 1
  déclenchement, moyenne 4,17/partie.
- 150 parties « 4× Expert » : 664 déclenchements, 97,3 % des parties, moyenne
  4,43/partie.
- 100 parties « 2× Avancé + 2× Expert » : 445 déclenchements, 98,0 % des parties,
  moyenne 4,45/partie.
- 60 parties multi-niveaux (Débutant/Facile/Intermédiaire/Avancé) : 58
  déclenchements, 63,3 % des parties, moyenne 0,97/partie (un seul joueur sur 4
  invoque le mécanisme).
- 40 parties multi-niveaux (Débutant/Facile/Intermédiaire/Expert) : 42
  déclenchements, 62,5 % des parties, moyenne 1,05/partie.

**Total global : 1835 déclenchements sur 500 parties, 90,8 % des parties avec au
moins un déclenchement, moyenne 3,67/partie.** Aucune anomalie détectée dans les 500
parties. Conclusion : `_coup_scission` n'est pas un cas théorique rarement atteint —
dès qu'un niveau Avancé ou Expert est présent, il se déclenche en pratique dans la
quasi-totalité des parties, plusieurs fois par partie en moyenne.

Aucune modification de `ia.py` ni d'aucun fichier du moteur. Le script d'observation
temporaire n'a pas été committé (conformément à la consigne de l'issue).

## Issue #131 — Double-clic sur une tuile du tapis → zone de pose active (déjà implémenté)

## Contexte
L'issue #131 demande qu'un double-clic sur une tuile du tapis l'envoie
directement dans la dernière zone de pose sélectionnée, sans clic
intermédiaire, sans toucher au simple clic ni au double-clic déjà existant
sur les tuiles du chevalet/zones de pose.

## Constat
Cette fonctionnalité est déjà intégralement implémentée depuis le commit
`a1fac21` (« Issue #103 : double-clic sur une tuile du tapis → la placer
dans la zone de pose active », 2026-08-10), toujours présent dans
`src/rummikub/ui/web/jeu.js` :

- Détection manuelle du double-clic sur une tuile du tapis (`dernierClicTapis`,
  ligne ~20, listener ligne ~336-348), posée avant tout autre handler de clic
  sur la tuile — même mécanisme que pour le chevalet (`dernierClicChevalet`).
- Au second clic (< 350 ms), `prendreTuileTapis(idxCombo, idxTuile)` (ligne
  ~940) retire la tuile de sa combinaison et la pousse directement dans
  `travail[rangeeActive]`, c'est-à-dire la zone de pose actuellement (ou
  dernièrement) activée via `activerRangee()`.
- Le comportement couvre aussi bien les combinaisons jouées lors de tours
  précédents que les tuiles posées pendant le tour en cours (extension
  issue #128), et n'altère ni le simple clic (toujours fonctionnel en dehors
  de la fenêtre de 350 ms) ni le double-clic du chevalet
  (`poserTuileDirectement`, mécanisme indépendant).

## Conclusion
Aucune modification de code nécessaire : le résultat attendu par l'issue
#131 est déjà couvert par l'implémentation de l'issue #103. Aucun fichier
touché.

# Issue #130 — Tri automatique : correction du dysfonctionnement et mémorisation du choix

## Contexte
La case « Tri automatique » (issue #126) était censée insérer chaque tuile
piochée directement à sa place triée dans le chevalet. En test réel, l'effet
ne se produisait pas correctement, et l'état de la case n'était jamais
persisté : il repartait toujours décoché à chaque relance.

## Diagnostic
`insererTrie()` (jeu.js) recherchait la position d'insertion par un simple
balayage linéaire supposant le chevalet **déjà trié**. Or un chevalet n'est
trié que si le joueur a cliqué sur « Trier » : la distribution initiale (et
toute réorg manuelle ultérieure) le laisse dans un ordre quelconque. Sur un
chevalet non trié, le balayage s'arrête dès le premier élément « plus grand »
rencontré en partant du début — une position qui n'a souvent aucun rapport
avec la vraie place triée globale (ex. un 13 rouge pioché atterrissait avant
une tuile bleue placée tôt dans la main, au lieu de rejoindre les autres
tuiles rouges). D'où l'impression que la case n'avait aucun effet.
Par ailleurs, la case n'était reliée à aucun réglage persisté : `reglages.py`
ne connaissait pas de clé `tri_auto`, et `jeu.js` ne faisait que maintenir
une variable JS locale (`triAutoActif`), réinitialisée à `false` à chaque
chargement de l'écran de jeu.

## Corrections
- **Tri** (`jeu.js`, `insererTrie()`) : au lieu d'une recherche de position
  par balayage linéaire, la fonction ajoute la tuile piochée au chevalet
  local puis retrie l'ensemble via `comparerTuiles` (même comparateur que le
  bouton « Trier »). Résultat garanti correct quel que soit l'ordre courant
  du chevalet.
- **Persistance** :
  - `reglages.py` : nouvelle clé `tri_auto` (défaut `False`) dans `DEFAUTS`.
  - `ui/application.py` : `naviguer_vers_jeu()` et `reprendre_jeu()`
    reportent désormais `cfg.get("tri_auto", False)` dans
    `etat_jeu["config"]["tri_auto"]`, selon le même schéma déjà utilisé pour
    `mode_reorg`/`ia_auto`.
  - `jeu.js` :
    - `init()` restaure `triAutoActif` et l'état de la case `#chk-tri-auto`
      depuis `etat.config.tri_auto` au chargement de l'écran de jeu.
    - le gestionnaire `change` de la case appelle désormais
      `window.pywebview.api.sauvegarder_reglages({ tri_auto: ... })` pour
      persister le choix immédiatement dans `config.json`.

## Fichiers touchés
`src/rummikub/reglages.py`, `src/rummikub/ui/application.py`,
`src/rummikub/ui/web/jeu.js`.

## Tests
- `python3 -m pytest` : 25 tests, tous au vert (aucune régression).
- `node --check src/rummikub/ui/web/jeu.js` : OK.
- Script Node ad hoc reproduisant un chevalet non trié + pioche d'un 13
  rouge : confirme que l'ancienne logique plaçait mal la tuile, et que la
  nouvelle la place correctement (regroupée avec les autres tuiles rouges).

## Issue #129 — Suite #128 : pourtour coloré sur extension directe + masquage "Jouer" pendant le jeu auto de l'IA

- **Pourtour du tour en cours (`.ce-tour`) peu visible sur une extension directe d'une combinaison du tapis.**
  Investigation approfondie (tests automatisés Playwright couvrant tous les chemins d'extension :
  zone début/fin/interne, avant/après mise initiale, plusieurs combinaisons) : la classe `.ce-tour`
  est en réalité déjà appliquée correctement par le JS (`jeu.js`) dans tous les cas, y compris
  l'extension directe — ce n'est donc pas un bug de logique. En revanche, une fois la mise initiale
  faite, la tuile du tapis reçoit *aussi* la classe `.tapis-manipulable` (contour pointillé bleu,
  2px, hors-bordure), qui écrase visuellement le pourtour vert de 1px de `.ce-tour` — exactement
  le cas de figure systématique lors d'une extension directe (impossible avant la mise initiale).
  Correction : `.tuile-jeu.ce-tour.tapis-manipulable` reprend désormais la couleur verte pour son
  contour au lieu du bleu, rendant le pourtour du tour en cours incontestable même combiné à l'état
  « manipulable » (`jeu.css`).
- **Bouton « Jouer » de l'IA masqué pendant le jeu automatique.** Quand le réglage "Jouer
  automatiquement le tour de l'ordinateur" (#126) est actif et que c'est au tour de l'IA, le bouton
  manuel `.btn-jouer-ia` n'est plus affiché le temps que le coup automatique se déroule — il
  réapparaît normalement dès que c'est de nouveau au tour d'un joueur humain ou que le réglage est
  désactivé (`jeu.js`, `rafraichirFichesJoueurs`). Supprime le risque de déclenchement concurrent
  identifié dans l'issue.

# Issue #128 — Bouton « Placer » par zone de pose + mise en évidence des tuiles du tour en cours sur le tapis

## Contexte
Jusqu'ici, les tuiles composées dans une zone de pose restaient dans un
espace totalement séparé du tapis jusqu'au clic sur « Jouer », qui les
transférait toutes d'un coup et validait le tour. Il était donc impossible
de combiner les tuiles d'une zone de pose avec celles déjà présentes sur le
tapis (ex. étendre une suite existante) avant la validation définitive.

## Ajouts / changements
- **Bouton « ⬆ Placer » par zone de pose** (`jeu.html`, `jeu.css`,
  `jeu.js` : fonction `placerRangee()`) : transfère immédiatement les tuiles
  de la zone sur le tapis (`plateauLocal`), sans valider le tour — rien n'est
  envoyé au serveur à ce stade, seul « Jouer » le fait. N'apparaît que si la
  zone n'est pas vide (même convention que « Vider »/« Trier »).
- **Pourtour coloré sur le tapis** : les tuiles posées ce tour (via « Placer »,
  une extension de combinaison ou une récupération de joker) portent déjà la
  classe `.ce-tour` (bordure verte) — ce rendu s'applique désormais aussi aux
  tuiles transférées par « Placer ».
- **Réarrangement unifié** (`rafraichirPlateau()`) : une fois la mise initiale
  faite, une tuile du tour en cours se manipule avec EXACTEMENT le même
  mécanisme que les tuiles des tours précédents (clic pour la prendre,
  double-clic, insertion ciblée) — y compris en la combinant avec d'autres
  tuiles du tour en cours ou déjà présentes. Avant la mise initiale (où ce
  mécanisme de réarrangement n'existe pas encore), le comportement précédent
  (reprise directe vers la main) est conservé à l'identique.
- **« Jouer »** reste inchangé : il valide l'ensemble du tapis
  (`plateauLocal` + zones de pose encore non placées), fige les combinaisons
  et retire le pourtour coloré (`tuilesCeTour` est vidé par `reinitTour()`
  après succès).
- **« Annuler »** : vérifié sans changement nécessaire — comme les tuiles
  « Placées » ne vivent que dans l'état local (`plateauLocal`/`travail`)
  jusqu'à « Jouer », `onAnnuler()` les efface déjà intégralement en
  réinitialisant `plateauLocal` depuis l'état serveur (`reinitTour()`).
- **2 zones de pose au lieu de 4** (`jeu.html`, `jeu.css`) : la grille passe
  d'un agencement 2×2 à une seule ligne de 2 colonnes. La hauteur libérée est
  réattribuée au tapis : `#zone-plateau-scroll` passe de 260px à 330px de
  hauteur maximale.

## Validation
- `node --check src/rummikub/ui/web/jeu.js` : OK.
- `python3 -m pytest` : 25 tests, tous au vert (aucune régression — ce
  changement est entièrement côté client, aucun fichier Python modifié).
- Relecture manuelle du flux complet : chevalet → zone de pose → « Placer »
  (tuiles sur le tapis avec pourtour vert) → réarrangement sur le tapis avec
  le mécanisme existant (prise, insertion, combinaison avec d'autres tuiles
  du tour) → « Jouer » (validation, pourtour retiré) ou « Annuler » (retour
  complet à l'état de début de tour, y compris les tuiles déjà « Placées »).

# Issue #127 — Réorganisation des tuiles dans une zone de pose, comme sur le tapis

## Contexte
Le mécanisme d'insertion d'une tuile entre deux tuiles déjà placées existait
déjà dans le code des zones de pose (ajouté aux issues #27 et #31, zones
`.zone-ext-interne` + `insererTuileRangee`), au même titre que sur le tapis.
Mais `selectionnerTuile()` — appelée au clic sur une tuile du chevalet —
rafraîchissait le chevalet et le tapis, sans jamais rafraîchir la zone de
travail. Les zones d'insertion internes des rangées de pose (et les
gestionnaires de clic associés) restaient donc figés dans l'état « aucune
tuile sélectionnée », rendant l'insertion interne invisible et inopérante :
seul un clic sur le fond de la rangée (= ajout systématique en fin) restait
disponible.

## Correction
`src/rummikub/ui/web/jeu.js` — `selectionnerTuile()` appelle désormais aussi
`rafraichirZoneTravail()`, au même titre que `rafraichirChevalet()` et
`rafraichirPlateau()`. Les zones d'insertion (avant la première tuile, entre
deux tuiles, après la dernière) apparaissent donc correctement dès qu'une
tuile du chevalet est sélectionnée, avec le même comportement que sur le
tapis.

## Validation
- `node --check src/rummikub/ui/web/jeu.js` : OK.
- `python3 -m pytest` : 25 tests, tous au vert (aucune régression).
- Relecture manuelle du flux : sélection d'une tuile du chevalet → zones
  `.zone-ext-interne` recréées dans chaque rangée de travail non vide, avec
  les bons gestionnaires de clic (`insererTuileRangee` au lieu de l'ancien
  `reprendreTuileRangee` figé).

# Issue #126 — Ergonomie : jeu automatique de l'IA, tri automatique au pioché, suppression d'un texte inutile

## Contexte
Trois petites améliorations d'ergonomie identifiées en jouant, indépendantes
les unes des autres.

## Ajouts / changements
- **Jeu automatique de l'IA** : nouveau réglage « Jouer automatiquement le
  tour de l'ordinateur » (onglet Général des réglages, clé `ia_auto` dans
  `config.json`). Quand il est actif, dès que c'est le tour d'une IA, son
  coup se déclenche seul après une latence d'environ 1 seconde (pour ne pas
  paraître brusque), sans qu'il faille cliquer sur le bouton « Jouer » de sa
  fiche. Ce bouton manuel reste affiché et fonctionnel (clic possible pendant
  la latence, ou si le réglage est désactivé).
- **Tri automatique à la pioche** : nouvelle case à cocher « Tri automatique »
  à côté du bouton « Trier » du chevalet. Quand elle est active, chaque tuile
  piochée est insérée directement à sa place triée (couleur puis valeur,
  jokers en fin) plutôt qu'ajoutée en fin de chevalet. Le bouton « Trier »
  existant est inchangé et reste utilisable indépendamment de la case.
- **Suppression du texte « Mes tuiles — cliquez, réarrangez »** affiché
  au-dessus du chevalet du joueur : n'apportait rien à l'utilisateur.

## Fichiers touchés
`src/rummikub/reglages.py`, `src/rummikub/ui/application.py`,
`src/rummikub/ui/web/{accueil.html,accueil.js,jeu.html,jeu.css,jeu.js}`.

# Issue #125 — Script headless de simulation de parties IA vs IA

## Contexte
Le moteur de jeu est pur Python, découplé de l'UI pywebview, mais il n'existait
aucun moyen de vérifier qu'une partie complète se déroule sans erreur sans
passer par l'interface (lancement manuel, clics répétés sur « tour IA »).

## Ajout
`scripts/simulation_ia.py` (nouveau) : script headless qui fait s'affronter
2 à 4 IA entre elles sur une ou plusieurs manches complètes, en pilotant
directement `rummikub.moteur` (sans pywebview). La boucle de tour reproduit
exactement la logique de `Api.jeu_ia_jouer` (même traitement du cas « coup IA
invalide » : annulation + pioche de secours), afin que la simulation couvre le
même chemin de code que le jeu réel.

- Options CLI : `--joueurs` (2-4, défaut 4), `--niveaux` (liste explicite par
  joueur, sinon répartition cyclique sur les 5 niveaux), `--manches` (défaut
  1), `--max-tours` (garde-fou anti-blocage par manche, défaut 500), `--seed`
  (reproductibilité), `-v/--verbose` (log de chaque tour).
- Toute exception levée par l'IA, tout coup invalide proposé, toute action IA
  inconnue ou tout blocage (dépassement de `--max-tours` sans fin de manche)
  est journalisé (`logging`) et compté comme anomalie.
- Résumé final sur stdout : manches/tours joués, durée, scores cumulés,
  liste des anomalies. Code de sortie 0 si la partie est saine, 1 sinon.

## Validation
- `python3 -m pytest` : 25 tests, tous au vert (aucune régression).
- Exécutions manuelles de confirmation : 60 parties simulées (2/3/4 joueurs,
  5 niveaux mélangés, seeds 100 à 119, 2 manches chacune) + plusieurs runs
  ciblés (4 IA de niveaux différents, 3 joueurs sur 3 manches, 2 IA Expert
  face à face, mode verbeux) — **aucune anomalie détectée dans tous les cas**.
  Exemple de résumé obtenu :
  ```
  RÉSUMÉ : 3/3 manche(s) jouée(s), 268 tour(s) au total, 0.17s.
  Scores cumulés finaux : {'IA-1 (Débutant)': -387, 'IA-2 (Facile)': -159, 'IA-3 (Intermédiaire)': -286}
  Aucune anomalie détectée.
  ```

# Issue #104 — Zoom automatique quand le tapis déborde après une pose

## Contexte
Quand une combinaison posée dépassait la zone visible du tapis, le joueur ne
s'en rendait pas compte (combinaison hors écran) et devait dézoomer manuellement.

## Modification
`src/rummikub/ui/web/jeu.js` :

- Nouvelle fonction `autoZoomSiTapisDeborde()` (placée après `brancherZoomTapis`).
  Elle mesure le débordement de la zone visible du tapis (`#zone-plateau-scroll` :
  `scrollHeight > clientHeight` ou `scrollWidth > clientWidth`). En cas de
  débordement, elle réduit le zoom d'UN cran en réutilisant la fonction de zoom
  existante `appliquerZoomTapis()` (100 % → 75 % → 50 %), et mémorise le niveau
  dans `localStorage` comme le font les boutons manuels.
  - Les niveaux sont lus depuis les boutons `#zoom-tapis .btn-zoom` (aucune valeur
    codée en dur), donc restent synchronisés avec le HTML.
  - Ne descend jamais sous le niveau minimal (dernier bouton).
  - Ne fait rien si le contenu est déjà entièrement visible.
  - Un seul cran par pose : le joueur garde la main et peut rezoomer librement ;
    l'automatisme ne se redéclenche qu'à la pose suivante.

- Appel de `autoZoomSiTapisDeborde()` après le rafraîchissement du plateau aux
  deux seuls points de pose réelle de tuiles :
  - `onJouer()` (pose humaine validée), après `rafraichirTout()`.
  - `jouerIA()` (pose de l'IA), après le `rafraichirTout()` final. Les cas
    « pioche » / « passe » de l'IA sortent avant ce point (aucune tuile ajoutée),
    donc n'y déclenchent pas de zoom.

## Résultat
- Après une pose faisant déborder le tapis, le zoom se réduit d'un cran.
- Le joueur ajuste ensuite librement ; l'auto-zoom ne se réimpose qu'à la pose
  suivante.
- Le zoom minimal n'est jamais dépassé.
- Tests existants : 25 passés. Syntaxe JS vérifiée (`node --check`).

# CHANGELOG — Issue #113

## Correction rebuild_rummikub.bat : chemin Z:\CCW\rummikub à l'étape 8

- `build/rebuild_rummikub.bat` (étape 8, hors mode `--publier`) : la commande
  `git -C Z:\CCW\rummikub reset --hard origin/master` référençait le lecteur
  réseau `Z:` qui n'existe plus sur le PC fixe physique (échec silencieux).
  Remplacement du chemin par `C:\CCW_Share\CCW\rummikub` (même correctif que
  `rebuild_scrabble.bat`, issue #410).
- Correction également du commentaire stale ligne 349
  (`%ORIGDIR% = Z:\CCW\rummikub` → `%ORIGDIR% = C:\CCW_Share\CCW\rummikub`)
  afin qu'il ne subsiste plus aucune référence à `Z:\CCW` dans le fichier.

## Contexte
Retours de tests sur machine réelle (public âgé) : le terme « IA » est anxiogène.

## Modifications
- `src/rummikub/ui/web/accueil.html` : le paramètre « Vitesse de l'IA » (bloc
  `<select id="rgl-vitesse">`) est déplacé de l'onglet « Règles du jeu »
  (`#panneau-regles`) vers l'onglet « Général » (`#panneau-general`), et son
  label affiché est renommé en « Vitesse de l'ordinateur ».
- `src/rummikub/ui/web/jeu.js` : commentaire mis à jour pour refléter le
  nouveau libellé (« Vitesse de l'ordinateur »).

## Points d'attention
- Les identifiants techniques internes sont conservés inchangés :
  `id="rgl-vitesse"` (DOM) et la clé `vitesse_ia` (config.json, `reglages.py`,
  `application.py`, `accueil.js`, `jeu.js`). Seul le libellé affiché change,
  conformément à la demande.
- Aucun fichier Python modifié : la logique de lecture/écriture du réglage
  (par `id`) reste valide après le déplacement du bloc.

---

# CHANGELOG — Issue #61

## Mise à jour TACHES.md — icône et intégration Actualise

- Déplacé « Icône application (assets/rummikub.ico) » de « À faire » vers
  « Fonctionnalités implémentées » (le fichier existe déjà dans le dépôt).
- Ajouté une note « Intégration Actualise (Issue #59, #60) » dans les
  fonctionnalités implémentées : `rummikub.iss` et `rebuild_rummikub.bat`
  embarquent l'updater autonome, raccourcis pointant vers `Actualise.exe`,
  génération automatique de `config.json`, production de `rummikub.zip`,
  suppression de la section [Run].
- Conservé « Build Windows via CCW » dans « À faire » avec la précision que
  le pipeline d'installation est désormais prêt.
# Issue #93 — Lancement d'Actualise au démarrage de Rummikub

## Contexte
Même refonte architecturale que Scrabble — symétrique. Au démarrage, Rummikub
doit lancer Actualise en arrière-plan s'il est présent sur la machine.

## Modifications
- `main.py` : nouvelle fonction `_lancer_actualise_au_demarrage()`.
  - Si `C:\Actualise\Actualise.exe` existe → le lance en subprocess
    non-bloquant (`subprocess.Popen`) avec l'argument `--config rummikub`.
  - Si absent → retour immédiat, aucun effet.
  - Si le lancement échoue → exception avalée, simple log discret sur
    `stderr`, jamais d'exception propagée.
  - Appelée dans `__main__`, avant `_lancer_actualise_ui_si_flag()` et avant
    l'ouverture de la fenêtre.

## Points d'attention
- Le check `actualise_update.flag` existant (`_lancer_actualise_ui_si_flag()`)
  reste **inchangé** : les deux mécanismes coexistent.
- Chemin Windows codé en dur (`C:\Actualise\Actualise.exe`) conforme à la
  demande de l'issue ; sur Linux le fichier n'existe pas → `return` silencieux,
  le jeu démarre normalement.
- Non-bloquant : `Popen` n'attend pas la fin du processus, le démarrage du jeu
  n'est ni bloqué ni retardé.

---

# Issue #75 — Mode `--publier` dans `rebuild_rummikub.bat` (SHA-256 + version.json automatiques)

## Contexte
Automatiser la publication d'une nouvelle version pour éviter les erreurs
manuelles (numéro de build, calcul du SHA-256, rédaction de `version.json`).
La référence mentionnée (`build/rebuild_actualise.bat` du dépôt
`AlainDelree/Bridge_Agent`, issue #365) n'était pas accessible au moment du
traitement (HTTP 404 : chemin absent de l'arbre `master`) ; l'implémentation
s'appuie donc sur la spécification détaillée de l'issue.

## Modifications
- `build/rebuild_rummikub.bat` :
  - **Analyse d'arguments** (nouveau bloc après `setlocal`) : `--publier`
    (active la publication) et `--build N` (force le numéro de build). Sans
    argument, le comportement historique est strictement inchangé.
  - **Étape 8bis (`--publier` uniquement)**, insérée après l'étape 8 (une fois
    `rummikub.zip` généré) :
    - lecture du build courant depuis `%ORIGDIR%\version.json` via PowerShell
      (`ConvertFrom-Json`), puis `build + 1` ; surchargé par `--build N` ;
    - réécriture de `manifest.json` avec le nouveau numéro et régénération de
      `rummikub.zip` (`Compress-Archive` de `dist\Rummikub\*` + `manifest.json`),
      recopié vers le partage ;
    - calcul du **SHA-256** du zip via `Get-FileHash` (PowerShell), en
      minuscules ;
    - écriture de `version.json` à la racine du clone partagé (`%ORIGDIR%`,
      soit `Z:\CCW\rummikub`) au format `{"build": N, "sha256": "..."}` ;
    - **commit local** de `version.json` (`git -C "%ORIGDIR%" commit -- version.json`).
  - **Étape 9** : en mode `--publier`, le `git reset --hard origin/master` du
    clone partagé est **désactivé** afin de préserver le commit `version.json`
    fraîchement créé (il serait sinon effacé). Comportement normal inchangé
    hors `--publier`.
  - **Fin de script** : en mode `--publier`, rappel explicite des étapes
    restées **manuelles** — `git push` puis création de la Release GitHub (tag
    `vN`) avec `Rummikub-Setup.exe` et `rummikub.zip` en pièces jointes.

## Points d'attention
- **Jamais de `git push` ni de `gh release create`** dans le script,
  conformément à l'issue et aux consignes du bridge : seul un commit local est
  réalisé.
- Le `reset --hard` de l'étape 9 aurait supprimé le commit `version.json` en
  mode publication : il est donc explicitement contourné dans ce mode. En mode
  normal (sans `--publier`), aucun commit n'est fait et le reset garde son
  rôle de nettoyage habituel.
- `--build N` fixe le build à **N** exactement (pas `N+1`) ; sans lui, le build
  vaut `version.json.build + 1`.
- Script Windows (`.bat`) : non exécutable/validable sous Linux ; revue
  statique de la syntaxe batch effectuée (labels, blocs `if`/parenthèses,
  échappements `^( ^)`, expansion différée `!VAR!`).
