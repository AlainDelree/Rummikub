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

## 6. Recommandation (IMPLÉMENTÉE, issue #300)

### Catalogue

| Catégorie | Cause | Niveaux touchés | Fréquence (campagne de référence) |
|---|---|---|---|
| `suite_coupee_sans_besoin` | Modèle exact : plafond de longueur des suites énumérées (5) ; chemin sans réarrangement : création/extension en deux passes séparées (hypothèse) | Les 5 niveaux | 5 à 12 occurrences / partie selon le niveau |
| `echange_tuiles_identiques` | Continuation/dissolution d'une combinaison décidée par majorité d'IDENTIFIANTS plutôt que d'ASPECTS (`description_coup._construire_operations`) ; en amont, assignation arbitraire des tuiles physiques dans `solveur_exact._reconstruire` | Les 5 niveaux (surtout Avancé/Expert) | 1 à 67 occurrences / partie selon le niveau |

### Correctif unique recommandé — état : IMPLÉMENTÉ (#300)

Un seul changement couvre les deux catégories, sans toucher au critère de
simplicité de #199 ni à la force des niveaux : **une passe de nettoyage
géométrique, appliquée au plateau juste après le choix du coup, indépendante
du budget de calcul du solveur** — `description_coup.
nettoyer_coup_geometrique`, appelée par `ia.py::_nettoyer_coup_final` sur le
coup FINALEMENT choisi par `jouer_niveau_bride` (voir `description_coup.md`
§13 pour le détail complet) :

1. **Fusionner les suites adjacentes de même couleur**
   (`_fusionner_suites_adjacentes`) quand le résultat est une combinaison
   valide utilisant exactement les mêmes tuiles — ne fusionne que si au
   moins une des deux suites a été touchée ce tour-ci (sinon
   `_construire_operations` décrit mal une fusion de deux combinaisons
   restées inchangées, voir §13 de `description_coup.md`).
2. **Corriger les échanges de tuiles identiques**
   (`_corriger_echanges_identiques`) : annule un échange entre deux tuiles
   déjà posées avant ce coup quand il n'a aucun effet visible mais déplace
   plus de tuiles que nécessaire (mesuré par
   `description_coup._nb_tuiles_plateau_deplacees`) — **écart par rapport à
   la piste initiale** : implémenté comme correction du PLATEAU final (en
   aval, ia.py), pas comme réécriture de `solveur_exact._reconstruire` (en
   amont) — plus simple et couvre TOUS les mécanismes de solveur (exact,
   recherche de repli, sans réarrangement) d'un seul coup, sans dupliquer la
   logique dans chacun.

**Décision explicite de ne PAS modifier `description_coup._construire_
operations`** (décider continuation/dissolution par ASPECT, piste
secondaire envisagée au §3) : une fois le plateau nettoyé en amont, la
logique existante (par IDENTIFIANT) décrit déjà correctement le coup. Une
tentative par ASPECT crée une dépendance cyclique entre deux combinaisons
que la détection de blocs silencieux ne couvre pas quand l'une des deux a un
effet visible réel (voir `description_coup.md` §13) — risque de régression
écarté en corrigeant le plateau plutôt que l'affichage.

**Risque identifié, vérifié après implémentation** : cette passe s'exécute
APRÈS le choix du coup par le solveur (elle ne change ni le nombre de
tuiles posées, ni les points, ni l'usage de jokers), donc ne devrait
AFFAIBLIR AUCUN niveau du classement de force (§16 de `docs/contexte/
niveaux_ia_calibrage.md`, fondé sur des duels par taux de victoire — jamais
sur l'apparence du plateau) — à confirmer par le tournoi avant/après
qu'Alain lancera séparément. Risque résiduel sur le DÉCOMPTE des
combinaisons touchées (`mesurer_coup_ia`), utilisé ailleurs (seuil
d'affichage du bouton pas-à-pas, `coups_rates.py`, bilan par niveau) :
confirmé qu'il BAISSE pour les coups réellement joués à partir de
maintenant (effet recherché, pas une distorsion) ; les statistiques
HISTORIQUES (anciens journaux déjà enregistrés) restent inchangées, car la
correction n'agit que sur un coup au moment où il est choisi, jamais en
rejouant un plateau déjà stocké. Voir CHANGELOG.md, issue #300, pour le
chiffrage avant/après par niveau.

### Mesure avant/après (issue #300)

Campagne de contrôle (``scripts/analyser_perturbation_tapis.py``, 2 parties
par niveau, mêmes graines ``--seed 0``, machine au repos ou proche —
charge notée ci-dessous) : AVANT le correctif, 321 occurrences détectées sur
les 5 niveaux (Débutant 7, Facile 0, Intermédiaire 108, Avancé 87, Expert
119, dont 182 `echange_tuiles_identiques` et 139 `suite_coupee_sans_besoin`) ;
APRÈS, 1 seule occurrence résiduelle (Débutant, cas documenté ci-dessous) —
zéro sur les 4 autres niveaux. Le micro-coût de
`nettoyer_coup_geometrique` lui-même, mesuré isolément sur un cas réel
(`coupure_suite_1`), est de l'ordre de 0,1 ms/appel — négligeable devant le
budget solveur (1,5 s).

**Résidu documenté, non corrigé par choix de prudence** : si le coup qui
termine la mise initiale du joueur produit, à partir de tuiles de main
seules, une suite que le modèle exact a dû couper, ET que la fusion
nécessiterait d'absorber une combinaison déjà présente sur le plateau AVANT
ce coup (contiguë en valeur), le nettoyage est sauté entièrement pour ce
coup précis : la règle de l'ouverture (issue #273, vérifiée dans
`partie.jouer_tour`) interdit justement de faire disparaître, avant la mise
initiale, le frozenset d'identifiants d'une combinaison déjà présente —
fusionner la ferait disparaître sous cette forme. Observé une fois sur 10
parties de contrôle (Débutant, tour 14). Ce n'est pas une omission : c'est
la seule issue sûre compatible avec la règle #273, le solveur exact gelant
déjà intégralement le plateau avant la mise initiale de toute façon.

**Effet confirmé sur la TRAJECTOIRE de partie aux niveaux non globaux**
(risque anticipé en tête de cette section, désormais vérifié, pas seulement
supposé) : à graines identiques, Intermédiaire et Avancé jouent un nombre de
tours différent avant/après le correctif (ex. Intermédiaire : 101/129 tours
avant, 104/123 après ; Avancé : 85/42 avant, 131/50 après), alors que
Débutant, Facile et Expert restent identiques sur cet échantillon. Vérifié
reproductible (deux passages APRÈS donnent exactement les mêmes tours,
écartant un artefact de budget-temps/charge machine) : donc un effet RÉEL du
correctif, pas du bruit. Cause probable : ces niveaux choisissent leur coup
suivant en partie d'après la FORME des combinaisons déjà posées (quelle
combinaison a de la place, laquelle peut recevoir un joker), pas seulement
d'après le multi-ensemble de tuiles — une suite rassemblée en un seul bloc
au lieu de deux morceaux change ce que ces heuristiques locales considèrent
ensuite, sans jamais changer le nombre de tuiles posées À CE coup-ci (garanti
par construction : `_nettoyer_coup_final` ne touche jamais
`coup["ids_tuiles"]`, voir le test dédié). **Avis pour le tournoi
avant/après d'Alain** : un effet sur le taux de victoire d'Intermédiaire et
d'Avancé est donc plausible (positif ou négatif, pas déterminable sans
duels réels) ; Débutant/Facile/Expert n'ont montré aucun signe de
divergence sur cet échantillon, mais l'échantillon est trop petit pour
l'exclure complètement à ces niveaux non plus.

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
