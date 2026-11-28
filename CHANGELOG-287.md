# Issue #287 — Petit écran : pouvoir effacer le texte des actions de l'IA qui repousse le sac et la légende

Sur un petit écran (ordinateur portable), un long résumé du dernier coup de
l'IA (`#resume-coup-ia`) pouvait repousser le sac de pioche
(`#compteur-pioche`) et la légende des pourtours de tuiles
(`#legende-couleurs`), situés juste après lui dans le panneau gauche
(`#colonne-gauche`), hors de la zone visible sans défilement du panneau.

- **`src/rummikub/ui/web/jeu.html`** : `#resume-coup-ia` contient désormais un
  bouton de fermeture (`#btn-fermer-resume-coup-ia`, « × ») et un conteneur de
  texte dédié (`#texte-resume-coup-ia`).
- **`src/rummikub/ui/web/jeu.css`** : `.texte-resume-coup-ia` borne la hauteur
  du texte (160px, 90px sous `max-height: 700px`, i.e. petit écran) avec
  défilement interne — garde-fou même sans action du joueur. Le bouton de
  fermeture est positionné en coin haut-droit de la zone.
- **`src/rummikub/ui/web/jeu.js`** (`rafraichirBoutonRejouerIA`) : le clic sur
  le bouton de fermeture masque `#resume-coup-ia` (`hidden`) et retient le
  texte masqué (`resumeCoupIaTexteMasque`). Le masquage est identifié par le
  **contenu du texte** (et non l'identité de l'objet `coup`, recréé à chaque
  rafraîchissement même sans nouveau coup de l'IA) : il persiste tant que le
  même texte est affiché, et se lève automatiquement dès qu'un texte
  différent apparaît (coup suivant de l'IA). Les boutons de rejeu animé et de
  « Pas à pas » sont inchangés.
- **`tests/test_playwright_masquage_resume_ia.py`** (nouveau) : Playwright sur
  `jeu.html` (mock minimal, pas de `pywebview`), à deux tailles de fenêtre de
  portable (1366×768 et 1024×600), avec un vrai résumé long construit par le
  moteur (`decrire_coup_ia`, cas « Clara », ~570 caractères, déjà utilisé par
  `test_playwright_pas_a_pas.py`) : la hauteur bornée réduit nettement le
  débordement du panneau gauche même sans action du joueur (comparé au même
  texte sans limite de hauteur) ; après clic sur le bouton de fermeture, le
  débordement est intégralement résorbé (sac et légende à leur place) ; le
  masquage persiste tant que le même coup/texte est réaffiché, mais se lève
  dès qu'un coup différent est injecté ; les boutons de rejeu animé et « Pas à
  pas » restent inchangés.
