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
