# 📊 Classements, Statistiques & Distinctions (Awards)

Alanbix propose un système complet pour suivre les performances individuelles et collectives tout au long de la LAN. Les classements sont calculés à la fois de manière persistante (en base de données) et de manière prévisionnelle (temps réel frontend).

---

## 🏆 Le Leaderboard Global Individuel

Accessible depuis l'onglet **Classement** de l'accueil et sur le Projecteur. Il liste les joueurs triés par points : les points acquis (colonne `points` de la table `users`), auxquels s'ajoutent les points provisoires des tournois en cours. La page **Joueurs** affiche le même total.

### Les Indicateurs de Progression (↑↓ NEW)
Pour rendre le classement dynamique, le frontend mémorise le dernier état du leaderboard dans la variable `previousLeaderboard` (persistance temporaire en mémoire locale).
À chaque rafraîchissement des données (via API ou WebSocket) :
* Si un joueur monte de $N$ places : Un badge vert **↑N** apparaît à côté de son nom.
* Si un joueur descend de $N$ places : Un badge rouge **↓N** apparaît.
* Si un joueur n'était pas présent dans le Top 10 lors du snapshot précédent et y fait son entrée : Un badge orange **NEW** s'affiche.
* Si sa position est inchangée : Aucun badge n'est affiché.

---

## 👥 Le Leaderboard des Équipes

Ce classement groupe les joueurs par la valeur de leur colonne `User.team_name` (leur équipe globale déclarée sur leur profil). Les lignes d'équipes sont colorées en violet (`var(--primary-purple)`) pour se distinguer du classement individuel.

### Les 2 Modes de Calcul de Score
L'administrateur peut choisir le mode de calcul depuis **Administration › Réglages › Général** (clé de configuration SQLite `team_scoring_mode`) :

1. **Mode Brut (`raw`)** :
   $$\text{Score Équipe} = \sum \text{Points de tous les membres}$$
   *Idéal si toutes les équipes ont le même nombre de joueurs.*
2. **Mode Pondéré (`weighted`)** :
   $$\text{Score Équipe} = \frac{\sum \text{Points de tous les membres}}{\text{Nombre de membres de l'équipe}}$$
   *Recommandé si la taille des équipes est déséquilibrée. Cela évite qu'une équipe de 8 joueurs écrase systématiquement une équipe de 3 joueurs.*

### Vue Expandable (Détail des membres)
Cliquer sur une ligne d'équipe dans le classement déploie instantanément un panneau listant tous les membres de cette équipe triés par points individuels, montrant ainsi la contribution exacte de chaque membre au score global.

---

## 🗂️ Fiche Joueur, Profil & Avatars Personnalisés
Cliquer sur le nom d'un joueur n'importe où sur l'application (leaderboards, annuaire, arbre de tournoi) ouvre une modale de profil complète (fond opaque `var(--bg-secondary)`) qui affiche :
1. **Statistiques Clés** : Score total, nombre de tournois disputés, et trophées remportés.
2. **Historique des Matchs** : La liste complète des tournois auxquels le joueur a participé. Pour chaque tournoi, un badge couleur indique le statut (**INSCRIT**, **EN COURS**, **TERMINE**), sa place finale, et le détail du calcul des points obtenus (ex: +10 victoire, +1 participation, +1.5 buts).
3. **Vitrine de Trophées** : Les distinctions automatiques décernées au joueur.

### 🎨 Éditeur d'Avatar Intégré
Depuis leur page Profil, les joueurs peuvent uploader leur propre avatar. Un mini-éditeur visuel (Canvas) s'ouvre à l'importation de l'image pour permettre de :
* **Zoomer / Dézoomer** : Ajuster la taille de l'image (0.5x à 4x) à l'aide d'un curseur.
* **Recadrer / Glisser** : Repositionner l'image au pixel près à la souris ou au doigt (sur smartphone).
* **Couleur de fond (transparence)** : Remplir l'arrière-plan des images PNG transparentes par une couleur pleine (Transparent, Blanc, Noir, Bleu Alanbix, Sombre ou couleur personnalisée).
* **Choix de la forme** : Configurer la forme du masque de rendu de l'avatar :
  * **Cercle** (par défaut)
  * **Arrondi** (carré aux angles adoucis)
  * **Carré** (carré pur sans arrondi)
* **Propagation globale** : La forme choisie par l'utilisateur est stockée en base de données et appliquée dynamiquement sur l'ensemble de l'interface de l'application (Sidebar, Leaderboard, Boîtes de chat, Brackets de Tournois, Plan de salle 2D, Mode Projecteur et Panel Admin).

![Profil Joueur](../../../screenshots/fr/profile.png)

---

## 🎁 Le Système de Distinctions Automatiques (Awards)

À chaque clôture de tournoi, le serveur recalcule 12 distinctions à partir de toutes les données de la LAN (table `awards`). Elles se consultent dans **Administration › Prix et distinctions**, où **Envoyer les prix aux joueurs** les notifie aux gagnants et les affiche sur leur profil.

![Prix et distinctions](../../../screenshots/fr/admin_awards.png)

### Les 12 Trophées Gérés
1. **Roi de la LAN** : Joueur occupant la 1ère place du classement général.
2. **L'Union fait la Force** : Équipe occupant la 1ère place du classement équipes.
3. **Le Bourreau des Brackets** : Joueur ayant infligé le plus grand nombre de défaites aux autres joueurs.
4. **Le Roi du Coop** : Joueur comptabilisant le plus de victoires dans des tournois joués en équipe.
5. **Le Loup Solitaire** : Joueur comptabilisant le plus de victoires dans des tournois joués en solo.
6. **Le Marathonien** : Joueur ayant disputé le plus grand nombre total de matchs, tous tournois confondus.
7. **La Gâchette Facile** : Joueur ayant réalisé le score maximal le plus élevé sur une seule partie.
8. **La Passoire de la LAN** : Joueur ayant encaissé le plus de points ou de buts.
9. **Le Chouchou des BYE** : Joueur ayant bénéficié du plus grand nombre de BYE.
10. **Le Suisse** : Joueur ayant obtenu le plus grand nombre de matchs nuls.
11. **Le Survivant du LB** : Joueur ayant disputé le plus de matchs dans le tableau de repêchage.
12. **L'Important c'est de Participer** : Joueur ayant le moins bon taux de victoires parmi ceux ayant disputé au moins 2 matchs.

### Notifications et Personnalisation
* **Notification** : Après l'envoi depuis l'administration, chaque gagnant reçoit une notification (type `award`) qui décrit sa distinction.
* **Personnalisation Admin** : Les titres et descriptions des distinctions peuvent être édités dans l'administration. Les descriptions supportent des variables dynamiques interpolées par le serveur lors de l'affichage (ex: `{points}`, `{wins}`, `{matches_played}`).

---

## 📊 Le Classement Prévisionnel (Live Standings)

Lorsqu'un tournoi est au statut **RUNNING** (en cours de jeu) :
* Le système calcule dynamiquement côté frontend un classement provisoire basé sur l'état actuel des matchs du bracket (nombre de victoires accumulées $\times$ points par victoire + scores marqués $\times$ multiplicateur de buts).
* Ce classement s'affiche sous forme de mini-leaderboard directement sous le bracket avec un badge clignotant **LIVE**.
* *Sécurité d'intégrité* : Ce calcul est purement visuel et n'altère en aucun cas la colonne `points` en base de données SQL tant que l'administrateur n'a pas validé la clôture officielle du tournoi.
