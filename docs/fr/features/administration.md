# 🛡️ Administration Système & Contrôles

Le panneau d'administration d'Alanbix (accessible uniquement aux utilisateurs ayant `is_admin = true` en base de données) regroupe les outils de modération, la gestion des jeux, et les commandes de maintenance de l'application.

---

## 🧭 Configuration guidée du serveur

Le premier compte créé sur un serveur neuf (l'administrateur) arrive sur **Configuration du serveur** (`/dashboard/setup`) au lieu de l'accueil joueur. Dix étapes, chacune pouvant être passée :

1. **L'événement** : nom de la LAN et langue par défaut.
2. **Le réseau** : noms du Wi-Fi de la LAN (reconnus par l'application mobile) et adresse à donner aux joueurs (avertissement si c'est une adresse `localhost`).
3. **La page Infos** : modèle prérempli (horaires, Wi-Fi, repas, règles générales) à compléter dans l'éditeur Markdown.
4. **Jeux et tournois** : vérification de SearXNG, qui est facultatif (avec l'aide pour l'installer ; sans lui, les jaquettes s'ajoutent par adresse d'image ou par fichier, et la fenêtre d'ajout s'ouvre sur l'adresse), ajout de jeux avec leur jaquette, les quatre formats expliqués avec un exemple de règles, le barème de points expliqué, et un premier tournoi créé sur place. Si l'on clique sur **Continuer** avec un tournoi commencé mais pas encore créé, Alanbix le signale d'abord ; un second clic passe sans lui.
5. **Serveur de jeux LANCommander** (facultatif) : le même bloc que dans **Réglages › Services** (adresse, activation, vérification du lien, webhook, jeux reliés, serveurs de match). Sans serveur LANCommander, on passe l'étape. Voir [LANCommander](lancommander.md).
6. **L'assistant Alanbix** (facultatif) : pas d'assistant, un modèle local (Ollama) ou un service en ligne avec une clé d'API ; test de connexion, choix du modèle et taille de contexte. Choisir « Pas d'assistant » passe aussi l'étape suivante (la base de connaissances) : les deux apparaissent comme passées.
7. **La base de connaissances** (facultatif) : à quoi servent les fiches et comment bien les écrire, installation du modèle de recherche intégré (135 Mo), et quelques questions que la page Infos ne couvre pas (contact, matériel à emprunter, parking, couchage) : chaque réponse devient une fiche.
8. **Le plan de salle** (facultatif) : générateur de tables (nombre de tables, places par table, tables par rangée) avec aperçu.
9. **Inviter les joueurs** : adresse, QR code et affiche imprimable.
10. **Récapitulatif** : « Terminer » ou « Je participe aussi » (enchaîne sur l'accueil joueur).

La progression est enregistrée sur le serveur (`admin_setup`). L'administration affiche un bandeau tant que la configuration n'est ni terminée ni masquée, et **Réglages › Général › Configuration guidée** la relance. Après une réinitialisation complète, elle réapparaît.

![Configuration guidée](../../../screenshots/fr/setup.png)

---

## 🎚️ Régie (onglet par défaut)

La Régie a deux colonnes. À gauche, **À traiter** : ce qui attend l'organisateur, le plus urgent en premier. Quand il n'y a rien, une seule ligne le dit.
* **Appels à l'aide** : demandes d'escalade venues de l'assistant IA. « Voir » ouvre la conversation d'origine (ou la plus récente du joueur) ; à défaut, « Écrire au joueur » ouvre ses messages privés. « Résolu » et « Ignorer » clôturent la demande.
* **Rappels** : les joueurs bloqués à l'installation et les matchs prêts qui attendent un serveur, chacun sur une ligne ; « Voir » descend jusqu'au bloc concerné à droite.
* **Matchs à saisir**, groupés par tournoi en cours : le tour, le nombre de matchs joués et une barre d'avancement, puis les scores du tour, saisissables directement ; « Voir » ouvre le tournoi. Dès que deux scores ou plus sont tapés, « Valider les N scores saisis » les envoie d'un coup, pratique en fin de tour.

À droite, le suivi :
* **Préparation des joueurs** (seulement si Alanbix est relié à un serveur LANCommander) : qui a installé les jeux de ses tournois, et qui est bloqué. Voir [Serveur de jeux LANCommander et Alanbix Pilote](lancommander.md).
* **Serveurs de match** (seulement si LANCommander a des serveurs pour un jeu relié) : quel serveur de jeu fait tourner quel match, et les matchs prêts qui en attendent un. Voir la même page, « Serveurs de jeu pour les matchs ».
* **Joueurs** : la liste des joueurs dont le chat public est coupé, et une recherche ; un clic sur un joueur ouvre sa fiche (voir plus bas).

![Régie](../../../screenshots/fr/admin_regie.png)

Les onglets sont rangés par usage. Après la Régie viennent ceux qui servent pendant la LAN : **Tournois et jeux**, **Joueurs**, **Conversations IA** et **Prix et distinctions**. À droite, séparés par un filet, ceux qui servent à préparer ou à réparer : **Réglages** et **Diagnostic**. La barre d'onglets reste en haut de l'écran pendant qu'on fait défiler la page. L'ambre est la couleur de l'administration : l'onglet et la page ouverts, les boutons, les liens et les interrupteurs y sont ambre, fenêtres comprises (le reste de l'appli reste bleu). Les avertissements y sont en orange.

---

## 👥 Gestion des Comptes Joueurs

Accessible via l'onglet **Administration › Joueurs**.

### Actions Individuelles
* **Création manuelle** : **Ajouter un joueur** ouvre une fenêtre : pseudo, mot de passe initial et équipe.
* **Fiche joueur** : un clic sur la ligne d'un joueur (ou sur **Gérer**) ouvre sa fiche, la même que depuis la Régie. Elle a trois parties :
  * **Profil**, enregistré avec le bouton **Enregistrer** : pseudo, équipe, place, points, droits d'administrateur, accès à l'assistant IA (le couper masque le chat IA de son interface), et suppression de l'avatar ;
  * **Actions immédiates**, appliquées sans enregistrer : couper le chat public (15 min, 30 min, 1 h, 24 h) ; pendant la coupure, la durée choisie reste allumée, la fiche indique l'heure de fin et le temps restant (« Coupé jusqu'à 19:20, encore 15 min »), une autre durée la fait repartir de maintenant et **Rétablir le chat public** la lève ; dans la liste des joueurs, un badge montre le temps restant à côté du pseudo. Viennent ensuite : réinitialiser le mot de passe (en cas d'oubli ; les sessions déjà ouvertes et les appareils liés du joueur sont déconnectés), écrire au joueur ;
  * **Supprimer le joueur**, avec une confirmation. Un compte administrateur ne se supprime pas : retirez-lui d'abord ses droits.

  Votre propre compte ne se modifie pas ici, mais depuis votre profil.

![Gestion des Joueurs](../../../screenshots/fr/admin_players.png)

### Génération d'un Pool de Test (G-46)
Pour valider le bon fonctionnement des brackets de tournoi ou de la messagerie sans avoir à créer manuellement 20 comptes :
* **Le Bouton** : Cliquez sur le bouton **"Générer 20 joueurs de test"** (`POST /admin/users/generate-test-pool`).
* **Résultat** : Crée instantanément 20 comptes de joueurs fictifs (mot de passe `test`, points à zéro) avec des pseudonymes de type gamers (ex: `FragMaster2000`, `CyberWolf`, etc.), répartis équitablement dans 4 équipes prédéfinies (*Alpha Wolves*, *Neon Vipers*, *Shadow Foxes*, *Iron Bears*). Cette opération est idempotente : elle n'écrase pas les pseudos déjà existants. À réserver aux essais, puisque tout le monde connaît ce mot de passe.

---

## 🎮 Bibliothèque de Jeux (SearXNG Proxy)

Pour associer une image et un règlement aux tournois, les administrateurs gèrent un catalogue local de jeux.
* **Création d'un Jeu** : Allez dans **Administration › Tournois et jeux**, section **Bibliothèque**, puis **Ajouter un Jeu**. (Dans le même onglet, la liste des tournois prend toute la largeur ; **Créer un tournoi** ouvre l'assistant de création dans une fenêtre. La fermer garde ce qui a été rempli.)
* **Recherche de jaquette automatique** : Pour éviter d'avoir à télécharger et héberger vous-même l'image d'un jeu, saisissez le nom du jeu et cliquez sur le bouton Loupe de recherche. Le serveur interroge en arrière-plan un moteur SearXNG (proxy local) pour récupérer l'image officielle et l'enregistrer localement dans `/app/data/game_images/` (volume persistant) afin de garantir l'offline-first de la LAN.
* **Upload manuel** : L'administration permet également de téléverser une image de couverture directement depuis le disque dur du PC de l'administrateur, qui sera stockée de manière persistante.

![Gestion de la Bibliothèque de Jeux](../../../screenshots/fr/admin_games.png)

---

## 🎛️ Réglages

L'onglet **Réglages** est fait de pages : une par entrée de la liste, à gauche sur ordinateur. Elles sont rangées en quatre blocs séparés par un filet : ce qu'on ajuste pendant la LAN (**Événement**, avec le nom et la langue de la LAN, **Tournois**, **Chat & modération**), l'**Assistant IA** et ses pages (Serveurs et modèle, Comportement, Consignes, Connaissances : le modèle se choisit sur chaque serveur et ses réglages suivent sur la même page), ce qu'on règle une fois avant (**Services**, **Traductions**, sur ordinateur) et la **Zone dangereuse**. Sous chaque page, « Page suivante » mène à la suivante ; l'adresse de la page (`?section=…`) peut être partagée. Sur téléphone, la liste vient d'abord, avec la valeur actuelle de chaque page, puis la page s'ouvre avec « ‹ Réglages » pour revenir. Les modifications sont enregistrées automatiquement, et chaque option est expliquée sur place.

* **Renommage de la LAN** : Le changement est sauvegardé via `PUT /admin/config/event_name` et se met à jour en temps réel sur les dashboards de tous les participants grâce au WebSocket.

* **Serveur de jeux LANCommander** (section Services, facultatif) : relie Alanbix à un serveur LANCommander pour que chaque joueur voie les jeux à installer et prépare son PC avec Alanbix Pilote. Voir [Serveur de jeux LANCommander et Alanbix Pilote](lancommander.md).

![Paramètres d'Administration](../../../screenshots/fr/admin_settings.png)


---

## ☢️ Contrôles d'Auto-Destruction (Boutons NUKE) (G-08)

Pour faciliter le nettoyage de la base de données entre deux événements ou après des phases de tests intensifs, la **Zone dangereuse** (**Réglages › Général**) propose des boutons de purge massive (dits **Boutons NUKE**) :

* **Purger le chat public** : supprime définitivement tous les messages du chat public et leurs images, et retire le message épinglé.
* **Tournois** : supprime tous les tournois, arbres, scores, équipes de tournoi et remet les points de tous les joueurs à zéro.
* **Joueurs** : supprime tous les comptes non administrateurs avec leurs messages, conversations IA, notifications, appareils et images envoyées ; leur pseudo est retiré des classements des tournois terminés.
* **Jeux** : supprime tous les jeux (et donc les tournois), leurs jaquettes téléversées et miniatures, et les fiches de la base de connaissances propres à un jeu.
* **Images** : supprime toutes les images envoyées (assistant IA, messages privés et d'équipe, chat public) et retire leurs références dans les messages.
* **Notifications** : supprime les notifications de tous les joueurs.
* **Distinctions** : supprime les distinctions attribuées et les textes personnalisés, puis recalcule les distinctions par défaut.
* **Plan de salle** : supprime toutes les tables, places et éléments du plan, et libère la place de chaque joueur.
* **Réinitialisation complète** : vide tout le serveur comme une nouvelle installation (toutes les données, tous les fichiers téléversés, les réglages et les traductions personnalisées). Les comptes administrateurs peuvent être conservés (pseudo, mot de passe, avatar). Il faut taper `RESET` pour confirmer ; les autres personnes connectées sont rechargées automatiquement.

![Zone dangereuse](../../../screenshots/fr/admin_danger_zone.png)

### Ergonomie de Sécurité (Pas de window.confirm)
Aucune purge n'utilise la boîte de dialogue du navigateur (`window.confirm`) : la confirmation s'affiche dans l'interface, et un second clic est nécessaire. La réinitialisation complète demande en plus de taper `RESET`.

---

## 📚 Base de Connaissances IA (RAG)

Pour alimenter la mémoire de l'assistant IA local (RAG) :
* **Où** : **Administration › Réglages › Assistant IA › Connaissances**. Chaque fiche est enregistrée dans la table `knowledge_base`.
* **Ajouter une fiche** : le texte est indexé aussitôt pour la recherche par mots-clés, et pour la recherche par le sens si un modèle d'embedding répond. Voir [l'assistant IA](ai-assistant.md).
* **Gérer les fiches** : modification et suppression fiche par fiche, bandeau d'état de la recherche et bouton **Réindexer les fiches**.
* **Suggestions** : quand l'assistant ne trouve pas une réponse, il peut proposer une fiche, que l'administrateur approuve ou refuse dans l'onglet **Conversations IA**. Les appels à l'aide, eux, se traitent dans la **Régie** ; l'onglet Conversations IA y renvoie.

![Base de connaissances](../../../screenshots/fr/admin_knowledge.png)

---

## 📡 Onglet Diagnostic

État du serveur (processeur, mémoire, disque) et tests réseau lancés à la main : ping, traceroute et DNS, avec le résultat en clair. Les tests partent du serveur Alanbix, pas de l'ordinateur de l'administrateur ni de celui d'un joueur.

![Diagnostic](../../../screenshots/fr/admin_diagnostics.png)

## 🩺 Diagnostic mémoire du serveur
Pour surveiller un serveur qui tourne depuis longtemps (par exemple un Raspberry Pi), l'API expose `GET /admin/diagnostics/memory`, réservé aux administrateurs (même session que l'application, même port).

- **Réponse par défaut** : mémoire du processus (`rss_mb`), nombre de connexions WebSocket, joueurs en ligne, file d'attente IA, caches et tâches asynchrones. Si l'un de ces compteurs grimpe sans jamais redescendre, c'est le signe d'une fuite.
- **`?top=30`** : liste les types d'objets Python les plus nombreux ; comparez deux appels espacés pour voir ce qui s'accumule.
- **`?trace=start`** puis **`?trace=diff`** : enregistre les allocations, puis affiche les lignes de code qui retiennent le plus de mémoire. **`?trace=stop`** arrête l'enregistrement (il ralentit le serveur : à n'utiliser que pour une analyse).

> Les connexions WebSocket n'utilisent plus la compression par message : chaque connexion en gardait un contexte de ~37 Ko, jamais libéré quand le réseau coupait brutalement (téléphone en veille). Voir le changelog 1.35.2.
