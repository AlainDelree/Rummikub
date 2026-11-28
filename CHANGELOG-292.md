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
