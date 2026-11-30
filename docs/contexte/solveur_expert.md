# Solveur de réarrangement global du plateau — niveau Expert

## 8bis. Solveur de réarrangement global du plateau — niveau Expert (#186, #206)

> **Depuis #206, Expert joue avec un MODÈLE EXACT** (programmation linéaire
> en nombres entiers, `moteur/solveur_exact.py`, voir §8ter). La recherche
> arborescente décrite dans cette section (`moteur/solveur.py`) reste en
> place, inchangée, comme **repli** (import de `highspy`/`numpy`
> impossible, budget dépassé sans solution, ou erreur).

`moteur/solveur.py::resoudre_coup(etat, idx, budget_temps)` reconstruit
librement tout le plateau (toutes les tuiles déjà posées peuvent changer de
combinaison, aucune ne peut disparaître) pour y poser le plus grand nombre
possible de tuiles du chevalet, jokers compris.

- **Principe** : compteurs par emplacement `(couleur, valeur)` (0 à 2
  tuiles réelles possibles) et 2 jokers du jeu, chacun marqué
  « obligatoire » s'il vient du plateau (doit impérativement finir dans une
  combinaison valide) ou « optionnel » s'il vient du chevalet (peut rester
  en main). Une recherche récursive mémoïsée choisit, à chaque étape, une
  combinaison consommant un emplacement obligatoire restant (branche en
  échec si aucune n'existe — aucune tuile du plateau ne doit disparaître),
  puis, une fois tous traités, tente d'y ajouter le plus de tuiles
  optionnelles (chevalet) possible.
- **Départage** (plusieurs réarrangements posant le même nombre de
  tuiles) : d'abord le plus de points posés, puis, à égalité, celui qui
  utilise le moins de jokers du chevalet — un joker reste une ressource
  précieuse même quand il ne change pas le nombre de tuiles posées ce
  tour-ci.
- **Mise initiale pas faite** : la recherche ignore le plateau (règle du
  jeu : pas d'y toucher avant la mise initiale) et cherche la meilleure
  combinaison formable depuis la seule main, sous la contrainte des points
  posés ≥ `mise_initiale_min` (repli en 2 passes documenté dans
  `solveur.py`, limite connue : pas nécessairement l'optimum exact sous
  cette contrainte). **Le plateau existant est intégralement gelé et
  reconduit tel quel dans le résultat** (règle « le plateau ne perd jamais
  de tuile », §4 de `moteur_regles.md`) — tests
  `test_expert_conserve_le_plateau_quand_la_mise_initiale_n_est_pas_faite`
  et consorts (`tests/test_ia.py`).
- **Combinaisons gelées** (`_separer_combos_figees`) : une combinaison du
  plateau qui ne partage aucune couleur/valeur avec la main et ne contient
  aucun joker est reconduite telle quelle, hors recherche — borne
  nécessaire pour la combinatoire, principal facteur de ralentissement en
  milieu/fin de partie.
- **Dégradation progressive sous budget de temps** (`BudgetDepasse`,
  `_resoudre`) : au-delà d'une dizaine de combinaisons pertinentes, l'arbre
  dépasse largement ce qu'un budget d'1 à 2 secondes permet de parcourir en
  entier. Si le budget s'épuise EN COURS d'exploration, la meilleure
  branche déjà trouvée est conservée (valide, pas nécessairement optimale)
  plutôt que tout perdre. `BudgetDepasse` n'est levée, et
  `jouer_niveau_expert` ne se replie sur Avancé (`joker_tactiques.md` §8)
  pour ce tour, que si RIEN n'a été trouvé avant expiration du budget
  (`BUDGET_TEMPS_EXPERT`, 1.5s par défaut, `moteur/ia.py`) ou que le
  solveur conclut lui-même qu'aucun coup n'existe.
- **Ordre de recherche optimisé** (depuis #190/#194, détail technique :
  docstring de `moteur/solveur.py` ; mesures avant/après : CHANGELOG, issues
  #190 et #194) : chaque candidat porte une signature `(type,
  couleur/valeur, taille)` ; parmi les candidats ex-aequo sur
  `_score_rapide` (typiquement ceux qui n'utilisent aucune tuile de la
  main), celui qui reproduit une combinaison déjà posée est tenté EN
  PREMIER, pour limiter les retours en arrière sur les zones non
  concernées par la main. La recherche vise d'abord « au moins 1 tuile
  posable », puis si trouvé « au moins 2 », etc. (paliers croissants,
  `_meilleur_rearrangement`/`_Contexte.objectif`/`_seuil_atteint` ; un petit
  palier est bien moins coûteux à prouver que l'optimum exact, et le
  dernier palier PROUVÉ atteignable avant expiration du budget est
  renvoyé), en visitant les emplacements par VALEUR croissante plutôt que
  par couleur (`_ordre_slot`), pour atteindre plus vite un groupe utile à
  la main d'une autre couleur. Aucun de ces réglages ne change le résultat
  optimal trouvé à budget suffisant, seulement la vitesse pour l'atteindre.
- **Performance** : rapide en début de partie (plateau simple, < quelques
  ms) ; sur un plateau chargé, trouve un premier coup jouable en quelques
  dizaines de ms, puis continue de chercher mieux jusqu'à expiration du
  budget — le repli total sur Avancé par manque de temps est rare.
- **Préférer le coup le plus simple à nombre de tuiles posées égal**
  (depuis #199, `solveur.PREFERER_SIMPLICITE`, activé par défaut, exposé en
  paramètre de `resoudre_coup`/`jouer_niveau_expert`) : parmi les solutions
  posant le même nombre de tuiles, le solveur préfère celle qui perturbe le
  moins le plateau — sans ce critère, il pouvait défaire et recréer
  plusieurs combinaisons pour ne poser, au final, qu'une seule tuile.
  - **Mesure** `(tuiles_déplacées, combinaisons_modifiées)` : nulle si un
    candidat n'utilise aucune tuile du plateau, ou si les tuiles utilisées
    reproduisent EXACTEMENT une combinaison déjà posée ; non nulle sinon.
    Deux tuiles de même aspect sont interchangeables, comme pour le
    pas-à-pas (#197, `description_coup.py::_aspect`) — calculée sur les
    compteurs par emplacement (`_perturbation_candidat`), sans reconstruire
    le plateau. `mesurer_perturbation` (API publique) fait le même calcul
    sur un plateau concret, pour les tests et `comparer_niveaux_ia.py`.
  - **Ordre de départage** : tuiles posées, puis perturbation minimale,
    puis points posés, puis économie de jokers (`ctx.cle`) ; le tri des
    candidats (`_resoudre`) fait REMPLACER (pas compléter) le critère de
    signature d'origine (#190), pour ne jamais faire gagner par coïncidence
    de forme un candidat qui FRAGMENTE une combinaison sur celui qui
    l'ÉTEND proprement.
  - **Limite documentée** : une combinaison fragmentée entre plusieurs
    candidats peut compter deux combinaisons modifiées là où un œil humain
    n'en verrait qu'une scindée en deux — sans fausser la distinction
    nulle/non-nulle, l'essentiel du critère. Résultat mesuré (CHANGELOG,
    issue #199) : baisse de la perturbation moyenne, sans dégradation du
    taux de victoire ni du temps par tour — critère activé par défaut.
- **Tests** : `tests/test_ia.py` — le solveur retrouve au moins aussi bien
  chaque scénario déjà couvert par Avancé, plus le démantèlement complet,
  un scénario de mise initiale, un scénario sans aucun coup possible, et le
  repli sur budget de temps dépassé ; cas de référence dédiés pour les
  stratégies ci-dessus (`tests/donnees/cas_expert_*.json`).

### 8ter. Modèle EXACT d'Expert — programmation linéaire en nombres entiers (issue #206, suite de #204)

Depuis #206, Expert joue avec un **modèle exact** (`moteur/solveur_exact.py`)
qui trouve TOUJOURS le coup posant le plus grand nombre de tuiles, y compris
les victoires immédiates et les recombinaisons multi-zones que la recherche
arborescente de §8bis peut rater. La recherche de §8bis reste le **repli**
(voir plus bas), inchangée.

- **Méthode** : programmation linéaire en nombres entiers (den Hertog &
  Hulshof, *The Computer Journal*, 2006), résolue par **HiGHS** via `highspy`
  (MIT) + `numpy` (BSD) — **sans** `cvxpy` ni `scipy` (≈3× plus légère :
  ~+55 Mo et ~+65 ms au démarrage). Énumère une fois pour toutes les
  ensembles valides possibles — **suites de longueur 3 à 5 uniquement**,
  groupes de 3-4, jokers en remplacement (~1170 ensembles) ; les suites
  plus longues sont recomposées à partir des courtes. Une variable entière
  `x_s ∈ {0,1,2}` par ensemble ; pour chaque type de tuile `i`, contrainte
  de conservation `t_i ≤ Σ a_{s,i} x_s ≤ t_i + r_i`. **Limite connue** (voir
  `ia_perturbation_tapis.md` §4) : la borne 3-5 préserve toujours le nombre
  optimal de tuiles posées, mais peut forcer la partition d'une suite
  longue du plateau en plusieurs ensembles même quand rien dans la main ne
  la concerne.
- **Critères de départage** (lexicographiques, par passes successives figeant
  l'optimum entier de la précédente ; le nombre de tuiles posées reste
  TOUJOURS le premier critère) : (1) tuiles posées, (2) perturbation minimale
  du plateau (#199 : tuiles déplacées puis combinaisons modifiées, via des
  variables d'affectation `cover`), (3) points posés, (4) économie de jokers
  de la main.
- **Mise initiale pas faite** : le plateau est GELÉ (reconduit à
  l'identique), les ensembles ne sont formés que depuis la main, avec la
  contrainte `Σ points_s x_s ≥ mise_initiale_min` (un test le vérifie).
- **Reproductibilité & budget** : HiGHS en `threads=1`, `random_seed=0`,
  sortie muette, limite de temps ferme = budget de production d'Expert
  (`BUDGET_TEMPS_EXPERT`, 1,5 s). Toute combinaison renvoyée est remise dans
  l'ordre puis **revalidée par `valider_combinaison`**, conservation des
  tuiles du plateau contrôlée — un résultat qui échouerait n'est jamais joué.
- **Repli, sans jamais bloquer le jeu ni lever** : en cas d'absence de
  `highspy`/`numpy` (`SolveurExactIndisponible`), de budget dépassé sans
  solution (`BudgetExactDepasse`) ou d'erreur, `jouer_niveau_expert` se
  replie sur la recherche de §8bis (`solveur.py`, inchangée), puis sur
  Avancé. `UTILISER_SOLVEUR_EXACT` (`ia.py`) ou
  `jouer_niveau_expert(..., utiliser_exact=False)` fige Expert sur
  l'ancienne recherche (`scripts/comparer_niveaux_ia.py --sans-exact`).
- **Chiffres de référence** : sur les 10 cas de référence, le modèle exact
  atteint `attendu_exact_tuiles` sur **10/10** (écart nul), en **406 ms en
  moyenne, 916 ms au plus** (budget 1,5 s). Tests :
  `tests/test_solveur_exact_maison.py`.

### 8quater. Autotest de l'exécutable `--autotest` (issue #208, suite de #206)

L'exécutable embarque `highspy` + `numpy` (modèle exact d'Expert, §8ter). Si
PyInstaller collecte mal ces paquets natifs, Expert retombe
**silencieusement** sur la recherche arborescente (§8bis), sans que rien ne
le signale avant ouverture de la fenêtre. L'option `--autotest` répond à ce
risque.

- **Point d'entrée** : `main.py` détecte `--autotest` dans `sys.argv` **avant**
  tout import de `rummikub.ui.application` → ni `pywebview` ni le moteur de
  fenêtre ne sont chargés. Logique dans **`src/rummikub/autotest.py`**
  (`executer_autotest(argv)`).
- **Ce qu'il vérifie et affiche** : version de Python, mode (sources /
  exécutable gelé), versions de `numpy`/`highspy`, présence des ressources
  web, puis résout une **petite position intégrée** (plateau vide + suite
  5-6-7 + groupe de 10, 6 tuiles attendues) et affiche le nombre de tuiles
  posées et la durée. **Code 0** si tout fonctionne, **1** sinon avec la
  cause. Ne lit/écrit **aucune donnée utilisateur**.
- **Rapport fichier** : l'exe Windows est fenêtré (`console=False`), sa
  sortie standard est perdue ; `--autotest <chemin>` écrit donc le même
  compte rendu dans ce fichier, repris par le script de build.
- **Script de build** (`build/rebuild_rummikub.bat`, Windows) : sous-étape
  **5bis** — lance `dist\Rummikub\Rummikub.exe --autotest <log>` après
  PyInstaller et **refuse le build** (exit 1) si le code de sortie n'est
  pas 0. Garde-fous de taille pour numpy+highspy (provisoires, à confirmer
  au 1ᵉʳ build Windows) : dossier non compressé **20-120 Mo**, installeur
  et zip compressés **5-50 Mo**.
- **`rummikub.spec`** : `excludes` ajoutés pour ne pas embarquer d'inutile —
  `scipy`, `matplotlib`, `pandas`, `tkinter`, Qt/PySide, sous-paquets de
  dev/tests de numpy. ⚠️ `numpy.libs/libscipy_openblas64_*.so` (~27 Mo) est
  l'**OpenBLAS vendu par numpy**, PAS le paquet `scipy` : **requis**, jamais
  à exclure. Référence de taille (essai Linux hors dépôt) : dossier
  **~74 Mo** — ne remplace pas le build Windows, qui reste seul déterminant.
- **Tests** : `tests/test_autotest.py` (succès, dépendances absentes
  simulées, ressources manquantes, écriture du rapport, et garantie que
  `--autotest` n'importe jamais `pywebview`/l'UI).

### 8bis-bis. Coups de grande envergure — limites connues du solveur sous budget (issue #200, suite de #194)

Un diagnostic (détail complet : CHANGELOG, issue #200) a établi que les
écarts « le joueur humain pose plus de tuiles que le solveur » signalés par
`scripts/analyser_coups_rates.py` venaient d'un bug de MESURE côté journal
(`persistance/coups_rates.py`, voir `coups_rates_bilan.md`), pas d'une
incomplétude du solveur.

- **Optimisation retenue** : `_candidats_suite` construit les tokens d'un
  intervalle de suite une seule fois par borne gauche `v1`, en étendant la
  borne droite `v2` d'une position à la fois, au lieu de reconstruire tout
  l'intervalle depuis zéro pour chaque largeur testée (coût quadratique
  identifié au profilage, jusqu'à 40 % du temps de recherche sur les cas
  les plus durs). Pure accélération, aucun changement de résultat.
- **Limite connue qui reste hors budget de production** (1.5s) : deux cas
  de référence (`tests/donnees/cas_expert_ia_*_tour59.json`, 7 tuiles, ~2s
  nécessaires ; `..._tour61.json`, 4 tuiles, cascade de jokers à travers 13
  combinaisons, ~5s nécessaires) ne sont pas atteints au budget de
  production — volontairement pas augmenté pour ce gain marginal, faute de
  cas réel de « grande main » authentiquement bloquée qui le justifierait.
- **Tests** (`tests/test_ia.py`) : gros budget (10-12s) et budget de
  production (tolérance ×6) par cas couvert ; `tour61` testé seulement à
  gros budget — depuis #306, via `horloge_solveur_deterministe` (budget de
  VOLUME de calcul, pas de temps réel) plutôt qu'un budget en secondes, pour
  rester fiable même sous charge CPU transitoire (voir §8bis, test du
  plafond « préférer simple »).

## 17. Vérifier qu'Expert ne décompose jamais le plateau inutilement (issue #215, suite de #199)

Le profil d'Expert (`niveaux_ia_calibrage.md` §16) montre qu'environ deux
tiers de ses poses sont « grandes » (**touchent** 3 combinaisons du plateau
ou plus). Le critère de simplicité de #199 est censé garantir que ces
recompositions sont toujours nécessaires. `scripts/verifier_simplicite_
expert.py` le vérifie **systématiquement** (script d'analyse SEUL — aucune
modification du moteur/IA/solveur) et fournit à Alain des exemples lisibles.

Pour chaque pose d'Expert : mesure la perturbation du coup RÉELLEMENT joué
(`mesurer_perturbation`) ; interroge INDÉPENDAMMENT le solveur avec un
budget GÉNÉREUX (`--budget-juge`, 5 s par défaut) pour obtenir « le coup le
plus simple posant le plus de tuiles » ; quand les deux posent le MÊME
nombre de tuiles, compare les perturbations → écart de simplicité. Un coup
posant MOINS que l'optimum (budget/coup raté, cf. §11 de
`coups_rates_bilan.md`) est compté à part. Deux sources : **journaux**
(`--journaux DIR`) ou, à défaut, **simulation** d'Expert contre lui-même.
Produit, dans un dossier de sortie hors dépôt (`--sortie`, gitignoré),
**`exemples_simplicite_expert.txt`** : une dizaine de cas en français
clair SANS jargon — plateau de départ et d'arrivée ENTIERS, main complète,
coup joué étape par étape, coup plus simple s'il existe, ligne
« décomposition nécessaire / évitable ».

Commande pour Alain :

```
PYTHONPATH=src python3 scripts/verifier_simplicite_expert.py \
    --journaux data/logs_parties --sortie /tmp/simplicite_expert
# ou, sans journaux, par simulation :
PYTHONPATH=src python3 scripts/verifier_simplicite_expert.py --donnes 20
```

**Résultat de la campagne de référence** (simulation Expert, 12 parties, 323
poses) : 100 % des poses au minimum de perturbation, 0 décomposition
évitable — y compris parmi les « gros » coups. « Toucher 3 combinaisons »
n'est PAS « déplacer des tuiles » : beaucoup de gros coups
prolongent/reforment des combinaisons sans déplacer la moindre tuile. Si un
écart non nul apparaissait, le script le SIGNALE sans corriger le solveur
(correction = issue dédiée).

### Tests

`tests/test_verifier_simplicite_expert.py` : coup déjà minimal → écart nul
(« nécessaire ») ; coup artificiellement SUR-DÉCOMPOSÉ → écart détecté
(« évitable ») ; coup posant moins que l'optimum exclu du calcul ; juge
indépendant et enchaînement complet sur un état jouable. Tournent sans
dépendance externe (le juge se replie sur la recherche arborescente).

## 17bis. Avancé aussi, et le motif « suite formée depuis plusieurs combinaisons » (issue #288, suite de #215)

#215 ne couvrait qu'Expert : #288 répète la vérification pour **Avancé
aussi** (perturbation bornée à 6, mais même solveur exact et même critère
de simplicité #199 dès qu'il joue le coup complet), ciblant spécifiquement
le motif « suite formée en fusionnant plusieurs combinaisons déjà posées ».

**`scripts/analyser_suites_multi_combos.py`** (script d'analyse SEUL, comme
#215). Fait jouer Avancé et Expert contre eux-mêmes (séparément), détecte à
chaque pose si le plateau d'arrivée contient une SUITE neuve de 3 tuiles ou
plus dont les tuiles déjà posées proviennent d'AU MOINS DEUX combinaisons
différentes du plateau de départ (`detecter_suites_multi_combos`, suivi
EXACT par identifiant de tuile, après relabelage des tuiles indiscernables
— **piège rencontré** : deux tuiles de même aspect peuvent être échangées
par le solveur SANS rien changer à l'écran, faux positifs sans ce
relabelage, #207 `description_coup._relabeler_tuiles_indiscernables`). Pour
chaque occurrence, réutilise le juge indépendant de #215
(`verifier_simplicite_expert.juge_optimum`, budget généreux) pour dire si une
solution posant au moins autant de tuiles existait en touchant moins de
combinaisons. Chaque niveau s'arrête dès que le motif est observé dans 2
parties différentes, plafonné à 30 parties sinon.

**Garde-fou contre le bruit de l'horloge murale** (`_reverifier_evitable`) :
le solveur exact est un algorithme ANYTIME borné par une limite de temps
MURALE (§8bis/§8ter) ; un ralentissement MOMENTANÉ de la machine pendant la
mesure peut faire manquer, une seule fois, la preuve d'un optimum de
simplicité — observé en pratique (décompositions « évitables » disparues en
rejouant les mêmes parties sur une machine au repos). Une décomposition
n'est donc comptée « évitable » qu'après confirmation par plusieurs appels
INDÉPENDANTS supplémentaires au juge.

**Résultat de la campagne de référence** (graine 0, 2 parties par niveau) :
le motif est COURANT aux deux niveaux (79 occurrences chez Avancé, 101 chez
Expert), mais **0 décomposition évitable sur les 180 occurrences** — le
coup réellement joué était toujours déjà au minimum de perturbation prouvé
par le juge indépendant.

### Tests

`tests/test_analyser_suites_multi_combos.py` : détection d'une fusion
réelle (2 origines) ; non-détection d'une simple extension (1 origine),
d'une suite issue de la main (0 origine), d'un ÉCHANGE DE TUILES
INDISCERNABLES entre deux combinaisons par ailleurs inchangées (régression
sur le piège ci-dessus) et d'une fusion en GROUPE (hors champ, suites
seulement).

## 18. Échéance commune pour tout le tour (issue #279, étude #277)

`BUDGET_TEMPS_EXPERT` (1,5 s par défaut, `moteur/ia.py`) borne CHAQUE appel au
solveur, mais pas le TOUR entier : les étapes qui rappellent le solveur au
cours d'un même tour (étape principale, `_appliquer_joker_utile`,
`_appliquer_echange_differe`, `_appliquer_joker_libre` — voir
`docs/contexte/joker_tactiques.md` §8 pour la chaîne du joker) recevaient
chacune, avant #279, une échéance neuve de `BUDGET_TEMPS_EXPERT`, pouvant
cumuler plusieurs fois ce budget sur un seul tour.

- **Échéance commune (`deadline_tour`)** : calculée UNE SEULE FOIS, au tout
  début du tour, par `jouer_niveau_bride` (horloge monotone,
  `time.monotonic()`), puis transmise à chaque étape qui peut rappeler le
  solveur. Chacune calcule son budget LOCAL comme le plus petit entre son
  budget habituel et le temps restant avant `deadline_tour`
  (`_budget_selon_echeance`) — y compris le repli interne d'Expert (modèle
  exact → recherche arborescente), qui reçoit le temps RÉELLEMENT restant
  plutôt qu'un budget plein à chaque étage.
- **Plafond du tour (`FACTEUR_PLAFOND_TOUR`, `moteur/ia.py`)** : par défaut
  deux fois le budget d'un appel (3 s avec `BUDGET_TEMPS_EXPERT` = 1,5 s),
  calculé par `_plafond_tour(budget_temps)` — suit le budget effectivement
  utilisé (réduit par les tests/scripts ou `--budget-solveur`) et ne
  descend jamais sous ce budget : la PREMIÈRE étape du tour dispose
  toujours d'un temps utile complet.
- **Comportement de repli à l'échéance** : dès que `deadline_tour` est
  dépassée, AUCUNE étape ne lance de nouvel appel au solveur.
  `jouer_niveau_expert` se replie directement sur Avancé ;
  `_appliquer_joker_utile` garde par défaut le joker non encore jugé (coup
  déjà trouvé renvoyé inchangé) ; `_appliquer_joker_libre` pioche plutôt
  que de laisser un nouveau joker libre à un adversaire (règle anti-don de
  joker, voir `docs/contexte/ia_anti_don_joker.md`). Le coup choisi reste
  identique à avant #279 tant qu'aucune étape n'a besoin de plus de temps
  que le plafond.
- **Portée** : mécanisme appliqué uniformément à tous les niveaux ; Débutant
  et Facile n'en voient jamais d'effet visible, Expert non plus en pratique
  (un seul appel principal dans l'immense majorité des tours).
- **Tests** : `tests/test_echeance_tour.py` — plafond toujours ≥ budget d'un
  appel ; budget local borné par l'échéance (horloge factice `_HorlogeIA`) ;
  coup inchangé à budget confortable ; nombre d'appels et temps simulé
  bornés sur le scénario du joker libre évité ; repli qui pioche plutôt que
  de laisser un joker libre quand l'échéance est déjà dépassée.
