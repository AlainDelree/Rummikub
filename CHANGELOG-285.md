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
