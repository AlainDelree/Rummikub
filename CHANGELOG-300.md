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
