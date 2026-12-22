# 🏆 Le Moteur de Tournois

Le moteur de tournoi d'Alanbix (`tournament_engine.py`) est le cœur opérationnel de la LAN party. Il gère de manière autonome la génération de brackets, la propagation des joueurs, la gestion des scores et la distribution des points globaux.

---

## 🧭 Cycle de Vie d'un Tournoi

Un tournoi traverse quatre statuts principaux dans la base de données :

```mermaid
graph LR
    OPEN[OPEN / Inscriptions] --> RUNNING[RUNNING / En Cours]
    RUNNING --> CLOSED[CLOSED / Clôturé]
    RUNNING --> DONE[DONE / Terminé]
    DONE --> CLOSED
    CLOSED -.->|Ré-ouvrir| DONE
```

1. **OPEN (Ouvert)** : Les inscriptions sont ouvertes. Les joueurs peuvent s'inscrire, se désinscrire ou créer/rejoindre des équipes. À sa première connexion, un joueur peut aussi s'inscrire depuis l'accueil, à l'étape **Mes Tournois** (après l'équipe et la place) : elle liste les tournois ouverts avec un bouton **S'inscrire**, et n'apparaît pas quand aucun tournoi n'est ouvert. À l'étape de la place, le plan montre toute la salle ; il se déplace au doigt ou à la souris et se zoome en pinçant, à la molette ou avec les boutons. Recharger la page garde l'étape en cours.
2. **RUNNING (En Cours)** : Le bracket est verrouillé et généré. Les matchs peuvent être scorés. Les inscriptions sont closes, et les joueurs ne peuvent plus créer, rejoindre, quitter ou supprimer une équipe (un administrateur le peut toujours).
3. **DONE (Terminé)** : Tous les matchs sont joués (ou la manche finale est validée en Chacun pour soi). Les scores restent corrigeables et le tournoi attend sa clôture.
4. **CLOSED (Clôturé)** : Les standings finaux sont figés, les points de classement général sont distribués aux profils des joueurs et les résumés IA sont envoyés.

Un administrateur peut aussi **masquer un tournoi** (icône en forme d'œil, ou `Masquer aux joueurs`) : les joueurs ne le voient plus, ni dans les listes ni sur le Projecteur, jusqu'à ce qu'il soit de nouveau affiché.

---

## 🗂️ Les 4 Formats de Bracket Supportés

### 1. Élimination Simple (`single_elim`)
* Arbre binaire classique.
* **Règle de propagation** : Le perdant est éliminé définitivement. Le gagnant avance au round suivant (`round + 1`, match = `ceil(m/2)`).
* En cas d'effectif impair ou non-puissance de 2, des cases `BYE` sont générées au Round 1.

### 2. Double Élimination (`double_elim`)
* Identique à l'élimination simple mais comporte un **Winners Bracket (WB)** et un **Losers Bracket (LB)**.
* Tout joueur perdant dans le Winners Bracket est basculé (droppé) dans le Losers Bracket à un round équivalent.
* **Algorithme de Drop (Winners -> Losers)** :
  * Les perdants de `WB Round 1` vont vers `LB Round 1`.
  * Les perdants de `WB Round K (K >= 2)` vont vers le round de Losers `LB Round 2*(K-1)`.
* La **Grande Finale (GF)** oppose le gagnant invaincu du Winners Bracket au vainqueur rescapé du Losers Bracket.
* *Note d'affichage* : Le round de la Grande Finale est labellisé `🏆 FINALE` avec un style doré et une marge d'espacement accrue pour le distinguer visuellement. Les rounds Losers vides sont automatiquement masqués du DOM.
* **Projecteur, vue « Matchs à jouer »** : entre les arbres et la page d'informations, le Projecteur liste les matchs prêts des tournois en cours, c'est-à-dire ceux dont tous les adversaires sont connus et le score pas encore saisi. Chaque joueur n'y est appelé qu'à un match à la fois : dans un championnat, où tous les matchs sont connus d'avance, seul son prochain match est montré. Quand un match a un serveur ([lien LANCommander](lancommander.md)), son nom et son adresse s'affichent sur la ligne, et ces matchs passent en premier. La vue est sautée quand aucun match n'est à jouer, et les tournois masqués n'y figurent pas.
* **Affichage Spectateur / Dashboard** : Pour éviter la compression horizontale sur les résolutions standards, le Winners Bracket et le Losers Bracket sont présentés sous forme de couches distinctes et empilés verticalement sur la vue Spectateur.

![Double Élimination](../../../screenshots/fr/tournament_double_elim.png)

### 3. Championnat / Tout contre tous (`round_robin`)
* Pas d'arbre d'élimination. Chaque participant affronte tous les autres participants à tour de rôle.
* Le système utilise l'**Algorithme de Rotation (Circle Method)** pour planifier automatiquement les journées (rounds) de match sans conflit de calendrier.
* Si le nombre de participants est impair, un participant fantôme "BYE" est inséré à chaque round.
* **Poules équilibrées** : les joueurs sont répartis aussi également que possible sans dépasser la taille choisie, et personne ne reste seul : 5 joueurs en poules de 4 donnent une poule de 3 et une de 2. Les salons du Chacun pour Soi suivent la même règle.
* Avec plusieurs poules, la vôtre s'affiche en premier ; sur téléphone, les poules sont empilées les unes sous les autres.
* En tournoi par équipes, la saisie du score affiche le nom des deux équipes : on saisit le score de son équipe, pas un score personnel.

* **Lisibilité Spectateur** : Le format dispose de cartes contrastées qui restent lisibles au-dessus des arrière-plans cinématiques de jeux.

![Championnat](../../../screenshots/fr/tournament_round_robin.png)

### 4. Chacun pour Soi (`ffa` / Free For All)
* Adapté aux jeux de course (Trackmania, Mario Kart) ou de combat multijoueur (Smash à 4).
* Une manche se compose d'une seule série de placements.
* Chaque joueur saisit son propre résultat de manche (un administrateur peut tout saisir). L'administrateur valide ensuite la manche et définit combien de joueurs avancent à la manche suivante.
* **Tableau de bord** : une fois son résultat saisi, le match quitte la liste « à jouer » de « Mes Matchs » et passe dans les résultats, avec une horloge et la mention « en attente des autres joueurs ». Le crayon rouvre la saisie pour le corriger tant que la manche suivante n'a pas commencé.
* **Vue en arbre** : les manches s'affichent de gauche à droite, chaque salon (groupe de joueurs) est relié aux salons d'où viennent ses joueurs ; zoom, déplacement et « Recentrer » comme pour l'arbre d'élimination. L'administrateur choisit le nombre de qualifiés **par salon** pour la manche suivante. La manche suivante doit garder au moins 2 joueurs et en éliminer au moins un ; pour désigner le vainqueur, utilisez « Terminer le tournoi ».
* **Mise en page fluide** : La vue spectateur utilise une disposition flexible (`flex-wrap`) et une hauteur dynamique (`fit-content`) qui élimine tout grand espace vide superflu entre les manches.
* **Annulation de manche (Rollback)** : Les annulations de manche FFA sont sécurisées par une modale de confirmation inline non intrusive (évitant ainsi les `window.confirm` bloquants du navigateur).

![FFA](../../../screenshots/fr/tournament_ffa.png)

---

### Poules puis phase finale (option des formats à élimination)
À la création (ou à l'édition avant le lancement), choisissez **« Poules, puis phase finale »** avec la taille des poules et le nombre de qualifiés par poule. La phase finale demande au moins 2 qualifiés en tout : avec un seul qualifié par poule, il faut au moins 2 poules, sinon le lancement du tournoi est refusé. Le nombre de qualifiés reste modifiable avec « Éditer » jusqu'au lancement de la phase finale.
1. **Phase de poules** : chaque poule joue un championnat (3 points la victoire, 1 le nul). Les tableaux de poule sont affichés avec les qualifiés en surbrillance.
2. Quand tous les matchs de poule sont joués, l'organisateur clique sur **« Lancer la phase finale »** : les qualifiés (premiers de poule d'abord, puis deuxièmes…) sont placés dans l'arbre d'élimination, en évitant de refaire un match de poule au premier tour.
3. L'onglet **Poules** reste consultable pendant la phase finale ; **« Revenir aux poules »** annule l'arbre tant qu'aucun match de la phase finale n'a été joué.
Les joueurs éliminés en poules sont classés derrière ceux de la phase finale. Une fois le tournoi lancé, le format et le mode de jeu sont verrouillés (réinitialisez le tournoi pour les changer).

![Phase de poules](../../../screenshots/fr/tournament_groups.png)

## ⚙️ Les Mécaniques de Match et de Score

### La page d'un tournoi (sur ordinateur)
En haut, une en-tête illustrée par l'image du jeu donne le nom du tournoi, son état, le jeu et le format ; pour un joueur qui a un match à jouer, la saisie rapide de son score vient juste dessous, puis l'arbre occupe le reste de la page.

* **Changer de tournoi** : la liste des tournois est rangée à gauche de la page. Le bouton `Tournois` de l'en-tête la replie pour donner toute la largeur à l'arbre, et la rouvre ; ce choix est gardé par navigateur.
* **`Règles`, `Joueurs`, `Classement live`** : ces informations s'ouvrent depuis l'en-tête.
* **Administration** : un administrateur a, sous l'en-tête, une ligne avec ses actions directes (lancer, terminer, réinitialiser, masquer, éditer ; terminer et réinitialiser demandent une confirmation sur place). Le bouton `Admin` de l'en-tête la replie ; ce choix est gardé lui aussi.

Un tournoi encore ouvert aux inscriptions garde la même en-tête, avec le bouton `Rejoindre` (ou `Se désinscrire`, qui demande une confirmation), et affiche dessous les inscrits et les équipes à la place de l'arbre. Sur téléphone, des pastilles sous le sélecteur ouvrent les règles, les joueurs, le classement et l'administration.

### Les tournois sur l'accueil
Sur ordinateur, l'onglet **Tournois en cours** de l'accueil montre une carte par tournoi : le jeu, le nombre de joueurs, l'avancement (matchs joués sur le total) et, pour le joueur connecté, s'il a un match à jouer et contre qui. Un clic sur la carte ouvre l'arbre du tournoi. Les tournois en cours viennent d'abord, puis ceux ouverts aux inscriptions, puis les tournois terminés.

### Identification visuelle du joueur
Le pseudo du joueur connecté (ou le nom de son équipe globale/de tournoi) est mis en surbrillance dans l'arbre du tournoi avec un fond teinté et un contour fin, adapté aux thèmes clair et sombre, pour tous les formats de bracket (Single/Double Élim, Round Robin, FFA).

### La Saisie et le Verrouillage Automatique (🔒)
* **Qui peut saisir ?** N'importe quel joueur participant au match concerné (si l'adversaire est déterminé), ou un Administrateur. La page d'accueil et la Régie proposent aussi cette saisie.
* **Saisie sur match TBD** : Il est interdit de saisir des scores sur un match dont l'adversaire n'est pas encore déterminé (joueur TBD, ID 0), ou sur une exemption (BYE) que le serveur règle seul, même pour un administrateur. Les champs de saisie correspondants sont automatiquement masqués sur le frontend et le backend rejette ces scores afin de prévenir la corruption des brackets.
* **Scores impossibles refusés** : le serveur refuse, pour tout le monde, un score qui ne peut pas exister : pas exactement un score par joueur ou équipe du match, un score négatif, un seul côté renseigné, une égalité dans un match à élimination (même si les poules autorisaient les nuls), une égalité quand les nuls ne sont pas autorisés, autre chose que 1 ou 0 en mode victoire / défaite, et toute saisie sur un tournoi clôturé (rouvrez-le d'abord). Un score refusé ne change rien au tournoi, et le message dit pourquoi.
* **Lancement et inscriptions** : un tournoi déjà lancé ne peut pas être relancé (le tirage effacerait tous les scores : « Réinitialiser » d'abord), et personne ne peut s'y inscrire après le tirage.
* **Fusion intelligente des scores** : Les scores saisis sont fusionnés de manière atomique avec les données existantes sur le backend pour éviter les conditions de concurrence (race conditions) et les écrasements accidentels en cas de soumission simultanée.
* **Le délai de saisie (5 s)** : Après validation par un joueur, le score reste annulable pendant 5 secondes avant d'être envoyé, pour rattraper une faute de frappe. Le score d'un administrateur part aussitôt.
* **Correction par les joueurs** : Un joueur peut corriger un match terminé (le sien, ou celui de son adversaire direct) tant que le tournoi n'a pas avancé au-delà de ce match. Ensuite, le match est verrouillé (🔒).
* **Forçage Admin** : Un Administrateur peut toujours corriger un score verrouillé.

### La Résolution récursive des "BYE"
* Si un joueur n'a pas d'adversaire au Round 1 (suite à un nombre impair de participants), le moteur de tournoi détecte un match `[Joueur, 0]`.
* Grâce à la fonction `_is_genuine_bye()`, le serveur remonte le tirage jusqu'au Round 1 : il vérifie si la place vide est un "vrai" BYE définitif ou si elle attend un vainqueur de match précédent.
* Si c'est un BYE, le joueur est automatiquement propagé au round suivant sans que l'administrateur n'ait à intervenir.

---

## 👥 Gestion des Équipes de Tournoi (Self-Service)

Lorsque l'option **Utiliser des équipes** (`config.use_teams = true`) est activée pour un tournoi :

1. **Création d'Équipe** : Tout joueur inscrit au tournoi peut créer sa propre équipe de jeu via le bouton `Créer une équipe`. Le créateur en devient le "propriétaire" (`created_by`) et le référent/capitaine (`👑`).
2. **Rejoindre une Équipe** : Un joueur inscrit et n'ayant pas d'équipe voit un bouton `⭐ Rejoindre` sur les équipes qui ne sont ni complètes ni verrouillées.
3. **Contrainte de taille (`team_size`)** : Le backend vérifie via l'endpoint `add_team_member` que la taille de l'équipe ne dépasse pas la limite définie sous peine de renvoyer un code HTTP 400.
4. **ID Équipes Négatifs** : Pour distinguer les joueurs des équipes dans les tables SQLite, les identifiants d'équipes dans le bracket sont négatifs (`-team_id`). Un dictionnaire `config._team_map` maintient la liaison Nom ↔ ID pour l'affichage en temps réel.
5. **Verrouillage d'Équipes & Rôle de Capitaine (`👑`)** :
   * **3 modes configurables par tournoi** : Ouvert (`open`), Contrôle Capitaine (`captain_only`), ou Contrôle Strict Admin (`admin_only`).
   * Le capitaine peut verrouiller/déverrouiller son équipe en un clic (`🔒`/`🔓`).
   * Un joueur peut quitter une équipe même si elle est verrouillée (empêche les entrées sans bloquer les sorties).
   * L'administrateur conserve un droit de bypass absolu (assignation de joueur, nomination de capitaine, forçage de verrou).
6. **Accordéons / Repliage des Équipes** : Boutons `Tout replier` et `Tout déplier` dans l'en-tête de la section pour naviguer fluidement dans les tournois réunissant des dizaines d'équipes.
7. **Édition à chaud & Changement de jeu (Game Swap)** : Modale d'édition accessible aux organisateurs permettant d'ajuster le nom, les consignes et de permuter le jeu associé (`game_id`) sans jamais altérer les matchs joués ou les scores enregistrés.

![Équipes de tournoi](../../../screenshots/fr/tournament_teams.png)

---

## 💰 Clôture, Distribution & Rollback des Points

### Bouton "Clôturer & Distribuer" (Admin)
Au clic sur ce bouton, le serveur calcule les scores et applique la grille de points configurée :
* `pts_winner` : Points attribués au 1er.
* `pts_second` : Points attribués au 2ème.
* `pts_third` : Points attribués au 3ème.
* `pts_participation` : Points attribués par match joué.
* `pts_per_match` : Bonus selon le score, de la valeur saisie (minimum) au double de cette valeur (maximum).

Les points calculés sont ajoutés définitivement à la colonne `points` de la table `users`. En cas de tournoi en équipe, tous les membres de l'équipe se voient attribuer ces points individuellement.

### Bouton "Ré-ouvrir" (Rollback Admin)
Si un tournoi a été clôturé par erreur :
1. L'admin clique sur **Ré-ouvrir**.
2. Le backend récupère l'historique des points distribués stocké dans le champ `results` (JSON) du tournoi.
3. Le serveur soustrait exactement ces deltas de points des profils des joueurs concernés, ramenant le tournoi à l'état **DONE** sans corrompre le classement général.

---

## 🎛️ Lexique des Boutons & Actions Clés

### Côté Administrateur (🛡️)
* **Bouton `Lancer`** : Génère le bracket initial à partir des participants inscrits. Passe le statut de `OPEN` à `RUNNING`.
* **Bouton `Répartir`** : (Seulement en mode Équipes, statut `OPEN`) Répartit aléatoirement les joueurs inscrits dans les équipes déjà créées, jusqu'à la taille configurée.
* **Bouton `Inscrire tout le monde`** : Inscrit en une fois tous les comptes au tournoi.
* **Bouton `Désinscrire tout`** : Vide la liste des participants et supprime toutes les équipes créées pour ce tournoi.
* **Bouton `Clôturer & Distribuer`** : Calcule les podiums, attribue les points globaux et met à jour le statut en `CLOSED`.
* **Bouton `Ré-ouvrir`** : Annule la clôture et lance la soustraction automatique des points distribués.
* **Forçage de Score (Saisie Admin)** : En cliquant sur un match du bracket (même s'il est verrouillé 🔒), l'admin accède à un panneau d'édition prioritaire pour corriger n'importe quel score.
* **Bouton `Supprimer` (Icône Corbeille)** : Après confirmation de sécurité, supprime définitivement le tournoi et toutes ses données associées (participants, équipes).

### Côté Joueur (👥)
* **Bouton `Rejoindre un tournoi`** (tableau de bord, panneau « Mes Matchs ») : Quand le joueur n'a aucun match à jouer, le panneau indique combien de tournois ouverts l'attendent encore et ce bouton ouvre le premier. S'il est déjà inscrit partout, il lit « Inscription faite, en attente du lancement ».
* **Boutons `S'inscrire` / `Se désinscrire`** : Permet de rejoindre ou quitter la liste des participants au tournoi (uniquement lorsque le statut est `OPEN`).
* **Bouton `Créer une équipe`** : (Seulement si le mode équipe est activé, statut `OPEN`) Crée une structure d'équipe vide. Le joueur en devient le propriétaire (`created_by`).
* **Bouton `⭐ Rejoindre`** : Permet à un joueur inscrit de rejoindre une équipe incomplète d'un autre joueur.
* **Bouton `Quitter l'équipe`** : Retire le joueur de son équipe actuelle.
* **Bouton `Dissoudre l'équipe`** : (Propriétaire uniquement) Supprime l'équipe et libère tous ses membres.
* **Bouton `Saisir le score`** (sur un match actif) : Ouvre le panneau de saisie des scores (soumis au cooldown de validation de 5s).
