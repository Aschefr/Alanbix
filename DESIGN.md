---
name: Alanbix
description: L'alambic qui distille votre LAN — gestion de LAN party auto-hébergée
colors:
  alembic-blue: "#3b82f6"
  alembic-blue-light-theme: "#2563eb"
  distillate-violet: "#a855f7"
  night-slate: "#0f172a"
  sidebar-slate: "#131d33"
  panel-slate: "#1b263b"
  sunken-slate: "#111a2e"
  raised-slate: "#27354f"
  frost-text: "#f8fafc"
  mist-text: "#94a3b8"
  daylight-bg: "#f1f5f9"
  daylight-panel: "#ffffff"
  daylight-well: "#f8fafc"
  daylight-border: "#cbd5e1"
  ink-text: "#0f172a"
  victory-green: "#22c55e"
  play-green: "#15803d"
  alert-red: "#ef4444"
  admin-amber: "#f59e0b"
typography:
  display:
    fontFamily: "Bricolage Grotesque, Segoe UI, system-ui, sans-serif"
    fontSize: "2rem"
    fontWeight: 700
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Bricolage Grotesque, Segoe UI, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
  body:
    fontFamily: "Onest, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
  label:
    fontFamily: "Onest, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
rounded:
  sm: "2px"
  md: "4px"
  lg: "6px"
  xl: "6px"
  modal: "6px"
spacing:
  xs: "0.5rem"
  sm: "0.75rem"
  md: "1rem"
  lg: "1.5rem"
components:
  button-primary:
    backgroundColor: "#2563eb"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "0.55rem 1.15rem"
  button-success:
    backgroundColor: "#15803d"
    textColor: "#ffffff"
    rounded: "{rounded.md}"
    padding: "0.55rem 1.15rem"
  panel:
    backgroundColor: "#1b263b"
    rounded: "{rounded.lg}"
  input:
    backgroundColor: "#111a2e"
    textColor: "{colors.frost-text}"
    rounded: "{rounded.md}"
---

# Design System: Alanbix

## Overview

**Creative North Star: "La Paillasse de l'Alambic"**

Alanbix est la paillasse sur laquelle l'alambic travaille : des surfaces mates et précises, rangées comme un plan de travail de labo, et une seule lueur bleue, celle du liquide dans la fiole. Rien ne brille à part elle : pas de verre fumé, pas de halo derrière les panneaux. La fiole penchée (logo `logo-alambic`, remplie de bleu) est la signature visuelle : grande et lumineuse sur l'écran de connexion (la seule lueur de l'appli), elle bouillonne au chargement et reste petite et sage dans les barres.

(Thème « B2 », décembre 2026 : remplace « Le Labo de l'Alambic », ses panneaux de verre et son halo bleu-violet.)

L'application est un outil (mode Operate) : la lisibilité dans une salle sombre, sur PC, téléphone et projecteur, passe avant l'effet. Le thème sombre est le thème par défaut. Le thème clair reprend exactement les mêmes teintes (ardoise + bleu) en version lumineuse : c'est le même labo, de jour.

**Key Characteristics:**
- Fond ardoise nuit mat (`#0f172a`), barre latérale ancrée (`#131d33`), panneaux opaques (`#1b263b`) et champs creusés (`#111a2e`), inspirés de la sobriété de LANCommander v2.2.
- Un seul bleu d'action (`#2563eb` / `#3b82f6`), vert Play (`#15803d`) réservé au lancement / validation directe (« Rejoindre le match ») ; le violet reste réservé à la mise en avant (mentions, surlignages) ; l'ambre ne fait que signaler l'administration.
- Une action forte par zone : dans « Mes matchs », seule l'étape du moment (entrer le score, rejoindre, valider) est pleine, le reste est secondaire.
- Titres en Bricolage Grotesque, texte en Onest, chiffres/scores en `tabular-nums`, polices embarquées localement (fonctionne hors internet).
- Icônes au trait (composant `Icon`) sur toute l'interface ; coins tendus (`2px` badges, `4px` boutons/champs, `6px` cartes et modales).
- Mobile (≤ 900px) : version compacte et plate (rayons `2/3/4px`), cibles tactiles de 44px.
- Rien sous 12px : états, compteurs, pastilles et étiquettes font au moins `0.75rem`.

## Colors

Palette froide ardoise + bleu, déclinée en deux luminosités qui partagent les mêmes teintes.

### Primary
- **Bleu Alambic** (#3b82f6 en sombre, #2563eb en clair) : boutons principaux, liens, onglet ou section actifs, liquide de la fiole. Sa lueur (`--accent-glow`) n'apparaît qu'autour de la fiole.

### Secondary
- **Violet Distillat** (#a855f7) : mise en avant uniquement (messages qui te mentionnent, surlignage, boutons de chat d'équipe qui pulsent). Fond `--highlight-bg` translucide.

### Tertiary
- **Ambre Admin** (#fbbf24 sombre / #b45309 clair) : la couleur de l'atelier des organisateurs. Dans l'administration (et la configuration guidée), `.section-admin` en fait l'accent entier : boutons pleins, liens, interrupteurs, choix sélectionnés, anneau de focus, onglet et page actifs, ainsi que les repères de zone (lien du menu, icône du titre, « Organisateurs »). Un bouton ambre plein porte un texte encre (`--on-accent` #1c1407, 11:1) en sombre, blanc en clair. Le reste de l'appli reste bleu, le logo aussi. Aussi les avertissements et les coéquipiers sur le plan de salle.

### Neutral
- **Ardoise Nuit** (#0f172a) : fond de page sombre ; texte principal en clair.
- **Ardoise Panneau** (#1e293b) / **Ardoise Relief** (#334155) : surfaces secondaires et tertiaires.
- **Givre** (#f8fafc) : texte principal en sombre. **Brume** (#94a3b8) : texte secondaire en sombre (#475569 en clair).
- **Jour** (#f1f5f9) fond clair, panneaux blancs (#ffffff), bordures #cbd5e1.
- États : **Vert Victoire** (#22c55e / #16a34a), **Rouge Alerte** (#ef4444 / #dc2626).

### Named Rules
**La Règle du Liquide Unique.** L'ambre (comme le bleu côté joueurs) ne colore que ce qui se clique ou dit « où je suis » : jamais une barre de progression, un compteur ou une colonne de chiffres, qui restent à l'encre. Une seule couleur d'action par espace : le bleu côté joueurs, l'ambre dans l'administration. Un bouton principal par zone ; le violet ne déclenche jamais d'action, il attire seulement l'œil. En administration, les avertissements passent à l'orange (#fb923c sombre / #c2410c clair) pour qu'« attention » ne se lise jamais « agir », et les états gardent leurs couleurs du côté joueurs (« Ouvert » en bleu).

**La Règle de la Lueur Unique.** Une seule chose luit dans l'appli : la fiole de l'écran de connexion. Panneaux, boutons, badges et textes sont mats.

**La Règle des Deux Luminosités.** Tout token existe en paire sombre/clair (`:root` puis `[data-theme="light"]`) avec la même teinte. Une couleur ajoutée sans son pendant clair est un bug.

## Typography

**Display Font:** Bricolage Grotesque (variable 200–800, avec Segoe UI, system-ui)
**Body Font:** Onest (variable 100–900, avec -apple-system, Segoe UI, Roboto)

**Character:** Bricolage Grotesque, expressive et un peu « bricolée » (en accord avec l'humour de la mascotte), porte les titres et le nom Alanbix ; Onest, neutre et très lisible en petit, porte tout le reste. Choisies le 2026-10-31 en remplacement d'Outfit et Inter (comparaison visuelle, option B).

### Hierarchy
Une seule échelle, en variables dans `app.css` ; chaque page s'y réfère au lieu de fixer ses propres tailles.
- **Titre de page** `--fs-page` (700, 1.625rem ; 1.375rem sur mobile) : un seul `h1` par page ; `title-premium` le met à l'encre, sans dégradé (le texte en dégradé est proscrit).
- **Titre de section** `--fs-section` (700, 1.0625rem) : en-têtes de blocs (« Mes matchs », « Appels à l'aide »).
- **Sous-section / onglets** `--fs-sub` (600–700, 0.875rem) : sous-titres, onglets internes.
- **Menu latéral** `--fs-nav` (600, 0.9375rem) : la page active a un fond bleu léger et le texte en bleu, sans trait sur le côté.
- **Body** (400, 1rem) : texte courant, champs.
- **Label** (600, 0.75rem, casse normale) : étiquettes de champs, compteurs. Minimum absolu de l'appli.
- **État** (700, 0.75–0.8125rem) : « En cours », « Inscriptions », « Prêt » s'écrivent en texte coloré (vert en cours, bleu inscriptions, gris terminé), pas en pastille.
- **Chiffres** : `tabular-nums` ; les points s'écrivent à la façon de la langue de l'interface (`$fmtPts`, « 27,8 » en français) et à l'encre, l'or restant aux médailles.

## Layout

Bureau : barre latérale fixe ancrée au bord gauche (`220px`, fond `--sidebar-bg`, séparée par un filet `1px`) avec logo, navigation icônes au trait + libellé, lien Administration ambre séparé, carte utilisateur et actions en bas ; contenu à droite. L'administration a deux niveaux : une rangée d'onglets simples (l'actif souligné d'ambre), rangés par usage — à gauche ce qui sert pendant la LAN (Régie, Tournois & Jeux, Joueurs, Conversations IA, Prix & Distinctions), poussés à droite derrière un filet ce qui sert à préparer ou réparer (Réglages, Diagnostic) —, puis dans Réglages une liste de **pages** (une page par entrée, jamais une longue page à ancres) en quatre blocs séparés par un filet : ce qu'on ajuste pendant la LAN (Événement, Tournois, Chat), l'Assistant IA et ses pages, ce qu'on règle une fois (Services, Traductions), la Zone dangereuse ; « Page suivante » sous chaque page. Sur téléphone, la liste vient seule (chaque ligne donne la valeur de sa page), puis la page avec un retour. La rangée d'onglets reste collée en haut de l'écran au défilement (sous la barre du haut sur téléphone). La Régie est une file « À traiter » à gauche (appels, rappels d'une ligne, scores groupés par tournoi avec leur avancement ; vide, une seule ligne) et le suivi à droite (préparation, serveurs, recherche de joueur). Tout ce qu'on fait à un joueur passe par une seule fiche (profil enregistré, actions immédiates, suppression), ouverte depuis la ligne du joueur ou la Régie ; les créations (tournoi, joueur) s'ouvrent en fenêtre, les réglages restent des pages et les confirmations restent sous le bouton cliqué.

Mobile (≤ 900px) : barre du haut de 52px (`--mobile-top-h`, plus la zone sûre) avec le logo et trois boutons de 44px (plan de salle, notifications, « Plus » qui regroupe Infos, Préparation, Thème et Réglages ; l'Administration s'y ajoute pour les organisateurs) et barre d'onglets en bas (44px : Accueil, Tournois, Messages, Assistant, Profil) en surfaces mates opaques. Respect des zones sûres (`--safe-*`). Densité resserrée, coins tendus (`2/3/4px`).

Espacements : base 1rem, boutons 0.55rem × 1.15rem, conteneurs avec gap de 1rem.

## Elevation & Depth

Profondeur par **étagement des tons mats et trois niveaux de bordures** (repos `--glass-border`, survol `--border-strong`, actif `--accent`), sans transparence ni halo. Les panneaux (classe historique `.glass`, désormais opaque et mate) et les champs creusés (`--surface-sunken`) ne portent aucune ombre portée. Les **fenêtres flottantes** (modales, menus, toasts) sont les seules surfaces à projeter une ombre marquée (`--modal-shadow` / `--popover-shadow`).

### Shadow Vocabulary
- **Cartes / Panneaux** : `none` (hiérarchie par contraste de ton `#0f172a → #1b263b` et filet `1px`).
- **Boutons pleins** : liseré supérieur lumineux `--btn-inset` (`inset 0 1px 0 rgba(255,255,255,0.16)`), sans halo ni soulèvement au survol.
- **Popovers / Toasts** : `0 12px 32px rgba(0,0,0,0.55)` sombre / `0 10px 28px rgba(15,23,42,0.14)` clair.
- **Modales** : `0 24px 64px rgba(0,0,0,0.72)` sombre / `0 24px 64px rgba(15,23,42,0.24)` clair.

### Named Rules
**La Règle du Résultat Lisible.** Ce qui s'efface (joueur éliminé, match terminé) passe en gris, jamais en opacité : un score reste toujours à contraste plein.

**La Règle des Trois Bordures.** Repos discret (`--glass-border`), survol net (`--border-strong`), focus/actif coloré (`--accent` + anneau `2px --focus-ring`). Un état se lit au fond, au texte ou à une bordure complète de `1px`, jamais à un trait épais sur un seul côté.

## Shapes

Coins tendus et architecturaux inspirés de LANCommander v2.2 : badges `2px` (`--radius-sm`), boutons/champs/onglets `4px` (`--radius-md`), cartes et modales `6px` (`--radius-lg`). Cercles (ou forme choisie par le joueur) pour les avatars. Sur mobile, les rayons passent à `2/3/4px`. La fiole du logo garde sa forme propre (`50% 50% 50% 10%`, inclinée de -15°).

## Components

### Buttons
- **Shape:** coins `4px` (`--radius-md`).
- **Primary:** fond `--accent-solid` (`#2563eb`), texte blanc, 600, liseré supérieur lumineux `--btn-inset`, bordure subtile `1px`.
- **Hover / Active / Focus:** luminosité +10 % au survol, -6 % à l'appui (sans saut vertical), anneau de focus clavier `2px --focus-ring`.
- **Success (Play) / Danger:** même géométrie en vert `#15803d` (ex. « Rejoindre le match ») ou rouge `#dc2626`.
- **Secondary:** fond `--bg-tertiary` (ou transparent), bordure `--border-strong`, texte `--text-main`, survol bordure `--accent`. C'est le rang de tout bouton qui n'est pas l'action du moment (« Tournois N » dans l'en-tête, « Corriger », « Voir l'arbre »).
- **Lien discret:** sans fond ni bordure, icône au trait + texte `--text-dim` (« Changer de serveur ou essayer la démo »).

### Cards / Containers
- **Corner Style:** `6px` (`4px` mobile).
- **Background:** opaque mat `#1b263b` en sombre, `#ffffff` en clair ; sous-blocs internes creusés (`#111a2e` / `#f8fafc`).
- **Shadow Strategy:** aucune ombre sur les cartes ; ombre réservée aux modales et popovers.
- **Border:** `1px` `--glass-border` + filet haut `--glass-border-highlight`.
- **Jaquette absente:** les initiales du jeu (`monogram()` + classe `.monogram`, teinte du jeu par `coverStyle()`) en Bricolage 800, dans une teinte propre au jeu (jamais rouge, ambre ni violet), jamais un carré vide.
- **Chiffres d'en-tête:** les chiffres de l'événement (Événement, Joueurs, Tournois) sont du texte séparé par des filets, pas des boîtes : rien de non cliquable ne doit ressembler à un bouton.

### Inputs / Fields
- **Style:** champ creusé (`#111a2e` sombre / `#f8fafc` clair), bordure `--glass-border`, coins `4px`.
- **Hover / Focus:** bordure `--border-strong` au survol ; bordure `--accent` + anneau `2px --focus-ring` au focus.

### Navigation
- **Bureau:** icône au trait + libellé Onest sur barre ancrée `--sidebar-bg`, élément actif sur fond bleu léger, texte bleu ; Administration en ambre, séparée par un trait.
- **Onglets:** texte simple, l'actif souligné de `2px` par-dessous (bleu dans l'appli, ambre en administration ; seul trait épais permis, il est horizontal).
- **Mobile:** onglets du bas avec icônes au trait et libellé court ; actif en bleu. Barre du haut : trois boutons, le reste dans « Plus ».

### Plan de salle
Le plan s'ouvre centré sur la place du joueur à une échelle lisible. Quand toute la salle est à l'écran et qu'un nom passerait sous 11px, chaque place ne montre que son numéro en grand et la pastille de son équipe. Sinon, sur chaque place : le numéro, le pseudo en grand (coupé avec « … » s'il déborde, en entier dans l'infobulle et la fiche) et, sur une seconde ligne, l'équipe derrière une petite pastille de sa couleur (`teamColor()`). Au projecteur, sous un avatar, l'équipe devient une étiquette courte. La place d'un joueur s'écrit « Poste B1 » avec l'icône épingle, jamais un emoji.

### La Fiole (Signature)
Logo `logo-alambic` : contour bleu 2px, liquide bleu à 60 % d'opacité ; version chargement avec liquide qui bouillonne et bulles qui montent ; version connexion (`login-fiole`, 84px, contour 3px) entourée de la seule lueur bleue de l'appli.

## Do's and Don'ts

### Do:
- **Do** utiliser les variables CSS (`--accent`, `--glass-bg`, `--text-dim`…) plutôt que des couleurs en dur, pour que les deux thèmes suivent.
- **Do** définir chaque nouveau token dans `:root` **et** dans `[data-theme="light"]`.
- **Do** garder un seul bouton bleu principal par zone.
- **Do** vouvoyer dans les textes français de l'appli (l'assistant IA garde sa personnalité propre).
- **Do** vérifier chaque écran en sombre, en clair, sur mobile et à distance (projecteur).

### Don't:
- **Don't** abandonner la fiole/alambic ni le thème sombre : ce sont des engagements d'identité.
- **Don't** utiliser le violet comme couleur d'action ; il reste réservé à la mise en avant.
- **Don't** remettre de verre fumé, de halo derrière les panneaux, de trait coloré épais sur un côté, de pastille sous 12px ni de libellé en capitales espacées.
- **Don't** mélanger bleu et ambre dans un même espace : bleu côté joueurs, ambre dans l'administration ; jamais de texte blanc sur l'ambre vif.
- **Don't** introduire une police chargée depuis internet : l'appli doit fonctionner hors ligne.
