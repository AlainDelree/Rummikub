# Issue #288 — Analyser par simulation si l'IA touche trop de combinaisons pour poser une suite

Pendant une partie jouée sur un autre PC (journal non activé, donc
invérifiable), Alain a eu l'impression que l'IA avait modifié plusieurs
combinaisons déjà posées pour réussir à poser les tuiles rouges 3, 4 et 5. Le
niveau joué n'était pas connu : vérification par simulation, Avancé contre
lui-même ET Expert contre lui-même, séparément. **Aucun changement au
moteur de jeu, à l'IA ni au solveur — script d'analyse seulement**, comme
#215. Voir **docs/contexte/solveur_expert.md §17bis**.

## 1. Détection du motif et vérification de nécessité

- Nouveau `scripts/analyser_suites_multi_combos.py`. Fait jouer un niveau
  contre lui-même, et pour chaque pose, détecte si le plateau d'arrivée
  contient une SUITE neuve de 3 tuiles ou plus dont les tuiles déjà posées
  proviennent d'au moins DEUX combinaisons différentes du plateau de départ
  (`detecter_suites_multi_combos`, suivi exact par identifiant de tuile,
  après relabelage des tuiles indiscernables — #207 — pour éviter un faux
  positif rencontré en le construisant : deux tuiles de même aspect peuvent
  être échangées par le solveur sans rien changer à l'écran).
- Pour chaque occurrence, réutilise le juge indépendant de #215
  (`verifier_simplicite_expert.juge_optimum`, budget généreux) pour
  déterminer si une solution posant au moins autant de tuiles existait en
  touchant moins de combinaisons.
- Arrêt anticipé par niveau (`--cases-cible`, défaut 2) dès que le motif est
  observé dans 2 parties différentes, plafonné à `--donnes-max` (défaut 30)
  sinon ; les deux niveaux sont indépendants.
- **Garde-fou contre le bruit de l'horloge murale** (`_reverifier_evitable`) :
  le solveur exact est borné par un budget de temps MURAL (anytime). Une
  campagne lancée en concurrence d'autres calculs lourds a d'abord trouvé 4
  décompositions « évitables » sur 102 occurrences (3,9 %) chez Expert ; en
  rejouant EXACTEMENT les mêmes parties sur une machine au repos, ces 4 cas
  ont disparu — artefact de charge machine, pas un défaut reproductible.
  Une décomposition n'est donc comptée « évitable » qu'après confirmation
  par des appels indépendants supplémentaires au juge.

## 2. Résultat de la campagne (graine 0, machine au repos)

2 parties par niveau (motif observé dès la 1ʳᵉ partie des deux, cible de 2
atteinte sans approcher le plafond de 30), budget de production 1,5 s, juge
à 5 s :

| Niveau | Parties jouées | Occurrences du motif | Évitables (après ré-vérification) |
|--------|:--:|:--:|:--:|
| Avancé | 2 / 30 | 79 | 0 (0,0 %) |
| Expert | 2 / 30 | 101 | 0 (0,0 %) |

**Le motif est COURANT aux deux niveaux** (cohérent avec le profil d'Expert,
~68 % de « gros » coups, §16/§17) mais **jamais évitable sur les 180
occurrences mesurées, aux deux niveaux** : chaque coup réel était déjà au
minimum de perturbation prouvé par le juge indépendant. **L'impression
d'Alain n'est pas confirmée** : une suite formée depuis plusieurs
combinaisons reste un coup visuellement spectaculaire, mais nécessaire pour
poser autant de tuiles, pas un choix arbitraire parmi des solutions
équivalentes. Conformément à la demande, **aucune modification du moteur,
de l'IA ni du solveur** (points 5/6 de l'issue, conditionnés à une
confirmation, ne s'appliquent donc pas).

Exemples lisibles (plateau avant/après complet) écrits hors dépôt par le
script lui-même (`--sortie`, répertoire temporaire par défaut) — non
conservés dans ce commit.

## 3. Tests

`tests/test_analyser_suites_multi_combos.py` : détection d'une fusion
réelle (2 origines) ; non-détection d'une simple extension (1 origine),
d'une suite entièrement issue de la main (0 origine), d'un échange de
tuiles indiscernables entre deux combinaisons par ailleurs inchangées
(régression sur le piège de relabelage ci-dessus) et d'une fusion en GROUPE
(motif volontairement hors champ — l'issue vise les suites).
