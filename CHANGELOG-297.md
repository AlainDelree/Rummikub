# Issue #297 — Alléger CONTEXTE.md : retrouver de la marge sous la limite de 4000 caractères

## Contexte

`CONTEXTE.md` mesurait 3889 caractères (`wc -m`), proche de la limite des
4000 premiers caractères injectés dans le prompt de chaque issue CCL : une
ligne d'index supplémentaire pour un futur fichier de domaine aurait fait
déborder la limite, rendant le contenu coupé invisible pour l'agent.
Procédure de référence : §12.3 de `BRIDGE_AGENT_DOC.md`.

## Modifications

- **`CONTEXTE.md`** : réduit de 3889 à 3192 caractères (`wc -m`), soit une
  marge d'environ 800 caractères. Seules les 15 lignes de l'index des
  fichiers de domaine ont été raccourcies (une ligne par fichier : nom,
  sujet en quelques mots, quand le lire, sans phrase longue) ; les règles
  impératives, l'architecture résumée et les conventions clés sont
  inchangées au mot près. Aucun contenu détaillé n'a été perdu : tout ce
  que les anciennes lignes d'index détaillaient existait déjà, en entier,
  dans le fichier de domaine correspondant — rien à déplacer. Aucune trace
  de récit/historique (numéro d'issue, date, « corrigé par »…) trouvée
  dans `CONTEXTE.md` lui-même, hormis le renvoi `(#187)` de la convention
  « le plateau ne perd jamais de tuile », qui identifie une RÈGLE actuelle
  (pas un récit) et a donc été conservé.
  - Vérifié : les 15 fichiers listés dans `docs/contexte/` correspondent
    exactement aux 15 lignes de l'index (aucun oubli, aucune entrée
    fantôme), `ia_perturbation_tapis.md` et `paquet_linux.md` (dont la
    ligne mentionne déjà `publier_deb.py`) y figuraient déjà.

## Vérification en lecture seule des fichiers de domaine (`docs/contexte/`)

Aucune modification apportée à ces fichiers (hors périmètre de cette
tâche). Recherche de passages ressemblant à du récit/historique déjà
couvert par `CHANGELOG.md`, pour décision ultérieure d'Alain (issue à
ouvrir si jugé utile) :

- `docs/contexte/niveaux_ia_calibrage.md`, section « ### Recalibrage
  #216/#217 — état final » (lignes 66-91, ≈1300 caractères) : le titre
  indique lui-même « récit complet dans CHANGELOG.md, issues #216 et
  #217 ». Contient un récit narratif des deux passes de recalibrage, mais
  aussi un tableau de réglages encore cités comme « finaux retenus » dans
  `moteur/niveaux.py` — à trier avec soin entre état actuel et récit avant
  toute suppression.
- `docs/contexte/pistes_amelioration_ia.md`, section « ### Archive :
  stratégies multi-tours de Champion du Monde » (lignes 402 à la fin du
  fichier, ≈1875 caractères) : explicitement nommée « Archive », tout son
  contenu semble être du matériau historique de recherche déjà consigné
  ailleurs.

Aucun autre passage suffisamment net (titre explicite « récit », « archive »
ou « obsolète ») n'a été trouvé dans les 13 autres fichiers de domaine ;
ils contiennent de nombreux renvois `(#NNN)` mais à titre de RÈGLES ou
DÉCISIONS actuelles tracées à leur origine, non de récits narratifs — un
examen plus approfondi fichier par fichier reste possible dans une issue
dédiée si Alain le souhaite.
