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
