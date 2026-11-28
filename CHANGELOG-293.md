# Issue #293 — Aide intégrée : zone de pose, tri, placement direct sur le tapis

Ajout d'une aide accessible en permanence via un bouton « ? », sur l'écran
de jeu (barre du haut) et sur l'accueil (près de l'icône réglages) : overlay
scrollable, défilable sur petit écran, sans jamais toucher à l'état de la
partie (lecture seule, aucun appel à `pywebview.api`).

Six rubriques, rédigées en lisant le comportement réel de `jeu.js`/`jeu.html`
(pas une supposition) :

- **La zone de pose** — les deux rangées de brouillon au-dessus du tapis,
  le bouton ↕ (trier une rangée), ✕ (vider), ⬆ Placer (transfert sur le
  tapis sans valider le tour).
- **Poser une tuile directement sur le tapis** — sélection d'une tuile du
  chevalet puis clic direct sur une combinaison du tapis (début/fin/milieu),
  sans passer par la zone de pose ; déplacement d'une tuile déjà posée.
- **Trier ses tuiles** — bouton « Trier » (couleur puis valeur, jokers en
  dernier, `comparerTuiles`), case « Tri automatique », bouton ↕ d'une
  rangée de la zone de pose (valeur seule).
- **Annuler un tour** — reprise tuile par tuile, et bouton « ✕ Annuler »
  qui remet tout à l'état de début de tour (le plateau ne perd jamais de
  tuile, #187).
- **Récupérer un joker** — sélection de la tuile compatible, clic sur le
  joker mis en surbrillance sur le tapis.
- **Revoir le coup de l'ordinateur** — rejeu animé, bouton « 📋 Pas à pas »
  (visible seulement pour un coup d'ampleur suffisante), vitesses du rejeu
  (Lente/Moyenne/Rapide) distinguées explicitement du réglage « Vitesse de
  l'ordinateur » de l'accueil, point de confusion plausible entre deux
  réglages de vitesse au nom proche.

Contenu et logique d'ouverture/fermeture centralisés dans `commun.js`
(`RUBRIQUES_AIDE`, `construireContenuAide`, `ouvrirAide`/`fermerAide`,
`brancherAide`), appelés depuis `brancherEvenements()` de `jeu.js` et
`accueil.js` — évite toute duplication entre les deux écrans. Fermeture par
le bouton ×, un clic hors de la carte, ou Échap. CSS partagé dans
`commun.css` (`.carte-aide`, `.aide-rubrique`, `.aide-schema`), avec
`@media (max-height: 700px)`/`(max-width: 480px)` pour rester lisible sur un
petit écran de portable (même seuil que `.texte-resume-coup-ia`, #287).

Deux rubriques comportent un petit schéma HTML/CSS (suite de blocs reliés
par des flèches) pour les notions spatiales : chevalet → zone de pose →
tapis, et chevalet → tapis directement.

**Volontairement non expliqué** : la légende des pourtours de couleur
(ce-tour / deplacee-tapis / combinaison invalide) est déjà affichée en clair
sous le sac de pioche (`afficherLegendeCouleurs`, jeu.js) — la dupliquer
dans l'aide aurait fait doublon sans rien clarifier de plus. Le zoom du
tapis (boutons 100%/75%/50%) et le réglage « Dé-zoomer automatiquement »
sont jugés suffisamment explicites par eux-mêmes. Idem pour les options des
Réglages (mise initiale 30 pts, valeur du joker en pénalité) : ce sont des
règles du jeu classique, pas des gestes d'interface à deviner.

**Pistes d'amélioration (hors de cette tâche)** : la manipulation du tapis
(reprendre une tuile posée par un adversaire avant la mise initiale — en
réalité impossible tant que `tapisManipulable()` est faux, mais ce n'est
visible qu'en essayant) reste un point où l'interface elle-même ne donne
aucun signal avant l'échec (pas de style "non cliquable" ni de message
préventif) ; décrire cette limite dans l'aide sans la rendre plus visible
dans le jeu lui-même aurait été plus mystérieux qu'utile. De même, l'échange
de joker (`peutRemplacerJoker`) a des règles fines (un joker ne peut pas en
remplacer un autre, contrainte de couleur en groupe) qui restent délicates à
résumer en une phrase simple ; la rubrique actuelle reste donc volontairement
générale.

Nouveau test Playwright `tests/test_playwright_aide.py` (7 cas, mock minimal
sans `window.pywebview` comme `test_playwright_pas_a_pas.py`) : ouverture/
fermeture (bouton, clic sur le fond, Échap), rubriques minimales présentes,
non-duplication du contenu à la réouverture, lisibilité à 360×640 (défilement
interne, aucun débordement de la carte hors de l'écran), et accès identique
depuis l'accueil. Suite complète : 630 passed, 13 skipped (inchangé par
ailleurs).
