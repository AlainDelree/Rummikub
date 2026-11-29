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
