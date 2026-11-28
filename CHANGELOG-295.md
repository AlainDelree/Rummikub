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
