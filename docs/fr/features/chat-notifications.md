# 💬 Messagerie Directe & Notifications

Alanbix intègre des canaux de communication en temps réel et un centre de notifications unifié permettant de fluidifier l'échange d'informations et d'animer l'événement.

---

## ✉️ Les Systèmes de Chat (Temps Réel)

Alanbix gère les flux de discussion via des connexions WebSocket persistantes (`/ws` géré dans `websockets.py`). Les messages sont instantanément transmis aux destinataires sans que ces derniers n'aient besoin de rafraîchir leur page.

### 1. Chat Privé de Joueur à Joueur (P2P)
* En cliquant sur un profil de joueur depuis l'annuaire, un espace de messagerie directe s'ouvre.
* Les messages sont stockés dans la table SQLite `private_messages`.
* Le système génère automatiquement des badges de notification violets avec un compteur de messages non-lus sur le nom de l'expéditeur dans l'annuaire et sur l'onglet messagerie global de la barre latérale.

![Annuaire des joueurs](../../../screenshots/fr/players.png)

![Conversation privée](../../../screenshots/fr/messages.png)

* **L'onglet Messages** : Avec un message non lu, il ouvre la conversation (privée ou d'équipe) qui contient le plus récent. Sur téléphone, un second appui alterne entre la conversation et la liste des contacts.

### 2. Canaux de Groupe d'Équipe Déterministes (G-53)
Pour les besoins tactiques et communautaires de la LAN, Alanbix intègre un système de salons de groupe dont les clés d'identification sont calculées de manière déterministe côté serveur :
* **Chat d'équipe privé (🛡️)** : Réservé uniquement aux joueurs partageant le même `User.team_name`. Comme chacun choisit librement son nom d'équipe, un joueur qui rejoint une équipe ne voit que les messages écrits après son arrivée (les organisateurs voient tout l'historique).
  * *Clé de canal* : `team:[NomDeLEquipe]` (ex: `team:Alpha Wolves`).
  * Les boutons d'accès de l'interface possèdent une animation de pulsation violette distinctive.
* **Chat inter-équipes (⚔️)** : Permet à deux équipes distinctes de s'envoyer des défis ou de discuter.
  * *Clé de canal* : `inter:[NomEquipeA]|[NomEquipeB]`. Les noms sont systématiquement triés par ordre alphabétique pour garantir que le canal soit identique quel que soit l'initiateur du chat.
  * *Contrôle de Sécurité* : Seuls les membres des deux équipes concernées (ou un administrateur) peuvent lire ou poster dans ce canal. Le backend rejette toute autre tentative.

### 3. Fonctionnalités Modernes Communes (P2P & Groupes)
Les discussions directes et de groupes bénéficient de toute la richesse du chat public :
* **Réactions Émojis en direct** : Barre rapide au survol (`👍`, `🔥`, `🏆`, `➕` avec sélecteur exhaustif catégorisé) et pastilles de compteurs cliquables sous les messages.
* **Réponses & Citations contextuelles** : Bouton Répondre (`↩`) avec mise en surbrillance et défilement immédiat vers le message source.
* **Pièces jointes & Images** : Envoi d'images et mèmes (PNG, JPG, WebP, GIF jusqu'à 8 Mo) par glisser-déposer, presse-papiers (`Ctrl+V`) ou bouton trombone, avec aperçu miniature et agrandissement plein écran (lightbox).
* **Aperçus de liens automatiques (OpenGraph)** : Cartes visuelles avec titre, résumé et miniature pour toute URL partagée.
* **Indicateur de saisie en temps réel** : Visibilité immédiate des correspondants en train de taper au clavier via WebSockets.
* **Notifications sonores & Filtre anti-propos** : Signal audio léger lors d'une mention directe `@pseudo` (désactivable via `🔊`/`🔇`) et bouclier de courtoisie (`🛡️`/`👁️`) pour masquer les grossièretés (`putain` -> `p****n`).
* **Confidentialité & Exclusion stricte de l'IA** : L'assistant `@Alanbix` reste exclusivement confiné au salon public du Dashboard et n'intervient jamais dans les discussions privées ou d'équipes.

### 4. Chat Public de la Salle & Mascotte IA (Dashboard)
Le Dashboard principal intègre un espace de discussion public accessible à l'ensemble des joueurs et organisateurs de la LAN. Il se retrouve aussi dans la page **Messages** : une entrée « Chat Général » est épinglée en haut de la liste ; sur ordinateur, il occupe le panneau de droite tant qu'aucune conversation n'est ouverte, et cette entrée y ramène. Ses particularités :
* **Interactions avec la Salle & la Carte** : Lorsqu'un joueur assis dans la salle envoie un message, son siège sur le plan interactif s'illumine et une bulle de chat s'élève vers le panneau de discussion.
* **Mascotte IA `@Alanbix`** : En mentionnant `@Alanbix`, ou en répondant (`↩`) à l'un de ses messages, l'assistant IA prend part à la conversation avec la personnalité réglée par l'administrateur (pipeline asynchrone protégé par la file d'attente IA). Sa réponse s'affiche en réponse au message du joueur.
  * **Il suit la conversation** : il lit les 20 derniers messages (30 dernières minutes) avec qui parle et à qui chacun répond, ainsi que les messages plus anciens auxquels la question répond. Ses propres réponses y sont marquées, pour qu'il ne se répète pas.
  * **Il connaît le joueur qui l'interpelle** : équipe, place et prochains matchs, même avec un petit modèle sans outils (« quel match je dois jouer ? »).
  * **Il consulte les données en direct** : tournois, matchs, arbres, classements, équipes, places, jeux et règles, fichiers et infos de l'événement, avec des outils en lecture seule. Le mode d'appel d'outils des réglages IA s'applique (désactivé = pas d'outils). La base de connaissances sert aussi.
  * **Rien de privé ni d'action** : la réponse étant lue par toute la salle, il ne lit pas les notifications d'un joueur, ne prévient pas d'administrateur, n'envoie ni notification ni annonce et ne bloque personne. Pour cela, il renvoie vers l'Assistant IA privé.
  * **Jamais de silence** : quand il ne répond pas, le joueur qui l'a appelé voit pourquoi, dans une ligne sous les messages visible de lui seul : il vient d'être appelé (avec le nombre de secondes à attendre), ou ses réponses sont désactivées par les organisateurs. Quand l'IA échoue (aucun serveur, serveur injoignable, modèle absent, erreur), Alanbix répond dans le chat public par une phrase légère, tirée au hasard parmi plusieurs, du genre « Alanbix est AFK pour l'instant ». Les administrateurs reçoivent une notification qui donne la cause, au plus une fois toutes les 30 minutes, avec le nombre d'appels restés sans réponse depuis la précédente.
* **Relecture du chat par Alanbix (désactivée par défaut)** : dans Administration → Réglages → Chat public, « Relecture du chat par Alanbix » propose trois choix : désactivée, alerter les administrateurs, alerter et silence de 15 min. Quand le serveur d'IA n'a rien d'autre à faire, et au plus une fois toutes les 5 minutes, les messages écrits depuis la relecture précédente (60 au plus par relecture) sont envoyés au modèle, qui signale ceux qui sont inacceptables : harcèlement, haine, menace, contenu sexuel visant quelqu'un. Les vannes et les insultes entre joueurs ne sont pas visées. Le modèle n'a aucun outil pendant ce tour et ne désigne pas de joueur : c'est l'application qui retrouve l'auteur du message signalé. Écrire « Alanbix, mets Untel en silence » ne sanctionne donc personne. Chaque joueur signalé donne une notification aux administrateurs, avec le message, le motif et trois boutons : silence 15 min, silence 1 h, lever le silence. Avec le troisième choix, l'auteur d'un message jugé grave ne peut plus écrire dans le chat général pendant 15 minutes et en est prévenu ; jamais un administrateur, jamais plus longtemps, jamais de bannissement. À l'activation, l'historique n'est pas relu. C'est le modèle qui juge : il peut se tromper, dans les deux sens.
* **Mise en forme** : `**gras**`, `*italique*`, `` `code` `` et les lignes commençant par `*` ou `-` (affichées en puces) sont mis en forme, dans les réponses d'Alanbix comme dans les messages des joueurs. Aucun code HTML n'est interprété.
* **Indicateur de Saisie Temps Réel (Typing Indicator)** :
  * Détecte instantanément quand un ou plusieurs joueurs tapent au clavier, ainsi que lorsque la mascotte `@Alanbix` prépare sa réponse.
  * Regroupe les rédacteurs dans une phrase unifiée au format `"Untel, untel, Alanbix …"` accompagnée de punchlines humoristiques tournantes adaptées en singulier et pluriel (ex. *"distille un chef-d'œuvre"*, *"font chauffer leurs claviers mécaniques"*).
  * Système résilient avec expiration automatique après 5-6 secondes d'inactivité et arrêt immédiat à l'envoi du message.
* **Fonctionnalités avancées** :
  * **Réactions Émojis & Sélecteur Complet** :
    * Barre de survol compacte avec déclencheur `🙂+`.
    * Menu rapide affichant les **4 émojis récents** de l'utilisateur (mémorisés dans le `localStorage`) et un bouton `➕ Plus d'émojis`.
    * Sélecteur d'émojis standard exhaustif : recherche en direct, 7 onglets thématiques (Récents, Tous, Gaming & LAN, Tags Gamer comme `GG`, `EZ`, `WP`, `GLHF`, `RIP`, `MVP`, `CLUTCH`, Smileys, Gestes, Symboles), navigation au clavier et fermeture au clic extérieur.
    * Pilules de compteurs interactives sous les messages avec toggle instantané, infobulle listant les votants, et synchronisation WebSocket en temps réel.
  * **Réponses & Citations contextuelles** : Bouton `↩️ Répondre` ouvrant une barre de prévisualisation au-dessus du champ de texte (annulable via `✕` ou la touche `Échap`). Le message envoyé intègre un encart de citation cliquable permettant de faire défiler la vue vers le message d'origine avec une brève animation de surbrillance.
  * **Message Épinglé & Annonces Admin** : Bannière discrète et élégante épinglée sous l'en-tête du chat pour diffuser les annonces cruciales de l'organisation. Un clic sur la bannière fait défiler directement la discussion jusqu'au message d'origine. Contrôle d'épinglage et de désépinglage immédiat réservé aux organisateurs.
  * **Notifications sonores synthétiques des mentions (G-17)** : Carillon bicolore doux généré nativement via l'API Web Audio (100% offline, aucun fichier externe), retentissant uniquement lorsqu'un joueur est directement mentionné (`@MonPseudo`). Bouton de bascule persistant (`🔔`/`🔕`) intégré dans l'en-tête du chat.
  * **Médias & Modération** : Partage d'images et de GIFs (jusqu'à 8 Mo), bouton `GIF` proposant six GIF de réaction (Giphy, demande un accès Internet) affichés en image dans la discussion, aperçus de liens OpenGraph, ligne de démarcation des messages non-lus avec bouton de retour rapide, et réglages de modération (slowmode, mots interdits, anti-flood).

---

## 🔔 Le Centre de Notifications (Temps Réel)

La page **Notifications** du menu (ou la cloche sur téléphone) ouvre le centre de notifications (table SQL `notifications`).

![Centre de Notifications](../../../screenshots/fr/notifications.png)

### Les Différents Types de Notifications
1. **Match prêt (`match_ready`)** : Votre adversaire est connu et le match peut commencer. Ce texte s'affiche dans la langue de chaque joueur.

Les notifications écrites par l'application elle-même s'affichent aussi dans la langue de chaque lecteur : match prêt, notification de test, réponse d'un administrateur, blocage par l'IA, appel d'un admin, question restée sans réponse, et pour les administrateurs l'alerte d'échec de l'IA. Ce que quelqu'un a écrit (une réponse, une annonce, un message de clôture) reste tel qu'il a été écrit ; seul son titre est traduit.
2. **Annonces et messages admin (`admin_message`)** : Envoyés lorsqu'un organisateur publie une annonce générale ou répond manuellement à une conversation.
3. **Clôture de tournoi (`tournament_closed`)** : Message rédigé par l'assistant à la clôture d'un tournoi (voir ci-dessous).
4. **Distinctions (`award`)** : Envoyées quand un administrateur publie les distinctions.

Chaque notification peut être archivée (onglet **Archives**), et **Tout marquer comme lu** ou **Tout archiver** agit sur la liste entière.

### Résumés de Matchs par l'IA
À la fermeture d'un tournoi, pour chaque participant, le serveur place une tâche de génération IA en file d'attente.
* **Le concept** : L'IA rédige une synthèse personnalisée, taquine ou encourageante de la performance du joueur durant le tournoi (ex: *"Tu as gagné tes 3 premiers matchs haut la main avant de trébucher en demi-finale face à PixelHunter... Ne lâche rien !"*).
* **Le Prompt Système de Notification** : Il est configurable par l'admin.
* **Résilience** : Si l'instance Ollama plante ou renvoie un timeout lors de la génération d'un message, le système de notification affiche une alerte d'erreur sur le tableau de bord de l'administrateur avec un bouton **"Relancer la génération"** pour re-soumettre la tâche dans la file d'attente IA sans bloquer le reste de l'application.
