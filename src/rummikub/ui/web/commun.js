function toast(msg, type = "info") {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.className = "visible" + (type !== "info" ? " " + type : "");
  clearTimeout(el._t);
  el._t = setTimeout(() => el.className = "", 3000);
}

// Visage souriant « lune » du joker, façon vraie tuile Rummikub (SVG).
// Les couleurs sont en `currentColor` : le visage prend donc la couleur du
// texte de la tuile (rouge ou noir selon le joker, cf. .tuile-jeu.joker.*).
const SVG_JOKER_FACE = `
<svg class="joker-face" viewBox="0 0 40 40" xmlns="http://www.w3.org/2000/svg"
     fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="20" cy="20" r="15.2" stroke-width="1.6"/>
  <path d="M10.5 15.2 Q13.8 12.4 17 15" stroke-width="1.4"/>
  <path d="M23 15 Q26.2 12.4 29.5 15.2" stroke-width="1.4"/>
  <circle cx="14" cy="18" r="1.5" fill="currentColor" stroke="none"/>
  <circle cx="26" cy="18" r="1.5" fill="currentColor" stroke="none"/>
  <path d="M20 17.5 L20 24 Q22.2 24 22.6 22.2" stroke-width="1.3"/>
  <path d="M12.8 26.5 Q20 33 27.2 26.5" stroke-width="1.7"/>
</svg>`;

// estJoker explicite : un joker a désormais une couleur réelle (rouge/noir), on
// ne peut plus déduire son statut de l'absence de couleur.
function creerTuileJeu(valeur, couleur, estJoker = false) {
  const d = document.createElement("div");
  d.className = "tuile-jeu" + (couleur ? " " + couleur : "") + (estJoker ? " joker" : "");
  d.dataset.valeur = valeur; d.dataset.couleur = estJoker ? "joker" : (couleur || "");

  const cercle = document.createElement("span");
  cercle.className = "tuile-cercle";
  if (estJoker) {
    cercle.innerHTML = SVG_JOKER_FACE;
  } else {
    const num = document.createElement("span");
    num.className = "tuile-num";
    num.textContent = valeur;
    cercle.appendChild(num);
  }

  const marque = document.createElement("span");
  marque.className = "tuile-marque";
  marque.textContent = "Rummikub";

  d.appendChild(cercle);
  d.appendChild(marque);
  return d;
}

// Tuile montrée dos visible (valeur et couleur non révélées) : utilisée pour
// l'animation de pioche d'un joueur IA (issue #145). Même gabarit qu'une
// vraie tuile (ombre, coins arrondis) mais disque vide et sans numéro.
function creerTuileDos() {
  const d = document.createElement("div");
  d.className = "tuile-jeu dos";

  const cercle = document.createElement("span");
  cercle.className = "tuile-cercle";
  d.appendChild(cercle);

  const marque = document.createElement("span");
  marque.className = "tuile-marque";
  marque.textContent = "Rummikub";
  d.appendChild(marque);

  return d;
}

function creerTuileTitre(lettre) {
  const d = document.createElement("div");
  if (lettre === " ") {
    d.className = "tuile-titre espace";
    return d;
  }
  d.className = "tuile-titre";

  const cercle = document.createElement("span");
  cercle.className = "tuile-cercle";
  cercle.textContent = lettre;

  const marque = document.createElement("span");
  marque.className = "tuile-marque";
  marque.textContent = "Rummikub";

  d.appendChild(cercle);
  d.appendChild(marque);
  return d;
}

function afficherTitreEnTuiles(texte, container) {
  container.innerHTML = "";
  for (const c of texte) container.appendChild(creerTuileTitre(c));
}

/* ------------------------------------------------------------ avatars SVG
 * Avatars du projet Scrabble (fichiers dans web/avatars/). Ils sont groupés
 * par genre pour pouvoir accorder l'avatar au prénom du joueur (voir
 * genres.js → genrePrénom). Le genre de chaque avatar a été déduit du contenu
 * visuel du SVG : cheveux longs et/ou boucles d'oreilles → féminin ; cheveux
 * courts, casquette, casque, barbe, calvitie → masculin. (Les noms de fichiers
 * étant neutres « avatar-NN », la déduction se fait sur le dessin.)
 */
// Genre déduit du dessin de chaque SVG (voir avatars/) :
//   02 cheveux longs + boucles d'oreilles, 08 nœud dans les cheveux,
//   10 cheveux longs + boucles d'oreilles, 15 bandeau + fleur → féminin.
//   Les autres portent barbe, moustache, casquette, cheveux courts/bouclés
//   ou casque, sans marqueur féminin → masculin.
const AVATARS_F = ["avatar-02", "avatar-08", "avatar-10", "avatar-15"];
const AVATARS_M = ["avatar-01", "avatar-03", "avatar-04", "avatar-05",
                   "avatar-06", "avatar-07", "avatar-09", "avatar-11",
                   "avatar-12", "avatar-13", "avatar-14"];
// Liste ordonnée complète : sert de grille de sélection (l'index reste stable,
// c'est lui qui est persisté dans les réglages via `avatar_index`).
const AVATARS = ["avatar-01", "avatar-02", "avatar-03", "avatar-04", "avatar-05",
                 "avatar-06", "avatar-07", "avatar-08", "avatar-09", "avatar-10",
                 "avatar-11", "avatar-12", "avatar-13", "avatar-14", "avatar-15"];

// Nom de fichier d'avatar pour un index (modulo, tolère les index négatifs).
function avatarPour(i) {
  return AVATARS[((i % AVATARS.length) + AVATARS.length) % AVATARS.length];
}

// Élément <img> pointant vers le SVG d'un avatar (nom SANS extension).
function elementAvatar(nomFichier, className) {
  const img = document.createElement("img");
  if (className) img.className = className;
  img.src = "avatars/" + nomFichier + ".svg";
  img.alt = "";
  return img;
}

// Groupe d'avatars cohérent avec le genre d'un prénom (genres.js). Repli sur
// la liste complète si genres.js absent ou genre inconnu.
function _avatarsPourPrenom(prenom) {
  const g = (typeof genrePrénom === "function") ? genrePrénom(prenom) : "inconnu";
  if (g === "F") return AVATARS_F;
  if (g === "M") return AVATARS_M;
  return AVATARS;
}

// Petit hash déterministe d'une chaîne (avatar stable d'un tour à l'autre).
function _hashChaine(s) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
  return Math.abs(h);
}

// Avatar aléatoire du bon genre pour un prénom, en évitant si possible ceux
// déjà attribués (`exclus` = liste de noms de fichiers).
function avatarAleatoirePourPrenom(prenom, exclus) {
  const base = _avatarsPourPrenom(prenom);
  const exset = new Set(exclus || []);
  const libres = base.filter((a) => !exset.has(a));
  const pool = libres.length ? libres : base;
  return pool[Math.floor(Math.random() * pool.length)];
}

// Avatar STABLE (déterministe) du bon genre pour un prénom : même prénom →
// même avatar à chaque affichage (utile en jeu, redessiné souvent).
function avatarStablePourPrenom(prenom) {
  const base = _avatarsPourPrenom(prenom);
  return base[_hashChaine(String(prenom || "")) % base.length];
}

/* ------------------------------------------------------------ aide intégrée (#293)
 * Accessible depuis l'accueil et l'écran de jeu via le bouton « ? » (même
 * contenu, partagé ici pour rester identique sur les deux écrans). Décrit ce
 * que fait réellement l'interface actuelle (vérifié dans jeu.js/jeu.html) —
 * à corriger si ce comportement change. Volontairement limité aux gestes
 * qu'un nouveau joueur risque de ne pas deviner ; les notions déjà
 * expliquées à l'écran (ex. la légende des pourtours de couleur, sous le sac
 * de pioche) ne sont pas dupliquées ici.
 */
const RUBRIQUES_AIDE = [
  {
    titre: "La zone de pose",
    html: `<p>Avant d'envoyer des tuiles sur le tapis, vous pouvez les
      disposer dans l'une des deux rangées de la « Zone de pose », juste
      au-dessus du tapis : un brouillon personnel, qui ne compte pas encore
      pour votre tour. Vous pouvez y trier une rangée (↕), la vider (✕), ou
      cliquer « ⬆ Placer » pour l'envoyer sur le tapis — cela reste encore
      modifiable jusqu'à ce que vous cliquiez sur « Jouer ».</p>
      <div class="aide-schema">
        <div class="aide-schema-case">Chevalet<br><small>vos tuiles</small></div>
        <div class="aide-schema-fleche">→<br><small>clic</small></div>
        <div class="aide-schema-case">Zone de pose<br><small>brouillon</small></div>
        <div class="aide-schema-fleche">→<br><small>⬆ Placer</small></div>
        <div class="aide-schema-case aide-schema-case-tapis">Tapis</div>
      </div>`,
  },
  {
    titre: "Poser une tuile directement sur le tapis",
    html: `<p>La zone de pose n'est pas obligatoire : une fois une tuile du
      chevalet sélectionnée (clic), cliquez directement sur le tapis pour la
      poser au début ou à la fin d'une combinaison existante, ou entre deux
      de ses tuiles. Une tuile déjà posée sur le tapis peut aussi être
      reprise d'un clic et déplacée ailleurs sur le tapis pendant votre
      tour — « ✕ Annuler » remet tout en place si besoin.</p>
      <div class="aide-schema">
        <div class="aide-schema-case">Chevalet<br><small>clic : sélection</small></div>
        <div class="aide-schema-fleche">⇢<br><small>clic sur le tapis</small></div>
        <div class="aide-schema-case aide-schema-case-tapis">Tapis<br><small>directement</small></div>
      </div>`,
  },
  {
    titre: "Trier ses tuiles",
    html: `<p>Le bouton « Trier », sous le chevalet, range toutes vos tuiles
      par couleur puis par valeur (les jokers en dernier). La case « Tri
      automatique » fait la même chose à chaque tuile piochée ou reprise en
      main. Dans la zone de pose, le petit bouton ↕ à côté de chaque rangée
      trie seulement cette rangée par valeur croissante — pratique pour
      construire une suite.</p>`,
  },
  {
    titre: "Annuler un tour",
    html: `<p>Tant que vous n'avez pas cliqué sur « ✓ Jouer », rien n'est
      définitif : chaque tuile posée ce tour (zone de pose ou tapis) peut
      être reprise d'un clic. Le bouton « ✕ Annuler » remet tout le tour à
      zéro en une fois : vos tuiles reviennent au chevalet et le tapis
      retrouve exactement son état du début du tour.</p>`,
  },
  {
    titre: "Récupérer un joker",
    html: `<p>Un joker posé sur le tapis peut parfois être échangé contre la
      vraie tuile qu'il représente : sélectionnez cette tuile dans votre
      chevalet, le joker compatible se met alors en surbrillance sur le
      tapis — cliquez dessus pour l'en retirer. Le joker libéré rejoint
      votre zone de pose : il vous appartient pour le reste du tour et doit
      être replacé ailleurs avant de jouer.</p>`,
  },
  {
    titre: "Revoir le coup de l'ordinateur",
    html: `<p>Après le tour d'un adversaire, le bouton « ▶ Dernier coup joué
      par... » rejoue son coup en animation. Pour un coup important, un
      bouton « 📋 Pas à pas » apparaît en plus : il permet d'avancer étape
      par étape, ou de comparer le tapis avant/après, à votre rythme et sans
      toucher à votre partie en cours. Les boutons Lente/Moyenne/Rapide sous
      ⏱ règlent uniquement la vitesse de ce rejeu à la demande — à ne pas
      confondre avec « Vitesse de l'ordinateur » dans les réglages de
      l'accueil, qui règle la vitesse à laquelle l'ordinateur joue
      réellement son tour.</p>`,
  },
];

// Construit le contenu de l'aide une seule fois (idempotent : un deuxième
// appel, sur l'autre écran ou à une ouverture suivante, ne duplique rien).
function construireContenuAide() {
  const cont = document.getElementById("contenu-aide");
  if (!cont || cont.childElementCount > 0) return;
  RUBRIQUES_AIDE.forEach((r) => {
    const sec = document.createElement("section");
    sec.className = "aide-rubrique";
    const h3 = document.createElement("h3");
    h3.textContent = r.titre;
    sec.appendChild(h3);
    const corps = document.createElement("div");
    corps.innerHTML = r.html; // contenu statique, pas de donnée utilisateur
    sec.appendChild(corps);
    cont.appendChild(sec);
  });
}

function ouvrirAide() {
  construireContenuAide();
  const ov = document.getElementById("overlay-aide");
  if (ov) ov.className = "overlay-visible";
}

function fermerAide() {
  const ov = document.getElementById("overlay-aide");
  if (ov) ov.className = "overlay-cache";
}

// Brancher les événements de l'aide : à appeler depuis brancherEvenements()
// de chaque écran (jeu.js / accueil.js). Ne modifie jamais l'état de la
// partie : l'aide est une simple lecture, sans appel à pywebview.api.
function brancherAide() {
  const btnOuvrir = document.getElementById("btn-aide");
  const btnFermer = document.getElementById("btn-fermer-aide");
  const ov = document.getElementById("overlay-aide");
  if (btnOuvrir) btnOuvrir.addEventListener("click", ouvrirAide);
  if (btnFermer) btnFermer.addEventListener("click", fermerAide);
  if (ov) {
    // Clic sur le fond sombre (hors de la carte) : ferme aussi l'aide.
    ov.addEventListener("click", (e) => { if (e.target === ov) fermerAide(); });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && ov && ov.className === "overlay-visible") fermerAide();
  });
}
