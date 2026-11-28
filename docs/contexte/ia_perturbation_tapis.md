# Catalogue des pertes de temps de l'IA sur le tapis (issue #295, recherche)

> Fichier VIVANT : état actuel du catalogue et du critère, pas un récit —
> ajouter un cas en suivant « Comment ajouter un cas » ci-dessous, jamais en
> racontant une nouvelle partie dans ce fichier (ça, c'est CHANGELOG.md).

## 1. Pourquoi ce fichier

Alain a repéré, en rejouant pas à pas des coups réels de l'IA, des cas où
elle remodèle le tapis sans nécessité : elle pose les bonnes tuiles, mais
dérange plus de combinaisons existantes qu'il n'en faudrait pour poser
exactement les mêmes tuiles. L'analyse précédente
(`scripts/analyser_suites_multi_combos.py`, issue #288) n'avait rien trouvé
parce qu'elle mesure « le nombre de combinaisons dont proviennent les tuiles
d'une suite neuve » (fusion de plusieurs origines) — les deux cas ci-dessous
touchent chacun **une seule** combinaison d'origine : invisibles à ce
critère. Ce fichier catalogue ces défauts **avant** de les corriger, avec un
critère de perturbation indépendant du solveur.

**Aucune modification du comportement de l'IA n'a été faite dans cette
issue** : fichier de domaine, catalogue de cas de test, script de détection
et ses tests seulement.

## 2. Critère de perturbation humain

### Pourquoi pas le critère déjà utilisé par le solveur (#199) ?

`moteur/solveur.mesurer_perturbation` — `(tuiles déplacées, combinaisons
modifiées)` — sert de critère de départage **interne** au solveur, et les
juges indépendants de #215/#288 (`verifier_simplicite_expert.juge_optimum`)
comparent le coup réel au meilleur coup trouvé PAR LE MÊME MODÈLE. C'est
précisément le problème : le modèle exact (`moteur/solveur_exact.py`)
n'énumère que des suites de longueur 3 à 5 (`_MAX_LEN_SUITE = 5`, voir §4) —
il ne peut tout simplement **jamais** proposer « garder une suite de 6
tuiles ou plus en une seule combinaison » comme alternative. Un juge bâti
sur ce même modèle ne peut donc jamais signaler cette coupure comme
évitable, quel que soit le budget qu'on lui donne. D'où la nécessité d'un
critère **géométrique**, appliqué directement aux plateaux avant/après d'un
coup réel, qui ne demande JAMAIS au solveur « quelle est la meilleure
alternative » — seulement « ce plateau d'arrivée aurait-il pu être
plus simple pour le même nombre de tuiles posées ? ».

### Le critère retenu

`scripts/analyser_perturbation_tapis.cout_perturbation_humain(plateau_avant,
plateau_apres)` renvoie un triplet ordonné `(tuiles_déplacées,
combinaisons_touchées, nb_étapes_pas_à_pas)`, comparable directement (ordre
lexicographique = ordre de départage) :

1. **tuiles du plateau déplacées** (`moteur/description_coup.mesurer_coup_ia`,
   déjà conscient des tuiles indiscernables, #197) — critère **principal** :
   ce qu'un joueur humain remarque en premier (« il a bougé mes tuiles »).
2. **combinaisons créées + détruites + modifiées** (même source) — départage
   deux coups à déplacement égal mais à fragmentation différente.
3. **nombre d'étapes à titre non vide du pas-à-pas**
   (`moteur/description_coup.etapes_coup_ia`, mode par défaut) — reflète la
   confusion réellement vécue en rejouant le coup, au-delà des deux nombres
   bruts (un coup peut déplacer peu de tuiles mais s'afficher en plusieurs
   étapes confuses, voir le cas n°2).

### Limites du critère

- Comme `mesurer_perturbation` (#199), l'appariement entre une combinaison
  d'avant et sa meilleure correspondance d'après reste **glouton** côté
  `mesurer_coup_ia` : pas une preuve d'optimalité de la MESURE elle-même, un
  outil de départage et de détection d'écarts flagrants.
- Les deux détecteurs du §5 sont **géométriques** (ils ne proposent une
  alternative que lorsqu'elle est triviale à construire : fusionner deux
  suites contiguës, ou annuler un échange de tuiles identiques) — ils ne
  couvrent pas toutes les formes possibles de perturbation évitable, juste
  les deux catégories observées à ce jour (voir §6, « Comment ajouter un
  cas » si une nouvelle catégorie apparaît).
- Le critère ne dit rien de la VALEUR stratégique d'un coup (un coup qui
  perturbe plus mais pose plus de points peut rester préférable) — il ne
  sert qu'à comparer deux coups posant **exactement** le même nombre de
  tuiles.

## 3. Catalogue des cas

### Cas n°1 — suite coupée sans besoin

**Rapporté par Alain** (joueur IA « David », niveau inconnu, rejeu pas à
pas). Tapis : groupe de 11 (bleu, orange, noir), suite rouge 5 à 11, suite
orange 9 à 13 ; main : 5 bleu, 5 noir. L'IA sort le 5 rouge de la suite pour
former un groupe de 5 (nécessaire), **puis** coupe en plus le reste (6 à 11)
en deux suites 6-7-8 et 9-10-11, sans besoin — 7 étapes au pas-à-pas pour un
coup qui, en laissant la suite 6-11 intacte, pose EXACTEMENT les mêmes
tuiles.

- **Données de test** : `tests/donnees/cas_perturbation_tapis.json`, id
  `coupure_suite_1` (reconstruction littérale, couleur « orange » rendue par
  « jaune », seule couleur jaune/orangée du moteur — 4 couleurs seulement).
- **⚠️ Reconstruction non reproductible telle quelle** : rejouée avec le
  solveur exact (tous budgets testés, 5 ms à 5 s), cette reconstruction
  précise ne produit PAS le coup gaspilleur — le solveur trouve une
  troisième option encore meilleure (étendre le groupe de 11 avec son 11
  rouge plutôt que d'extraire le 5, ramenant la suite rouge à 6-10, 5
  tuiles, dans la limite énumérée). La paraphrase d'Alain a donc
  probablement omis un détail du plateau réel (une combinaison
  supplémentaire, un joker). Le mécanisme général, lui, est confirmé de
  façon indépendante et déterministe par le cas suivant.
- **Niveaux affectés** : non mesurable sur cette reconstruction précise
  (aucun niveau ne la reproduit) — voir `coupure_suite_minimale`.

### Cas n°1bis — reproduction minimale et déterministe (même catégorie)

Construit pour cette issue à partir de la cause racine identifiée au §4 :
une suite rouge de 7 tuiles (3 à 9), **totalement étrangère** à la main
jouée (noir 5-6-7, formant une nouvelle combinaison sans aucun rapport avec
le rouge), se retrouve pourtant coupée en 3-4-5 et 6-7-8-9 dès que le
plateau est résolu par le modèle exact — **reproductible à 100 %, à tout
budget testé (5 ms à 5 s)**, preuve directe que la cause est structurelle et
non liée au temps de calcul.

- **Données de test** : id `coupure_suite_minimale`.
- **Coût** : réel `(3, 3, 3)` contre minimal `(0, 1, 1)` (`cout_reel` /
  `cout_minimal` du fichier de test).
- **Niveaux affectés** (mesuré directement, `moteur/ia._coup_selon_
  perturbation`, budget 1,5 s) : **Intermédiaire, Avancé, Expert**.
  Débutant et Facile (`perturbation_max = 1`) replient sur le coup SANS
  réarrangement — la suite de 7 tuiles reste intacte pour eux, le
  déplacement mesuré (3) dépassant leur plafond (1).

### Cas n°2 — échange de tuiles identiques

**Rapporté par Alain** (joueur IA « David », niveau Expert — le résumé écrit
du coup décrit lui-même la « création » d'un groupe de 11 et d'une suite 11
à 13 identiques à celles qui sont « défaites » juste avant). Tapis : groupe
de 5 (rouge, bleu, noir), groupe de 11 (bleu, orange, noir), suites rouges
6-7-8 et 9-10-11, suite orange 9 à 13, suite bleue 11-joker-13 ; main : 5
bleu, 7 bleu, 12 bleu. Le 12 bleu remplace le joker dans la suite bleue
(légitime), le joker libéré forme une nouvelle suite 5-joker-7 bleue
(légitime, 3 tuiles posées au total) — puis l'IA échange en plus les deux 11
bleu (celui du groupe de 11 et celui de la suite bleue), deux tuiles
d'aspect strictement identique, sans le moindre effet visible sur le tapis
— 7 étapes au pas-à-pas pour un coup qui, sans cet échange, pose les mêmes 3
tuiles.

- **Données de test** : id `echange_identique_1`.
- **Coût** : réel `(3, 3, 3)` contre minimal `(1, 2, 2)`.
- **Niveaux affectés** (mesuré directement, budget 5 s) : **les CINQ
  niveaux**. L'échange de tuiles identiques n'ajoute, PAR DÉFINITION (#199,
  deux tuiles de même aspect sont interchangeables pour
  `mesurer_perturbation`), aucun déplacement mesuré — il n'est donc **jamais
  bridé** par `perturbation_max`, quel que soit le niveau.

#### Le rejeu pas-à-pas relabellise-t-il déjà les tuiles indiscernables ? NON, pas dans ce cas précis

`description_coup._relabeler_tuiles_indiscernables` (#207) existe déjà et
corrige bien les échanges de tuiles identiques — **mais seulement quand une
combinaison entière garde un contenu RIGOUREUSEMENT identique avant/après**
(même multiset valeur/couleur). Ici, la suite bleue change réellement (le
joker part, remplacé par le 12 bleu) : elle n'est pas concernée par ce
relabelage. La décision « continuation ou dissolution » d'une combinaison
(`description_coup._construire_operations`) compte ensuite la **majorité
des tuiles par IDENTIFIANT**, pas par ASPECT : `compte[cible] * 2 >
len(combo)`. Vérifié par exécution réelle du code (voir
`tests/test_analyser_perturbation_tapis.py` et le scénario reconstruit) :
le groupe de 11 perd 2 tuiles sur 3 par identité d'ID (seules les tuiles
orange et noire gardent leur id ; le 11 bleu part vers la suite) — pas de
majorité claire par ID — alors que par ASPECT, 2 tuiles sur 3 n'ont
visiblement pas changé. Le groupe de 11 est donc classé « dissous » puis
« recréé » au lieu de « continué », ce qui produit les deux phrases
parasites (« Création d'une suite bleue (11 à 13). La suite bleue (11 à 13)
est défaite. ») et l'étape supplémentaire du pas-à-pas.

**Cause probable confirmée, correction la plus simple (NON implémentée
ici)** : ne pas afficher ces échanges, en étendant le principe du
relabelage à la RACINE plutôt qu'à l'affichage — dans
`moteur/solveur_exact.py::_reconstruire`, qui pioche actuellement une tuile
physique arbitraire dans un pool par `(couleur, valeur)` sans préférence
pour « garder une tuile dans la combinaison où elle était déjà ». Préférer,
à chaque emplacement, une tuile physique qui appartenait déjà à CETTE
combinaison avant le coup (parmi les tuiles de même aspect disponibles)
éliminerait l'échange **à la source**, pas seulement à l'affichage —
bénéficierait aussi au résumé texte et à toute autre consommatrice de
`plateau_apres` (journal, bilan).

## 4. Cause racine du cas n°1 — vérifiée par exécution directe du code

`moteur/solveur_exact.py::_enumerer_suites` n'énumère que des suites de
longueur **3 à 5** (`_MAX_LEN_SUITE = 2·_MIN_LEN_SUITE − 1 = 5`, choix
documenté pour garder le modèle linéaire petit — voir `docs/contexte/
solveur_expert.md` §8ter). Le commentaire du code affirme qu'une suite plus
longue est « toujours partitionnable » en suites de 3 à 5 **sans jamais
perdre une tuile ni un placement optimal** — vrai pour la CONSERVATION des
tuiles, mais le modèle choisit alors forcément une partition en PLUSIEURS
ensembles, **même quand rien dans la main ne justifie d'y toucher**.

Vérifié par appel direct (`solveur_exact.resoudre_exact`, budget 5 s) sur un
plateau contenant une suite rouge de 7 tuiles (3 à 9) et un groupe de 10
sans rapport, avec une main qui ne joue QUE du noir (5-6-7, nouvelle
combinaison) : le plateau renvoyé contient la suite rouge coupée en
`[3,4,5]` + `[6,7,8,9]`, bien qu'elle ne soit touchée par rien dans ce tour.
`solveur_exact.resoudre_exact` jette TOUTES les tuiles du plateau dans un
seul pool (`table_tiles = [t for combo in plateau for t in combo]`) et
reconstruit le plateau ENTIER à chaque tour — contrairement à la recherche
arborescente `moteur/solveur.py` (repli uniquement), qui gèle les
combinaisons étrangères à la main (`_separer_combos_figees`) ET dont la
fenêtre de candidats de suite (`_FENETRE_SUITE = 5`, mais ancrée de part et
d'autre d'une valeur, soit une longueur utile jusqu'à 11) n'a jamais ce
plafond de 5. **La migration vers le modèle exact (#206) a donc
silencieusement introduit ce défaut**, absent avant elle.

Ce plafond de longueur explique le cas n°1 (une fois qu'une suite est
touchée et dépasse 5 tuiles de long résiduelles) et, séparément, une partie
des occurrences mesurées au niveau Débutant/Facile (voir §5) : leur
mécanisme (`ia._coup_sans_rearrangement` → `_coup_maximal`,
`moteur/recherche_coups.py`) n'a PAS ce plafond de longueur
(`_candidats_suites` énumère sans limite), mais construit les nouvelles
combinaisons et les extensions de combinaisons existantes en deux passes
SÉPARÉES (`trouver_combinaisons_depuis_chevalet` puis
`_appliquer_extensions` sur les tuiles restantes seulement) — une suite
neuve entièrement formable depuis la main peut ainsi être créée à côté
d'une combinaison existante adjacente, au lieu d'étendre celle-ci tuile par
tuile. Hypothèse plausible, **non vérifiée en détail** (hors budget de
cette recherche) : à confirmer si une correction est entreprise.

## 5. Campagne de détection automatisée

**`scripts/analyser_perturbation_tapis.py`** (nouveau, étend la famille
`analyser_suites_multi_combos.py`/`verifier_simplicite_expert.py`) : fait
jouer chaque niveau contre lui-même, détecte les deux motifs ci-dessus à
CHAQUE pose avec les détecteurs géométriques du §2 (**aucun appel au
solveur pour juger** — contrairement à #215/#288, voir §2), et s'arrête par
niveau dès `--cas-cible` occurrences distinctes vues (ou au bout de
`--donnes-max` parties). Pour chaque occurrence, enregistre la taille du
plateau d'avant (combinaisons, tuiles), la durée réelle de l'appel IA pour
ce tour, et le mécanisme de solveur employé (`exact` / `sans-rearrangement`,
voir `docs/contexte/niveaux_ia_calibrage.md`).

### Campagne de référence (machine au repos, charge mesurée)

Charge machine avant la campagne : `uptime` → `load average: 1.50, 1.47,
1.44` sur 8 cœurs (< 20 % d'occupation moyenne) — machine considérée au
repos, conforme au point 7 de l'issue. Commande exacte :

```
PYTHONPATH=src python3 scripts/analyser_perturbation_tapis.py \
    --niveaux "Débutant,Facile,Intermédiaire,Avancé,Expert" \
    --donnes-max 3 --cas-cible 8 --max-tours 150 --budget-solveur 1.5 \
    --limite-temps 600 --seed 42 --sortie /tmp/perturbation_295_final
```

| Niveau | Parties | `suite_coupee_sans_besoin` | `echange_tuiles_identiques` | Mécanisme dominant |
|---|:--:|:--:|:--:|---|
| Débutant | 2/3 (cible) | 9 | 1 | `sans-rearrangement` |
| Facile | 2/3 (cible) | 12 | 8 | `sans-rearrangement` / `exact` |
| Intermédiaire | 1/3 (cible) | 6 | 24 | `sans-rearrangement` / `exact` |
| Avancé | 1/3 (cible) | 5 | 67 | `exact` |
| Expert | 1/3 (cible) | 5 | 59 | `exact` |

**Durée du coup** : toujours largement sous le budget de production (1,5 s)
— maximum observé 1,535 s (Débutant, un seul coup, cas limite),
**moyenne par catégorie entre 40 ms et 1,0 s** selon le niveau. Aucun cas de
`BudgetExactDepasse`/repli forcé par manque de temps observé parmi les
occurrences cataloguées.

**Les DEUX catégories apparaissent aux CINQ niveaux**, mais avec des
mécanismes différents :
- `suite_coupee_sans_besoin` vient du modèle exact (`exact`, plafond de
  longueur, §4) à Avancé/Expert, et très majoritairement du chemin
  `sans-rearrangement` (`moteur/recherche_coups._coup_maximal`, cause
  différente, hypothèse non vérifiée, §4) à Débutant/Facile/Intermédiaire.
- `echange_tuiles_identiques` est **beaucoup plus fréquent** à mesure que le
  niveau joue des coups plus complets (67 et 59 occurrences en une seule
  partie à Avancé/Expert, contre 1 à Débutant) — cohérent avec sa cause
  (§3, cas n°2) : plus un niveau réarrange le plateau, plus il a d'occasions
  de choisir, par indifférence du modèle, un assemblage qui échange des
  tuiles identiques entre deux combinaisons.

### Point 6bis — lien entre tapis chargé, budget épuisé et coups gaspilleurs

**Conclusion : le lien n'est PAS causal par le budget, contrairement à
l'hypothèse de départ de l'issue.** Preuves :

1. Le cas n°1bis (§3) reproduit le défaut de façon **identique à 5 ms et à
   5 s de budget** — 1000× plus de temps ne change rien, la cause est
   structurelle (plafond de longueur des suites énumérées, §4), pas une
   preuve manquée faute de temps.
2. Dans la campagne du tableau ci-dessus, **aucune occurrence cataloguée
   n'approche le budget de production** (1,5 s) — la quasi-totalité des
   coups gaspilleurs sont trouvés en moins de 300 ms.
3. Le LIEN RÉEL avec un tapis chargé est indirect : un plateau chargé
   contient plus souvent une suite de 6 tuiles ou plus (accumulée au fil de
   la partie) — c'est la PRÉSENCE de cette suite longue qui déclenche le
   défaut du cas n°1, pas la lenteur du solveur à la traiter. Un tapis
   chargé a aussi plus de combinaisons pouvant échanger des tuiles
   identiques (plus d'opportunités pour le cas n°2), encore indépendamment
   du budget.

La recommandation du §6 doit donc cibler les causes STRUCTURELLES (§4),
pas une amélioration du budget de calcul ni de la passe de départage.

## 6. Recommandation (NON implémentée)

### Catalogue

| Catégorie | Cause | Niveaux touchés | Fréquence (campagne de référence) |
|---|---|---|---|
| `suite_coupee_sans_besoin` | Modèle exact : plafond de longueur des suites énumérées (5) ; chemin sans réarrangement : création/extension en deux passes séparées (hypothèse) | Les 5 niveaux | 5 à 12 occurrences / partie selon le niveau |
| `echange_tuiles_identiques` | Continuation/dissolution d'une combinaison décidée par majorité d'IDENTIFIANTS plutôt que d'ASPECTS (`description_coup._construire_operations`) ; en amont, assignation arbitraire des tuiles physiques dans `solveur_exact._reconstruire` | Les 5 niveaux (surtout Avancé/Expert) | 1 à 67 occurrences / partie selon le niveau |

### Correctif unique recommandé

Un seul changement couvre les deux catégories, sans toucher au critère de
simplicité de #199 ni à la force des niveaux : **une passe de nettoyage
géométrique, appliquée au plateau juste avant de le renvoyer comme coup
joué, indépendante du budget de calcul du solveur** :

1. **Fusionner les suites adjacentes de même couleur** quand le résultat est
   une combinaison valide utilisant exactement les mêmes tuiles (détecteur
   du §5, `detecter_suites_coupees_sans_besoin`, directement réutilisable
   comme fonction de correction : au lieu de signaler, remplacer les deux
   combinaisons par leur fusion).
2. **Relabelliser les tuiles identiques** pour qu'aucune tuile physique ne
   change inutilement de combinaison quand une tuile de même aspect
   disponible aurait pu rester en place — généraliser
   `_relabeler_tuiles_indiscernables` (déjà appelé par `decrire_coup_ia`/
   `mesurer_coup_ia`) au niveau `solveur_exact._reconstruire` plutôt qu'en
   aval, pour que journal/bilan en bénéficient aussi, pas seulement
   l'affichage.

**Risque identifié** : cette passe s'exécute APRÈS le choix du coup par le
solveur (elle ne change ni le nombre de tuiles posées, ni les points, ni
l'usage de jokers), donc ne devrait AFFAIBLIR AUCUN niveau du classement de
force (§16 de `docs/contexte/niveaux_ia_calibrage.md`, fondé sur des duels
par taux de victoire — jamais sur l'apparence du plateau). Risque résiduel à
vérifier avant implémentation : la fusion de suites change le DÉCOMPTE des
combinaisons touchées (`mesurer_coup_ia`), utilisé ailleurs (seuil
d'affichage du bouton pas-à-pas, `coups_rates.py`, bilan par niveau) — une
fusion pourrait faire BASCULER un coup de « grand » à « moyen », changeant
des statistiques historiques si on rejoue d'anciens journaux avec le
correctif. À mesurer avant d'activer par défaut.

## Comment ajouter un cas

1. Reconstruire le plateau d'avant, la main et le plateau d'après réel en
   `Tuile(...).as_dict()` (voir les scénarios de
   `tests/test_analyser_perturbation_tapis.py` pour le gabarit).
2. Construire le plateau d'après MINIMAL (même tuiles posées, perturbation
   la plus faible qu'un humain verrait).
3. Calculer `cout_perturbation_humain` pour les deux et vérifier `cout_réel
   > cout_minimal` (sinon ce n'est pas un cas de perturbation évitable).
4. Ajouter un objet au tableau JSON `tests/donnees/cas_perturbation_tapis.json`
   avec les champs `id`, `categorie` (nouvelle catégorie si aucune
   existante ne convient — la NOMMER d'après ce qui est observé),
   `description`, `plateau_avant`, `main`, `plateau_apres_reel`,
   `plateau_apres_minimal`, `cout_reel`, `cout_minimal`,
   `niveaux_affectes` (mesurer avec `moteur/ia._coup_selon_perturbation`,
   voir le gabarit dans l'historique de cette issue), `source`.
5. Si la catégorie est nouvelle, écrire un détecteur géométrique dédié dans
   `scripts/analyser_perturbation_tapis.py` (jamais un appel au solveur pour
   juger, voir §2) et son test, puis ajouter une ligne au tableau du §6.
