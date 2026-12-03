# 🗺️ Plan de Salle Interactif

Le plan de salle interactif d'Alanbix permet de représenter graphiquement la disposition physique de la LAN, de gérer l'attribution des sièges et de faciliter la localisation des participants.

![Plan de salle](../../../screenshots/fr/room_plan.png)

---

## 🛠️ L'Éditeur de Salle (Vue Administrateur)

Accessible aux administrateurs depuis la page **Plan Salle**, bouton **Éditer**. Cet éditeur permet de concevoir le plan physique de l'événement grâce à un canevas 2D interactif.

### Les Éléments Disponibles (barre d'outils)
La barre d'outils ajoute les éléments suivants sur le canevas (**+ Table**, puis la liste des éléments avec **+ Élément**) ; ils se déplacent ensuite à la souris :
* **Siège** : L'élément principal sur lequel un joueur peut s'asseoir.
* **Table** : Meubles de différentes dimensions pour structurer les rangées.
* **Éléments Structurels** : Portes, Racks Techniques, Écrans de projection, **Bornes Wi-Fi**, élément générique.
* **Éléments de Vie** : Coin Cuisine, Bar de ravitaillement, Sanitaires (WC).

![Éditeur de Salle](../../../screenshots/fr/room_plan_editor.png)

### Actions sur les Éléments du Canevas
* **Sélection et Déplacement** : Cliquez sur une table ou un élément pour le sélectionner (contour bleu) : un panneau s'ouvre dans le coin du plan avec son nom, son nombre de sièges, « Sièges auto », « Ajouter une place », **Pivoter de 90°**, **Dupliquer** (une table avec ses sièges, posée sur la première place libre en dessous) et **Supprimer**. Maintenez le clic pour le déplacer : des **guides d'alignement** apparaissent quand ses bords ou son centre s'alignent avec un autre objet, et une pile de tables se cale sur un écart égal (repères roses). Cliquer dans le vide désélectionne.
* **Tout effacer** : vide le plan dans l'éditeur après confirmation ; Ctrl+Z le restaure tant qu'il n'est pas enregistré. À l'enregistrement, les joueurs assis sur une place qui n'existe plus sont libérés (vaut pour toute place supprimée). La zone dangereuse de l'administration propose aussi « Plan de salle » pour le supprimer directement.
* **Clavier** : flèches pour déplacer la sélection (Maj : 5 cases), Suppr pour supprimer (Entrée confirme une table), Ctrl+D pour dupliquer, Échap pour désélectionner, Ctrl+Z / Ctrl+Y pour annuler / rétablir (100 étapes), Ctrl+S pour enregistrer.
* **Modifications non enregistrées** : une pastille « Non enregistré » s'affiche à côté du bouton Sauvegarder ; fermer l'éditeur ou quitter la page propose alors de rester, d'abandonner les modifications ou d'enregistrer.
* **Lisibilité** : les sièges affichent leur numéro (`7` plutôt que `T1_S7`), seule la table sélectionnée montre son bouton `+`, et les éléments (porte, cuisine, bar, toilettes, rack, écran, borne Wi-Fi) utilisent les icônes au trait de l'application, sur tous les plans (éditeur, tableau de bord, Projecteur, accueil).
* **L'assistant IA connaît les éléments** : un joueur peut lui demander « où est la borne Wi-Fi ? » ou « où sont les toilettes ? ». Il répond avec des repères et une direction (« entre la Table 2 et la Table 3, côté droit de la salle »), une distance approximative seulement en complément, et peut proposer les places libres les plus proches d'une borne Wi-Fi. `@Alanbix` le sait aussi dans le chat public. Pensez donc à placer les bornes Wi-Fi, les toilettes et la porte sur le plan.
* **Rotation coordonnée** : Cliquer sur la poignée de rotation d'une table (au bout droit de la table) et la faire pivoter déplace et oriente automatiquement tous les sièges associés en arc de cercle autour du centre de la table.
* **Confirmation de suppression (Table)** : Supprimer une table affiche une boîte de confirmation visuelle (`✓` / `✕`) affichée au centre de la table, à la place de son nom, pour éviter tout clic accidentel, et supprime automatiquement en cascade tous les sièges associés à cette table.
* **Ajout direct de siège** : Les sièges se placent **autour** de la table, comme des chaises : une rangée le long du bord haut, puis une le long du bord bas, centrées sur sa longueur. Un bouton vert `+` (siège fantôme) s'affiche à la prochaine place libre ; cliquer dessus génère un siège avec un ID séquentiel unique (ex. `T5_S9`). Le bouton saute les places couvertes par une autre table ou un autre siège, et disparaît quand les deux rangées sont pleines : pour plus de places, allongez la table (une table de 300 accueille 5 sièges par côté). Un siège reste lié à sa table par son ID, donc la suit quand elle est déplacée ou tournée. Une nouvelle table est fine (80 de profondeur) et se pose en laissant la place de ses sièges. Le bouton **+ Poste** de la barre d'outils continue au-delà, sur des rangées supplémentaires juste au-dessus puis en dessous de la table. Les plans plus anciens, avec les sièges sur la table, restent valables.
* **Sièges auto** : activée par défaut sur chaque nouvelle table (qui arrive donc avec ses sièges) et sur les tables du générateur ; cochée pour la table sélectionnée (cliquer sur une table la sélectionne), cette case donne à la table autant de sièges que sa longueur en accueille, et les ajoute ou les retire pendant qu'on la redimensionne. L'ajout de sièges un par un est alors verrouillé sur cette table jusqu'à ce que la case soit décochée. Un siège occupé par un joueur n'est jamais retiré : il passe sur une rangée supplémentaire.
* **Ouverture sur votre place** : un joueur installé voit d'abord sa place et ses voisins, à une taille où les pseudos se lisent. Le bouton **Recentrer** (ou le chargement, pour qui n'a pas encore de place) calcule la boîte englobante de tous les éléments (tables, chaises, décorations) et affiche toute la salle avec une marge de 15px.
* **Vue d'ensemble lisible** : quand toute la salle est à l'écran et qu'un pseudo s'afficherait sous 11 px, une place prise montre l'avatar du joueur, ou à défaut ses initiales (« PH » pour PixelHunter), entouré de la couleur de son équipe ; une place libre montre son numéro en grand. Le pseudo complet reste dans l'infobulle et la fiche de la place. En zoomant, les pseudos reviennent.
* **Sauvegarde** : Bouton **Sauvegarder** (ou Ctrl+S). Le plan est enregistré dans la table SQLite `room_map` et mis à jour en direct chez tous les joueurs.

---

## 🪑 L'Assignation des Places

Le système gère l'association entre les comptes utilisateurs et les identifiants de sièges placés sur la carte.

### Choix en Libre-Service (Joueur)
* Depuis la vue Plan de Salle publique, un joueur connecté clique sur un siège libre : sa fiche s'ouvre avec **S'installer ici**. Une place déjà prise ne peut pas être réservée, même si deux joueurs cliquent en même temps.
* Son pseudo et son avatar apparaissent immédiatement sur le plan pour tous les autres utilisateurs grâce à la synchronisation WebSocket.
* Si le joueur change d'avis, le lien **Libérer ma place** en haut de la page lui rend sa liberté.
* L'administrateur peut verrouiller le placement : les joueurs ne peuvent alors plus choisir ni quitter leur place.

![Plan de Salle Zoom](../../../screenshots/fr/room_plan_zoom.png)

### La fiche d'une place
Cliquer sur une place ouvre sa fiche : une bulle à côté de la chaise sur ordinateur, un panneau en bas de l'écran sur téléphone. Elle se ferme avec la croix, Échap ou un clic ailleurs ; cliquer sur une autre place ouvre directement la sienne.
* **Le joueur assis** : avatar, pseudo, **En ligne / Hors ligne**, équipe, et l'étiquette **Coéquipier** s'il est dans votre équipe.
* **Son match à jouer** : pour chaque tournoi en cours, le match prêt auquel il est appelé (« PixelHunter vs CyberWolf »). **Voir** ouvre le tournoi centré sur ce match, entouré en orange quelques secondes.
* **Envoyer un message** ouvre la conversation avec lui ; sur sa propre place, le bouton devient **Libérer ma place**.

![Fiche d'une place (administrateur)](../../../screenshots/fr/room_plan_card.png)

### Administration et Assignation Manuelle
* **Glisser-déposer** : l'administrateur prend un joueur assis et le lâche sur une autre place (sur téléphone, un appui long sur la place, puis glisser). Sur une place libre, le joueur s'y installe ; sur une place occupée, les deux joueurs **échangent leur place** aussitôt.
* **Joueurs à placer** : sous le plan, la barre liste les joueurs sans place. On en glisse un sur une place, ou on clique sur lui puis sur la place. Lâché sur une place occupée, il demande d'abord « Remplacer DragonByte par Basalt ? » dans la fiche ; l'occupant revient alors dans la liste. Glisser un joueur assis sur cette barre libère sa place.
* **Fiche, partie Administration** : sous ce que voit un joueur, **Libérer la place** et **Gérer le joueur**, qui ouvre la même fiche joueur que dans Administration › Joueurs. Sur une place libre, la fiche propose aussi la liste des joueurs à placer.
* Le serveur refuse toujours deux joueurs sur une même place.
* **Bouton "Libérer tout" (Bulk Unassign)** : Situé dans l'en-tête de l'éditeur d'administration. Ce bouton envoie une requête `POST /room/admin-unassign-all` au backend pour désassigner instantanément tous les joueurs de la salle d'un seul coup (pratique lors de la réinitialisation de l'événement). Une confirmation « Oui, tout libérer » est demandée avant l'action.
* **Plan vide** : tant qu'aucune table ni aucun poste n'existe, la page affiche un message explicatif ; l'administrateur dispose d'un bouton « Dessiner le plan » qui ouvre directement l'éditeur.

---

## 🖱️ Navigation Avancée : Zoom Centré sur le Curseur

Pour offrir une expérience fluide, le plan de salle dispose d'un moteur de manipulation 2D (Pan & Zoom) codé en Vanilla JS sans aucune dépendance externe lourde.

* **Zoom Centré** : L'utilisation de la molette de la souris oriente le facteur d'échelle directement vers la position physique du pointeur de la souris (et non vers le coin supérieur gauche du conteneur).
* **Pan (Déplacement)** : Maintenez le bouton gauche de la souris enfoncé (ou glissez avec un doigt sur tablette/mobile) pour faire glisser le plan.
* **Filtre de Sécurité Drag-Threshold** : Le système applique un seuil de pixels minimum avant de valider un déplacement. Cela évite de déplacer accidentellement la carte lorsqu'un joueur souhaite simplement cliquer sur son siège.

---

## 🔗 Synergie avec les Brackets de Tournois

Une fonctionnalité unique d'Alanbix est le croisement de données entre l'emplacement physique et l'état des matchs de tournoi :
* Dans l'arbre d'un tournoi actif, à côté du pseudo de chaque joueur dans un match, apparaît un petit badge représentant son numéro de siège (ex: **T1_S5**).
* **Clic de Localisation** : Cliquer sur ce badge de siège téléporte l'utilisateur directement sur la vue Plan de Salle, centre automatiquement la caméra sur le poste de ce joueur et applique une animation de pulsation pour le mettre en évidence.
