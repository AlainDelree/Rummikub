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
