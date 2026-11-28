# Issue #290 — Vitesse « rapide » de pose des tuiles par l'IA : la rendre vraiment rapide, surtout en fin de partie

La vitesse « rapide » de l'IA (réglage `vitesse_ia`, onglet Général) restait
lassante en fin de partie, quand l'IA pose beaucoup de tuiles en un seul
tour. Deux causes dans `src/rummikub/ui/web/jeu.js` :

- **Bug** : `animerPoseTuiles()` recevait bien un paramètre `finPause`
  (`vitesse.finPose`), mais sa dernière pause était codée en dur à 800 ms
  (`await new Promise(r => setTimeout(r, 800))`), quelle que soit la vitesse.
  « Rapide » (`finPose: 250`) attendait donc en réalité 800 ms comme les
  autres vitesses. Corrigé : `setTimeout(r, finPause)`.
- **Pas de plafond** : pour un coup à plus de 3 tuiles, le délai entre
  tuiles était multiplié par 1.4 sans aucune limite — un coup de fin de
  partie (beaucoup de tuiles) durait donc proportionnellement bien plus
  longtemps qu'un coup d'une ou deux tuiles, même en « Rapide ».

Changements (`VITESSES_IA["Rapide"]` et `animerPoseTuiles()`) :

| | avant #290 | après #290 |
|---|---|---|
| `reflexion` | 200 ms | 100 ms |
| `tuile` | 250 ms | 110 ms |
| `premiereTuile` | 80 ms | 40 ms |
| `finPose` (réellement appliqué depuis le correctif) | 800 ms (bug) | 120 ms |
| plafond de la boucle tuile par tuile (`plafondBoucle`, nouveau) | aucun | 900 ms |

`animerPoseTuiles()` accepte un 8ᵉ paramètre optionnel `plafondBoucle` : si
la durée estimée de la boucle (hors pause finale) dépasse ce plafond, le
délai entre tuiles est resserré pour y tenir, avec un plancher de 40 ms qui
garde chaque tuile visible à l'œil. Seule « Rapide », pour le coup IA en
direct (`jouerIA`), renseigne ce plafond — les 3 autres vitesses (et le
rejeu à la demande, réglage séparé `vitesse_rejeu_ia`) restent inchangées
dans leur comportement, à l'exception du correctif du bug ci-dessus (qui ne
change rien pour elles : leur `finPose`/pause de fin valait déjà 800 ms).

Durées réelles mesurées (Playwright, `animerPoseTuiles()` appelée
directement) : 1 tuile 880 ms → 160 ms (×5.5), 2 tuiles 1130 ms → 270 ms
(×4.2), 16 tuiles (fin de partie) 6130 ms → 1015 ms (×6.0, et ne scale plus
quasi-linéairement avec le nombre de tuiles).

- **`src/rummikub/ui/web/jeu.js`** : correctif + nouvelles constantes +
  `plafondBoucle`, voir ci-dessus.
- **`tests/test_playwright_vitesse_ia.py`** : deux nouveaux tests mesurant
  la durée réelle (horloge de la page) d'un tour IA « Rapide » avec peu
  (1 tuile) puis beaucoup (16 tuiles) de tuiles, et vérifiant que le plafond
  empêche une croissance proportionnelle au nombre de tuiles.
