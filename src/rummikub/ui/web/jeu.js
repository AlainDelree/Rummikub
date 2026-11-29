"use strict";

// Avatars SVG et helpers genrés : voir commun.js (AVATARS, avatarPour,
// elementAvatar, avatarStablePourPrenom) + genres.js (genrePrénom).
const COULEURS_ORDRE = { rouge: 0, bleu: 1, jaune: 2, noir: 3 };

// ------------------------------------------------------------ état local
let etat = null;              // état complet de la partie (dict serveur)
let chevaletLocal = [];       // ordre local du chevalet, conservé entre les tours
let tuileSelectionnee = null; // id de tuile sélectionnée sur le chevalet
let tuilesCeTour = [];        // ids des tuiles posées ce tour
let plateauLocal = [];        // tapis existant, potentiellement étendu ce tour
let travail = [[], []];       // 2 zones de pose (issue #128), chacune = [dict_tuile, ...]
let rangeeActive = 0;         // index 0-1 de la rangée de travail active
let reorgSource = null;       // id de la tuile source d'un échange (réorg clic-long)
let tuilesOrigineTapis = [];  // ids des tuiles PRISES sur le tapis ce tour
let trouJoker = null;         // { combo, pos } : trou laissé par un joker pris (guidage)
let comboActive = null;       // index de la combo ciblée pour l'insertion, ou null (issue #47)
let dernierClicChevalet = { id: null, temps: 0 }; // détection du double-clic
// Texte du résumé de coup IA masqué par le joueur (issue #287), ou null si
// rien n'est masqué — voir rafraichirBoutonRejouerIA().
let resumeCoupIaTexteMasque = null;
// Détection du double-clic sur une tuile du tapis (issue #103) : attachée à
// TOUTE tuile manipulable, quel que soit le mode, elle compare l'id de la
// tuile (donnée du modèle, pas la référence DOM — fiable même après un
// rafraîchissement). Sur 2e clic détecté : prend la tuile (prendreTuileTapis)
// ET finalise immédiatement (finaliserSelectionTapis), pour un dépôt en une
// seule interaction, comme le double-clic sur le chevalet.
let dernierClicTapis = { id: null, temps: 0 };
// Cas particulier où le 1er clic lui-même prend déjà la tuile (aucune autre
// tuile en attente, cf. branche « tapisManipulable » ci-dessous) : la tuile
// quitte alors le DOM immédiatement, donc le 2e clic du geste ne peut plus
// retrouver son id — il retombe sur sa combinaison source (le conteneur
// « combo-cliquable »). On mémorise cette combinaison et l'horodatage pour
// que ce 2e clic soit simplement absorbé (finaliserSelectionTapis) plutôt que
// reciblé comme destination (issue #133).
let derniereTuilePriseTapis = { idxCombo: null, temps: 0 };
// Minuteur de l'activation différée d'une combinaison du tapis comme cible,
// quand le 1er clic qui la déclenche porte en réalité sur une tuile précise
// (voir le commentaire détaillé dans rafraichirPlateau, branche modeCible) —
// annulé si un 2e clic sur la même tuile survient avant son échéance (issue #156).
let activationCombinaisonDifferee = null;
// Détection de l'appui long (500 ms) sur une tuile du chevalet → active la réorg
let appuiLong = { timer: null, id: null, declenche: false };
let dragSourceId = null;      // id de la tuile en cours de glisser-déposer
let dernierePositionSouris = { x: 0, y: 0 }; // dernière position connue du curseur (fantôme, issue #50)
let triAutoActif = false;     // case "Tri automatique" (issue #126) : insère les tuiles piochées déjà triées
let indexAutoIAProgramme = null; // index_joueur_actuel pour lequel un jeu auto de l'IA est déjà programmé (issue #126)
// true pendant toute la durée du coup IA en direct (jouerIA), y compris
// l'animation de pose tuile par tuile APRÈS que le serveur ait déjà avancé
// le tour : le serveur a traité le coup dès que `etat` est mis à jour, donc
// estMonTour() redeviendrait vrai avant la fin de l'animation visuelle sans
// ce garde-fou — un clic sur "Piocher" pendant cette fenêtre serait alors
// accepté par le serveur tout en désynchronisant l'animation en cours
// (issue #151, suite de #146 qui ne couvrait que la latence AVANT le coup).
let animationCoupIAEnCours = false;
// Ids des tuiles de la combinaison en cours de construction pendant l'animation
// du coup IA (issue #294) : non null uniquement pendant `animerPoseTuiles`,
// consulté par `rafraichirPlateau` pour surligner cette seule combinaison le
// temps qu'elle se construise, avant de passer à la suivante.
let idsComboEnConstructionIA = null;
let dezoomAutoActif = true;     // réglage "Dé-zoom automatique du tapis" (issue #135) ;
                                  // persisté via Reglages
// issue #155 : dès que le joueur touche lui-même au zoom (clic sur 100/75/50%) une
// seule fois pendant la partie en cours, il a compris le principe et gère lui-même —
// le dé-zoom automatique ne doit plus RIEN imposer pour le reste de CETTE partie,
// quel que soit l'état de débordement aux tours suivants. Contrairement à
// `dezoomAutoActif` (réglage global persisté entre les parties), ce drapeau est propre
// à la partie en cours : une simple variable JS, naturellement remise à false à chaque
// chargement de jeu.html (nouvelle partie ou reprise), sans persistance côté serveur.
let zoomModifieManuellementCettePartie = false;
// Outil de test « Main de l'IA » (issue #298) : replié par défaut, à
// chaque chargement de jeu.html — pas de persistance, c'est un outil de
// débogage ponctuel, pas une préférence durable.
let panneauMainIAPlie = true;

// Signatures (listes d'ids jointes par "|") des combinaisons signalées comme
// invalides par le dernier contrôle serveur (Vérifier/Jouer) — issue #136.
// Une combinaison dont le contenu change (ajout/retrait d'une tuile) ne
// correspond plus à sa signature et perd donc automatiquement le surlignage.
let combosInvalidesSignatures = [];

// ------------------------------------------------------------ utilitaires
function clone(x) { return JSON.parse(JSON.stringify(x)); }

// Signature d'une combinaison (liste de dicts tuile) pour la comparer aux
// combos_invalides renvoyés par le serveur (issue #136).
function signatureCombo(tuiles) { return tuiles.map((t) => t.id).join("|"); }

function indexHumain() {
  if (!etat) return 0;
  const i = etat.joueurs.findIndex((j) => !j.est_ia);
  return i >= 0 ? i : 0;
}

function joueurCourantEstIA() {
  return !!(etat && etat.joueurs[etat.index_joueur_actuel] &&
            etat.joueurs[etat.index_joueur_actuel].est_ia);
}

function estMonTour() {
  return etat && etat.index_joueur_actuel === indexHumain() &&
         !etat.manche_terminee && !animationCoupIAEnCours;
}

// Le tapis est manipulable dès que c'est le tour du joueur humain et que sa
// mise initiale est faite (comme au jeu physique). Le bouton « Annuler »
// couvre les fausses manipulations. Remplace l'ancien toggle « Mode tapis ».
function tapisManipulable() {
  return estMonTour() &&
         !!(etat.joueurs[indexHumain()] &&
            etat.joueurs[indexHumain()].mise_initiale_faite);
}

function decrireTuile(d) {
  if (!d) return "?";
  if (d.est_joker) return "Joker";
  return d.couleur + " " + d.valeur;
}

// Construit un élément .tuile-jeu à partir d'un dict tuile.
function tuileDepuisDict(d) {
  const el = creerTuileJeu(d.valeur, d.couleur, d.est_joker);
  el.dataset.id = d.id;
  return el;
}

// ------------------------------------------------------------ fantôme (issue #50)
// Retrouve le dict d'une tuile par son id (chevalet, zone de travail ou tapis).
function trouverDictTuile(id) {
  const c = chevaletLocal.find((t) => t.id === id);
  if (c) return c;
  for (const rangee of travail) {
    const t = rangee.find((x) => x.id === id);
    if (t) return t;
  }
  for (const combo of plateauLocal) {
    const t = combo.find((x) => x.id === id);
    if (t) return t;
  }
  return null;
}

// Marque (transparence) toutes les tuiles d'origine d'id `id` : elles « volent ».
function marquerFantomeSource(id) {
  document.querySelectorAll(".tuile-jeu").forEach((t) => {
    if (t.dataset.id === id) t.classList.add("fantome-source");
  });
}

// Crée le fantôme : copie visuelle agrandie de la tuile, suivant le curseur.
function creerFantome(id) {
  detruireFantome();
  const d = trouverDictTuile(id);
  if (!d) return;
  const el = tuileDepuisDict(d);
  el.id = "tuile-fantome";
  el.classList.add("tuile-fantome");
  el.style.left = dernierePositionSouris.x + "px";
  el.style.top = dernierePositionSouris.y + "px";
  document.body.appendChild(el);
  marquerFantomeSource(id);
}

// Détruit le fantôme et rend leur opacité aux tuiles d'origine.
function detruireFantome() {
  const f = document.getElementById("tuile-fantome");
  if (f) f.remove();
  document.querySelectorAll(".tuile-jeu.fantome-source").forEach(
    (t) => t.classList.remove("fantome-source"));
}

// Synchronise le fantôme avec l'état de sélection : le (re)crée si une tuile est
// sélectionnée, le détruit sinon. À appeler APRÈS les rafraîchissements de rendu
// (les éléments source doivent exister pour recevoir `fantome-source`).
function majFantome() {
  if (tuileSelectionnee !== null) creerFantome(tuileSelectionnee);
  else detruireFantome();
}

// Repli SVG du sac (utilisé si Sac_de_jeu.png est absent / ne charge pas).
function sacSvgHtml(nb) {
  return `
    <svg width="54" height="60" viewBox="0 0 54 60"
         xmlns="http://www.w3.org/2000/svg">
      <path d="M20 14 Q20 6 27 6 Q34 6 34 14"
            fill="none" stroke="#c9a961" stroke-width="2.5"
            stroke-linecap="round"/>
      <rect x="6" y="14" width="42" height="38" rx="10" ry="10"
            fill="#f5e6c8" stroke="#c9a961" stroke-width="2"/>
      <ellipse cx="16" cy="22" rx="5" ry="3"
               fill="rgba(255,255,255,0.4)"/>
      <text x="27" y="40" text-anchor="middle"
            font-family="system-ui, sans-serif"
            font-size="${nb > 99 ? 14 : nb > 9 ? 17 : 20}"
            font-weight="700" fill="#3b2f1a">${nb}</text>
    </svg>`;
}

// Bascule sur le SVG de repli si l'image du sac ne se charge pas.
function sacImgFallback(img) {
  const cont = img.closest("#compteur-pioche");
  if (!cont) return;
  const nb = cont.dataset.nb || "0";
  cont.innerHTML = sacSvgHtml(nb) + `<div class="sac-label">tuiles</div>`;
}

// Redessine l'icône « sac de pioche » (image + nombre superposé).
function mettreAJourSac(nb) {
  const cont = document.getElementById("compteur-pioche");
  if (!cont) return;
  cont.dataset.nb = nb;
  cont.innerHTML = `
    <div class="sac-pioche">
      <img src="Sac_de_jeu.png" alt="Sac de pioche" class="sac-img"
           onerror="sacImgFallback(this)">
      <span class="sac-nombre">${nb}</span>
    </div>
    <div class="sac-label">tuiles</div>`;
}

// Légende des pourtours de tuiles (issue #159), affichée sous le sac de
// pioche : de vraies tuiles miniatures (mêmes classes qu'en jeu, donc
// toujours cohérentes avec les couleurs réelles) plutôt qu'une simple liste
// de texte. Statique : ne dépend pas de l'état de la partie, construite une
// seule fois à l'init.
function afficherLegendeCouleurs() {
  const cont = document.getElementById("legende-couleurs");
  if (!cont) return;

  // Chiffre tiré au hasard (1-13) pour chaque tuile d'exemple plutôt qu'une
  // valeur fixe : rend la légende plus parlante (issue #167), une vraie
  // tuile de jeu affiche toujours un chiffre.
  const valeurAlea = () => 1 + Math.floor(Math.random() * 13);

  const miniTuile = (classe) => {
    const el = creerTuileJeu(valeurAlea(), "noir", false);
    el.classList.add("legende-tuile-mini");
    if (classe) el.classList.add(classe);
    return el;
  };

  const item = (exemple, texte) => {
    const div = document.createElement("div");
    div.className = "legende-item";
    div.appendChild(exemple);
    const span = document.createElement("span");
    span.textContent = texte;
    div.appendChild(span);
    return div;
  };

  cont.appendChild(item(miniTuile("ce-tour"),
    "Nouvelle tuile posée depuis la main ce tour"));
  cont.appendChild(item(miniTuile("deplacee-tapis"),
    "Tuile du tapis déplacée ce tour"));
  cont.appendChild(item(miniTuile("tuile-ia-deplacee"),
    "Tuile de l'IA réarrangée pendant un rejeu"));

  const groupe = document.createElement("div");
  groupe.className = "groupe-combinaison combi-invalide legende-groupe-mini";
  groupe.appendChild(miniTuile(null));
  groupe.appendChild(miniTuile(null));
  cont.appendChild(item(groupe, "Combinaison invalide"));
}

// ------------------------------------------------------------ rafraîchissement
function rafraichirTout() {
  if (!etat) return;
  rafraichirIndicateurManche();
  rafraichirFichesJoueurs();
  rafraichirPlateau();
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
  rafraichirBoutonRejouerIA();
  mettreAJourSac((etat.pioche || []).length);
  rafraichirPanneauMainIA();
  if (etat.manche_terminee) afficherFinDeManche();
  verifierAutoIA();
}

// Outil de test « Main de l'IA » (issue #298), jamais actif par défaut :
// affiche le chevalet de chaque IA (nom + tuiles), en lecture seule (aucun
// écouteur de clic/glisser posé sur ces tuiles — ne modifie jamais le jeu),
// uniquement si etat.config.voir_main_ia est vrai (réglage caché, clé
// config.json — voir reglages.py). Reconstruit à chaque appel, qu'il soit
// pour l'instant plié ou déplié : se met donc à jour à chaque tour, comme
// le reste de l'interface (appelé depuis rafraichirTout()).
function rafraichirPanneauMainIA() {
  const panneau = document.getElementById("panneau-main-ia");
  if (!panneau || !etat) return;
  const actif = !!(etat.config && etat.config.voir_main_ia);
  panneau.hidden = !actif;
  if (!actif) return;
  const contenu = document.getElementById("contenu-main-ia");
  contenu.innerHTML = "";
  (etat.joueurs || []).filter((j) => j.est_ia).forEach((j) => {
    const bloc = document.createElement("div");
    bloc.className = "main-ia-bloc";
    const nom = document.createElement("div");
    nom.className = "main-ia-nom";
    nom.textContent = j.nom;
    bloc.appendChild(nom);
    const tuiles = document.createElement("div");
    tuiles.className = "main-ia-tuiles";
    (j.chevalet || []).forEach((d) => {
      tuiles.appendChild(creerTuileJeu(d.valeur, d.couleur, d.est_joker));
    });
    bloc.appendChild(tuiles);
    contenu.appendChild(bloc);
  });
}

// Plie/déplie le panneau « Main de l'IA » (issue #298), sans jamais toucher
// à l'état de la partie — purement visuel.
function basculerPanneauMainIA() {
  panneauMainIAPlie = !panneauMainIAPlie;
  document.getElementById("contenu-main-ia").hidden = panneauMainIAPlie;
  document.getElementById("btn-plier-main-ia")
    .setAttribute("aria-expanded", String(!panneauMainIAPlie));
  document.getElementById("icone-plier-main-ia").textContent =
    panneauMainIAPlie ? "▸" : "▾";
}

// Affiche « Manche N / M » dans la barre supérieure quand le match compte
// plusieurs manches (issue #203) ; reste masqué pour une partie d'une seule
// manche (comportement par défaut, barre inchangée).
function rafraichirIndicateurManche() {
  const el = document.getElementById("indicateur-manche");
  if (!el) return;
  const nbManches = (etat.config && etat.config.nb_manches) || 1;
  const numero = etat.manche_numero || 1;
  if (nbManches > 1) {
    el.textContent = "Manche " + numero + " / " + nbManches;
    el.hidden = false;
  } else {
    el.textContent = "";
    el.hidden = true;
  }
}

// Jeu automatique du tour de l'IA (issue #126, réglage "Jouer automatiquement
// le tour de l'ordinateur") : dès que c'est le tour d'une IA, programme son
// coup après une latence d'environ 1 s (pour ne pas paraître brusque). Le
// bouton « Jouer » manuel est masqué pendant ce temps (issue #129, voir
// rafraichirFichesJoueurs) : plus de risque de double déclenchement.
function verifierAutoIA() {
  if (!etat || etat.manche_terminee || !joueurCourantEstIA()) {
    indexAutoIAProgramme = null;
    return;
  }
  if (!(etat.config && etat.config.ia_auto)) return;
  if (indexAutoIAProgramme === etat.index_joueur_actuel) return; // déjà programmé
  indexAutoIAProgramme = etat.index_joueur_actuel;
  setTimeout(() => {
    const btnIA = document.querySelector(".btn-jouer-ia");
    if (btnIA && btnIA.disabled) return; // déjà déclenché manuellement entre-temps
    if (etat && !etat.manche_terminee && joueurCourantEstIA()) jouerIA();
  }, 1000);
}

function rafraichirFichesJoueurs() {
  const cont = document.getElementById("fiches-joueurs");
  cont.innerHTML = "";
  const idxH = indexHumain();
  etat.joueurs.forEach((j, i) => {
    const fiche = document.createElement("div");
    fiche.className = "fiche-joueur" +
      (i === etat.index_joueur_actuel ? " actif" : "");

    // Avatar : index explicite s'il existe (choisi à l'accueil), sinon avatar
    // stable accordé au genre du prénom (parties reprises sans avatar_index).
    const nomFichierAvatar = j.avatar_index != null
      ? avatarPour(j.avatar_index)
      : avatarStablePourPrenom(j.nom);
    const av = elementAvatar(nomFichierAvatar, "avatar-fiche");
    fiche.appendChild(av);

    const info = document.createElement("div");
    info.className = "info-fiche";
    const nom = document.createElement("div");
    nom.className = "nom-fiche";
    nom.textContent = j.nom;
    if (j.est_ia && j.niveau) {
      const bn = document.createElement("span");
      bn.className = "badge-niveau";
      bn.textContent = j.niveau;
      nom.appendChild(bn);
    }
    info.appendChild(nom);

    const meta = document.createElement("div");
    meta.className = "meta-fiche";
    const nbT = (j.chevalet || []).length;
    const sm = j.score_manche || 0;
    meta.textContent = "🁢 " + nbT + " tuiles" +
      (sm !== 0 ? " · " + (sm >= 0 ? "+" : "") + sm + " pts" : "");
    info.appendChild(meta);
    fiche.appendChild(info);

    if (i === idxH && i === etat.index_joueur_actuel && !etat.manche_terminee) {
      const badge = document.createElement("span");
      badge.className = "badge-actif";
      badge.textContent = "▶ À vous";
      fiche.appendChild(badge);
    }
    // Tour d'une IA : bouton « Jouer » pour déclencher son coup manuellement.
    // Masqué quand le réglage « Jouer automatiquement le tour de l'ordinateur »
    // (issue #126) est actif : le coup se déclenche déjà tout seul, et laisser
    // le bouton cliquable créerait une concurrence avec ce déclenchement
    // automatique (issue #129) — inutile puisqu'il n'a alors aucun sens.
    const iaAuto = !!(etat.config && etat.config.ia_auto);
    if (j.est_ia && i === etat.index_joueur_actuel && !etat.manche_terminee && !iaAuto) {
      const btnIA = document.createElement("button");
      btnIA.className = "btn-jouer-ia";
      btnIA.textContent = "Jouer";
      btnIA.addEventListener("click", jouerIA);
      fiche.appendChild(btnIA);
    }
    cont.appendChild(fiche);
  });
}

function rafraichirPlateau() {
  const zone = document.getElementById("zone-plateau");
  zone.innerHTML = "";
  const tuileSel = tuileSelectionnee !== null;
  // Mode « insertion ciblée » (issue #47) : quand le tapis est manipulable et
  // qu'une tuile de la main est prête, on ne déballe les zones d'insertion que
  // sur la SEULE combinaison ciblée (comboActive). Les autres restent en rendu
  // normal, cliquables pour devenir la cible.
  const modeCible = tapisManipulable() && tuileSel;
  plateauLocal.forEach((combo, idxCombo) => {
    const groupe = document.createElement("div");
    groupe.className = "groupe-combinaison";
    // Combinaison devenue invalide (<3 tuiles) suite à une manipulation, ou
    // signalée invalide par le dernier contrôle serveur (issue #136) :
    // signalée en rouge jusqu'à ce que le joueur la complète/corrige ou annule.
    const estSignaleeInvalide = combosInvalidesSignatures.includes(signatureCombo(combo));
    if (combo.length < 3 || estSignaleeInvalide) groupe.classList.add("combi-invalide");
    // Surlignage de la combinaison en cours de construction par l'animation
    // du coup IA (issue #294) — voir `idsComboEnConstructionIA`.
    if (idsComboEnConstructionIA &&
        combo.some(d => idsComboEnConstructionIA.has(d.id))) {
      groupe.classList.add("combi-ia-construction");
    }

    // En mode ciblé : cette combo est-elle celle qui montre ses zones ?
    const estActive = modeCible && comboActive === idxCombo;
    if (modeCible && !estActive) {
      // Combo non ciblée : conteneur cliquable pour la désigner comme cible.
      groupe.classList.add("combo-cliquable");
      groupe.addEventListener("click", () => {
        // Fin d'un double-clic sur une tuile de CETTE combo (issue #133) :
        // le premier clic l'a déjà prise et envoyée en zone de travail ; ce
        // second clic retombe ici (la tuile d'origine a disparu du DOM) et
        // ne doit pas la recibler comme destination mais simplement
        // finaliser le dépôt déjà effectué.
        if (idxCombo === derniereTuilePriseTapis.idxCombo &&
            Date.now() - derniereTuilePriseTapis.temps < 350) {
          derniereTuilePriseTapis = { idxCombo: null, temps: 0 };
          finaliserSelectionTapis();
          return;
        }
        comboActive = idxCombo;
        rafraichirPlateau();
      });
    } else if (estActive) {
      groupe.classList.add("combo-active");
    }

    // Les zones d'insertion s'affichent : hors mode ciblé, dès qu'une tuile est
    // prête (comportement historique) ; en mode ciblé, sur la combo active seule.
    const afficherZones = modeCible ? estActive : tuileSel;

    // Position du trou (index d'insertion) laissé par un joker retiré de CETTE
    // combinaison — pour surligner en orange la zone correspondante.
    const posTrou = (trouJoker && trouJoker.combo === combo) ? trouJoker.pos : -1;

    // Zone d'extension en début de combinaison (= insertion en position 0)
    const extDebut = document.createElement("div");
    extDebut.className = "zone-ext zone-ext-debut" + (afficherZones ? "" : " masquee") +
      (posTrou === 0 ? " trou-joker" : "");
    extDebut.title = "Ajouter la tuile sélectionnée en début";
    extDebut.addEventListener("click", (e) => { e.stopPropagation(); etendreTapis(idxCombo, "debut"); });
    groupe.appendChild(extDebut);

    combo.forEach((d, idxTuile) => {
      // Zone d'insertion interne entre la tuile précédente et celle-ci
      // (position exacte = idxTuile). Uniquement quand une tuile est prête.
      if (idxTuile > 0 && afficherZones) {
        const zi = document.createElement("div");
        zi.className = "zone-ext zone-ext-interne" +
          (posTrou === idxTuile ? " trou-joker" : "");
        zi.title = "Insérer la tuile sélectionnée ici";
        zi.addEventListener("click", (e) => { e.stopPropagation(); insererTuileTapis(idxCombo, idxTuile); });
        groupe.appendChild(zi);
      }

      const el = tuileDepuisDict(d);
      // Tuile posée sur le tapis pendant le tour en cours (via les rangées de
      // pose, un « Placer », une extension ou une récupération de joker),
      // pas encore validée par « Jouer » : pourtour coloré (issue #128). Elle
      // se réarrange avec EXACTEMENT le même mécanisme que les tuiles des
      // tours précédents (ci-dessous) — seule l'avant mise-initiale (où ce
      // mécanisme n'existe pas encore) garde un retour direct vers la main.
      // Parmi ces tuiles du tour, celles qui étaient déjà sur le tapis avant
      // ce tour et ont simplement été déplacées/réorganisées (tuilesOrigineTapis)
      // reçoivent un pourtour bleu plutôt que vert, pour les distinguer des
      // tuiles réellement nouvelles issues de la main (issue #136).
      const estCeTour = tuilesCeTour.includes(d.id);
      const estDeplaceeDuTapis = tuilesOrigineTapis.includes(d.id);
      if (estDeplaceeDuTapis) el.classList.add("deplacee-tapis");
      else if (estCeTour) el.classList.add("ce-tour");

      // Détecteur de double-clic (issue #103/#133) : attaché à TOUTE tuile
      // manipulable, quel que soit le mode, AVANT le handler de clic simple
      // ci-dessous. Au 1er clic, il ne fait qu'enregistrer l'id/horodatage et
      // laisse le clic simple suivre son cours normal. Au 2e clic (même id,
      // moins de 350 ms : fiable même si le re-rendu a remplacé l'élément DOM,
      // puisqu'on compare une donnée du modèle, pas une référence DOM), il
      // coupe le clic simple (stopImmediatePropagation) et prend la tuile
      // directement, puis finalise (pas de sélection/fantôme en attente).
      // Seule exception : la branche « prise immédiate » plus bas, où le clic
      // simple retire déjà la tuile du DOM — dans ce cas, le 2e clic du geste
      // ne retombe plus sur cette tuile et est géré séparément (voir le
      // conteneur « combo-cliquable » ci-dessus).
      if (tapisManipulable()) {
        el.addEventListener("click", (e) => {
          const maintenant = Date.now();
          if (dernierClicTapis.id === d.id &&
              maintenant - dernierClicTapis.temps < 350) {
            e.stopImmediatePropagation();
            if (activationCombinaisonDifferee) {
              clearTimeout(activationCombinaisonDifferee);
              activationCombinaisonDifferee = null;
            }
            dernierClicTapis = { id: null, temps: 0 };
            prendreTuileTapis(idxCombo, idxTuile);
            finaliserSelectionTapis();
            return;
          }
          dernierClicTapis = { id: d.id, temps: maintenant };
        });
      }

      if (!tapisManipulable() && estCeTour) {
        // Avant la mise initiale, le réarrangement façon tapis n'est pas
        // encore proposé (tapisManipulable() faux) : seule la reprise directe
        // vers la main reste disponible pour ces tuiles.
        el.addEventListener("click", (e) => { e.stopPropagation(); reprendreTuile(d.id); });
      } else if (modeCible) {
        // Insertion ciblée : sur la combo active, cliquer une tuile insère la
        // tuile sélectionnée AVANT elle — SAUF si la tuile ciblée est un
        // joker que la tuile de la main sélectionnée remplace exactement :
        // dans ce cas, c'est un échange (retrait du joker, insertion de la
        // tuile à sa place, joker libéré attaché au curseur), pas un simple
        // ajout à côté (#143, suite #137 : cette branche « modeCible », ajoutée
        // par #47 après la récupération de joker originale, est toujours
        // évaluée avant l'ancienne branche « joker-recuperable » plus bas, qui
        // de ce fait ne peut en réalité jamais s'exécuter pendant son propre
        // tour — tapisManipulable() y est alors systématiquement vrai).
        // L'échange est proposé dès le PREMIER clic, même si la combo n'est
        // pas encore active (#146, suite #143 qui ne le proposait qu'une fois
        // la combo activée) : activer une combo insère les zones d'extension
        // internes (afficherZones), ce qui décale horizontalement les tuiles
        // suivantes — un second clic de l'utilisateur au même endroit (geste
        // naturel pour « cliquer deux fois sur le joker ») rate alors sa
        // cible et retombe sur la tuile voisine, d'où l'ajout à côté au lieu
        // de l'échange, constaté sur un groupe où le joker n'est pas en tête.
        const tuileSelDict = trouverDictTuile(tuileSelectionnee);
        const estEchangeJoker = d.est_joker && tuileSelDict &&
          chevaletLocal.some((t) => t.id === tuileSelDict.id) &&
          peutRemplacerJoker(tuileSelDict, valeurJokerDansCombo(combo, idxTuile));
        if (estEchangeJoker) {
          el.classList.add("tapis-manipulable", "joker-recuperable");
          el.addEventListener("click", (e) => {
            e.stopPropagation();
            tenterRecupererJoker(idxCombo, idxTuile, d);
          });
        } else if (estActive) {
          el.classList.add("tapis-manipulable");
          el.addEventListener("click", (e) => {
            e.stopPropagation();
            insererTuileTapis(idxCombo, idxTuile);
          });
        } else {
          // Combo non active et sans échange possible pour cette tuile (issue
          // #156, même cause que le commentaire #146 ci-dessus mais pour la
          // prise directe d'une tuile plutôt que l'échange d'un joker) : un
          // clic ici active normalement la combo comme cible via le conteneur
          // « combo-cliquable » (bulle), ce qui révèle ses zones d'insertion
          // et décale les tuiles suivantes. Si ce clic est en réalité le 1er
          // d'un double-clic visant à PRENDRE cette tuile précise (ex. un
          // joker fraîchement libéré en bout de combinaison), le 2e clic — visé
          // aux mêmes coordonnées écran — rate alors sa cible décalée et
          // atterrit sur une zone d'insertion ou une tuile voisine : la prise
          // échoue de façon intermittente selon la position de la tuile dans
          // sa combinaison. On coupe la remontée au conteneur et on diffère
          // l'activation de 350 ms (durée de la fenêtre de double-clic) ; le
          // détecteur ci-dessus annule ce délai dès qu'il détecte le 2e clic.
          el.addEventListener("click", (e) => {
            e.stopPropagation();
            activationCombinaisonDifferee = setTimeout(() => {
              activationCombinaisonDifferee = null;
              comboActive = idxCombo;
              rafraichirPlateau();
            }, 350);
          });
        }
      } else if (tapisManipulable()) {
        // Tapis manipulable (aucune tuile prête) : toute tuile peut être « prise »
        // (dès le 1er clic, elle rejoint directement la zone de travail active,
        // voir prendreTuileTapis). Un double-clic produit donc déjà ce résultat
        // dès son premier clic ; le second clic du geste, lui, retombe sur la
        // combinaison source (la tuile d'origine a disparu du DOM) et est
        // intercepté par le handler du conteneur ci-dessus (issue #133).
        el.classList.add("tapis-manipulable");
        el.addEventListener("click", () => {
          derniereTuilePriseTapis = { idxCombo, temps: Date.now() };
          prendreTuileTapis(idxCombo, idxTuile);
        });
      }
      groupe.appendChild(el);
    });

    // Zone d'extension en fin de combinaison (= insertion en fin)
    const extFin = document.createElement("div");
    extFin.className = "zone-ext zone-ext-fin" + (afficherZones ? "" : " masquee") +
      (posTrou === combo.length ? " trou-joker" : "");
    extFin.title = "Ajouter la tuile sélectionnée en fin";
    extFin.addEventListener("click", (e) => { e.stopPropagation(); etendreTapis(idxCombo, "fin"); });
    groupe.appendChild(extFin);

    zone.appendChild(groupe);
  });
}

// Rendu de la zone de travail (2 zones de pose, issue #128)
function rafraichirZoneTravail() {
  const tuileSel = tuileSelectionnee !== null;
  travail.forEach((rangee, i) => {
    const cont = document.querySelector(`.rangee-tuiles[data-rangee="${i}"]`);
    const wrap = document.querySelector(`.rangee-travail[data-rangee="${i}"]`);
    const ind  = document.querySelector(`.rangee-indicateur[data-rangee="${i}"]`);
    if (!cont || !wrap) return;
    cont.innerHTML = "";
    wrap.classList.toggle("active", i === rangeeActive);
    wrap.classList.toggle("non-vide", rangee.length > 0);
    // Rangée signalée invalide par le dernier contrôle serveur (issue #136),
    // tant que son contenu n'a pas changé depuis (voir signatureCombo).
    wrap.classList.toggle("combi-invalide",
      combosInvalidesSignatures.includes(signatureCombo(rangee)));
    if (ind) ind.classList.toggle("actif", i === rangeeActive);
    // Zone d'insertion avant la première tuile (position 0), visible quand une
    // tuile est prête à être posée. Même système que sur le tapis (issue #27).
    if (tuileSel && rangee.length > 0) cont.appendChild(zoneInsertionRangee(i, 0));
    rangee.forEach((d, idx) => {
      const el = tuileDepuisDict(d);
      // Tuile prise sur le tapis ce tour (déplacement) : pourtour bleu plutôt
      // que vert, pour la distinguer d'une tuile venant réellement de la main
      // ce tour-ci (issue #136).
      el.classList.add(tuilesOrigineTapis.includes(d.id) ? "deplacee-tapis" : "ce-tour");
      if (d.id === tuileSelectionnee) el.classList.add("selectionnee");
      el.addEventListener("click", (e) => {
        e.stopPropagation();
        // Tuile prête (autre que celle-ci) : cliquer une tuile de la rangée
        // insère la tuile sélectionnée AVANT elle (miroir du tapis, issue #27).
        if (tuileSel && d.id !== tuileSelectionnee) insererTuileRangee(i, idx);
        else reprendreTuileRangee(d.id, i);
      });
      cont.appendChild(el);
      // Zone d'insertion après cette tuile (= avant la suivante, ou en fin de
      // rangée pour la dernière — l'ancien clic-sur-rangée reste en secours).
      if (tuileSel) cont.appendChild(zoneInsertionRangee(i, idx + 1));
    });
  });
}

// Crée une zone d'insertion (style .zone-ext-interne, 20px) pour la rangée de
// travail `indexRangee` à la position `pos`. Clic → insère la tuile
// sélectionnée à cette position exacte via splice().
function zoneInsertionRangee(indexRangee, pos) {
  const zi = document.createElement("div");
  zi.className = "zone-ext zone-ext-interne";
  zi.title = "Insérer la tuile sélectionnée ici";
  zi.addEventListener("click", (e) => {
    e.stopPropagation();
    insererTuileRangee(indexRangee, pos);
  });
  return zi;
}

// Réconcilie l'ordre local avec le contenu serveur après une action :
// conserve l'ordre local des tuiles encore présentes, retire celles jouées,
// et ajoute en fin les tuiles nouvellement piochées.
function reconcilierChevalet() {
  const serveur = (etat.joueurs[indexHumain()].chevalet) || [];
  const parId = new Map(serveur.map((d) => [d.id, d]));
  const nouveau = [];
  chevaletLocal.forEach((d) => {
    if (parId.has(d.id)) { nouveau.push(parId.get(d.id)); parId.delete(d.id); }
  });
  parId.forEach((d) => nouveau.push(d)); // tuiles piochées → en fin
  chevaletLocal = nouveau;
}

// Repart de l'ordre serveur (init, annulation, nouvelle manche).
function reinitChevaletLocal() {
  chevaletLocal = clone(etat.joueurs[indexHumain()].chevalet || []);
}

function rafraichirChevalet() {
  const chev = document.getElementById("chevalet");
  chev.innerHTML = "";
  const tuiles = chevaletLocal;
  const drag = modeReorgReglage() === "drag";
  tuiles.forEach((d) => {
    const el = tuileDepuisDict(d);
    if (d.id === tuileSelectionnee) el.classList.add("selectionnee");
    if (reorgSource !== null) {
      // Un échange est en cours : la source est surlignée, les autres sont cibles
      if (d.id === reorgSource) el.classList.add("source-reorg");
      else el.classList.add("cible-reorg");
    }
    if (drag) brancherDragChevalet(el, d);
    else brancherAppuiLongChevalet(el, d);
    chev.appendChild(el);
  });
  for (let i = tuiles.length; i < 14; i++) {
    const vide = document.createElement("div");
    vide.className = "emplacement-vide";
    // En mode glisser-déposer, un emplacement vide accepte une tuile → fin de rangée
    if (drag) brancherDropFin(vide);
    chev.appendChild(vide);
  }
  majHintChevalet();
}

// Indice discret sous le chevalet : rappelle le geste de réorganisation selon
// le mode réglé, et disparaît dès qu'une réorganisation est en cours.
function majHintChevalet() {
  const hint = document.getElementById("chevalet-hint");
  if (!hint) return;
  const drag = modeReorgReglage() === "drag";
  const reorgEnCours = reorgSource !== null || dragSourceId !== null;
  hint.textContent = drag
    ? "Glissez les tuiles pour les réordonner"
    : "Cliquez sur une tuile puis sur sa destination";
  hint.classList.toggle("masque", reorgEnCours);
}

// Mode de réorganisation choisi dans les réglages : "clic" (appui long + clic)
// ou "drag" (glisser-déposer). Repli sur "clic" si non défini.
function modeReorgReglage() {
  return (etat && etat.config && etat.config.mode_reorg) || "clic";
}

// Handler courant du bouton Piocher/Passer fusionné (issue #28). Mémorisé
// pour pouvoir retirer l'ancien écouteur avant d'en ajouter un nouveau.
let handlerBoutonPioche = null;

function rafraichirBoutons() {
  const aPose = tuilesCeTour.length > 0;
  const piocheVide = (etat.pioche || []).length === 0;
  const monTour = estMonTour();
  document.getElementById("btn-annuler").disabled = !aPose;
  document.getElementById("btn-jouer").disabled = !aPose || !monTour;
  // Bouton Piocher/Passer fusionné : devient « Passer » quand la pioche est
  // vide et que c'est mon tour, sinon reste « Piocher » (issue #28).
  const btnPiocher = document.getElementById("btn-piocher");
  const passerMode = piocheVide && monTour;
  const handler = passerMode ? onPasser : onPiocher;
  btnPiocher.textContent = passerMode ? "⏭ Passer" : "⬇ Piocher";
  btnPiocher.disabled = aPose || !monTour;
  // Retirer l'ancien écouteur avant d'ajouter le nouveau pour éviter les doublons.
  if (handlerBoutonPioche) {
    btnPiocher.removeEventListener("click", handlerBoutonPioche);
  }
  btnPiocher.addEventListener("click", handler);
  handlerBoutonPioche = handler;
}

// Active/désactive le bouton de rejeu selon le TOUT DERNIER coup de l'IA,
// quel qu'il soit (issue #144, remplace l'ancienne liste "Derniers coups").
// Seule une vraie pose peut être rejouée en animation ; une pioche ou un
// passage n'ont rien à rejouer, le bouton reste désactivé mais affiche quand
// même fidèlement la nature de ce dernier coup (issue #157 : avant ce
// correctif, une pioche/passe laissait affiché le rejeu d'une ancienne pose).
function rafraichirBoutonRejouerIA() {
  const btn = document.getElementById("btn-rejouer-coup-ia");
  const divResume = document.getElementById("resume-coup-ia");
  const btnPasAPas = document.getElementById("btn-pas-a-pas-coup-ia");
  if (!btn) return;
  const coup = etat.dernier_coup_ia;
  if (!coup) {
    btn.disabled = true;
    btn.textContent = "▶ Dernier coup joué par l'ordinateur";
    if (divResume) divResume.hidden = true;
    resumeCoupIaTexteMasque = null;
    if (btnPasAPas) { btnPasAPas.hidden = true; btnPasAPas.disabled = true; }
    return;
  }
  // Compat anciennes parties sauvegardées (avant #157) : le champ "type"
  // n'existait pas encore et le coup mémorisé n'était alors jamais qu'une
  // pose.
  const type = coup.type || "pose";
  if (type === "pose") {
    btn.disabled = false;
    btn.textContent = "▶ Dernier coup joué par " + coup.nom;
  } else if (type === "piocher") {
    btn.disabled = true;
    btn.textContent = "⬇ " + coup.nom + " a pioché";
  } else {
    btn.disabled = true;
    btn.textContent = "⏭ " + coup.nom + " a passé son tour";
  }

  // Résumé écrit (issue #189) : calculé côté Python (moteur/description_
  // coup.py) au moment du coup, simplement affiché ici — absent pour une
  // pioche/un passage (rien à résumer), ou pour une partie reprise d'avant
  // #189 (champ "resume" alors absent du dict persisté).
  // Masquage (issue #287) : identifié par le TEXTE du résumé (et non par
  // l'identité de l'objet "coup", recréé à chaque rafraîchissement même
  // sans nouveau coup de l'IA) — tant que le même texte est affiché, le
  // masquage posé par le joueur reste actif ; un texte différent (nouveau
  // coup de l'IA) le lève automatiquement.
  const texteResume = (type === "pose" && coup.resume) || "";
  const texteResumeEl = document.getElementById("texte-resume-coup-ia");
  if (divResume && texteResumeEl) {
    texteResumeEl.textContent = texteResume;
    const masque = texteResume !== "" && texteResume === resumeCoupIaTexteMasque;
    divResume.hidden = !texteResume || masque;
    if (!texteResume) resumeCoupIaTexteMasque = null;
  }

  // Bouton « Pas à pas » (issue #189/#191, critère revu #207) : visible dès
  // que le coup déplace au moins une tuile du plateau OU modifie au moins deux
  // combinaisons (défaites/modifiées, échanges de tuiles identiques ignorés).
  // Un coup qui ne fait qu'ajouter des tuiles de la main à une seule
  // combinaison, ou en créer, reste sans bouton (seul le rejeu animé).
  const afficherPasAPas = type === "pose" && coupMeriteePasAPas(coup);
  if (btnPasAPas) {
    btnPasAPas.hidden = !afficherPasAPas;
    btnPasAPas.disabled = !afficherPasAPas;
  }

  // Outils de signalement (issue #299), outils de TEST jamais visibles pour
  // un joueur ordinaire : affichés seulement si etat.config.outils_signalement
  // est vrai (réglage caché, clé config.json distincte de "voir_main_ia" —
  // voir reglages.py) ET que le bouton « Pas à pas » lui-même est affiché
  // (ces outils vivent à l'intérieur de son overlay, voir jeu.html).
  const divOutils = document.getElementById("outils-signalement-coup-ia");
  if (divOutils) {
    divOutils.hidden = !(afficherPasAPas &&
      !!(etat.config && etat.config.outils_signalement));
  }
}

// Décide si le bouton « Pas à pas » doit apparaître pour ce coup (issue #207).
// S'appuie sur coup.mesure (calculée côté Python, moteur/description_coup.py).
// Repli pour les parties sauvegardées avant #207 (mesure absente) : ancien
// critère sur le nombre de changements condensés (>= 2).
function coupMeriteePasAPas(coup) {
  if (!coup) return false;
  const m = coup.mesure;
  if (m) {
    return (m.nb_tuiles_plateau_deplacees || 0) >= 1 ||
           (m.nb_combinaisons_modifiees || 0) >= 2;
  }
  return nbChangementsPasAPas(coup.etapes || []) >= 2;
}

// ------------------------------------------------------------ sélection / placement
function selectionnerTuile(id) {
  tuileSelectionnee = (tuileSelectionnee === id) ? null : id;
  // Toute (dé)sélection remet la cible d'insertion à zéro : le joueur devra
  // (re)cliquer une combinaison pour dérouler ses zones d'insertion (issue #47).
  comboActive = null;
  rafraichirChevalet();
  rafraichirPlateau(); // afficher/masquer les zones d'extension du tapis
  // Afficher/masquer les zones d'insertion internes des rangées de travail
  // (sinon une tuile sélectionnée reste insérable seulement en fin de rangée,
  // issue #127).
  rafraichirZoneTravail();
  majFantome(); // (dé)sélection → crée / détruit le fantôme (issue #50)
}

// -------------------------------------------- réorganisation par appui long
// Un appui maintenu 500 ms sur une tuile du chevalet active le mode réorg pour
// cette tuile (reorgSource) ; un appui court reste une sélection normale.
function brancherAppuiLongChevalet(el, d) {
  el.addEventListener("pointerdown", () => demarrerAppuiLong(d));
  el.addEventListener("pointerup", () => finAppuiLong(d));
  el.addEventListener("pointerleave", annulerAppuiLong);
  el.addEventListener("pointercancel", annulerAppuiLong);
}

function demarrerAppuiLong(d) {
  if (!estMonTour()) return; // pas de réorg hors du tour (issue #96)
  annulerAppuiLong();
  appuiLong.id = d.id;
  appuiLong.declenche = false;
  appuiLong.timer = setTimeout(() => {
    appuiLong.declenche = true;
    // Active (ou désactive si déjà source) la réorg pour cette tuile.
    reorgSource = (reorgSource === d.id) ? null : d.id;
    rafraichirChevalet();
  }, 500);
}

function annulerAppuiLong() {
  if (appuiLong.timer) { clearTimeout(appuiLong.timer); appuiLong.timer = null; }
}

function finAppuiLong(d) {
  const declenche = appuiLong.declenche;
  annulerAppuiLong();
  appuiLong.declenche = false;
  // Appui long déjà traité (réorg activée) : ne pas déclencher le clic normal.
  if (declenche) return;
  onClickTuileChevalet(d);
}

// -------------------------------------------- réorganisation par glisser-déposer
function brancherDragChevalet(el, d) {
  el.draggable = true;
  el.addEventListener("dragstart", (e) => {
    if (!estMonTour()) { e.preventDefault(); return; } // pas de réorg hors tour (issue #96)
    dragSourceId = d.id;
    if (e.dataTransfer) {
      e.dataTransfer.effectAllowed = "move";
      try { e.dataTransfer.setData("text/plain", d.id); } catch (_) {}
    }
    el.classList.add("drag-en-cours");
    majHintChevalet();
  });
  el.addEventListener("dragend", () => {
    dragSourceId = null;
    el.classList.remove("drag-en-cours");
    majHintChevalet();
  });
  el.addEventListener("dragover", (e) => {
    e.preventDefault();
    if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
    el.classList.add("drag-survol");
  });
  el.addEventListener("dragleave", () => el.classList.remove("drag-survol"));
  el.addEventListener("drop", (e) => {
    e.preventDefault();
    el.classList.remove("drag-survol");
    const src = dragSourceId ||
      (e.dataTransfer ? e.dataTransfer.getData("text/plain") : null);
    deplacerTuileChevalet(src, d.id);
  });
  // Un clic simple (sans glisser) conserve la sélection normale.
  el.addEventListener("click", () => onClickTuileChevalet(d));
}

// Emplacement vide : cible de dépôt qui envoie la tuile glissée en fin de chevalet.
function brancherDropFin(el) {
  el.addEventListener("dragover", (e) => { e.preventDefault(); });
  el.addEventListener("drop", (e) => {
    e.preventDefault();
    const src = dragSourceId ||
      (e.dataTransfer ? e.dataTransfer.getData("text/plain") : null);
    deplacerTuileChevalet(src, null);
  });
}

// Déplace la tuile `idSource` juste avant `idCible` dans chevaletLocal.
// Si `idCible` est null, la tuile est placée en fin de chevalet.
function deplacerTuileChevalet(idSource, idCible) {
  if (!idSource || idSource === idCible) return;
  const iS = chevaletLocal.findIndex((t) => t.id === idSource);
  if (iS < 0) return;
  const [d] = chevaletLocal.splice(iS, 1);
  if (idCible === null) {
    chevaletLocal.push(d);
  } else {
    const iC = chevaletLocal.findIndex((t) => t.id === idCible);
    if (iC < 0) chevaletLocal.push(d);
    else chevaletLocal.splice(iC, 0, d);
  }
  rafraichirChevalet();
}

// Clic sur une tuile du chevalet : échange (réorg en cours) OU sélection pour pose
function onClickTuileChevalet(d) {
  // Hors du tour du joueur humain, aucune sélection/manipulation de tuile n'est
  // permise, comme les boutons d'action déjà désactivés (issue #96).
  if (!estMonTour()) return;
  if (reorgSource !== null) {
    // réorganisation : clic sur une seconde tuile → échange
    if (d.id === reorgSource) { reorgSource = null; rafraichirChevalet(); return; }
    // Échanger les deux tuiles dans le chevalet
    const chev = chevaletLocal;
    const iA = chev.findIndex((t) => t.id === reorgSource);
    const iB = chev.findIndex((t) => t.id === d.id);
    if (iA >= 0 && iB >= 0) [chev[iA], chev[iB]] = [chev[iB], chev[iA]];
    reorgSource = null;
    rafraichirChevalet();
    return;
  }
  // comportement normal : un clic sélectionne, un double-clic pose directement.
  // Détection manuelle du double-clic : le re-rendu du chevalet remplace les
  // éléments DOM à chaque clic, donc l'événement natif « dblclick » n'est pas
  // fiable. On compare l'id de la tuile et l'horodatage du clic précédent.
  const maintenant = Date.now();
  if (dernierClicChevalet.id === d.id &&
      maintenant - dernierClicChevalet.temps < 350) {
    dernierClicChevalet = { id: null, temps: 0 };
    poserTuileDirectement(d);
    return;
  }
  dernierClicChevalet = { id: d.id, temps: maintenant };
  selectionnerTuile(d.id);
}

// Double-clic sur une tuile du chevalet : la placer directement dans la rangée
// active (rangeeActive vaut 0 par défaut si aucune n'a été activée).
function poserTuileDirectement(d) {
  tuileSelectionnee = d.id;
  placerTuileDansRangee(); // gère lui-même le blocage « pas votre tour »
}

function retirerDuChevalet(id) {
  const chev = chevaletLocal;
  const i = chev.findIndex((t) => t.id === id);
  if (i < 0) return null;
  return chev.splice(i, 1)[0];
}

// Depuis l'issue #14, chevaletLocal est un clone distinct du chevalet serveur
// (etat.joueurs[indexHumain()].chevalet). Les deux doivent rester synchronisés
// pendant le tour : sinon le compteur de tuiles de la fiche joueur (qui lit le
// chevalet serveur) se désynchronise. Ces helpers gardent le chevalet serveur
// en phase quand une tuile est déplacée vers/depuis le tapis.
function retirerDuChevaletServeur(id) {
  const chev = etat && etat.joueurs[indexHumain()] &&
    etat.joueurs[indexHumain()].chevalet;
  if (!chev) return;
  const i = chev.findIndex((t) => t.id === id);
  if (i >= 0) chev.splice(i, 1);
}

function rendreAuChevaletServeur(d) {
  const chev = etat && etat.joueurs[indexHumain()] &&
    etat.joueurs[indexHumain()].chevalet;
  if (!chev || !d) return;
  if (!chev.some((t) => t.id === d.id)) chev.push(d);
}

// Remet une tuile reprise dans chevaletLocal : à sa place triée si « Tri
// automatique » est actif (issue #251, comme une tuile piochée via
// insererTrie), sinon en fin de chevalet comme avant. Partagé par tous les
// chemins de retour au chevalet (zone de pose, tapis, vidage de rangée).
function rendreAuChevaletLocal(d) {
  if (triAutoActif) insererTrie(d);
  else chevaletLocal.push(d);
}

// Retire et retourne une tuile « plaçable » par id, qu'elle soit sur le
// chevalet ou déjà dans une rangée de travail (cas du mode tapis, où une tuile
// prise sur le tapis transite par la zone de travail avant d'être déplacée).
// Retourne { d, source: "chevalet"|"travail" } ou null.
function prelevereTuilePlacable(id) {
  const iC = chevaletLocal.findIndex((t) => t.id === id);
  if (iC >= 0) return { d: chevaletLocal.splice(iC, 1)[0], source: "chevalet" };
  for (let r = 0; r < travail.length; r++) {
    const iT = travail[r].findIndex((t) => t.id === id);
    if (iT >= 0) return { d: travail[r].splice(iT, 1)[0], source: "travail" };
  }
  return null;
}

// ------------------------------------------------------------ zone de travail
// Rendre une rangée active
function activerRangee(index) {
  rangeeActive = index;
  rafraichirZoneTravail();
}

// Placer la tuile sélectionnée du chevalet dans la rangée active
function placerTuileDansRangee() {
  if (tuileSelectionnee === null) return;
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  const info = prelevereTuilePlacable(tuileSelectionnee);
  if (!info) return;
  travail[rangeeActive].push(info.d);
  // Une tuile venant du chevalet devient « posée ce tour » ; une tuile déjà
  // en zone de travail (déplacement entre rangées) y figure déjà.
  if (info.source === "chevalet") tuilesCeTour.push(info.d.id);
  tuileSelectionnee = null;
  detruireFantome(); // tuile posée → le fantôme disparaît (issue #50)
  rafraichirZoneTravail();
  rafraichirPlateau(); // masquer les zones d'extension
  rafraichirChevalet();
  rafraichirBoutons();
}

// Insérer la tuile sélectionnée à une position exacte `pos` d'une rangée de
// travail. Miroir de placerTuileDansRangee() mais via splice() : sert les zones
// d'insertion internes et le clic direct sur une tuile de la rangée (issue #31).
function insererTuileRangee(indexRangee, pos) {
  if (tuileSelectionnee === null) return;
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  rangeeActive = indexRangee;
  // Si la tuile sélectionnée est déjà dans CETTE rangée avant `pos` (déplacement
  // interne d'une tuile prise sur le tapis), son retrait décale les index.
  const jSel = travail[indexRangee].findIndex((t) => t.id === tuileSelectionnee);
  const info = prelevereTuilePlacable(tuileSelectionnee);
  if (!info) return;
  const posEff = (jSel >= 0 && jSel < pos) ? pos - 1 : pos;
  travail[indexRangee].splice(posEff, 0, info.d);
  // Une tuile venant du chevalet devient « posée ce tour » ; une tuile déjà en
  // zone de travail (déplacement) y figure déjà.
  if (info.source === "chevalet") tuilesCeTour.push(info.d.id);
  tuileSelectionnee = null;
  detruireFantome(); // tuile posée → le fantôme disparaît (issue #50)
  rafraichirZoneTravail();
  rafraichirPlateau(); // masquer les zones d'extension
  rafraichirChevalet();
  rafraichirBoutons();
}

// Clic sur une tuile d'une rangée.
// - Tuile prise sur le tapis : on la (dé)sélectionne pour pouvoir la déplacer
//   vers une extension du tapis ou une autre rangée (jamais vers le chevalet :
//   elle n'appartient pas au joueur).
// - Tuile du chevalet : retour au chevalet comme auparavant.
function reprendreTuileRangee(id, indexRangee) {
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  const i = travail[indexRangee].findIndex((t) => t.id === id);
  if (i < 0) return;
  if (tuilesOrigineTapis.includes(id)) {
    tuileSelectionnee = (tuileSelectionnee === id) ? null : id;
    rafraichirZoneTravail();
    rafraichirPlateau();
    rafraichirChevalet();
    majFantome(); // (dé)sélection d'une tuile du tapis (issue #50)
    return;
  }
  const d = travail[indexRangee].splice(i, 1)[0];
  rendreAuChevaletLocal(d); // tri auto si actif (issue #251)
  rendreAuChevaletServeur(d); // symétrie avec etendreTapis/insererTuileTapis (#138)
  tuilesCeTour = tuilesCeTour.filter((x) => x !== id);
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
}

// Placer les tuiles d'une zone de pose sur le tapis, SANS valider le tour
// (issue #128) : elles rejoignent plateauLocal comme une nouvelle combinaison,
// visuellement distinguée par leur pourtour coloré (classe "ce-tour", déjà
// posée par tuilesCeTour) et dès lors réarrangeables avec le mécanisme du
// tapis — y compris en les combinant avec d'autres tuiles du tour en cours.
// Rien n'est envoyé au serveur ici : seul « Jouer » valide définitivement.
function placerRangee(index) {
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  const tuiles = travail[index];
  if (tuiles.length === 0) return;
  plateauLocal.push(tuiles);
  travail[index] = [];
  // La tuile sélectionnée, si elle vient de cette rangée, n'existe plus en
  // zone de pose (elle est désormais sur le tapis) : désélectionner.
  if (tuiles.some((t) => t.id === tuileSelectionnee)) tuileSelectionnee = null;
  comboActive = null;
  trouJoker = null;
  detruireFantome();
  rafraichirPlateau();
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
}

// Vider une rangée → retour des tuiles au chevalet. Les tuiles prises sur le
// tapis n'appartiennent pas au joueur : elles restent dans la rangée (seul
// « Annuler » remet le tapis dans son état de début de tour).
function viderRangee(index) {
  const restants = [];
  travail[index].forEach((d) => {
    if (tuilesOrigineTapis.includes(d.id)) {
      restants.push(d);
    } else {
      rendreAuChevaletLocal(d); // tri auto si actif (issue #251)
      tuilesCeTour = tuilesCeTour.filter((id) => id !== d.id);
    }
  });
  travail[index] = restants;
  if (restants.length > 0 && tuileSelectionnee === null) {
    toast("Tuiles du tapis : utilisez « Annuler » pour tout remettre");
  }
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
}

// ------------------------------------------------------------ extension du tapis
// Ajouter la tuile sélectionnée à l'extrémité d'une combinaison du tapis
function etendreTapis(idxCombo, position) {
  if (tuileSelectionnee === null) return;
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  const info = prelevereTuilePlacable(tuileSelectionnee);
  if (!info) return;
  const d = info.d;
  if (info.source === "chevalet") {
    // Retirer la tuile des DEUX vues du chevalet (locale + serveur) pour éviter
    // la désynchronisation introduite à l'issue #14.
    retirerDuChevaletServeur(d.id);
    tuilesCeTour.push(d.id);
  }
  // (source "travail" : la tuile figure déjà dans tuilesCeTour)
  if (position === "fin") plateauLocal[idxCombo].push(d);
  else plateauLocal[idxCombo].unshift(d);
  tuileSelectionnee = null;
  detruireFantome(); // tuile posée → le fantôme disparaît (issue #50)
  comboActive = null; // retour au rendu normal du tapis (issue #47)
  trouJoker = null; // le guidage a rempli son rôle
  rafraichirPlateau();
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
}

// Insérer la tuile sélectionnée à une position exacte `pos` d'une combinaison
// du tapis. Miroir de etendreTapis() mais via splice() : sert les zones
// d'insertion internes et le clic direct sur une tuile en mode tapis.
function insererTuileTapis(idxCombo, pos) {
  if (tuileSelectionnee === null) return;
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  const combo = plateauLocal[idxCombo];
  if (!combo) return;
  const info = prelevereTuilePlacable(tuileSelectionnee);
  if (!info) return;
  const d = info.d;
  if (info.source === "chevalet") {
    // Symétrie avec etendreTapis : retirer des deux vues du chevalet.
    retirerDuChevaletServeur(d.id);
    tuilesCeTour.push(d.id);
  }
  // (source "travail" : la tuile figure déjà dans tuilesCeTour)
  combo.splice(pos, 0, d);
  tuileSelectionnee = null;
  detruireFantome(); // tuile posée → le fantôme disparaît (issue #50)
  comboActive = null; // insertion faite → retour au rendu normal (issue #47)
  trouJoker = null; // le trou (le cas échéant) est comblé
  rafraichirPlateau();
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
}

// Reprendre une tuile ajoutée ce tour sur le tapis.
// - Tuile du chevalet posée sur le tapis → retour au chevalet.
// - Tuile prise sur le tapis (mode manipulation) → retour en zone de travail
//   et sélectionnée, prête à être redéplacée (jamais renvoyée au chevalet).
function reprendreTuile(id) {
  for (let ic = 0; ic < plateauLocal.length; ic++) {
    const combo = plateauLocal[ic];
    const i = combo.findIndex((t) => t.id === id);
    if (i < 0) continue;
    const d = combo.splice(i, 1)[0];
    if (tuilesOrigineTapis.includes(id)) {
      travail[rangeeActive].push(d);
      tuileSelectionnee = d.id;
    } else {
      rendreAuChevaletLocal(d); // tri auto si actif (issue #251)
      rendreAuChevaletServeur(d); // symétrie avec etendreTapis
      tuilesCeTour = tuilesCeTour.filter((x) => x !== id);
    }
    if (combo.length === 0) plateauLocal.splice(ic, 1);
    break;
  }
  rafraichirPlateau(); rafraichirZoneTravail(); rafraichirChevalet(); rafraichirBoutons();
  majFantome(); // la tuile reprise du tapis peut redevenir sélectionnée (issue #50)
}

// ------------------------------------------------------------ manipulation du tapis
// Prendre une tuile à l'intérieur d'une combinaison du tapis : elle quitte
// plateauLocal, entre dans tuilesCeTour, atterrit dans la rangée de travail
// active et devient sélectionnée (pour la déplacer aussitôt vers une extension
// du tapis si voulu, ou la rendre à la main si elle en vient — issue #138).
// La combinaison source vidée est retirée ; réduite à moins de 3 tuiles, elle
// reste affichée en rouge (voir rafraichirPlateau).
function prendreTuileTapis(idxCombo, idxTuile) {
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  const combo = plateauLocal[idxCombo];
  if (!combo) return;
  const d = combo[idxTuile];
  if (!d) return;
  // Une tuile déjà posée ce tour depuis la main (ex. placée sur le tapis puis
  // redéplacée au sein du tapis ce même tour) garde son origine « main » : si
  // on ne la reconnaît pas ici, elle serait marquée à tort « origine tapis »
  // et ne pourrait plus repartir en main sans « Annuler » tout le tour (#138).
  const venaitDeLaMain = tuilesCeTour.includes(d.id) &&
                         !tuilesOrigineTapis.includes(d.id);
  combo.splice(idxTuile, 1);
  if (!tuilesCeTour.includes(d.id)) tuilesCeTour.push(d.id);
  if (!venaitDeLaMain && !tuilesOrigineTapis.includes(d.id)) {
    tuilesOrigineTapis.push(d.id);
  }
  travail[rangeeActive].push(d);
  tuileSelectionnee = d.id;
  // Un joker retiré laisse un trou à mettre en évidence (guidage pour placer la
  // tuile de remplacement) ; toute autre prise efface un éventuel guidage.
  trouJoker = (d.est_joker && combo.length > 0) ? { combo, pos: idxTuile } : null;
  if (combo.length === 0) plateauLocal.splice(idxCombo, 1);
  rafraichirPlateau();
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
  majFantome(); // la tuile prise sur le tapis devient sélectionnée (issue #50)
}

// Fin d'un double-clic sur une tuile du tapis (issue #133) : le premier clic
// l'a déjà prise et déposée dans la zone de travail active via
// prendreTuileTapis (même résultat que poserTuileDirectement pour le
// chevalet). Le second clic du geste ne retombe plus sur la tuile d'origine
// (elle a quitté le DOM) mais sur sa combinaison source ; il ne doit donc pas
// la recibler comme destination, seulement nettoyer la sélection en attente
// (fantôme, cible d'insertion) pour terminer le geste en une seule interaction.
function finaliserSelectionTapis() {
  tuileSelectionnee = null;
  comboActive = null;
  trouJoker = null;
  detruireFantome();
  rafraichirPlateau();
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
}

// ------------------------------------------------------------ récupération de joker
// Détermine la valeur/couleur que le joker représente dans sa combinaison.
// Retourne { valeur, couleur, type } ou null si indéterminable.
function valeurJokerDansCombo(combo, idxJoker) {
  const reelles = combo.filter((d) => !d.est_joker);
  if (reelles.length === 0) return null;

  const couleursUniques = [...new Set(reelles.map((d) => d.couleur))];

  if (couleursUniques.length === 1) {
    // Suite : même couleur, valeurs consécutives.
    // La valeur du joker = sa position dans la séquence depuis le 1er réel.
    const premiereReelle = combo.find((d) => !d.est_joker);
    const idxPremiere = combo.indexOf(premiereReelle);
    const base = premiereReelle.valeur - idxPremiere;
    return {
      valeur: base + idxJoker,
      couleur: couleursUniques[0],
      type: "suite",
    };
  } else {
    // Groupe : même valeur, couleurs différentes.
    const valeur = reelles[0].valeur;
    const couleursPresentes = reelles.map((d) => d.couleur);
    const toutesColors = ["rouge", "bleu", "jaune", "noir"];
    const couleurManquante = toutesColors.find(
      (c) => !couleursPresentes.includes(c)) || null;
    return {
      valeur: valeur,
      couleur: couleurManquante,
      couleursPresentes: couleursPresentes,
      type: "groupe",
    };
  }
}

function peutRemplacerJoker(tuileSel, infoJoker) {
  if (!infoJoker) return false;
  if (tuileSel.valeur !== infoJoker.valeur) return false;
  if (infoJoker.type === "suite" && tuileSel.couleur !== infoJoker.couleur)
    return false;
  // Un joker ne peut pas en remplacer un autre (les jokers ont désormais une
  // couleur réelle : on teste est_joker, plus l'absence de couleur).
  if (infoJoker.type === "groupe" && tuileSel.est_joker)
    return false;
  // Groupe : refuser si la couleur proposée est déjà présente ailleurs dans
  // le groupe (sinon le remplacement créerait un doublon de couleur, #142).
  if (
    infoJoker.type === "groupe" &&
    infoJoker.couleursPresentes.includes(tuileSel.couleur)
  )
    return false;
  return true;
}

// Tenter de récupérer un joker du tapis en le remplaçant par la tuile sélectionnée.
function tenterRecupererJoker(idxCombo, idxTuile, dictJoker) {
  if (!tuileSelectionnee) return;
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }

  const chev = chevaletLocal;
  const idxSel = chev.findIndex((t) => t.id === tuileSelectionnee);
  if (idxSel < 0) return;
  const tuileSel = chev[idxSel];

  const infoJoker = valeurJokerDansCombo(plateauLocal[idxCombo], idxTuile);
  if (!peutRemplacerJoker(tuileSel, infoJoker)) {
    toast("Cette tuile ne peut pas remplacer ce joker", "erreur");
    return;
  }

  // 1. Retirer la tuile du chevalet
  chev.splice(idxSel, 1);

  // 2. Remplacer le joker par la tuile dans plateauLocal
  plateauLocal[idxCombo][idxTuile] = tuileSel;

  // 3. La tuile compte comme jouée ce tour
  tuilesCeTour.push(tuileSel.id);

  // 4. Le joker atterrit dans la rangée active, marqué comme venant du tapis
  // (même traitement qu'une tuile prise directement dessus, issue #137).
  travail[rangeeActive].push(dictJoker);
  tuilesOrigineTapis.push(dictJoker.id);

  // 5. Le joker aussi compte comme joué (il DOIT être rejoué)
  tuilesCeTour.push(dictJoker.id);

  // 6. Le joker libéré devient la tuile sélectionnée, attaché au curseur comme
  // s'il venait d'être pris sur le tapis, prêt à être replacé ailleurs (#137).
  tuileSelectionnee = dictJoker.id;

  rafraichirPlateau();
  rafraichirZoneTravail();
  rafraichirChevalet();
  rafraichirBoutons();
  majFantome(); // le joker libéré suit le curseur (issue #50 / #137)
  toast("Joker récupéré — placez-le dans votre zone de pose");
}

function reinitTour() {
  tuilesCeTour = [];
  tuilesOrigineTapis = [];
  combosInvalidesSignatures = [];
  tuileSelectionnee = null;
  detruireFantome(); // pas de fantôme résiduel entre les tours (issue #50)
  comboActive = null;
  trouJoker = null;
  plateauLocal = clone(etat.plateau || []);
  travail = [[], []];
  rangeeActive = 0;
  const rc = document.getElementById("resultat-calcul");
  if (rc) { rc.textContent = ""; rc.className = ""; }
}

// ------------------------------------------------------------ actions serveur
async function onAnnuler() {
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  try {
    const res = await window.pywebview.api.jeu_annuler();
    if (res && res.etat) etat = res.etat;
  } catch (e) { /* annulation purement locale en repli */ }
  reinitChevaletLocal(); // seul cas où on repart de l'ordre serveur
  // reinitChevaletLocal() repart de l'ordre serveur, qui n'est pas trié : le
  // tri du chevalet n'existe que côté client et est donc perdu à ce moment-là.
  // On le réapplique si le tri automatique est actif, pour rester cohérent
  // avec son réglage (issue #158, étendu à #251).
  if (triAutoActif) trierChevalet();
  reinitTour();
  rafraichirTout();
}

async function onVerifierCalc() {
  const zone = document.getElementById("resultat-calcul");
  const rangeesPosees = travail.filter((r) => r.length > 0);
  const plateauComplet = [...plateauLocal, ...rangeesPosees];
  try {
    const res = await window.pywebview.api.jeu_verifier_plateau(plateauComplet, tuilesCeTour);
    // Surligne en rouge, directement sur le tapis/zones de pose, la ou les
    // combinaisons fautives (issue #136) — remplacé à chaque nouveau contrôle.
    combosInvalidesSignatures = (res.combos_invalides || []).map((ids) => ids.join("|"));
    if (res.valide) {
      zone.className = "ok";
      // Une fois la mise initiale faite, le seuil de 30 points ne s'applique
      // plus aux tours suivants : seule la validité importe (issue #173).
      zone.textContent = tapisManipulable()
        ? "✓ Plateau valide"
        : "✓ Plateau valide — " + res.points_ce_tour + " points";
    } else {
      zone.className = "ko";
      zone.textContent = "✗ " + (res.erreurs || []).join(" ; ");
    }
    rafraichirPlateau();
    rafraichirZoneTravail();
  } catch (e) {
    zone.className = "ko";
    zone.textContent = "Erreur : " + e;
  }
}

async function onJouer() {
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  const rangeesPosees = travail.filter((r) => r.length > 0);
  const nouveauPlateau = [...plateauLocal, ...rangeesPosees];
  try {
    const res = await window.pywebview.api.jeu_jouer_coup({
      ids_tuiles: tuilesCeTour,
      nouveau_plateau: nouveauPlateau,
    });
    if (res && res.ok) {
      etat = res.etat;
      reconcilierChevalet();
      reinitTour();
      rafraichirTout();
      autoZoomSiTapisDeborde(); // issue #104 : dézoome d'un cran si le tapis déborde
      toast("Coup joué", "succes");
    } else {
      toast((res && res.erreur) || "Coup invalide", "erreur");
      // Surligne en rouge la ou les combinaisons fautives signalées par le
      // serveur, directement sur le tapis/zones de pose (issue #136).
      combosInvalidesSignatures = (res && res.combos_invalides || []).map((ids) => ids.join("|"));
      rafraichirPlateau();
      rafraichirZoneTravail();
    }
  } catch (e) {
    toast("Erreur : " + e, "erreur");
  }
}

// Affiche la tuile piochée en grand au centre de l'écran (~1 s), puis l'anime
// en la rétrécissant et la glissant vers le bas en direction du chevalet.
// À la fin, l'overlay est retiré et le callback `apres` est appelé (il se
// charge d'afficher la tuile dans le chevalet). Repli immédiat si `dict` est
// absent (on ne bloque jamais le déroulement du tour).
function animerPiochee(dict, apres) {
  if (!dict) { apres(); return; }

  const overlay = document.createElement("div");
  overlay.id = "overlay-pioche";

  const el = tuileDepuisDict(dict);
  el.classList.add("tuile-piochee-grande");
  overlay.appendChild(el);
  document.body.appendChild(overlay);

  // Phase 1 : tuile grande et centrée pendant 1 s.
  setTimeout(() => {
    // Phase 2 : glissement/rétrécissement vers le chevalet (transition CSS 500 ms).
    el.classList.add("vers-chevalet");
    setTimeout(() => {
      overlay.remove();
      apres();
    }, 500);
  }, 1000);
}

// Variante de animerPiochee() pour un joueur IA (issue #145) : la tuile est
// montrée dos visible (valeur non révélée) et glisse du centre de l'écran
// vers la fiche du joueur IA concerné (position calculée dynamiquement,
// car elle dépend du nombre de joueurs et de la mise en page).
function animerPiocheeIA(idxIA, apres) {
  const overlay = document.createElement("div");
  overlay.id = "overlay-pioche";

  const el = creerTuileDos();
  el.classList.add("tuile-piochee-grande");
  overlay.appendChild(el);
  document.body.appendChild(overlay);

  const fiche = document.querySelectorAll(".fiche-joueur")[idxIA];
  let dx = 0, dy = -42 * window.innerHeight / 100; // repli : vers le haut
  if (fiche) {
    const rFiche = fiche.getBoundingClientRect();
    dx = rFiche.left + rFiche.width / 2 - window.innerWidth / 2;
    dy = rFiche.top + rFiche.height / 2 - window.innerHeight / 2;
  }
  el.style.setProperty("--dx", dx + "px");
  el.style.setProperty("--dy", dy + "px");

  setTimeout(() => {
    el.classList.add("vers-ia");
    setTimeout(() => {
      overlay.remove();
      apres();
    }, 500);
  }, 1000);
}

async function onPiocher() {
  // Garde client en plus du bouton désactivé (#146) : un clic en vol juste
  // avant que rafraichirBoutons() ne désactive le bouton (ex. la fenêtre de
  // latence avant le coup auto de l'IA) ne doit rien déclencher — le serveur
  // refuse de toute façon l'action hors tour, mais autant l'éviter ici aussi.
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  try {
    const res = await window.pywebview.api.jeu_piocher();
    if (res && res.ok) {
      etat = res.etat;
      const t = (res.tuiles_piochees || [])[0];
      reconcilierChevalet();
      if (triAutoActif && t) insererTrie(t);
      reinitTour();
      // Rafraîchir tout SAUF le chevalet : la tuile piochée n'y apparaît
      // qu'à la fin de l'animation (elle est d'abord montrée en grand).
      rafraichirFichesJoueurs();
      rafraichirPlateau();
      rafraichirZoneTravail();
      rafraichirBoutons();
      rafraichirBoutonRejouerIA();
      mettreAJourSac((etat.pioche || []).length);
      animerPiochee(t, () => {
        rafraichirChevalet();
        if (etat.manche_terminee) afficherFinDeManche();
        verifierAutoIA();
      });
    } else {
      toast((res && res.erreur) || "Impossible de piocher", "erreur");
    }
  } catch (e) {
    toast("Erreur : " + e, "erreur");
  }
}

async function onPasser() {
  if (!estMonTour()) { toast("Ce n'est pas votre tour", "erreur"); return; }
  try {
    const res = await window.pywebview.api.jeu_passer();
    if (res && res.ok) {
      etat = res.etat;
      reconcilierChevalet();
      reinitTour();
      rafraichirTout();
    } else {
      toast((res && res.erreur) || "Impossible de passer", "erreur");
    }
  } catch (e) {
    toast("Erreur : " + e, "erreur");
  }
}

// ------------------------------------------------------------ IA (déclenchée par l'humain)
// Vitesse d'animation selon le réglage « Vitesse de l'ordinateur ».
// `reflexion` : attente avant que l'IA joue. `tuile` : délai entre deux
// tuiles posées pendant l'animation. `premiereTuile`/`finPose` : pauses
// fixes de animerPoseTuiles() (avant la 1re tuile, après la dernière) —
// jusqu'à l'issue #251 ces deux pauses étaient des constantes codées en dur
// (200 ms / 800 ms) PARTAGÉES par les 4 vitesses : pour un coup d'un ou deux
// tuiles (le cas le plus fréquent), elles dominaient largement `tuile`, si
// bien que "Rapide" ne paraissait quasiment pas plus rapide que "Normale".
// Seule la ligne "Rapide" est raccourcie ici ; les 3 autres gardent leurs
// valeurs d'avant #251 (y compris les 200/800 ci-dessus, repris tels quels).
// Issue #290 : la pause de fin (`finPose`) était en réalité ignorée par
// animerPoseTuiles() (800 ms codés en dur quelle que soit la vitesse) — bug
// corrigé, ce qui rendait "Rapide" bien plus lent que ses propres réglages ne
// le laissaient croire. Les 4 valeurs de "Rapide" sont en plus réduites ici
// (au moins deux fois moins d'attente qu'avant #290 sur un coup d'une ou deux
// tuiles) et `plafondBoucle` plafonne la durée totale de la boucle tuile par
// tuile pour qu'un coup de fin de partie (beaucoup de tuiles) ne soit plus
// proportionnellement bien plus long — voir animerPoseTuiles().
const VITESSES_IA = {
  "Instantanée": { reflexion: 0,    tuile: 100, premiereTuile: 200, finPose: 800 },
  "Rapide":      { reflexion: 100,  tuile: 110, premiereTuile: 40,  finPose: 120,
                    plafondBoucle: 900 },
  "Normale":     { reflexion: 800,  tuile: 700, premiereTuile: 200, finPose: 800 },
  "Lente":       { reflexion: 1500, tuile: 1200, premiereTuile: 200, finPose: 800 },
};
function vitesseIA() {
  return VITESSES_IA[(etat.config && etat.config.vitesse_ia) || "Normale"]
    || VITESSES_IA["Normale"];
}

// Vitesse du REJEU à la demande du dernier coup IA (réglage distinct de la
// vitesse de l'ordinateur ci-dessus, issue #160) : multiplicateur appliqué au
// délai entre tuiles. Échelle décalée vers le bas par #164 (globalement plus
// lente qu'à l'origine) : l'ancien "Rapide" (1×, comportement #149) est
// supprimé ; les anciens "Moyenne" et "Lente" deviennent les nouveaux
// "Rapide" et "Moyenne", et un nouveau palier "Lente" encore plus lent est
// ajouté. Une préférence enregistrée sous l'ancien "Rapide" reste un
// libellé valide (la clé existe toujours dans cette table), elle bascule
// donc automatiquement vers le nouveau "Rapide" (ex-"Moyenne", 1.5×).
// #251 : "Rapide" repasse de 1.5× à 1.0× — même défaut que ci-dessus (les
// pauses fixes de animerPoseTuiles dominaient le ressenti) : voir
// PAUSES_REJEU_IA, qui fournit maintenant à "Rapide" ses propres pauses
// courtes au lieu des 200/800 ms partagées par "Lente" et "Moyenne".
const MULTIPLICATEURS_REJEU_IA = { "Lente": 3.2, "Moyenne": 2.2, "Rapide": 1.0 };
function multiplicateurRejeuIA() {
  return MULTIPLICATEURS_REJEU_IA[(etat.config && etat.config.vitesse_rejeu_ia) || "Moyenne"]
    || 2.2;
}

// Pauses fixes (avant la 1re tuile / après la dernière) du rejeu animé,
// indexées sur son propre sélecteur de vitesse plutôt que sur « Vitesse de
// l'ordinateur » (issue #251). "Lente"/"Moyenne" reprennent les anciennes
// constantes partagées (200/800 ms, inchangées) ; "Rapide" obtient les
// mêmes pauses courtes que le coup de l'IA en direct.
const PAUSES_REJEU_IA = {
  "Lente":   { premiere: 200, fin: 800 },
  "Moyenne": { premiere: 200, fin: 800 },
  "Rapide":  { premiere: 80,  fin: 250 },
};
function pausesRejeuIA() {
  return PAUSES_REJEU_IA[(etat.config && etat.config.vitesse_rejeu_ia) || "Moyenne"]
    || PAUSES_REJEU_IA["Moyenne"];
}

// Compare l'ancien et le nouveau plateau et retourne les tuiles nouvellement
// posées par l'IA, dans l'ordre de pose (pour l'animation une par une).
function trouverTuilesAjoutees(ancienPlateau, nouveauPlateau) {
  const idsAncien = new Set(
    (ancienPlateau || []).flatMap(combo => combo.map(d => d.id))
  );
  const ajoutees = [];
  (nouveauPlateau || []).forEach((combo, idxCombo) => {
    combo.forEach((d, idxTuile) => {
      if (!idsAncien.has(d.id)) {
        ajoutees.push({ dict: d, idxCombo, idxTuile });
      }
    });
  });
  return ajoutees;
}

// Compare l'ancien et le nouveau plateau et retourne les tuiles déjà posées
// (présentes dans l'ancien plateau) qui ont rejoint une combinaison
// différente — cas du réarrangement par l'IA (ex. _coup_scission, qui
// détache une tuile d'une suite pour former un groupe). Pour chaque
// combinaison de l'ancien plateau, ses tuiles sont regroupées selon la
// combinaison du nouveau plateau où elles se retrouvent ; le groupe
// d'arrivée majoritaire est considéré comme la « continuation » de la
// combinaison (une simple extension ou une scission qui raccourcit une
// combinaison sans la vider reste ainsi sa propre continuation), les tuiles
// parties dans un autre groupe d'arrivée sont, elles, comptées comme
// déplacées. Une approche par simple différence de voisinage compterait à
// tort les tuiles restées groupées (ex. le reste d'une suite scindée) comme
// déplacées dès qu'une seule tuile quitte leur combinaison (issue #149).
function trouverTuilesDeplacees(ancienPlateau, nouveauPlateau) {
  const comboApresParId = new Map();
  (nouveauPlateau || []).forEach((combo, idxCombo) => {
    combo.forEach((d, idxTuile) => {
      comboApresParId.set(d.id, { dict: d, idxCombo, idxTuile });
    });
  });

  const idsDeplaces = new Set();
  (ancienPlateau || []).forEach(comboAvant => {
    const parCible = new Map();
    comboAvant.map(d => d.id).forEach(id => {
      const info = comboApresParId.get(id);
      if (!info) return; // ne devrait pas arriver : une tuile posée n'est jamais retirée du plateau
      if (!parCible.has(info.idxCombo)) parCible.set(info.idxCombo, []);
      parCible.get(info.idxCombo).push(id);
    });
    if (parCible.size <= 1) return; // toutes les tuiles sont restées ensemble

    let cibleContinuation = null, max = -1;
    parCible.forEach((ids, cible) => {
      if (ids.length > max) { max = ids.length; cibleContinuation = cible; }
    });
    parCible.forEach((ids, cible) => {
      if (cible !== cibleContinuation) ids.forEach(id => idsDeplaces.add(id));
    });
  });

  return [...idsDeplaces].map(id => comboApresParId.get(id));
}

// Regroupe les tuiles à animer (`tuiAjoutees` + `tuilesDeplacees`) PAR
// COMBINAISON D'ARRIVÉE plutôt que de les enchaîner en deux blocs bruts
// (issue #294) : avant cette issue, toutes les tuiles déplacées défilaient
// d'abord, puis toutes les tuiles neuves — deux tuiles d'une même
// combinaison pouvaient donc se retrouver très éloignées l'une de l'autre
// dans l'animation dès que l'une venait du tapis et l'autre de la main,
// donnant l'impression que l'IA recomposait le tapis au hasard.
// - Ordre ENTRE combinaisons : celles qui complètent une combinaison déjà
//   présente sur le tapis avant le coup (continuation : extension, joker
//   remplacé...) d'abord, puis les combinaisons entièrement nouvelles —
//   dans les deux cas par index croissant du plateau d'arrivée (gauche à
//   droite dans `plateauApres`, ordre stable et prévisible).
// - Ordre DANS une combinaison : position finale croissante (`idxTuile`),
//   qui correspond déjà à l'ordre naturel croissant des valeurs pour une
//   suite (contrainte positionnelle de `valider_suite`) ; pour un groupe
//   (plusieurs couleurs à la même valeur), tri explicite par couleur
//   (mêmes rangs que le tri du chevalet, `COULEURS_ORDRE`), joker en dernier.
function construireGroupesAnimationIA(
  tuiAjoutees, tuilesDeplacees, plateauAvant, plateauApres,
) {
  const idsAncien = new Set(
    (plateauAvant || []).flatMap(combo => combo.map(d => d.id))
  );
  const parCombo = new Map(); // idxCombo -> [{ dict, idxCombo, idxTuile, deplacee }]
  const ajouter = (t, deplacee) => {
    if (!parCombo.has(t.idxCombo)) parCombo.set(t.idxCombo, []);
    parCombo.get(t.idxCombo).push({ ...t, deplacee });
  };
  tuilesDeplacees.forEach(t => ajouter(t, true));
  tuiAjoutees.forEach(t => ajouter(t, false));

  parCombo.forEach((etapesCombo, idxCombo) => {
    const combo = (plateauApres || [])[idxCombo] || [];
    const nbCouleursReelles = new Set(
      combo.filter(d => !d.est_joker).map(d => d.couleur)
    ).size;
    if (nbCouleursReelles > 1) {
      // Groupe : tri par couleur, joker en dernier.
      etapesCombo.sort((a, b) => {
        if (a.dict.est_joker) return 1;
        if (b.dict.est_joker) return -1;
        const ca = COULEURS_ORDRE[a.dict.couleur] ?? 9;
        const cb = COULEURS_ORDRE[b.dict.couleur] ?? 9;
        return ca - cb;
      });
    } else {
      // Suite (ou groupe réduit à une seule couleur réelle visible, ex.
      // presque tout en jokers) : position finale croissante = valeur
      // croissante, déjà garanti par le moteur pour une suite valide.
      etapesCombo.sort((a, b) => a.idxTuile - b.idxTuile);
    }
  });

  const idxCombos = [...parCombo.keys()];
  idxCombos.sort((a, b) => {
    const combinaisonExistaitDeja = (idx) =>
      ((plateauApres || [])[idx] || []).some(d => idsAncien.has(d.id));
    const contA = combinaisonExistaitDeja(a);
    const contB = combinaisonExistaitDeja(b);
    if (contA !== contB) return contA ? -1 : 1;
    return a - b;
  });

  return idxCombos.map(idxCombo => ({
    idsFinaux: new Set(((plateauApres || [])[idxCombo] || []).map(d => d.id)),
    etapes: parCombo.get(idxCombo),
  }));
}

// Anime sur le tapis, combinaison par combinaison (issue #294 ; auparavant
// deux blocs bruts : d'abord toutes les tuiles déjà posées qui changent de
// combinaison, `tuilesDeplacees`, surbrillance bleue — cas d'un réarrangement
// comme _coup_scission —, puis toutes les tuiles neuves venues de la main,
// `tuiAjoutees`, surbrillance dorée). Une par une au rythme
// `delaiEntreTuiles`, une courte pause supplémentaire marquant le passage à
// la combinaison suivante. Part de `plateauAvant` (état initial, donc les
// tuiles déplacées encore dans leur ancienne combinaison) et converge vers
// `plateauApres`. Utilisé pour le coup IA en direct (jouerIA) et pour son
// rejeu à la demande (issue #144 ; réarrangement + rythme : issue #149).
// `premierePause`/`finPause` (issue #251) : pauses fixes avant la première
// tuile et après la dernière, choisies par l'appelant selon sa propre
// vitesse (vitesseIA().premiereTuile/finPose en direct, pausesRejeuIA() au
// rejeu) — plutôt que les constantes 200/800 ms d'avant #251, partagées par
// toutes les vitesses et qui empêchaient "Rapide" de paraître plus rapide
// sur un coup d'une ou deux tuiles.
// `plafondBoucle` (issue #290, optionnel) : durée maximale souhaitée pour la
// boucle tuile par tuile (hors `finPause`) ; seule la vitesse "Rapide" du
// coup IA en direct le renseigne, pour qu'un tour à beaucoup de tuiles reste
// borné au lieu de s'allonger proportionnellement au nombre de tuiles.
async function animerPoseTuiles(
  tuiAjoutees, tuilesDeplacees, plateauAvant, plateauApres, delaiEntreTuiles,
  premierePause = 200, finPause = 800, plafondBoucle = null,
) {
  const groupes = construireGroupesAnimationIA(
    tuiAjoutees, tuilesDeplacees, plateauAvant, plateauApres);
  const etapes = groupes.flatMap(g => g.etapes.map((e, i) => ({
    ...e, debutGroupe: i === 0, idsGroupe: g.idsFinaux,
  })));
  const idsAReveler = new Set(etapes.map(e => e.dict.id));
  const idsRevelees = new Set();

  // Rythme : un coup à plusieurs tuiles défile trop vite pour être bien suivi
  // visuellement — on ralentit le délai entre chaque tuile dès qu'il y en a
  // plus de 3 à animer (issue #149).
  let delaiEffectif = etapes.length > 3
    ? Math.round(delaiEntreTuiles * 1.4)
    : delaiEntreTuiles;

  // Courte pause marquant le passage à la combinaison suivante (issue #294),
  // en plus du délai normal entre deux tuiles — bornée pour rester courte et
  // perceptible sans allonger sensiblement la durée totale du tour (prise en
  // compte dans le plafond ci-dessous pour "Rapide").
  const pauseCombinaison = Math.min(300, Math.max(60, Math.round(delaiEffectif * 0.5)));
  const nbChangementsCombinaison = Math.max(0, groupes.length - 1);

  // Plafond de durée totale (issue #290, "Rapide" seule) : sans lui, un tour
  // de fin de partie posant beaucoup de tuiles reste proportionnellement
  // beaucoup plus long qu'un tour d'une ou deux tuiles, même en "Rapide".
  // Quand la durée estimée dépasse le plafond fourni par l'appelant, le
  // délai entre tuiles est resserré pour tenir dans ce budget, avec un
  // plancher qui garde chaque tuile visible à l'œil.
  if (plafondBoucle) {
    const DELAI_MIN_VISIBLE = 40;
    const nbIntervalles = Math.max(0, etapes.length - 1);
    const dureeEstimee = premierePause + nbIntervalles * delaiEffectif
      + nbChangementsCombinaison * pauseCombinaison;
    if (nbIntervalles > 0 && dureeEstimee > plafondBoucle) {
      delaiEffectif = Math.max(
        DELAI_MIN_VISIBLE,
        Math.round((plafondBoucle - premierePause
          - nbChangementsCombinaison * pauseCombinaison) / nbIntervalles));
    }
  }

  plateauLocal = clone(plateauAvant || []).filter(c => c.length > 0);
  idsComboEnConstructionIA = null;
  rafraichirPlateau();

  for (let i = 0; i < etapes.length; i++) {
    const pauseTransition = (i > 0 && etapes[i].debutGroupe) ? pauseCombinaison : 0;
    await new Promise(r =>
      setTimeout(r, i === 0 ? premierePause : delaiEffectif + pauseTransition));
    idsRevelees.add(etapes[i].dict.id);
    idsComboEnConstructionIA = etapes[i].idsGroupe;

    // Reconstruire progressivement le plateau visible à partir du plateau
    // final : tuiles non concernées par l'animation + tuiles déjà révélées.
    plateauLocal = (plateauApres || []).map(combo =>
      combo.filter(d => !idsAReveler.has(d.id) || idsRevelees.has(d.id))
    ).filter(c => c.length > 0);

    rafraichirPlateau();

    const { dict } = etapes[i];
    const classeApparition = etapes[i].deplacee ? "tuile-ia-deplacee" : "tuile-ia-posee";
    // Appliquer l'animation sur la tuile qui vient d'apparaître / de bouger
    setTimeout(() => {
      document.querySelectorAll("#zone-plateau .tuile-jeu").forEach(el => {
        if (el.dataset.id === dict.id) {
          el.classList.add(classeApparition);
          setTimeout(() => {
            el.classList.remove(classeApparition);
            el.classList.add("tuile-ia-highlight");
          }, 700);
        }
      });
    }, 50);
  }

  // Fin de l'animation : plus aucune combinaison « en construction ».
  idsComboEnConstructionIA = null;
  rafraichirPlateau();

  // Attendre la fin de la dernière animation
  await new Promise(r => setTimeout(r, finPause));
}

// Efface les surbrillances dorées laissées par animerPoseTuiles.
function effacerSurbrillanceIA() {
  setTimeout(() => {
    document.querySelectorAll(".tuile-ia-highlight").forEach(el => {
      el.classList.remove("tuile-ia-highlight");
    });
  }, 2000);
}

// L'humain clique « Jouer » sur la fiche de l'IA active pour déclencher son coup.
// Les tuiles posées par l'IA apparaissent une par une avec une animation lente
// et visible (jeu destiné à des personnes âgées).
async function jouerIA() {
  const btnIA = document.querySelector(".btn-jouer-ia");
  if (btnIA) btnIA.disabled = true;
  // Couvre toute la durée du coup IA, y compris l'animation de pose qui suit
  // la réponse serveur : estMonTour() doit rester fausse jusqu'à la toute
  // fin, sinon le bouton "Piocher" se réactive dès que `etat` est mis à jour
  // (donc avant que l'animation visuelle n'ait fini) — issue #151.
  animationCoupIAEnCours = true;

  const vitesse = vitesseIA();
  const delaiReflexion     = vitesse.reflexion;
  const DELAI_ENTRE_TUILES = vitesse.tuile;

  // Index de l'IA qui joue (avant que l'état ne soit écrasé)
  const idxIA = etat.index_joueur_actuel;

  // Mettre la fiche IA en mode « réfléchit… »
  const ficheActive = document.querySelectorAll(".fiche-joueur")[idxIA];
  if (ficheActive) {
    ficheActive.classList.add("ia-reflechit", "ia-joue");
    const meta = ficheActive.querySelector(".meta-fiche");
    if (meta) meta.textContent = "réfléchit";
  }

  try {
    // Lancer la requête ET le délai de « réflexion » en parallèle : le jeu
    // paraît plus naturel même si le serveur répond instantanément.
    const [res] = await Promise.all([
      window.pywebview.api.jeu_ia_jouer(),
      new Promise(r => setTimeout(r, delaiReflexion))
    ]);

    if (!res || !res.ok || !res.etat) {
      toast((res && res.erreur) || "Tour IA impossible", "erreur");
      if (ficheActive) ficheActive.classList.remove("ia-reflechit", "ia-joue");
      animationCoupIAEnCours = false;
      rafraichirTout();
      return;
    }

    // Calculer les tuiles ajoutées / déplacées AVANT de mettre à jour l'état.
    // Un dernier coup de type "piocher"/"passer" (#157) n'a par définition
    // rien ajouté ni déplacé sur le tapis : on l'exclut explicitement via le
    // champ fiable `dernier_coup_ia.type` plutôt que de se fier uniquement à
    // une comparaison de plateaux avant/après pour le détecter — garantit
    // qu'aucune tuile ne reçoive à tort le pourtour bleu/doré de l'IA après
    // une simple pioche ou un passage (issue #165).
    const ancienPlateau = clone(etat.plateau || []);
    const nouvelEtat    = res.etat;
    const typeCoupIA    = (nouvelEtat.dernier_coup_ia &&
      nouvelEtat.dernier_coup_ia.type) || "pose";
    const tuiAjoutees     = typeCoupIA === "pose"
      ? trouverTuilesAjoutees(ancienPlateau, nouvelEtat.plateau || [])
      : [];
    const tuilesDeplacees = typeCoupIA === "pose"
      ? trouverTuilesDeplacees(ancienPlateau, nouvelEtat.plateau || [])
      : [];

    // Mettre à jour l'état (mais on reconstruit le plateau visible à la main)
    etat = nouvelEtat;
    reconcilierChevalet(); // le tour d'une IA ne change pas l'ordre du chevalet humain
    reinitTour();

    // Cas « pioche » ou « passe » : aucune tuile ajoutée ni déplacée
    if (typeCoupIA !== "pose") {
      rafraichirFichesJoueurs();
      mettreAJourSac((etat.pioche || []).length);
      const nomIA = (nouvelEtat.joueurs[idxIA] || {}).nom || "L'IA";
      const estPioche = typeCoupIA === "piocher";
      toast(nomIA + " " + (estPioche ? "pioche" : "passe son tour"));
      if (estPioche) {
        await new Promise((r) => animerPiocheeIA(idxIA, r));
      } else {
        await new Promise(r => setTimeout(r, 800));
      }
      animationCoupIAEnCours = false;
      rafraichirTout();
      return;
    }

    rafraichirFichesJoueurs();
    rafraichirChevalet();
    rafraichirBoutonRejouerIA();
    mettreAJourSac((etat.pioche || []).length);

    await animerPoseTuiles(
      tuiAjoutees, tuilesDeplacees,
      ancienPlateau, clone(etat.plateau || []), DELAI_ENTRE_TUILES,
      vitesse.premiereTuile, vitesse.finPose, vitesse.plafondBoucle || null);

    // Finaliser : plateau complet + rafraîchissement normal
    plateauLocal = clone(etat.plateau || []);
    animationCoupIAEnCours = false;
    rafraichirPlateau();
    rafraichirTout();
    autoZoomSiTapisDeborde(); // issue #104 : dézoome d'un cran si le tapis déborde

    effacerSurbrillanceIA();

  } catch (e) {
    toast("Erreur IA : " + e, "erreur");
    animationCoupIAEnCours = false;
    rafraichirTout();
  }
}

// Modale stylée (remplace confirm() natif, issue #147) demandant de
// confirmer la remise en main des tuiles non validées du tour en cours
// avant de rejouer le dernier coup de l'IA. Résout true/false selon le
// bouton cliqué.
function confirmerRejeuIA(nomIA) {
  return new Promise((resolve) => {
    const overlay = document.getElementById("overlay-confirm-rejeu");
    document.getElementById("titre-confirm-rejeu").textContent =
      "Dernier coup de " + nomIA;
    const btnOui = document.getElementById("btn-confirm-rejeu-oui");
    const btnNon = document.getElementById("btn-confirm-rejeu-non");
    const conclure = (val) => {
      overlay.className = "overlay-cache";
      btnOui.removeEventListener("click", surOui);
      btnNon.removeEventListener("click", surNon);
      resolve(val);
    };
    const surOui = () => conclure(true);
    const surNon = () => conclure(false);
    btnOui.addEventListener("click", surOui);
    btnNon.addEventListener("click", surNon);
    overlay.className = "overlay-visible";
  });
}

// Bouton « Dernier coup joué par l'ordinateur » : rejoue à la demande
// l'animation du dernier coup de pose de l'IA, sans rien changer à l'état de
// la partie. Si le tour en cours d'Alain a déjà des tuiles posées sur le
// tapis (non validées), elles doivent d'abord retourner dans sa main pour
// ne pas brouiller le rejeu — on prévient donc avant de les y remettre
// (issue #144, modale stylée en #147).
async function rejouerDernierCoupIA() {
  const coup = etat.dernier_coup_ia;
  if (!coup || (coup.type || "pose") !== "pose") return; // rien à rejouer (pioche/passe)

  if (tuilesCeTour.length > 0) {
    const ok = await confirmerRejeuIA(coup.nom);
    if (!ok) return;
    await onAnnuler(); // remet les tuiles du tour en cours dans la main,
    // déjà retriée par onAnnuler() si le tri automatique est actif (#158, #251)
  }

  const tuiAjoutees = trouverTuilesAjoutees(
    coup.plateau_avant, coup.plateau_apres);
  const tuilesDeplacees = trouverTuilesDeplacees(
    coup.plateau_avant, coup.plateau_apres);
  if (tuiAjoutees.length === 0 && tuilesDeplacees.length === 0) return;

  const btn = document.getElementById("btn-rejouer-coup-ia");
  if (btn) btn.disabled = true;

  const delaiRejeu = Math.round(vitesseIA().tuile * multiplicateurRejeuIA());
  const pauses = pausesRejeuIA();
  await animerPoseTuiles(
    tuiAjoutees, tuilesDeplacees,
    coup.plateau_avant, coup.plateau_apres, delaiRejeu,
    pauses.premiere, pauses.fin);

  plateauLocal = clone(etat.plateau || []);
  rafraichirPlateau();
  if (btn) btn.disabled = false;
  effacerSurbrillanceIA();
}

// ------------------------------------------- rejeu pas-à-pas (issue #189)
// Mode optionnel, à côté du rejeu animé ci-dessus (jamais déclenché par lui,
// ni l'inverse) : pour un coup touchant plusieurs combinaisons, le joueur
// avance lui-même étape par étape (Suivant/Précédent), chaque étape montrant
// un aperçu en LECTURE SEULE du plateau (aucun gestionnaire d'interaction
// attaché) et une phrase descriptive, les deux déjà calculées côté Python
// (moteur/description_coup.py::etapes_coup_ia, voir coup.etapes). Ne modifie
// jamais l'état de la partie ; peut être quitté à tout moment.
let etapesPasAPasActuelles = [];
let indexEtapePasAPas = 0;
// Coup en cours d'inspection + modes d'affichage (issue #207) : le découpage
// condensé est toujours le mode par défaut à chaque ouverture ; « Détailler »
// bascule vers le tuile-par-tuile, « Avant / Après » vers la comparaison.
let coupPasAPasActuel = null;
let modeDetaillePasAPas = false;
let modeComparaisonPasAPas = false;

// Nombre de CHANGEMENTS réels (hors écrans "Départ"/"Les jokers", qui ne
// modifient rien à l'écran) : c'est ce compte, pas la longueur brute de la
// liste d'étapes, qui détermine si le pas-à-pas vaut la peine d'être proposé
// (issue #191 : "Départ" et "Les jokers" existent même pour un coup simple).
function nbChangementsPasAPas(etapes) {
  return (etapes || []).filter((e) => !e.titre).length;
}

// Construit un aperçu statique d'un plateau (liste de combinaisons) dans le
// conteneur donné, en réutilisant tuileDepuisDict pour un rendu visuel
// identique au vrai tapis, mais sans AUCUN écouteur d'événement. Marque les
// combinaisons "provisoires" (issue #191 : une combinaison mi-démantelée,
// temporairement invalide, affichée différemment d'une vraie "combinaison
// invalide" du jeu) et met en SURBRILLANCE FORTE (tuile-pas-active, issue
// #209) la ou les tuiles concernées par l'étape courante — exactement celles
// que la phrase de l'étape nomme (etape.surbrillance), pour qu'on les repère
// d'un coup d'œil, nettement plus que le cadre provisoire et le liseré de la
// combinaison modifiée.
// Palette des pastilles d'origine (issue #214, point 3) : couleurs vives,
// distinctes des couleurs de tuile (rouge/bleu/jaune/noir) et du magenta de la
// surbrillance active, pour relier sans ambiguïté une tuile à son point de
// départ.
const COULEURS_REPERE = ["#06b6d4", "#a855f7", "#14b8a6", "#f97316",
                         "#8b5cf6", "#0ea5e9"];

// Repères d'origine d'une étape (issue #214, point 3) : pour chaque tuile qui
// vient de CHANGER d'endroit entre l'étape précédente et celle-ci (cadre →
// plateau quand une combinaison se forme/complète, plateau → cadre quand une
// combinaison est défaite), on prépare un couple de pastilles de MÊME couleur :
// une « départ » dans la zone qu'elle quitte, une « arrivée » sur la tuile à sa
// nouvelle place. On se limite aux tuiles nommées par l'étape (surbrillance)
// pour rester lisible. Une vraie flèche reliant les deux points n'est pas
// réalisable proprement dans la mise en page actuelle (cadre et plateau sont
// deux zones séparées, re-rendues à chaque étape) : on livre donc le repère par
// pastilles, explicitement prévu en repli par l'issue.
function calculerReperesOrigine(etapePrec, etape) {
  const vide = { arrivees: {}, departsCadre: [], departsPlateau: [] };
  if (!etapePrec) return vide;
  const idsCadre = (e) => new Set((e.cadre || []).map((c) => c.tuile.id));
  const idsPlateau = (e) => new Set(
    (e.plateau || []).flat().map((d) => d.id));
  const cadrePrec = idsCadre(etapePrec), platPrec = idsPlateau(etapePrec);
  const cadreCur = idsCadre(etape), platCur = idsPlateau(etape);
  const dictCur = {};
  (etape.cadre || []).forEach((c) => { dictCur[c.tuile.id] = c.tuile; });
  (etape.plateau || []).flat().forEach((d) => { dictCur[d.id] = d; });

  const arrivees = {}, departsCadre = [], departsPlateau = [];
  let n = 0;
  (etape.surbrillance || []).forEach((id) => {
    const dict = dictCur[id];
    if (!dict) return;
    let sens = null;
    if (platCur.has(id) && cadrePrec.has(id)) sens = "cadre->plateau";
    else if (cadreCur.has(id) && platPrec.has(id)) sens = "plateau->cadre";
    if (!sens) return;
    const couleur = COULEURS_REPERE[n % COULEURS_REPERE.length];
    n += 1;
    arrivees[id] = couleur;
    if (sens === "cadre->plateau") departsCadre.push({ dict, couleur });
    else departsPlateau.push({ dict, couleur });
  });
  return { arrivees, departsCadre, departsPlateau };
}

// Petite pastille « arrivée » posée en coin d'une tuile : point de couleur, relié
// par la couleur à la pastille « départ » de la zone d'origine.
function poserPastilleArrivee(el, couleur) {
  const p = document.createElement("span");
  p.className = "pastille-arrivee";
  p.style.setProperty("--repere", couleur);
  el.appendChild(p);
}

// Bandeau « départ » prépendu à une zone (cadre ou plateau) : une pastille de
// couleur par tuile qui VIENT de quitter cette zone à cette étape, avec le nom
// court de la tuile, pour la relier à sa pastille « arrivée ».
function creerBandeauDeparts(markers) {
  if (!markers || !markers.length) return null;
  const bandeau = document.createElement("div");
  bandeau.className = "bandeau-departs";
  const titre = document.createElement("span");
  titre.className = "bandeau-departs-titre";
  titre.textContent = "Départ :";
  bandeau.appendChild(titre);
  markers.forEach((m) => {
    const chip = document.createElement("span");
    chip.className = "chip-depart";
    chip.style.setProperty("--repere", m.couleur);
    chip.textContent = m.dict.est_joker ? "joker"
      : m.dict.valeur + " " + (m.dict.couleur || "");
    bandeau.appendChild(chip);
  });
  return bandeau;
}

function rendreApercuPlateauPasAPas(conteneur, plateau, provisoires,
                                    surbrillance, reperes) {
  conteneur.innerHTML = "";
  const provSet = new Set(provisoires || []);
  const surbSet = new Set(surbrillance || []);
  const arrivees = (reperes && reperes.arrivees) || {};
  const bandeau = creerBandeauDeparts(reperes && reperes.departsPlateau);
  if (bandeau) conteneur.appendChild(bandeau);
  (plateau || []).forEach((combo, idx) => {
    const groupe = document.createElement("div");
    groupe.className = "groupe-combinaison";
    if (provSet.has(idx)) groupe.classList.add("combi-provisoire");
    combo.forEach((d) => {
      const el = tuileDepuisDict(d);
      if (surbSet.has(d.id)) el.classList.add("tuile-pas-active");
      if (arrivees[d.id]) poserPastilleArrivee(el, arrivees[d.id]);
      groupe.appendChild(el);
    });
    conteneur.appendChild(groupe);
  });
}

// Construit le cadre « tuiles à placer » : tuiles de la main (pourtour vert,
// même code couleur que la légende "ce-tour") et tuiles libérées du plateau
// (pourtour orange, "deplacee-tapis") pas encore replacées à ce stade.
// Affiche "vide" une fois le cadre réellement vide (dernière étape). Une tuile
// du cadre nommée par l'étape courante (etape.surbrillance : par ex. une tuile
// de la main à l'écran « Départ », ou une tuile qui vient de rejoindre le
// cadre) reçoit la MÊME surbrillance forte (tuile-pas-active) que sur le
// plateau (issue #209), par-dessus son pourtour de provenance vert/orange.
function rendreCadrePasAPas(conteneur, cadre, surbrillance, reperes) {
  conteneur.innerHTML = "";
  const surbSet = new Set(surbrillance || []);
  const arrivees = (reperes && reperes.arrivees) || {};
  const bandeau = creerBandeauDeparts(reperes && reperes.departsCadre);
  if (bandeau) conteneur.appendChild(bandeau);
  if (!cadre || !cadre.length) {
    const vide = document.createElement("span");
    vide.className = "cadre-vide";
    vide.textContent = "vide";
    conteneur.appendChild(vide);
    return;
  }
  cadre.forEach((entree) => {
    const el = tuileDepuisDict(entree.tuile);
    el.classList.add(entree.origine === "main" ? "ce-tour" : "deplacee-tapis");
    if (surbSet.has(entree.tuile.id)) el.classList.add("tuile-pas-active");
    if (arrivees[entree.tuile.id]) poserPastilleArrivee(el, arrivees[entree.tuile.id]);
    conteneur.appendChild(el);
  });
}

function rendreEtapePasAPas() {
  const etape = etapesPasAPasActuelles[indexEtapePasAPas];
  if (!etape) return;
  const soustitre = document.getElementById("soustitre-etape-pas-a-pas");
  if (soustitre) soustitre.textContent = etape.titre || "";
  document.getElementById("texte-etape-pas-a-pas").textContent = etape.texte;
  // Repères d'origine (issue #214, point 3) : calculés par diff avec l'étape
  // précédente, ils relient chaque tuile déplacée à son point de départ.
  const etapePrec = indexEtapePasAPas > 0
    ? etapesPasAPasActuelles[indexEtapePasAPas - 1] : null;
  const reperes = calculerReperesOrigine(etapePrec, etape);
  rendreApercuPlateauPasAPas(
    document.getElementById("zone-plateau-pas-a-pas"), etape.plateau,
    etape.provisoires, etape.surbrillance, reperes);
  rendreCadrePasAPas(
    document.getElementById("cadre-tuiles-pas-a-pas"), etape.cadre,
    etape.surbrillance, reperes);
  document.getElementById("compteur-etape-pas-a-pas").textContent =
    "Étape " + (indexEtapePasAPas + 1) + " / " + etapesPasAPasActuelles.length;
  document.getElementById("btn-pas-a-pas-precedent").disabled =
    indexEtapePasAPas === 0;
  document.getElementById("btn-pas-a-pas-suivant").disabled =
    indexEtapePasAPas === etapesPasAPasActuelles.length - 1;
}

// Phrase d'ampleur du coup affichée en tête du pas-à-pas (issue #207, point 3)
// à partir de coup.mesure (moteur/description_coup.py::mesurer_coup_ia). Vide
// si la mesure est absente (partie d'avant #207).
const TAILLE_FEMININE = { petit: "petite", moyen: "moyenne", grand: "grande" };
function majLigneTaillePasAPas(coup) {
  const ligne = document.getElementById("ligne-taille-pas-a-pas");
  if (!ligne) return;
  const m = coup && coup.mesure;
  if (!m) { ligne.textContent = ""; return; }
  // Accord singulier/pluriel sur le nom ET son participe (0 et 1 → singulier).
  const acc = (n, nom, participe) =>
    `${n} ${nom}${n > 1 ? "s" : ""} ${participe}${n > 1 ? "s" : ""}`;
  const taille = TAILLE_FEMININE[m.taille] || m.taille;
  ligne.textContent =
    `Coup de ${taille} taille : ` +
    acc(m.nb_tuiles_plateau_deplacees, "tuile", "du plateau déplacée") + ", " +
    acc(m.nb_combinaisons_modifiees, "combinaison", "modifiée") + ", " +
    acc(m.nb_tuiles_posees, "tuile", "posée") + " depuis la main.";
}

// Étapes à afficher selon le mode courant (condensé par défaut, détaillé après
// « Détailler »). Repli sur coup.etapes si etapes_detaillees est absent.
function etapesSelonMode(coup) {
  if (modeDetaillePasAPas && coup && coup.etapes_detaillees &&
      coup.etapes_detaillees.length) {
    return coup.etapes_detaillees;
  }
  return (coup && coup.etapes) || [];
}

// Ouvre le mode pas-à-pas sur le dernier coup de l'IA. Le bouton qui déclenche
// cet appel n'est affiché/activé par rafraichirBoutonRejouerIA() que pour un
// coup qui mérite le pas-à-pas (coupMeriteePasAPas).
function ouvrirPasAPas() {
  const coup = etat.dernier_coup_ia;
  if (!coupMeriteePasAPas(coup)) return;
  coupPasAPasActuel = coup;
  // Mode condensé + vue « étapes » à CHAQUE ouverture (issue #207, point 2).
  modeDetaillePasAPas = false;
  modeComparaisonPasAPas = false;
  etapesPasAPasActuelles = etapesSelonMode(coup);
  indexEtapePasAPas = 0;
  document.getElementById("titre-pas-a-pas").textContent =
    "Rejeu pas à pas — " + ((coup && coup.nom) || "l'ordinateur");
  majLigneTaillePasAPas(coup);
  majBoutonsModePasAPas();
  appliquerVuePasAPas();
  rendreEtapePasAPas();
  document.getElementById("overlay-pas-a-pas").className = "overlay-visible";
}

// Met à jour le libellé/état des deux boutons de mode.
function majBoutonsModePasAPas() {
  const btnDet = document.getElementById("btn-pas-a-pas-detailler");
  const btnCmp = document.getElementById("btn-pas-a-pas-comparaison");
  if (btnDet) {
    btnDet.textContent = modeDetaillePasAPas ? "Condenser" : "Détailler";
    // Le découpage détaillé n'a d'intérêt que s'il diffère du condensé.
    const aDetail = coupPasAPasActuel && coupPasAPasActuel.etapes_detaillees &&
      coupPasAPasActuel.etapes_detaillees.length >
      ((coupPasAPasActuel.etapes || []).length);
    btnDet.hidden = modeComparaisonPasAPas || !aDetail;
  }
  if (btnCmp) {
    btnCmp.textContent = modeComparaisonPasAPas ? "Voir les étapes" : "Avant / Après";
  }
}

// Affiche la vue « étapes » ou la vue « comparaison » selon le mode.
function appliquerVuePasAPas() {
  const vueEtapes = document.getElementById("vue-etapes-pas-a-pas");
  const vueComp = document.getElementById("vue-comparaison-pas-a-pas");
  if (vueEtapes) vueEtapes.hidden = modeComparaisonPasAPas;
  if (vueComp) vueComp.hidden = !modeComparaisonPasAPas;
  if (modeComparaisonPasAPas) rendreComparaisonPasAPas();
}

// Bascule condensé <-> détaillé (bouton « Détailler »/« Condenser »).
function basculerDetaillerPasAPas() {
  if (!coupPasAPasActuel) return;
  modeDetaillePasAPas = !modeDetaillePasAPas;
  etapesPasAPasActuelles = etapesSelonMode(coupPasAPasActuel);
  indexEtapePasAPas = 0;
  majBoutonsModePasAPas();
  rendreEtapePasAPas();
}

// Bascule vue étapes <-> comparaison Avant/Après (bouton « Avant / Après »).
function basculerComparaisonPasAPas() {
  if (!coupPasAPasActuel) return;
  modeComparaisonPasAPas = !modeComparaisonPasAPas;
  majBoutonsModePasAPas();
  appliquerVuePasAPas();
}

// Construit la vue comparative « Avant / Après » (issue #207, point 4) : les
// deux plateaux en lecture seule, combinaisons modifiées ou créées mises en
// évidence, tuiles distinguées selon leur origine (main de l'IA / déplacée).
// Signature VISUELLE d'une tuile (aspect : valeur/couleur, ou "J" pour un
// joker quelconque) — indépendante de l'identifiant interne. Deux tuiles de
// même signature sont interchangeables à l'écran (même principe que
// `_relabeler_tuiles_indiscernables` côté Python, issue #214, défaut 5a).
function signatureAspectTuile(d) {
  return d.est_joker ? "J" : d.valeur + "_" + d.couleur;
}
function signatureAspectCombo(combo) {
  return combo.map(signatureAspectTuile).sort().join("|");
}

// Apparie bijectivement les combinaisons d'avant et d'après par leur CONTENU
// visible (multiset d'aspects) : une combinaison d'après qui retrouve une
// combinaison d'avant de même contenu encore libre est INCHANGÉE (ne pas la
// marquer « modifiée ou créée »), même si ses identifiants internes ont bougé.
// Retourne l'ensemble des index (du plateau donné) à mettre en évidence.
function indexCombinaisonsModifiees(plateauCible, plateauAutre) {
  const dispo = {};
  (plateauAutre || []).forEach((c) => {
    const s = signatureAspectCombo(c);
    dispo[s] = (dispo[s] || 0) + 1;
  });
  const evidence = new Set();
  (plateauCible || []).forEach((c, idx) => {
    const s = signatureAspectCombo(c);
    if (dispo[s] > 0) dispo[s] -= 1;   // appariée à une combinaison inchangée
    else evidence.add(idx);            // nouvelle ou au contenu réellement changé
  });
  return evidence;
}

// Légende illustrée de la vue « Avant / Après » (issue #214, point 5c) :
// construite une seule fois, elle met un vrai exemple DANS chaque repère — UNE
// mini-tuile dans le repère vert (« venue de la main ») et orange (« déplacée
// d'une autre combinaison »), TROIS mini-tuiles côte à côte dans le repère bleu
// (« combinaison modifiée ou créée »). La forme (une tuile vs un groupe de
// tuiles) se lit alors sans dépendre du texte. Mini-tuiles réelles (creerTuileJeu)
// avec un chiffre, un peu plus petites que celles du plateau.
function construireLegendePasAPas() {
  const cont = document.getElementById("legende-pas-a-pas");
  if (!cont || cont.dataset.pret) return;
  cont.dataset.pret = "1";
  cont.innerHTML = "";
  const alea = () => 1 + Math.floor(Math.random() * 13);
  const mini = (classe) => {
    const el = creerTuileJeu(alea(), "noir", false);
    el.classList.add("legende-tuile-mini");
    if (classe) el.classList.add(classe);
    return el;
  };
  const item = (repere, texte) => {
    const div = document.createElement("span");
    div.className = "legende-pas-item";
    div.appendChild(repere);
    const span = document.createElement("span");
    span.textContent = texte;
    div.appendChild(span);
    return div;
  };
  cont.appendChild(item(mini("ce-tour"), "Venue de la main de l'IA"));
  cont.appendChild(item(mini("deplacee-tapis"),
    "Déplacée d'une autre combinaison"));
  // Repère bleu : une vraie combinaison miniature (trois tuiles) entourée du
  // liseré bleu, pour signifier « une combinaison » et non « une tuile ».
  const groupe = document.createElement("span");
  groupe.className = "legende-combi-illustree";
  groupe.appendChild(mini(null));
  groupe.appendChild(mini(null));
  groupe.appendChild(mini(null));
  cont.appendChild(item(groupe, "Combinaison modifiée ou créée"));
}

function rendreComparaisonPasAPas() {
  const coup = coupPasAPasActuel;
  if (!coup) return;
  construireLegendePasAPas();
  const avant = coup.plateau_avant || [];
  const apres = coup.plateau_apres || [];
  const idsAvant = new Set();
  avant.forEach((c) => c.forEach((d) => idsAvant.add(d.id)));
  // Tuiles du plateau déplacées (même logique que l'animation / la mesure).
  const deplacees = new Set(
    trouverTuilesDeplacees(avant, apres).map((info) => info.dict.id));
  // Mise en évidence par CONTENU visible (issue #214, défaut 5a) : une
  // combinaison identique avant/après n'est plus entourée de bleu.
  const evidenceAvant = indexCombinaisonsModifiees(avant, apres);
  const evidenceApres = indexCombinaisonsModifiees(apres, avant);

  rendreCoteComparaison(
    document.getElementById("comparaison-avant"), avant,
    (c, idx) => evidenceAvant.has(idx), () => "neutre");
  rendreCoteComparaison(
    document.getElementById("comparaison-apres"), apres,
    (c, idx) => evidenceApres.has(idx),
    (d) => (!idsAvant.has(d.id) ? "main"
            : (deplacees.has(d.id) ? "deplacee" : "neutre")));
}

// Rend un plateau dans la vue comparative. `comboEnEvidence(combo, idx)` décide
// si la combinaison est mise en évidence ; `origineTuile(dict)` renvoie
// "main"/"deplacee"/"neutre" pour colorer le pourtour de chaque tuile — appliqué
// UNIQUEMENT dans une combinaison mise en évidence (une combinaison inchangée
// ne doit porter aucun repère de tuile, issue #214).
function rendreCoteComparaison(conteneur, plateau, comboEnEvidence, origineTuile) {
  if (!conteneur) return;
  conteneur.innerHTML = "";
  (plateau || []).forEach((combo, idx) => {
    const groupe = document.createElement("div");
    groupe.className = "groupe-combinaison";
    const enEvidence = comboEnEvidence(combo, idx);
    if (enEvidence) groupe.classList.add("combi-modifiee");
    combo.forEach((d) => {
      const el = tuileDepuisDict(d);
      const origine = enEvidence ? origineTuile(d) : "neutre";
      if (origine === "main") el.classList.add("ce-tour");
      else if (origine === "deplacee") el.classList.add("deplacee-tapis");
      groupe.appendChild(el);
    });
    conteneur.appendChild(groupe);
  });
}

function fermerPasAPas() {
  document.getElementById("overlay-pas-a-pas").className = "overlay-cache";
}

function etapePasAPasSuivante() {
  if (indexEtapePasAPas < etapesPasAPasActuelles.length - 1) {
    indexEtapePasAPas++;
    rendreEtapePasAPas();
  }
}

function etapePasAPasPrecedente() {
  if (indexEtapePasAPas > 0) {
    indexEtapePasAPas--;
    rendreEtapePasAPas();
  }
}

// ============================================== outils de signalement (#299)
// Une lettre par couleur, devant la valeur (ex. "R7" = 7 rouge) ; un joker
// est toujours noté "J" SEUL, sans valeur — jamais confondu avec "J" + un
// chiffre, qui désigne une tuile jaune (voir la ligne de légende en tête du
// texte copié, construireTexteCopieCoupIA).
const LETTRE_COULEUR_SIGNALEMENT = { rouge: "R", bleu: "B", jaune: "J", noir: "N" };

function abregeTuileSignalement(t) {
  if (!t) return "?";
  if (t.est_joker) return "J";
  return (LETTRE_COULEUR_SIGNALEMENT[t.couleur] || "?") + t.valeur;
}

function abregeComboSignalement(tuiles) {
  return (tuiles || []).map(abregeTuileSignalement).join(" ");
}

// Construit le texte humainement lisible copié par « Copier le coup »
// (issue #299, point 1) : légende des abréviations, nom/niveau de l'IA,
// tapis avant le coup (une combinaison par ligne), main de l'IA avant le
// coup, tuiles posées, tapis après le coup, nombre d'étapes du pas-à-pas.
// N'altère jamais `coup` ni l'état de la partie.
function construireTexteCopieCoupIA(coup) {
  const lignes = [];
  lignes.push("Légende : R=rouge, B=bleu, J=jaune, N=noir (lettre+valeur, " +
    "ex. R7 = 7 rouge) ; J seul = joker.");
  lignes.push("");
  lignes.push("IA : " + (coup.nom || "l'ordinateur") +
    (coup.niveau ? " (" + coup.niveau + ")" : ""));
  lignes.push("");
  lignes.push("Tapis avant le coup :");
  const plateauAvant = coup.plateau_avant || [];
  if (plateauAvant.length) {
    plateauAvant.forEach((combo) => lignes.push("  " + abregeComboSignalement(combo)));
  } else {
    lignes.push("  (vide)");
  }
  lignes.push("");
  const mainAvant = coup.main_ia_avant || [];
  lignes.push("Main de l'IA avant le coup : " +
    (mainAvant.length ? abregeComboSignalement(mainAvant) : "(inconnue)"));
  lignes.push("");
  const idsPosees = new Set(coup.ids_tuiles_posees || []);
  const tuilesPosees = mainAvant.filter((t) => idsPosees.has(t.id));
  lignes.push("Tuiles posées : " +
    (tuilesPosees.length ? abregeComboSignalement(tuilesPosees) : "(aucune)"));
  lignes.push("");
  lignes.push("Tapis après le coup :");
  (coup.plateau_apres || []).forEach((combo) => lignes.push("  " + abregeComboSignalement(combo)));
  lignes.push("");
  lignes.push("Nombre d'étapes du pas-à-pas : " + ((coup.etapes || []).length));
  return lignes.join("\n");
}

// Copie `texte` dans le presse-papiers : API moderne en priorité, repli
// document.execCommand("copy") sinon (certaines WebView embarquées par
// pywebview peuvent ne pas exposer navigator.clipboard — voir le rapport de
// l'issue #299 pour ce qui a pu être vérifié ou non en conditions réelles).
function copierTexteDansPressePapiers(texte) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    return navigator.clipboard.writeText(texte);
  }
  return new Promise((resolve, reject) => {
    try {
      const zone = document.createElement("textarea");
      zone.value = texte;
      zone.style.position = "fixed";
      zone.style.opacity = "0";
      document.body.appendChild(zone);
      zone.focus();
      zone.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(zone);
      if (ok) resolve(); else reject(new Error("execCommand copy a échoué"));
    } catch (e) {
      reject(e);
    }
  });
}

// Bouton « Copier le coup » (issue #299) : place le texte du coup
// actuellement affiché dans le pas-à-pas dans le presse-papiers. Lecture
// seule : ne modifie jamais la partie ni le pas-à-pas.
function copierCoupIA() {
  const coup = coupPasAPasActuel || etat.dernier_coup_ia;
  if (!coup) return;
  const texte = construireTexteCopieCoupIA(coup);
  copierTexteDansPressePapiers(texte).then(() => {
    toast("Coup copié dans le presse-papiers", "succes");
  }).catch(() => {
    toast("Copie dans le presse-papiers impossible", "erreur");
  });
}

// Bouton « Signaler ce coup » (issue #299) : enregistre le coup affiché dans
// le fichier dédié côté Python (voir ui/api.py:jeu_signaler_coup et
// persistance/signalements.py). Lecture seule côté jeu : ne modifie jamais
// la partie ni le pas-à-pas.
function signalerCoupIA() {
  if (!window.pywebview || !window.pywebview.api ||
      !window.pywebview.api.jeu_signaler_coup) return;
  window.pywebview.api.jeu_signaler_coup().then((res) => {
    if (res && res.ok) {
      toast("Coup signalé (" + res.chemin + ")", "succes");
    } else {
      toast("Signalement impossible" +
        ((res && res.erreur) ? " : " + res.erreur : ""), "erreur");
    }
  }).catch((e) => toast("Erreur : " + e, "erreur"));
}

// ------------------------------------------------------------ fin de manche
// Dispatcher appelé à chaque fin de manche : si c'est aussi la dernière
// manche de la partie, le message de fin de manche serait redondant avec le
// classement final qui affiche le même résultat — on saute donc directement
// à ce dernier (issue #141). Sinon, overlay intermédiaire classique.
function afficherFinDeManche() {
  if (etat.terminee) {
    afficherClassementFinal();
  } else {
    afficherFinManche();
  }
}

// Overlay récapitulatif de la manche (non-finale) : score_manche + score_cumul
// de chaque joueur, gagnant mis en avant, bouton « Manche suivante ».
function afficherFinManche() {
  const overlay = document.getElementById("overlay-fin");
  const gi = etat.gagnant_manche_index;
  const gagnant = (gi != null && etat.joueurs[gi]) ? etat.joueurs[gi].nom : "—";
  document.getElementById("titre-fin").textContent = "🏆 " + gagnant + " remporte la manche";
  // Manche bloquée (issue #255) : plus personne ne peut jouer, la pioche
  // étant vide — le gagnant n'a pas forcément vidé son chevalet, juste le
  // moins pénalisé. Note affichée pour éviter toute confusion côté joueur.
  document.getElementById("sous-titre-fin").textContent = etat.manche_bloquee
    ? "Plus personne ne peut jouer (pioche épuisée) — moins de pénalité l'emporte."
    : "";

  const table = document.getElementById("tableau-scores");
  let html = "<tr><th>Joueur</th><th>Manche</th><th>Total</th></tr>";
  etat.joueurs.forEach((j, i) => {
    const cls = (i === gi) ? " class='gagnant'" : "";
    html += "<tr" + cls + "><td>" + j.nom + "</td><td>" +
      (j.score_manche >= 0 ? "+" : "") + (j.score_manche || 0) + "</td><td>" +
      (j.score_cumul || 0) + "</td></tr>";
  });
  table.innerHTML = html;

  overlay.className = "overlay-visible";
}

// Overlay de classement final : joueurs classés par score_cumul décroissant,
// accompagné d'une animation de feu d'artifice (issue #141).
function afficherClassementFinal() {
  const overlay = document.getElementById("overlay-classement");
  const classement = etat.joueurs
    .map((j) => ({ nom: j.nom, score: j.score_cumul || 0 }))
    .sort((a, b) => b.score - a.score);

  // Égalité en tête (issue #203) : plusieurs joueurs au plus haut score
  // cumulé. On l'affiche explicitement plutôt que de désigner arbitrairement
  // un vainqueur unique.
  const meilleur = classement.length ? classement[0].score : 0;
  const exAequo = classement.filter((j) => j.score === meilleur);
  const egalite = exAequo.length >= 2;
  const gagnant = classement.length ? classement[0].nom : "—";
  document.getElementById("titre-classement").textContent = egalite
    ? "🏁 Égalité : " + exAequo.map((j) => j.nom).join(", ") + " !"
    : "🏁 " + gagnant + " remporte la partie !";

  const table = document.getElementById("tableau-classement");
  let html = "<tr><th>Rang</th><th>Joueur</th><th>Score total</th></tr>";
  const MEDAILLES = ["🥇", "🥈", "🥉"];
  classement.forEach((j, rang) => {
    // En cas d'égalité en tête, tous les ex æquo partagent le rang 1 et la
    // médaille d'or ; le surlignage « gagnant » les couvre tous.
    const exAequoTete = egalite && j.score === meilleur;
    const cls = (rang === 0 || exAequoTete) ? " class='gagnant'" : "";
    const medaille = exAequoTete ? "🥇 " : (MEDAILLES[rang] ? MEDAILLES[rang] + " " : "");
    const rangAffiche = exAequoTete ? 1 : (rang + 1);
    html += "<tr" + cls + "><td>" + medaille + rangAffiche + "</td><td>" +
      j.nom + "</td><td>" + j.score + "</td></tr>";
  });
  table.innerHTML = html;
  lancerFeuArtifice();
  overlay.className = "overlay-visible";
}

// Génère les particules du feu d'artifice affiché derrière la carte du
// classement final : plusieurs bouquets, chacun formé de particules qui
// jaillissent du centre du bouquet dans des directions aléatoires (CSS pour
// le mouvement, JS seulement pour randomiser position/couleur/délai).
function lancerFeuArtifice() {
  const zone = document.getElementById("feu-artifice");
  if (!zone) return;
  const COULEURS_FEU = ["#fde047", "#f87171", "#60a5fa", "#4ade80", "#f472b6", "#fb923c"];
  const BOUQUETS = [{ x: 18, y: 28 }, { x: 82, y: 22 }, { x: 50, y: 60 }, { x: 15, y: 70 }, { x: 85, y: 68 }];
  let html = "";
  BOUQUETS.forEach((bouquet, ib) => {
    const delaiBouquet = ib * 0.35;
    for (let i = 0; i < 14; i++) {
      const angle = (360 / 14) * i;
      const distance = 50 + (i % 3) * 15;
      const couleur = COULEURS_FEU[(ib + i) % COULEURS_FEU.length];
      html += `<span class="particule-feu" style="--fx:${bouquet.x}%; --fy:${bouquet.y}%; ` +
        `--angle:${angle}deg; --distance:${distance}px; --couleur:${couleur}; ` +
        `--delai:${delaiBouquet}s;"></span>`;
    }
  });
  zone.innerHTML = html;
}

async function onNouvelleManche() {
  try {
    const res = await window.pywebview.api.jeu_nouvelle_manche();
    if (res && res.ok) {
      etat = res.etat;
      reinitChevaletLocal(); // nouvelle donne → ordre serveur
      reinitTour();
      document.getElementById("overlay-fin").className = "overlay-cache";
      rafraichirTout();
    } else {
      toast((res && res.erreur) || "Indisponible", "erreur");
    }
  } catch (e) {
    toast("Erreur : " + e, "erreur");
  }
}

async function onRetourAccueil() {
  try { await window.pywebview.api.jeu_retour_accueil(); }
  catch (e) { toast("Erreur : " + e, "erreur"); }
}

// ------------------------------------------------------------ tri du chevalet
// Ordre de référence : couleur puis valeur croissante, jokers en fin
// (partagé par le bouton "Trier" et l'insertion automatique à la pioché).
function comparerTuiles(a, b) {
  if (a.est_joker) return 1;
  if (b.est_joker) return -1;
  const ca = COULEURS_ORDRE[a.couleur] ?? 9;
  const cb = COULEURS_ORDRE[b.couleur] ?? 9;
  if (ca !== cb) return ca - cb;
  return (a.valeur || 0) - (b.valeur || 0);
}

function trierChevalet() {
  chevaletLocal.sort(comparerTuiles);
  rafraichirChevalet();
}

// Insère `tuile` dans chevaletLocal à sa place triée (issue #126, case "Tri
// automatique"). Le chevalet n'étant pas forcément déjà trié (distribution
// initiale aléatoire, réorg manuelle), une simple recherche de position
// linéaire ne garantit pas que la tuile finisse à sa VRAIE place triée
// globale (issue #130) : on retrie donc tout le chevalet après l'ajout,
// comme le fait le bouton « Trier ».
function insererTrie(tuile) {
  const iExistant = chevaletLocal.findIndex((t) => t.id === tuile.id);
  if (iExistant < 0) chevaletLocal.push(tuile);
  chevaletLocal.sort(comparerTuiles);
}

// Tri d'une rangée de la zone de pose par valeur croissante (issue #66).
// Ex. 9,10,8 → 8,9,10. Les jokers sont renvoyés en fin de rangée.
function trierRangee(index) {
  travail[index].sort((a, b) => {
    if (a.est_joker) return 1;
    if (b.est_joker) return -1;
    return (a.valeur || 0) - (b.valeur || 0);
  });
  rafraichirZoneTravail();
}

// ------------------------------------------------------------ événements
function brancherEvenements() {
  brancherAide(); // commun.js (issue #293)
  document.getElementById("btn-retour").addEventListener("click", onRetourAccueil);
  document.getElementById("btn-trier").addEventListener("click", trierChevalet);
  document.getElementById("chk-tri-auto").addEventListener("change", (e) => {
    triAutoActif = e.target.checked;
    window.pywebview.api.sauvegarder_reglages({ tri_auto: triAutoActif });
  });
  document.getElementById("btn-annuler").addEventListener("click", onAnnuler);
  document.getElementById("btn-rejouer-coup-ia")
    .addEventListener("click", rejouerDernierCoupIA);
  // Masquer le texte du résumé de coup IA (issue #287) : sur petit écran, il
  // peut repousser le sac de pioche et la légende hors de vue.
  document.getElementById("btn-fermer-resume-coup-ia")
    .addEventListener("click", () => {
      resumeCoupIaTexteMasque = document.getElementById("texte-resume-coup-ia")
        .textContent;
      document.getElementById("resume-coup-ia").hidden = true;
    });
  document.getElementById("btn-pas-a-pas-coup-ia")
    .addEventListener("click", ouvrirPasAPas);
  // Outil de test « Main de l'IA » (issue #298) : plier/déplier le panneau.
  document.getElementById("btn-plier-main-ia")
    .addEventListener("click", basculerPanneauMainIA);
  document.getElementById("btn-pas-a-pas-suivant")
    .addEventListener("click", etapePasAPasSuivante);
  document.getElementById("btn-pas-a-pas-precedent")
    .addEventListener("click", etapePasAPasPrecedente);
  document.getElementById("btn-pas-a-pas-quitter")
    .addEventListener("click", fermerPasAPas);
  document.getElementById("btn-pas-a-pas-detailler")
    .addEventListener("click", basculerDetaillerPasAPas);
  document.getElementById("btn-pas-a-pas-comparaison")
    .addEventListener("click", basculerComparaisonPasAPas);
  // Outils de signalement (issue #299), outils de test cachés par défaut
  // (voir rafraichirBoutonRejouerIA).
  document.getElementById("btn-copier-coup-ia")
    .addEventListener("click", copierCoupIA);
  document.getElementById("btn-signaler-coup-ia")
    .addEventListener("click", signalerCoupIA);
  document.getElementById("btn-verifier-calc").addEventListener("click", onVerifierCalc);
  document.getElementById("btn-jouer").addEventListener("click", onJouer);
  // Le bouton #btn-piocher (fusion Piocher/Passer) reçoit son écouteur
  // dynamiquement dans rafraichirBoutons() selon le contexte (issue #28).
  document.getElementById("btn-nouvelle-manche").addEventListener("click", onNouvelleManche);
  document.getElementById("btn-fin-retour").addEventListener("click", onRetourAccueil);
  document.getElementById("btn-classement-retour").addEventListener("click", onRetourAccueil);

  brancherZoomTapis();
  brancherVitesseRejeuIA();

  // Zone de travail : clic sur une rangée (fond ou numéro) = placer / activer
  document.querySelectorAll(".rangee-travail").forEach((rangeeEl) => {
    const i = parseInt(rangeeEl.dataset.rangee, 10);
    rangeeEl.addEventListener("click", (e) => {
      // Ignorer les clics sur une tuile ou sur les boutons vider / trier / placer
      if (e.target.classList.contains("btn-vider-rangee")) return;
      if (e.target.classList.contains("btn-trier-rangee")) return;
      if (e.target.classList.contains("btn-placer-rangee")) return;
      if (e.target.closest(".tuile-jeu")) return;
      if (tuileSelectionnee !== null) {
        rangeeActive = i;
        placerTuileDansRangee();
      } else {
        activerRangee(i);
      }
    });
  });
  document.querySelectorAll(".btn-vider-rangee").forEach((btn) => {
    const i = parseInt(btn.dataset.rangee, 10);
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      viderRangee(i);
    });
  });
  document.querySelectorAll(".btn-trier-rangee").forEach((btn) => {
    const i = parseInt(btn.dataset.rangee, 10);
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      trierRangee(i);
    });
  });
  document.querySelectorAll(".btn-placer-rangee").forEach((btn) => {
    const i = parseInt(btn.dataset.rangee, 10);
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      placerRangee(i);
    });
  });

  // Fantôme (issue #50) : la tuile sélectionnée suit le curseur.
  document.addEventListener("mousemove", (e) => {
    dernierePositionSouris = { x: e.clientX, y: e.clientY };
    const f = document.getElementById("tuile-fantome");
    if (f) {
      f.style.left = e.clientX + "px";
      f.style.top = e.clientY + "px";
    }
  });
  // Clic droit n'importe où → relâche la tuile tenue (toggle sélection → null),
  // détruit le fantôme et supprime le menu contextuel natif.
  document.addEventListener("contextmenu", (e) => {
    if (tuileSelectionnee !== null) {
      e.preventDefault();
      selectionnerTuile(tuileSelectionnee); // toggle → null → majFantome() détruit
    }
  });
}

// ------------------------------------------------------------ zoom du tapis
// Le zoom (issue #92) applique un transform: scale sur le SEUL #zone-plateau ;
// la zone de travail et le chevalet ne sont pas touchés. Le niveau choisi est
// mémorisé (localStorage) pour être restauré au chargement suivant.
const ZOOM_TAPIS_CLE = "rummikub_zoom_tapis";

function appliquerZoomTapis(valeur) {
  const plateau = document.getElementById("zone-plateau");
  if (!plateau) return;
  plateau.style.setProperty("--zoom-tapis", valeur);
  // Surbrillance du bouton correspondant.
  document.querySelectorAll("#zoom-tapis .btn-zoom").forEach((b) => {
    b.classList.toggle("actif", b.dataset.zoom === valeur);
  });
}

function brancherZoomTapis() {
  const boutons = document.querySelectorAll("#zoom-tapis .btn-zoom");
  if (!boutons.length) return;
  // Restauration du dernier niveau (défaut 100%).
  let initial = "1";
  try {
    const memo = localStorage.getItem(ZOOM_TAPIS_CLE);
    if (memo && [...boutons].some((b) => b.dataset.zoom === memo)) initial = memo;
  } catch (e) { /* localStorage indisponible : on reste à 100% */ }
  appliquerZoomTapis(initial);
  boutons.forEach((b) => {
    b.addEventListener("click", () => {
      // issue #155 : un clic manuel désactive définitivement le dé-zoom automatique
      // pour le reste de cette partie (restauration du niveau mémorisé au chargement
      // de la page, ci-dessus, n'est PAS un clic manuel et ne compte donc pas).
      zoomModifieManuellementCettePartie = true;
      appliquerZoomTapis(b.dataset.zoom);
      try { localStorage.setItem(ZOOM_TAPIS_CLE, b.dataset.zoom); } catch (e) {}
    });
  });
}

// --------------------------------------------- vitesse du rejeu (écran de jeu)
// Contrôle directement accessible pendant la partie (issue #164, déplacé
// depuis l'écran Réglages). La préférence reste persistée dans config.json
// via la même API que les autres réglages modifiables en jeu (tri_auto...).
// Les écouteurs sont branchés ici (avant le chargement de `etat`, comme pour
// le zoom) ; la mise en surbrillance du niveau courant est appliquée plus
// tard par restaurerVitesseRejeuIA(), une fois `etat.config` disponible.
function brancherVitesseRejeuIA() {
  const boutons = document.querySelectorAll("#vitesse-rejeu-ia .btn-vitesse-rejeu");
  if (!boutons.length) return;
  boutons.forEach((b) => {
    b.addEventListener("click", () => {
      const valeur = b.dataset.vitesse;
      etat.config = etat.config || {};
      etat.config.vitesse_rejeu_ia = valeur;
      boutons.forEach((bb) => bb.classList.toggle("actif", bb === b));
      window.pywebview.api.sauvegarder_reglages({ vitesse_rejeu_ia: valeur });
    });
  });
}

function restaurerVitesseRejeuIA() {
  const boutons = document.querySelectorAll("#vitesse-rejeu-ia .btn-vitesse-rejeu");
  if (!boutons.length) return;
  const actuel = (etat.config && etat.config.vitesse_rejeu_ia) || "Moyenne";
  boutons.forEach((b) => b.classList.toggle("actif", b.dataset.vitesse === actuel));
}

// Zoom automatique au débordement (issue #104) : après une pose de tuiles, si le
// contenu du tapis dépasse la zone visible (#zone-plateau-scroll : hauteur bornée
// + défilement), on réduit le zoom d'UN cran (100% → 75% → 50%) pour rendre la
// combinaison posée visible. On ne descend jamais sous le niveau minimal et on ne
// fait rien si tout est déjà visible.
// Peut être désactivé via le réglage "Dé-zoom automatique du tapis" (issue #135).
//
// issue #155 : tant que le joueur n'a jamais touché lui-même au zoom pendant la
// partie en cours, cet automatisme continue de s'appliquer à CHAQUE tour (il est
// réévalué à chaque pose, cf. les appels dans jouerIA/onJouer) — un dé-zoom
// automatique à 75% n'est donc plus "oublié" dès le tour suivant si le tapis déborde
// encore. Mais dès que le joueur clique une seule fois sur un bouton de zoom
// (`zoomModifieManuellementCettePartie`, cf. brancherZoomTapis), on considère qu'il a
// compris le principe et veut gérer lui-même : l'automatisme n'impose plus RIEN pour
// le reste de cette partie, quel que soit l'état de débordement aux tours suivants.
//
// issue #140 (suite #135) : ce niveau n'est PLUS mémorisé dans localStorage (contrairement
// à un clic manuel sur un bouton de zoom, cf. brancherZoomTapis). Sinon, un dé-zoom
// automatique survenu une seule fois lors d'une ancienne partie restait collé comme
// « préférence » et faisait démarrer TOUTES les parties suivantes déjà dézoomées dès
// la première tuile posée — ce qui, en usage réel prolongé (localStorage persistant
// entre les parties, contrairement à un test Playwright isolé qui repart toujours
// d'un stockage vide), donnait l'impression d'un dé-zoom prématuré systématique.
// Le réexamen à chaque chargement de page (voir l'appel dans init()) suffit à
// retrouver le bon niveau pour une partie reprise dont le tapis est déjà chargé.
function autoZoomSiTapisDeborde() {
  if (!dezoomAutoActif) return; // réglage désactivé (issue #135)
  if (zoomModifieManuellementCettePartie) return; // issue #155 : main laissée au joueur
  const scroll = document.getElementById("zone-plateau-scroll");
  const plateau = document.getElementById("zone-plateau");
  if (!scroll || !plateau) return;
  // La lecture de scrollHeight/scrollWidth force un reflow : les dimensions
  // reflètent donc le contenu fraîchement rendu.
  //
  // issue #155 : un débordement vertical d'à peine quelques pixels (un simple filet
  // dépassant du cadre) déclenchait déjà un cran de dé-zoom complet, alors qu'il
  // restait visiblement encore de la place à l'écran. On tolère donc désormais une
  // marge verticale avant de considérer que ça « déborde » vraiment — l'équivalent
  // d'environ une ligne de tuiles supplémentaire au niveau de zoom actuel (hauteur de
  // tuile ~56px + l'écart de 10px entre lignes, cf. jeu.css, mis à l'échelle du zoom
  // courant). Aucune valeur exacte n'étant donnée par le besoin métier, cette marge a
  // été choisie comme compromis raisonnable entre « déclenche encore trop tôt » et
  // « laisse déborder visiblement » — voir le CHANGELOG pour le détail du choix. La
  // largeur n'a pas cette tolérance : un débordement horizontal, même minime, coupe
  // réellement des tuiles au bord du cadre et doit rester corrigé immédiatement.
  const zoomActuelPourMarge = parseFloat(
    (plateau.style.getPropertyValue("--zoom-tapis") || "1").trim()
  ) || 1;
  const MARGE_VERTICALE_PX = 66 * zoomActuelPourMarge;
  const deborde = scroll.scrollHeight > scroll.clientHeight + MARGE_VERTICALE_PX
    || scroll.scrollWidth > scroll.clientWidth;
  if (!deborde) return;
  // Niveaux disponibles dans l'ordre des boutons (du plus grand au plus petit),
  // pour rester synchronisé avec le HTML sans coder les valeurs en dur ici.
  const niveaux = [...document.querySelectorAll("#zoom-tapis .btn-zoom")]
    .map((b) => b.dataset.zoom);
  if (!niveaux.length) return;
  const actuel = (plateau.style.getPropertyValue("--zoom-tapis") || "").trim()
    || niveaux[0];
  const idx = niveaux.indexOf(actuel);
  // Niveau inconnu, ou déjà au minimal : on ne réduit pas davantage.
  if (idx === -1 || idx >= niveaux.length - 1) return;
  const suivant = niveaux[idx + 1];
  appliquerZoomTapis(suivant);
}

// ------------------------------------------------------------ init
async function init() {
  brancherEvenements();
  afficherLegendeCouleurs();
  try {
    etat = await window.pywebview.api.jeu_get_etat();
  } catch (e) {
    toast("Erreur de chargement de la partie", "erreur");
    return;
  }
  if (!etat || !etat.joueurs) {
    toast("Aucune partie en cours", "erreur");
    return;
  }
  reinitChevaletLocal();
  reinitTour();
  // Restaure l'état de la case "Tri automatique" tel que persisté (issue #130).
  triAutoActif = !!(etat.config && etat.config.tri_auto);
  const chkTriAuto = document.getElementById("chk-tri-auto");
  if (chkTriAuto) chkTriAuto.checked = triAutoActif;
  // Restaure le niveau de vitesse du rejeu tel que persisté (issue #164).
  restaurerVitesseRejeuIA();

  // Si actif, trie déjà la main dès l'affichage (distribution initiale en
  // début de partie, ou reprise d'une partie sauvegardée) : ce init() est le
  // point de passage commun aux deux cas (naviguer_vers_jeu / reprendre_jeu
  // chargent tous deux jeu.html, sans attendre la première pioche (#166).
  if (triAutoActif) chevaletLocal.sort(comparerTuiles);
  // Réglage "Dé-zoom automatique du tapis" (issue #135) : absent (vieille
  // partie reprise sans ce champ) ⇒ comportement historique conservé (actif).
  dezoomAutoActif = !(etat.config && etat.config.dezoom_auto === false);
  // Tapis vide (nouvelle partie, ou reprise avant la première pose) : remet le
  // zoom à 100% même si une ancienne valeur dézoomée traîne en mémoire (issue
  // #140). Sans ce correctif, un dé-zoom automatique déclenché une seule fois
  // dans une partie précédente restait collé indéfiniment (localStorage
  // persiste entre les parties, contrairement à un test isolé qui repart
  // toujours à zéro) : chaque NOUVELLE partie démarrait déjà dézoomée, dès la
  // première tuile posée, donnant l'impression d'un dé-zoom prématuré.
  if (!etat.plateau || etat.plateau.length === 0) {
    appliquerZoomTapis("1");
    try { localStorage.setItem(ZOOM_TAPIS_CLE, "1"); } catch (e) {}
  }
  rafraichirTout();
  // Réévalue le dé-zoom automatique sur le tapis tel que chargé (issue #140) :
  // une partie reprise avec un tapis déjà bien rempli doit retrouver le bon
  // niveau de zoom dès l'affichage, sans attendre la pose suivante — et sans
  // dépendre du niveau mémorisé par une partie précédente sans rapport.
  autoZoomSiTapisDeborde();
}

let _initFait = false;
function initUneFois() {
  if (_initFait) return;
  _initFait = true;
  init();
}
window.addEventListener("pywebviewready", initUneFois);
document.addEventListener("DOMContentLoaded", () => {
  if (window.pywebview) initUneFois();
});
