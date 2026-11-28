# Issue #289 — Installation Ubuntu en un geste (nom de fichier fixe, commande unique, robustesse)

Objectif : qu'une personne qui n'y connaît rien installe le jeu sur Ubuntu
par double-clic ou par une seule commande, tout seul, sans rien installer à
la main. Le paquet `.deb` existait déjà (#258) mais n'avait jamais été
essayé comme un utilisateur ordinaire ni publié dans une Release.

- **`scripts/construire_deb.py`** :
  - Produit en plus une copie à nom fixe `dist/rummikub_amd64.deb` (identique
    octet pour octet au fichier versionné), à publier avec lui sur chaque
    Release : donne une URL « dernière version » stable
    (`…/releases/latest/download/rummikub_amd64.deb`).
  - Nouvelle fonction `determiner_glibc_min()` : mesure, par `objdump -T` sur
    tous les `.so`/l'exécutable du dossier onedir, la plus haute version de
    GLIBC réellement requise (`2.38` pour ce build, dû à `libpython3.12.so`,
    `libstdc++.so.6`, etc.), et déclare `Depends: libc6 (>= 2.38)` dans le
    contrôle du paquet. Avant ce changement, installer sur un Ubuntu plus
    ancien que 24.04 (glibc trop vieille) réussissait sans erreur et le jeu
    échouait seulement au lancement (`version 'GLIBC_2.38' not found`) ;
    désormais apt refuse l'installation avec un message explicite sur
    `libc6`.
  - Vérifié : `gir1.2-webkit2-4.1` n'a pas d'alternative valable pour élargir
    la compatibilité — `gir1.2-webkit2-4.0` n'existe plus dans les dépôts
    Ubuntu 24.04, et pywebview 6.2.1 ne sait utiliser que `WebKit2` 4.1/4.0,
    jamais la nouvelle liaison GTK4 `WebKit` 6.0.
- **`README.md`** (section « Jouer ») : documentation publique réécrite en
  français simple — la commande unique d'installation/mise à jour, le
  double-clic, le lancement depuis le menu des applications, la
  désinstallation (parties conservées), et la version minimale d'Ubuntu
  (24.04 LTS).
- **`docs/contexte/paquet_linux.md`** : nom de fichier fixe + commande
  unique documentés, dépendance `libc6` et son origine, limites non
  vérifiées mises à jour (commande non testée de bout en bout — aucune
  Release ne publie encore `rummikub_amd64.deb` — double-clic et
  installation réelle toujours à faire par Alain sur une machine graphique).

## Vérifié ici (sans interface graphique)

- Reconstruction complète avec le script existant à partir de la version
  courante du dépôt (`1.0.15`) : `dist/rummikub_1.0.15_amd64.deb` et
  `dist/rummikub_amd64.deb`, identiques (SHA-256 égaux).
- `dpkg-deb --info`/`--contents` : métadonnées de contrôle complètes et
  correctes (`Package`, `Version`, `Section: games`, `Architecture: amd64`,
  `Maintainer`, `Depends: gir1.2-webkit2-4.1, libc6 (>= 2.38)`, `Homepage`,
  `Description`), arborescence installée conforme (`/opt/rummikub`,
  `/usr/bin/rummikub`, lanceur `.desktop`, icônes `hicolor`).
- `desktop-file-validate assets/rummikub.desktop` : aucune erreur.
- `ruff check scripts/construire_deb.py` : aucune remarque (dont les
  nouveaux `S603`/`S607` de `determiner_glibc_min`, traités comme les cas
  déjà jugés dans `docs/contexte/linter_securite.md`).
- `dpkg --compare-versions` : confirme que `2.35-0ubuntu3.8` (libc6
  d'Ubuntu 22.04) est bien `< 2.38` et que `2.39-0ubuntu8.12` (Ubuntu
  24.04.5) est bien `>= 2.38`.

## Non vérifié ici (à faire par Alain)

- Double-clic sur le `.deb` téléchargé, dans le centre de logiciels
  d'Ubuntu, dépendances comprises.
- La commande unique de bout en bout, une fois la Release publiée avec
  `rummikub_amd64.deb`.
- Lancement réel du jeu (fenêtre graphique), mise à jour par-dessus une
  installation existante, désinstallation.
