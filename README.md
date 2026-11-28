# Rummikub

Un Rummikub à jouer seul contre l'ordinateur, avec une interface web affichée
dans une fenêtre native via [pywebview](https://pywebview.flowrl.com/).
Fonctionne sous Windows et sous Linux.

## Ce que le jeu propose

- De 1 à 3 adversaires contrôlés par l'ordinateur dans une même partie.
- Cinq niveaux de difficulté, du plus faible au plus fort : **Débutant**,
  **Facile**, **Intermédiaire**, **Avancé**, **Expert**.
- Le nombre de manches du match est réglable avant de lancer la partie (de 1
  à 9).
- Tous les niveaux calculent leur coup par programmation linéaire en nombres
  entiers résolue par HiGHS ; la difficulté est réglée par des limites
  (réarrangements permis, coups oubliés). Repli automatique sur une recherche
  arborescente si ce solveur est indisponible.
- Les parties en cours sont sauvegardées et peuvent être reprises depuis
  l'écran d'accueil.

## Jouer

**Sous Windows**, le plus simple est de télécharger l'installeur de la
dernière version depuis la page
[Releases](https://github.com/AlainDelree/Rummikub/releases) du dépôt, puis
de l'exécuter.

**Sous Ubuntu 24.04 LTS ou plus récent**, deux façons d'installer, au choix :

- **Une seule commande**, dans un terminal (télécharge la dernière version
  et l'installe, dépendances comprises) :

  ```
  curl -fL -o rummikub_amd64.deb https://github.com/AlainDelree/Rummikub/releases/latest/download/rummikub_amd64.deb && sudo apt install -y ./rummikub_amd64.deb
  ```

- **Double-clic** : télécharger le fichier `.deb` depuis la page
  [Releases](https://github.com/AlainDelree/Rummikub/releases), puis
  double-cliquer sur le fichier téléchargé pour l'ouvrir dans le centre de
  logiciels d'Ubuntu et cliquer sur « Installer » (mot de passe demandé au
  besoin).

Dans les deux cas, apt installe automatiquement les quelques bibliothèques
système nécessaires (moteur web WebKitGTK) : rien d'autre à faire. Une icône
**Rummikub** apparaît ensuite dans le menu des applications ; un clic suffit
pour lancer le jeu, sans terminal.

**Mettre à jour** : relancer la même commande ci-dessus (ou re-télécharger
et réinstaller le `.deb`). Les parties et réglages du joueur ne sont jamais
touchés.

**Désinstaller** : `sudo apt remove rummikub` retire le jeu et son lanceur ;
les parties et réglages du joueur, dans son dossier personnel (voir
« Données personnelles » ci-dessous), ne sont jamais supprimés.

**Ubuntu plus ancien qu'24.04** : l'installation est refusée proprement par
apt (message clair sur la bibliothèque système manquante), plutôt que
d'échouer au lancement du jeu — voir `docs/contexte/paquet_linux.md`.

Voir `docs/contexte/paquet_linux.md` pour le détail des dépendances et
`scripts/construire_deb.py` pour reconstruire le paquet soi-même
(`python3 scripts/construire_deb.py`, produit `dist/rummikub_<version>_amd64.deb`
ET une copie à nom fixe `dist/rummikub_amd64.deb`, cette dernière à publier en
plus sur chaque Release).

**Depuis les sources** (Windows ou Linux), avec Python 3.12 installé :

```
pip install -r requirements.txt
python main.py
```

## Développer

Le dépôt est organisé ainsi :

- `src/rummikub/` — le code de l'application :
  - `moteur/` — logique de jeu pure (règles, IA, solveurs) ;
  - `persistance/` — sauvegarde des parties et journal ;
  - `ui/` — fenêtre pywebview, API exposée au front-end web.
- `tests/` — suite de tests pytest.
- `scripts/` — outils de mesure et d'analyse (IA, solveurs, parties).
- `installeur/` — script Inno Setup de l'installeur Windows.
- `build/` — script de reconstruction complète du binaire Windows.
- `scripts/construire_deb.py` — construit le paquet `.deb` Ubuntu/Linux.
- `assets/rummikub.desktop`, `assets/icons_deb/` — lanceur et icônes du
  paquet Linux.

Installer les dépendances (versions épinglées dans `requirements.txt`) puis
lancer le jeu :

```
pip install -r requirements.txt
python main.py
```

Lancer la suite de tests (environ 2 minutes) :

```
python -m pytest tests/ -q
```

## Construire l'installeur Windows

Le script `build/rebuild_rummikub.bat` reconstruit l'exécutable avec
PyInstaller puis l'installeur avec Inno Setup. Voir `CONTEXTE.md` (règles et
index) et `docs/contexte/` pour le détail des étapes.

## Construire le paquet Linux (.deb)

```
python3 scripts/construire_deb.py
```

Compile avec PyInstaller si nécessaire (`--force-pyinstaller` pour forcer
une recompilation), puis assemble `dist/rummikub_<version>_amd64.deb`. Voir
`docs/contexte/paquet_linux.md` pour le détail (dépendances système,
emplacements, limites connues).

### Publier le paquet Linux sur une Release (réservé au mainteneur)

Une fois la Release GitHub de la version publiée (installeur et archive
Windows ajoutés à la main) :

```
python3 scripts/publier_deb.py vNN
```

(remplacer `vNN` par le nom de la balise, par exemple `v16`). Le script
reconstruit le `.deb` à jour, l'envoie sur cette Release (remplace les
fichiers déjà présents sans toucher aux fichiers Windows), et met à jour le
texte d'installation Ubuntu en tête de la description. Il ne crée jamais de
Release ni de balise. Ajouter `--a-blanc` pour voir ce qui serait fait sans
rien envoyer ni modifier. Nécessite l'outil `gh` (GitHub CLI) installé et
connecté (`gh auth login`) — voir `docs/contexte/paquet_linux.md`.

## Données personnelles

Les réglages et les parties du joueur restent sur sa machine :
`config.json`, `data/parties.db` et `data/logs_parties/` :
- en développement, à la racine du dépôt (`config.json`) et dans `data/` ;
- jeu installé sous Windows : `%APPDATA%\Rummikub` ;
- jeu installé sous Linux (paquet `.deb`) : `$XDG_DATA_HOME/rummikub` si
  cette variable est définie, sinon `~/.local/share/rummikub`.

Ces fichiers ne sont pas versionnés dans le dépôt.

## Documentation technique

- `CONTEXTE.md` — règles impératives, architecture résumée et index des
  fichiers de domaine ; le détail vit dans `docs/contexte/`.
- `CHANGELOG.md` — historique des modifications.
