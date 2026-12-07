# 🎮 Alanbix — Système de Gestion de LAN Party

<p align="center">
  <img src="screenshots/fr/dashboard.png" alt="Alanbix Dashboard" width="800"/>
</p>

**Alanbix** (A-LAN-bix) est un système de gestion de LAN party auto-hébergé de nouvelle génération, assisté par l'IA.  
Nommé en clin d'œil à *Alambix* de l'univers d'Astérix — une machinerie complexe qui distille la connaissance aux joueurs à travers un pipeline technique ultra-léger et optimisé.

> 🏆 Moteur de tournoi complet • 🗺️ Plan de salle interactif • 🤖 Chat IA local (Ollama) • 📊 Mode spectateur pour projecteur

---

## ✨ Fonctionnalités

### 🏆 Moteur de Tournois
- **Brackets multi-formats** : Élimination simple, Double élimination, Championnat (Round Robin), FFA (Chacun pour soi).
- **Gestion des équipes** : Création libre, gestion des droits, répartition aléatoire.
- **Scores en direct** : Mise à jour des brackets en temps réel via WebSocket.
- **Distribution des points** : Configurable par tournoi (gagnant, placement, participation, par but).
- **Source de vérité Backend** : Les points sont calculés côté serveur, aucune dérive côté client.
- **Avancement automatique** : Progression automatique dans le bracket, gestion des "BYE", détection de la Grande Finale.
- **Annuler/Rollback** : Réouverture des tournois clôturés avec annulation automatique des points distribués.
- **Drapeau à damier** : Bannière visuelle claire lorsqu'un tournoi est terminé.
- **Vérouillage des scores** : Délai de saisie (5s) pour les joueurs, verrouillage automatique des matchs terminés, indicateur 🔒 visuel. Seuls les admins peuvent corriger un score verrouillé.
- **Édition à chaud & Changement de jeu (Game Swap)** : Modification du nom, des règles spécifiques et du jeu lié d'un tournoi déjà créé ou en cours sans perte d'historique ou de progression.
- **Verrouillage d'équipes & Rôle de Référent (👑)** : Configuration fine des inscriptions (ouvert à tous, contrôle capitaine ou contrôle admin strict) et accordéons repliables ("Tout replier" / "Tout déplier").

### 📊 Dashboard & Classements
- **Classement global** : Leaderboard avec indicateurs de progression (↑↓ NEW).
- **Classement par équipes** : Modes de calcul pondéré ou brut.
- **Classements live** : Projections en direct générées par le backend.
- **Profils joueurs** : Historique complet des tournois et détail des points obtenus.
- **Page d'informations** : Page formatée en Markdown pour les plannings, règles et liens utiles.
- **Gestionnaire de fichiers** : Les admins peuvent uploader des fichiers utiles (torrents, patchs, configs…) téléchargeables par les joueurs directement depuis la page d'informations.

### 👥 Joueurs & Communauté
- **Annuaire organisé** : Visualisation de tous les participants inscrits, regroupés par équipe.
- **Messagerie privée (P2P) & Salons d'équipes enrichis** : Interface moderne alignée sur le chat public (réactions émojis, réponses/citations, partage d'images/captures jusqu'à 8 Mo avec lightbox, aperçus OpenGraph, indicateur de frappe en direct et synthèse sonore discrète sur mention directe). L'assistant `@Alanbix` en est rigoureusement exclu pour préserver l'intimité des joueurs.
- **Filtre anti-propos insultants (côté client, opt-in)** : Masquage intelligent multilingue des mots grossiers (`putain` -> `p****n`) activable d'un clic via le bouclier (`🛡️`/`👁️`) dans l'en-tête de chat ou dans les réglages du profil.
- **Badges de notifications intelligents** : Compteurs de messages non-lus globaux et par joueur, mis à jour instantanément via WebSocket.
- **Messagerie de groupe** : Chat d'équipe privé (🛡️) et chat inter-équipes (⚔️) avec badges non-lus distincts, boutons avec pulse violet, et channels déterministes.
- **Actions rapides** : Raccourcis en un clic pour voir l'historique des points d'un joueur ou localiser son siège sur le plan interactif.
- **Avatars personnalisés** : Importation d'une image de profil avec un mini-éditeur visuel intégré (zoom, rognage/déplacement, couleur de fond pour les PNG transparents et choix de la forme de l'avatar : cercle, carré arrondi ou carré pur). La forme choisie est automatiquement propagée à travers toutes les pages du projet (sidebar, chats, brackets, plan 2D, etc.).

### 📽️ Mode Spectateur (Projecteur)
- **Cycle automatique 6 vues** : Classement → Équipes → Plan de salle → Bracket → Matchs à jouer → Infos.
- **Matchs à jouer** : les matchs auxquels les joueurs sont appelés, un par joueur, avec l'adresse du serveur quand le match en a un.
- **Fonds d'écran cinématiques** : Images de jeux en plein écran avec effet de vignetage.
- **Contrôles clavier** : ← → (naviguer), Espace (pause/reprendre).
- **Actualisation WebSocket** : Rafraîchissement automatique au moindre changement de score.
- **Optimisation des affichages** : Empilement vertical de la Winner et de la Loser Bracket (Double Élimination) ; contraste et lisibilité accrus en Round Robin ; disposition fluide (flex-wrap) en FFA pour éliminer les espaces vides.

### 🗺️ Plan de Salle Interactif
- **Drag & drop** : Placement libre des sièges et des tables (pour les admins).
- **Sélection en libre-service** : Les joueurs peuvent choisir leur propre place.
- **Navigation depuis le bracket** : Cliquez sur un badge de siège directement dans un arbre de tournoi pour le localiser sur la carte.
- **Zoom auto-adaptatif** : Ajustement automatique à la taille de l'écran.
- **Zoom centré sur le curseur** : Avec prise en charge du déplacement (pan).
- **Éléments logistiques** : Placement de mobilier (portes, cuisine, bar, WC, racks techniques, écrans) avec rotation et drag & drop.

### 🤖 Assistant IA (Ollama & OpenAI / LocalAI)
- **Compatibilité multi-moteurs** : Supporte à la fois les instances locales d'Ollama et les API compatibles OpenAI (LocalAI, vllm, LM Studio, etc. se terminant par `/v1`).
- **Réponses en streaming** : Affichage fluide via Server-Sent Events.
- **Base de connaissances** : Recherche par mots-clés toujours active, complétée par une recherche par le sens (aucune base de données externe requise). Un petit modèle de recherche intégré s'installe en un clic et tourne sur le processeur.
- **Modèles conseillés** : Pour un serveur Ollama, liste de modèles testés sur de vraies questions Alanbix, téléchargeables directement depuis l'application.
- **Équilibrage de charge / Failover** : Équilibrage multi-instances avec gestion des priorités et basculement automatique (failover).
- **Diagnostics réseau déportés côté client** : Possibilité d'exécuter les outils de diagnostic réseau (ping, traceroute, DNS) directement depuis le navigateur de l'utilisateur pour contourner l'isolation réseau de Docker.
- **Compression du contexte** : Troncature, compactage et résumé IA pour économiser les tokens.
- **Édition & Retry inline** : Possibilité de modifier ses messages ou de relancer une génération directement dans le chat.
- **Prompt système configurable** : Personnalisable depuis le panneau d'administration.
- **Notifications de tournoi générées par l'IA** : Messages de fin de match personnalisés et humoristiques pour chaque participant.
- **Horodatage des messages** : Chaque message (utilisateur et IA) affiche l'heure d'envoi.
- **Auto-nommage des conversations v2** : Le titre est généré automatiquement après la première réponse, en utilisant jusqu'à 3 échanges pour un titre plus pertinent.
- **Renommage manuel avec suggestion IA** : Bouton ✏️ sur chaque conversation (sidebar) ouvrant un modal d'édition avec suggestion IA asynchrone. La suggestion est traitée via la file d'attente Ollama et retournée via WebSocket sans bloquer l'interface.
- **File d'attente unifiée** : Toutes les requêtes IA (chat, compression, suggestions de titre) passent par l'`IAQueueManager` avec priorités différenciées — plus de contention entre les requêtes.

### 🔔 Notifications
- **Centre de notifications** : Un espace centralisé pour toutes les alertes des joueurs.
- **Messages IA de tournois** : Résumés automatiques à la clôture d'un événement.
- **Messages Admin** : Alertes lorsqu'un administrateur répond dans une conversation IA.
- **Suivi lu/non-lu** : Compteur animé dans le menu latéral.
- **Alertes d'erreur** : Notifications admin avec bouton pour relancer la génération IA en cas d'échec.
- **Distribution en temps réel** : Broadcast immédiat via WebSocket.

### 🎮 Serveur de jeux LANCommander (facultatif)
- **Lien avec [LANCommander](https://github.com/LANCommander/LANCommander)** : LANCommander distribue, installe et lance les jeux ; Alanbix reste le site de la LAN et guide chaque joueur. Sans ce lien, rien ne change.
- **Page « Mes jeux »** : les jeux des tournois du joueur et leur état d'installation, mis à jour en direct.
- **Alanbix Pilote (Windows et Linux)** : un fichier téléchargé depuis Alanbix règle le réseau avec l'accord du joueur, installe le lanceur déjà connecté et les jeux de ses tournois, puis nettoie le PC après la LAN.
- **Partage des jeux entre PC (facultatif)** : un PC qui a déjà un jeu l'envoie aux autres PC de la LAN, l'empreinte vérifiée, et le serveur prend le relais si ça échoue ; l'organisateur choisit le niveau (désactivé, vérifié, complet). Page « Mes jeux » : provenance, partage et place sur le disque.
- **Serveurs de jeu pour les matchs** : un serveur LANCommander démarré pour un match, configuré avec le nom du match et le nombre de joueurs, arrêté à la saisie du score ; bouton « Rejoindre le match » pour les joueurs.
- **Tableaux des organisateurs** : préparation des joueurs, serveurs de match et bouton « Vérifier le lien ».
- Guide complet : [docs/fr/features/lancommander.md](docs/fr/features/lancommander.md).

### 🛡️ Administration
- **Gestion complète des joueurs** : Créer, modifier, réinitialiser les mots de passe, promouvoir/révoquer les administrateurs.
- **Modération IA** : Restreindre l'accès à l'IA pour certains joueurs ou prendre la main en direct sur une conversation.
- **Bibliothèque de jeux** : Recherche de jaquettes intégrée via une instance SearXNG configurable par l'admin (désactivée par défaut), upload manuel et téléchargement local automatique.
- **Cycle de vie des tournois** : Création → Lancement → Scores → Clôture → Distribution des points.
- **Paramètres système** : Nom de l'événement, mode de calcul des équipes, configuration IA.
- **Monitoring des instances IA** : Widget d'état en temps réel (en ligne/occupé/hors ligne) dans la barre latérale.
- **Contrôles de purge (Nuke)** : Suppression en masse pour les tournois, joueurs, jeux, images et notifications.

---

## 📸 Interface & Visite Guidée

### 🏠 L'Expérience Joueur

**Dashboard**  
Le hub central pour tous les participants. Les joueurs peuvent y voir rapidement le classement général, la position de leur équipe, les tournois actifs et les annonces récentes. L'interface propose un design sobre aux surfaces mates, avec une seule lueur bleue (voir `DESIGN.md`).
![Dashboard](screenshots/fr/dashboard.png)

**Page d'Informations**  
Une page gérée en Markdown où les organisateurs peuvent afficher les horaires, les règles, le code WiFi et les liens importants. Elle défile également automatiquement sur le projecteur !
![Information Page](screenshots/fr/info.png)

**Arbres de Tournois (Brackets)**  
Qu'il s'agisse d'un duel tendu en Double Élimination ou d'un match chaotique à 16 joueurs en Chacun pour soi (FFA), la vue du bracket se met à jour en temps réel. Les joueurs peuvent facilement suivre qui avance vers la grande finale.
![Double Elimination](screenshots/fr/tournament_double_elim.png)
![FFA Tournament](screenshots/fr/tournament_ffa.png)

**Annuaire des Joueurs & Messagerie Privée**  
Besoin de trouver quelqu'un ou de vérifier ses scores ? La page des joueurs regroupe tout le monde par équipe. Cliquer sur un joueur ouvre un chat privé en direct, parfait pour organiser vos matchs ou trouver votre prochain adversaire.
![Players Directory](screenshots/fr/players.png)

**Centre de Notifications & Profils**  
Ne manquez rien. Lorsqu'un tournoi se termine, l'IA génère un message récapitulatif personnalisé. Les administrateurs peuvent également envoyer des notifications directes, et toutes les alertes non lues sont suivies avec un système de badges unifié. Les joueurs peuvent également consulter le détail complet de leurs points sur leur profil.
![Notifications](screenshots/fr/notifications.png)
![Player Profile](screenshots/fr/profile.png)

**Plan de Salle Interactif**  
Fini de tourner en rond pour trouver sa place. Les joueurs peuvent zoomer et se déplacer sur la carte interactive pour localiser leur bureau assigné ou voir où sont assis leurs amis.
![Room Plan Zoom](screenshots/fr/room_plan_zoom.png)

### 🤖 L'Assistant IA

**Le Compagnon Intelligent de la LAN**  
Propulsé par une instance locale d'Ollama, l'assistant IA sait tout sur la LAN. Il peut répondre aux questions sur le planning, le classement actuel ou les règles d'un jeu spécifique, directement depuis l'interface de chat.
![AI Chat](screenshots/fr/ai_assistant.png)

### 📽️ Mode Projecteur (Spectateur)

**Rotation Automatique Mains-libres**  
Conçu pour tourner sur un grand écran ou un vidéoprojecteur, ce mode fait défiler automatiquement le classement, le plan de salle, les arbres de tournois en cours et les infos toutes les quelques secondes, avec les images des jeux en fond d'écran. Il suit le thème clair ou sombre choisi.
![Spectator Leaderboard](screenshots/fr/spectator_leaderboard.png)
![Spectator Bracket](screenshots/fr/spectator_bracket.png)
![Spectator Map](screenshots/fr/spectator_map.png)

### 📱 Sur Téléphone

**Tout dans la poche**
Sur téléphone, l'interface passe à cinq onglets en bas de l'écran : accueil avec ses matchs à jouer, tournois, messages, assistant et profil.
<p>
  <img src="screenshots/fr/mobile_dashboard.png" alt="Accueil sur téléphone" width="260"/>
  <img src="screenshots/fr/mobile_tournament.png" alt="Tournoi sur téléphone" width="260"/>
  <img src="screenshots/fr/mobile_messages.png" alt="Messages sur téléphone" width="260"/>
</p>

### 🛡️ Administration & Contrôles

**Régie**
L'onglet par défaut rassemble ce qui demande l'attention de l'organisateur pendant la LAN : appels à l'aide, scores à saisir, modération rapide et tournois en cours.
![Admin Live Control](screenshots/fr/admin_regie.png)

**Gestion des Tournois**  
Les administrateurs ont le contrôle total sur le cycle de vie du tournoi : brouillon, lancement, scores et clôture. Ils peuvent également configurer des prompts IA personnalisés pour générer des résumés de fin de match épiques ou hilarants pour les participants.
![Admin Tournaments](screenshots/fr/admin_tournaments.png)

**Éditeur de Plan de Salle**  
Une interface drag-and-drop permettant aux organisateurs de cartographier l'espace physique. Créez des tables, ajoutez des sièges et assignez les joueurs en quelques clics.
![Room Plan Editor](screenshots/fr/room_plan_editor.png)

**Bibliothèque de Jeux**  
Gerez les jeux joues pendant la LAN. Le systeme peut recuperer automatiquement des jaquettes de haute qualite en configurant votre instance SearXNG privee dans les parametres d'administration, et les stocke localement pour un fonctionnement garanti hors-ligne.
![Admin Games](screenshots/fr/admin_games.png)

**Modération des Joueurs**  
Les admins peuvent gérer les comptes, réinitialiser les mots de passe et définir les affiliations d'équipes. Besoin d'intervenir ? Les administrateurs peuvent même prendre le contrôle d'une conversation IA pour parler directement à un joueur si le robot s'embrouille !
![Admin Players](screenshots/fr/admin_players.png)
![Admin AI Takeover](screenshots/fr/admin_conversations.png)

**Paramètres IA & Globaux**  
Configurez les instances Ollama, ajustez les limites de contexte et gérez les paramètres globaux du système. Le tableau de bord inclut un widget d'état en direct pour surveiller la charge et la disponibilité de l'IA.
![Admin Settings](screenshots/fr/admin_settings.png)
![Admin AI Settings](screenshots/fr/admin_ai_settings.png)

---

## 🚀 Démarrage Rapide

### Prérequis
- [Docker](https://docs.docker.com/get-docker/) & [Docker Compose](https://docs.docker.com/compose/install/)
- *(Optionnel)* [Ollama](https://ollama.ai/) pour les fonctionnalités de chat IA.

### 1. Installation en Production (Recommandé pour Serveurs, RPi, VPS)

Pour déployer Alanbix sur un serveur (Raspberry Pi, VPS, serveur local dédié), nous utilisons l'**image standalone unifiée** : elle intègre l'API FastAPI et les fichiers statiques du frontend sur un port unique (`41481`) et ne requiert aucun processus Node.js :

1. Téléchargez `docker-compose.prod.yml` (sans cloner le dépôt) et démarrez Alanbix :
   ```bash
   curl -LO https://raw.githubusercontent.com/Aschefr/Alanbix/master/docker-compose.prod.yml
   curl -L https://raw.githubusercontent.com/Aschefr/Alanbix/master/.env.example -o .env
   docker compose -f docker-compose.prod.yml up -d
   ```
   *(Profils optionnels cumulables : `--profile searxng` pour les jaquettes, `--profile lancommander` pour le serveur de jeux, `--profile frontal` pour le partage Complet via Caddy — voir [docs/fr/quickstart.md](docs/fr/quickstart.md).)*

2. L'application est immédiatement accessible sur :
   - **Interface Alanbix (Web & API)** : `http://<IP_DU_SERVEUR>:41481`

> 💡 **Données persistantes** : La base de données et les médias sont automatiquement enregistrés dans le dossier `./data/`.

---

### 2. Installation en Développement (Local / Contribution)

Si vous souhaitez modifier le code source et bénéficier du rechargement à chaud (Vite HMR & FastAPI reload) :

1. Lancez les conteneurs de développement :
   ```bash
   docker compose up -d --build
   ```

2. Les services seront disponibles sur :
   - **Interface Joueurs (Frontend Vite)** : `http://localhost:41481` (port 5173 en interne)
   - **API Backend (FastAPI)** : `http://localhost:8000`
   - **Documentation API** : `http://localhost:8000/docs`

---

### 3. Installation sur Unraid OS

Alanbix est disponible dans le store **Community Applications** d'Unraid :
1. Ouvrez l'onglet **Apps** d'Unraid et cherchez **Alanbix**.
2. Cliquez sur **Install**, vérifiez le port et le dossier `appdata`, puis **Apply**.

Sans le store, copiez le modèle [`alanbix.xml`](https://github.com/Aschefr/unraid-templates/blob/master/alanbix.xml) du dépôt `Aschefr/unraid-templates` dans `/boot/config/plugins/dockerMan/templates-user/` sur votre clé USB Unraid, puis choisissez **Add Container > User Templates > Alanbix**.


### Premiers Pas

1. **Inscrivez-vous** pour créer le premier compte — il devient automatiquement **administrateur** 👑
2. La **configuration guidée** vous accompagne ensuite étape par étape : nom de la LAN, réseau, page Infos, jeux et premier tournoi, assistant IA, plan de salle et invitation des joueurs (QR code et affiche). Tout reste modifiable dans l'onglet **Administration**.
3. Partagez l'URL aux joueurs pour qu'ils puissent s'inscrire et rejoindre l'événement.
4. Ouvrez **/spectator** sur un projecteur pour l'affichage en direct de la salle.

### Moteurs IA (Ollama & OpenAI / LocalAI)

Si vous possédez une instance Ollama ou un endpoint compatible OpenAI (LocalAI, LM Studio, etc.) :
- **Ollama** : Doit être accessible sur son port par défaut (ex: `http://localhost:11434`).
- **Compatibles OpenAI (LocalAI, LM Studio, vLLM, etc.)** : Utilisez l'URL se terminant par `/v1` (ex: `http://192.168.1.100:8080/v1`).
- **Services en ligne compatibles OpenAI (OpenAI, Mistral, OpenRouter, Groq…)** : indiquez l'adresse `/v1` du service et sa **clé d'API** ; la clé reste sur le serveur.

Configurez et gérez vos instances IA directement dans l'interface de l'application : **Administration › Réglages › Assistant IA › Serveurs et modèle**.

---

## 🏗️ Architecture

```
Alanbix/
├── backend/              # FastAPI (Python 3.11)
│   ├── app/
│   │   ├── main.py       # Point d'entrée, CORS, fichiers statiques
│   │   ├── models.py     # Modèles SQLAlchemy (SQLite)
│   │   ├── schemas.py    # Schémas Pydantic
│   │   ├── auth.py       # Authentification JWT
│   │   ├── database.py   # Gestion des sessions BDD
│   │   ├── tournament_engine.py  # Logique de brackets (Duel, RR, FFA)
│   │   ├── websockets.py # Gestionnaire d'événements WebSocket
│   │   └── routers/      # Endpoints de l'API
│   ├── static/i18n/      # Traductions (fr.json)
│   └── Dockerfile
├── frontend/             # SvelteKit + Vite
│   ├── src/
│   │   ├── lib/          # Client API, auth, WebSocket
│   │   └── routes/       # Pages (dashboard, spectator, etc.)
│   ├── static/           # Polices, images de jeux
│   └── Dockerfile
├── docker-compose.yml    # Orchestration Docker
├── .env.example          # Modèle de configuration réseau/LAN
└── VERSION               # Version SemVer
```

### Stack Technique

| Couche | Technologie |
|-------|-----------|
| **Frontend** | SvelteKit, Vite, Vanilla CSS |
| **Backend** | FastAPI, SQLAlchemy, Pydantic |
| **Base de données** | SQLite (un seul fichier) |
| **Intelligence Artificielle** | Ollama (LLM Local), NumPy (recherche vectorielle) |
| **Infrastructure** | Docker, Docker Compose |
| **Temps Réel** | WebSocket, Server-Sent Events |

### Principes de Conception

- **Zéro dépendance externe** : Polices, icônes, scripts — absolument tout est hébergé localement.
- **Offline-first** : Fonctionne sans aucune connexion internet (les jaquettes de jeux sont auto-téléchargées localement via SearXNG).
- **Optimisation Matérielle** : Animations et transitions CSS "GPU-friendly", spécifiquement réglées pour réduire les couches de compositing.
- **Base de données monolithique** : SQLite — ultra-portable, aucune configuration requise.
- **Thèmes clair et sombre** : Le thème suit l'appareil, ou le choix du joueur dans ses paramètres.

---

## 🌐 Langues & Internationalisation (i18n)

Alanbix supporte pleinement le multi-langue grâce à son système i18n natif côté backend et frontend. **L'interface est disponible en Français, Anglais et Espagnol**.

Les fichiers de traduction de référence se trouvent dans `backend/static/i18n/`. Les administrateurs peuvent également ajouter, éditer et synchroniser des clés de langue en direct depuis le panneau d'administration de l'application.

> ⚠️ **Important (Pour les développeurs)** : Modifiez toujours les fichiers JSON i18n via Python avec `encoding='utf-8-sig'` pour éviter de corrompre le BOM (spécificité sous Windows).

## 💻 Développement Local

Si vous souhaitez exécuter Alanbix localement pour le développement (hors Docker) :

### Backend (FastAPI)

1. Naviguez dans le dossier `backend` :
   ```bash
   cd backend
   ```
2. Créez et activez un environnement virtuel Python :
   ```bash
   python -m venv venv
   # Sur Windows (PowerShell)
   .\venv\Scripts\Activate.ps1
   # Sur Linux/macOS
   source venv/bin/activate
   ```
3. Installez les dépendances :
   ```bash
   pip install -r requirements.txt
   ```
4. Lancez le serveur de développement FastAPI :
   ```bash
   uvicorn app.main:app --reload --port 8000 --ws-per-message-deflate false
   ```
   Le backend sera disponible sur : 👉 **http://localhost:8000**

### Frontend (SvelteKit)

1. Naviguez dans le dossier `frontend` :
   ```bash
   cd ../frontend
   ```
2. Installez les dépendances Node.js :
   ```bash
   npm install
   ```
3. Lancez le serveur de développement SvelteKit :
   ```bash
   npm run dev -- --port 5173
   ```
   Le frontend de développement sera disponible sur : 👉 **http://localhost:5173**

---

## 📄 Licence

Ce projet est sous licence MIT. Voir le fichier [LICENSE](LICENSE) pour plus de détails.

---

## 🤝 Contribution

1. Forkez le dépôt
2. Créez votre branche de fonctionnalité (`git checkout -b feature/ma-super-feature`)
3. Commitez vos changements (`git commit -m 'Ajout d'une super feature'`)
4. Pushez vers la branche (`git push origin feature/ma-super-feature`)
5. Ouvrez une Pull Request

---

<p align="center">
  Fait avec ❤️ pour toutes les LAN parties
</p>
