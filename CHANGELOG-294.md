# Issue #294 — Animation de l'IA : travailler combinaison par combinaison pour qu'on puisse suivre

Pendant le rejeu animé du coup de l'IA (`animerPoseTuiles`, `jeu.js` — tuile
par tuile, distinct du pas-à-pas en lecture seule de `description_coup.py`,
jamais touché par cette issue), les tuiles étaient posées dans un ordre
difficile à suivre : exemple observé, un 8 posé, puis un 11, puis un 13,
puis un AUTRE 8 rejoignant le premier, puis un 12 rejoignant le 11 — donnant
l'impression que l'IA remodelait le tapis au hasard.

## Ancien ordre

`animerPoseTuiles` enchaînait deux blocs bruts, sans tenir compte de la
combinaison d'arrivée : d'abord **toutes** les tuiles déjà posées qui
changent de combinaison (`tuilesDeplacees`), puis **toutes** les tuiles
neuves venues de la main (`tuiAjoutees`). Dès qu'une même combinaison
d'arrivée recevait à la fois une tuile déplacée et une tuile neuve (cas
fréquent d'un réarrangement du solveur), ses deux tuiles se retrouvaient
très éloignées l'une de l'autre dans l'animation, avec d'autres
combinaisons intercalées entre les deux.

## Nouvel ordre

Nouvelle fonction `construireGroupesAnimationIA(tuiAjoutees, tuilesDeplacees,
plateauAvant, plateauApres)` (`jeu.js`) :

- **Dans une combinaison** : valeur croissante pour une suite (déjà garanti
  par la position dans le plateau final, `valider_suite` imposant un ordre
  positionnel) ; par couleur (`COULEURS_ORDRE`, joker en dernier) pour un
  groupe.
- **Entre combinaisons** : celles qui complètent une combinaison déjà
  présente sur le tapis avant le coup (continuation) d'abord, puis les
  combinaisons entièrement nouvelles — dans les deux cas par index croissant
  du plateau d'arrivée (ordre stable, gauche à droite plutôt qu'arbitraire).

`animerPoseTuiles` consomme directement ces groupes au lieu des deux blocs
bruts. Le plateau final affiché reste rigoureusement identique au plateau
réel du coup (`plateauApres`) : seul l'ordre visuel de révélation change,
jamais le résultat ni la logique de jeu.

## Combinaison en cours de construction identifiable + pause entre combinaisons

- Nouvelle classe CSS `.combi-ia-construction` (`jeu.css`, surlignage violet
  léger, statique — pas de pulsation comme `.combi-invalide`) appliquée par
  `rafraichirPlateau` sur la combinaison en cours de construction, pilotée
  par la nouvelle variable `idsComboEnConstructionIA` (mise à jour à chaque
  tuile posée dans `animerPoseTuiles`, remise à `null` dès que l'animation
  se termine).
- Courte pause supplémentaire (`pauseCombinaison`, bornée entre 60 et 300 ms
  selon la vitesse) au moment de passer à la combinaison suivante, en plus
  du délai normal entre deux tuiles.

## Effet sur la durée du tour

`pauseCombinaison` est intégrée au calcul du plafond `plafondBoucle` (issue
#290, vitesse « Rapide » du coup IA en direct) : la durée totale estimée
(tuiles + pauses entre combinaisons) reste bornée par le même plafond
qu'avant, le délai entre tuiles étant resserré en conséquence si besoin.
Pour les autres vitesses (Normale/Lente, et les 3 réglages du rejeu à la
demande), la pause ajoutée est plafonnée à 300 ms et ne s'applique qu'au
nombre de CHANGEMENTS de combinaison (généralement 1 à 5 sur un coup
complexe) : l'allongement total reste de l'ordre de la seconde au pire, non
significatif par rapport à la durée d'un tour complet.

## Tests

Nouveau fichier `tests/test_playwright_animation_par_combinaison.py`
(Playwright, mock minimal, jamais l'application réelle — voir
`docs/contexte/tests_frontend.md` §7), utilisant le coup RÉEL enregistré
`tests/donnees/pas_a_pas_clara_tour45.json` (plusieurs combinaisons
touchées, dont des combinaisons mixtes déplacée+ajoutée qui reproduisaient
exactement le défaut) :

- la donnée de test touche bien des combinaisons mixtes (garde-fou) ;
- les tuiles d'une même combinaison d'arrivée sont contiguës dans l'ordre
  d'animation (jamais scindées par d'autres combinaisons) ;
- l'ordre dans chaque combinaison est le bon (valeurs croissantes pour une
  suite, couleurs dans l'ordre pour un groupe) ;
- les combinaisons déjà existantes passent avant les nouvelles ;
- le plateau final après animation complète est strictement identique au
  plateau réel du coup ;
- exactement une combinaison est surlignée « en construction » à la fois
  pendant l'animation, et le surlignage est effacé à la fin.

Suite complète (`pytest -q`) : **629 passed, 13 skipped** après ce
changement (aucune régression sur les tests existants, notamment
`test_playwright_vitesse_ia.py` et `test_playwright_pas_a_pas.py`).

## Fichiers modifiés

- `src/rummikub/ui/web/jeu.js` : `construireGroupesAnimationIA` (nouvelle
  fonction), `animerPoseTuiles` (regroupement + pause + surlignage),
  `rafraichirPlateau` (application de `.combi-ia-construction`), nouvelle
  variable globale `idsComboEnConstructionIA`.
- `src/rummikub/ui/web/jeu.css` : classe `.combi-ia-construction`.
- `tests/test_playwright_animation_par_combinaison.py` (nouveau).
- `docs/contexte/description_coup.md` : §12septies (nouvelle sous-section).

## Suite demandée par l'issue

L'issue #294 demandait de la traiter après l'issue sur la vitesse « rapide »
de l'IA si elle n'était pas encore fusionnée (toutes deux touchent aux
délais de l'animation). Vérifié dans ce worktree : l'issue #290 est déjà
fusionnée (voir CHANGELOG.md, en tête) — `VITESSES_IA["Rapide"]` et
`plafondBoucle` existent déjà dans `jeu.js` avant cette issue. Aucune
dépendance bloquante.
