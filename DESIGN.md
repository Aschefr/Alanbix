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
    letterSpacing: "0.05em"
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
  glass-panel:
    backgroundColor: "#1b263b"
    rounded: "{rounded.lg}"
  input:
    backgroundColor: "#111a2e"
    textColor: "{colors.frost-text}"
    rounded: "{rounded.md}"
---

# Design System: Alanbix

## Overview

**Creative North Star: "Le Labo de l'Alambic"**

Alanbix est un alambic : du verre, un liquide bleu qui distille l'information, des reflets nets. L'interface est un laboratoire nocturne, avec des panneaux de verre fumé posés sur un fond ardoise profond. Un halo bleu et violet très diffus flotte derrière eux, comme la lueur d'un liquide. La fiole penchée (logo `logo-alambic`, remplie de bleu) est la signature visuelle et réapparaît dans le chargement (bulles qui bouillonnent).

L'application est un outil (mode Operate) : la lisibilité dans une salle sombre, sur PC, téléphone et projecteur, passe avant l'effet. Le thème sombre est le thème par défaut. Le thème clair reprend exactement les mêmes teintes (ardoise + bleu) en version lumineuse : c'est le même labo, de jour.

**Key Characteristics:**
- Fond ardoise nuit mat (`#0f172a`), barre latérale ancrée (`#131d33`), panneaux opaques (`#1b263b`) et champs creusés (`#111a2e`), inspirés de la sobriété de LANCommander v2.2.
- Un seul bleu d'action (`#2563eb` / `#3b82f6`), vert Play (`#15803d`) réservé au lancement / validation directe (« Rejoindre le match ») ; le violet reste réservé à la mise en avant (mentions, surlignages).
- Titres en Bricolage Grotesque, texte en Onest, chiffres/scores en `tabular-nums`, polices embarquées localement (fonctionne hors internet).
- Icônes au trait (composant `Icon`) sur toute l'interface ; coins tendus (`2px` badges, `4px` boutons/champs, `6px` cartes et modales).
- Mobile (≤ 900px) : version compacte et plate (rayons `2/3/4px`).

## Colors

Palette froide ardoise + bleu, déclinée en deux luminosités qui partagent les mêmes teintes.

### Primary
- **Bleu Alambic** (#3b82f6 en sombre, #2563eb en clair) : boutons principaux, liens, étape active, liquide de la fiole, halo des boutons (`--accent-glow`).

### Secondary
- **Violet Distillat** (#a855f7) : mise en avant uniquement (messages qui te mentionnent, surlignage, boutons de chat d'équipe qui pulsent). Fond `--highlight-bg` translucide.

### Tertiary
- **Ambre Admin** (#f59e0b) : signale l'espace d'administration (lien « Administration ») et les avertissements ; aussi les coéquipiers sur le plan de salle.

### Neutral
- **Ardoise Nuit** (#0f172a) : fond de page sombre ; texte principal en clair.
- **Ardoise Panneau** (#1e293b) / **Ardoise Relief** (#334155) : surfaces secondaires et tertiaires.
- **Givre** (#f8fafc) : texte principal en sombre. **Brume** (#94a3b8) : texte secondaire en sombre (#475569 en clair).
- **Jour** (#f1f5f9) fond clair, panneaux blancs (#ffffff), bordures #cbd5e1.
- États : **Vert Victoire** (#22c55e / #16a34a), **Rouge Alerte** (#ef4444 / #dc2626).

### Named Rules
**La Règle du Liquide Unique.** Le bleu est la seule couleur d'action. Un bouton principal par zone ; le violet ne déclenche jamais d'action, il attire seulement l'œil.

**La Règle des Deux Luminosités.** Tout token existe en paire sombre/clair (`:root` puis `[data-theme="light"]`) avec la même teinte. Une couleur ajoutée sans son pendant clair est un bug.

## Typography

**Display Font:** Bricolage Grotesque (variable 200–800, avec Segoe UI, system-ui)
**Body Font:** Onest (variable 100–900, avec -apple-system, Segoe UI, Roboto)

**Character:** Bricolage Grotesque, expressive et un peu « bricolée » (en accord avec l'humour de la mascotte), porte les titres et le nom Alanbix ; Onest, neutre et très lisible en petit, porte tout le reste. Choisies le 2026-10-31 en remplacement d'Outfit et Inter (comparaison visuelle, option B).

### Hierarchy
Une seule échelle, en variables dans `app.css` ; chaque page s'y réfère au lieu de fixer ses propres tailles.
- **Titre de page** `--fs-page` (700, 1.625rem ; 1.375rem sur mobile) : un seul `h1` par page ; `title-premium` y ajoute le dégradé blanc → brume (sombre) ou encre → bleu (clair).
- **Titre de section** `--fs-section` (700, 1.0625rem) : en-têtes de blocs (« Mes matchs », « Appels à l'aide »).
- **Sous-section / onglets** `--fs-sub` (600–700, 0.875rem) : sous-titres en capitales espacées, onglets internes.
- **Menu latéral** `--fs-nav` (600, 0.9375rem) : la page active a un fond bleu léger et un trait bleu à gauche.
- **Body** (400, 1rem) : texte courant, champs.
- **Label** (600, 0.75rem, majuscules, espacement léger) : étiquettes de champs, badges.

## Layout

Bureau : barre latérale fixe ancrée au bord gauche (`220px`, fond `--sidebar-bg`, séparée par un filet `1px`) avec logo, navigation icônes au trait + libellé, lien Administration ambre séparé, carte utilisateur et actions en bas ; contenu à droite. En Administration, les 8 onglets tiennent sur une seule ligne sur ordinateur.

Mobile (≤ 900px) : barre du haut compacte (40px, logo + icônes d'action) et barre d'onglets en bas (44px : Accueil, Tournois, Messages, Assistant, Profil) en surfaces mates opaques. Respect des zones sûres (`--safe-*`). Densité resserrée, coins tendus (`2/3/4px`).

Espacements : base 1rem, boutons 0.55rem × 1.15rem, conteneurs avec gap de 1rem.

## Elevation & Depth

Profondeur par **étagement des tons mats et trois niveaux de bordures** (repos `--glass-border`, survol `--border-strong`, actif `--accent`) plutôt que par glassmorphism ou halos néon. Les panneaux `.glass` et les champs creusés (`--surface-sunken`) ne portent aucune ombre portée. Les **fenêtres flottantes** (modales, menus, toasts) sont les seules surfaces à projeter une ombre marquée (`--modal-shadow` / `--popover-shadow`).

### Shadow Vocabulary
- **Cartes / Panneaux** : `none` (hiérarchie par contraste de ton `#0f172a → #1b263b` et filet `1px`).
- **Boutons pleins** : liseré supérieur lumineux `--btn-inset` (`inset 0 1px 0 rgba(255,255,255,0.16)`), sans halo ni soulèvement au survol.
- **Popovers / Toasts** : `0 12px 32px rgba(0,0,0,0.55)` sombre / `0 10px 28px rgba(15,23,42,0.14)` clair.
- **Modales** : `0 24px 64px rgba(0,0,0,0.72)` sombre / `0 24px 64px rgba(15,23,42,0.24)` clair.

### Named Rules
**La Règle des Trois Bordures.** Repos discret (`--glass-border`), survol net (`--border-strong`), focus/actif coloré (`--accent` + anneau `2px --focus-ring`).

## Shapes

Coins tendus et architecturaux inspirés de LANCommander v2.2 : badges `2px` (`--radius-sm`), boutons/champs/onglets `4px` (`--radius-md`), cartes et modales `6px` (`--radius-lg`). Cercles (ou forme choisie par le joueur) pour les avatars. Sur mobile, les rayons passent à `2/3/4px`. La fiole du logo garde sa forme propre (`50% 50% 50% 10%`, inclinée de -15°).

## Components

### Buttons
- **Shape:** coins `4px` (`--radius-md`).
- **Primary:** fond `--accent-solid` (`#2563eb`), texte blanc, 600, liseré supérieur lumineux `--btn-inset`, bordure subtile `1px`.
- **Hover / Active / Focus:** luminosité +10 % au survol, -6 % à l'appui (sans saut vertical), anneau de focus clavier `2px --focus-ring`.
- **Success (Play) / Danger:** même géométrie en vert `#15803d` (ex. « Rejoindre le match ») ou rouge `#dc2626`.
- **Secondary:** fond `--bg-tertiary`, bordure `--border-strong`, texte `--text-main`, survol bordure `--accent`.

### Cards / Containers
- **Corner Style:** `6px` (`4px` mobile).
- **Background:** opaque mat `#1b263b` en sombre, `#ffffff` en clair ; sous-blocs internes creusés (`#111a2e` / `#f8fafc`).
- **Shadow Strategy:** aucune ombre sur les cartes ; ombre réservée aux modales et popovers.
- **Border:** `1px` `--glass-border` + filet haut `--glass-border-highlight`.

### Inputs / Fields
- **Style:** champ creusé (`#111a2e` sombre / `#f8fafc` clair), bordure `--glass-border`, coins `4px`.
- **Hover / Focus:** bordure `--border-strong` au survol ; bordure `--accent` + anneau `2px --focus-ring` au focus.

### Navigation
- **Bureau:** icône au trait + libellé Onest sur barre ancrée `--sidebar-bg`, élément actif en bleu avec filet gauche `3px` ; Administration en ambre, séparée par un trait.
- **Mobile:** onglets du bas avec icônes au trait et libellé court ; actif en bleu.

### La Fiole (Signature)
Logo `logo-alambic` : contour bleu 2px, liquide bleu à 60 % d'opacité qui luit ; version chargement avec liquide qui bouillonne et bulles qui montent.

## Do's and Don'ts

### Do:
- **Do** utiliser les variables CSS (`--accent`, `--glass-bg`, `--text-dim`…) plutôt que des couleurs en dur, pour que les deux thèmes suivent.
- **Do** définir chaque nouveau token dans `:root` **et** dans `[data-theme="light"]`.
- **Do** garder un seul bouton bleu principal par zone.
- **Do** vérifier chaque écran en sombre, en clair, sur mobile et à distance (projecteur).

### Don't:
- **Don't** abandonner la fiole/alambic ni le thème sombre : ce sont des engagements d'identité.
- **Don't** utiliser le violet comme couleur d'action ; il reste réservé à la mise en avant.
- **Don't** introduire une police chargée depuis internet : l'appli doit fonctionner hors ligne.
