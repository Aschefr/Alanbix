# 🚀 Guide de Démarrage Rapide

Ce guide vous aide à installer et configurer Alanbix pour la première fois pour votre événement.

---

## 💾 Prérequis
* **Docker & Docker Compose** installés sur votre serveur de LAN.
* **Ollama ou endpoint compatible OpenAI (LocalAI, etc.)** (facultatif mais recommandé pour l'IA) en cours d'exécution locale ou sur le réseau.

---

## 🛠️ Étape 1 : Déploiement

Alanbix peut être installé de trois manières différentes selon vos besoins de production et de développement.

### Option A : Depuis Docker Hub (Recommandé pour la Production)
Pour un déploiement rapide et stable en production sans cloner ni compiler le code, le fichier officiel `docker-compose.prod.yml` est **autonome** (aucun fichier annexe à télécharger : les configurations SearXNG et Caddy y sont générées automatiquement au démarrage ; compatible Docker Compose v2+, y compris **Dockge**, et images `amd64` / `arm64` pour Raspberry Pi 5) :

```bash
curl -LO https://raw.githubusercontent.com/Aschefr/Alanbix/master/docker-compose.prod.yml
curl -L https://raw.githubusercontent.com/Aschefr/Alanbix/master/.env.example -o .env
# (Recommandé) Renseignez ALANBIX_LAN_IP=192.168.1.50 dans .env
docker compose -f docker-compose.prod.yml up -d
```

Par défaut, cette commande démarre **Alanbix seul**. Des profils Docker Compose cumulables permettent d'ajouter les services optionnels (via `--profile` en CLI, ou via `COMPOSE_PROFILES` dans `.env` pour **Dockge / Portainer**) :

* **Recherche de jaquettes (`--profile searxng`)** — *Changement de comportement : SearXNG ne démarre plus par défaut avec `docker-compose.prod.yml` ; si vous l'utilisiez déjà, ajoutez `--profile searxng` (ou `COMPOSE_PROFILES=searxng` dans `.env`).*
  ```bash
  docker compose -f docker-compose.prod.yml --profile searxng up -d
  ```
  Une `secret_key` aléatoire est générée automatiquement au démarrage (ou définissez `SEARXNG_SECRET` dans `.env`), le format JSON est déjà activé et l'adresse SearXNG par défaut d'Alanbix est déjà `http://searxng:8080` : rien à saisir dans les réglages.
* **Serveur de jeux LANCommander (`--profile lancommander`)** : ajoute LANCommander sur le port `1337` avec les deux volumes indispensables montés (`/app/Data` **et** `/root/.aspnet/DataProtection-Keys`). Dans Alanbix, saisissez toujours l'**adresse IP LAN de l'hôte** (ex. `http://192.168.1.50:1337`, jamais `http://lancommander:1337`, car elle est envoyée aux PC des joueurs). Si LANCommander lance des serveurs de match dédiés dans son conteneur, ajoutez aussi leurs ports dans la section `ports:` de `lancommander` (ex. `26000:26000/udp` pour Xonotic ; sur Raspberry Pi ARM64, seuls les serveurs de jeu ayant un binaire ARM64 peuvent tourner dans le conteneur). En réseau bridge Docker, la découverte UDP (Beacon) ne passe pas vers le LAN ; cela ne bloque pas Alanbix Pilote, qui configure directement le lanceur. Voir [Serveur de jeux LANCommander](features/lancommander.md).
* **LANCommander + frontal Caddy (`--profile frontal`, partage niveau Complet)** : décommentez `LANCOMMANDER_PORT=1339` dans `.env` (Caddy prend le port `1337` des joueurs et LANCommander passe sur `1339`), puis lancez :
  ```bash
  docker compose -f docker-compose.prod.yml --profile frontal up -d
  ```
  Si `docker compose up` indique que le port `1337` est déjà pris, vérifiez que `LANCOMMANDER_PORT=1339` est bien décommenté dans `.env`. Les profils se cumulent, par exemple `--profile searxng --profile frontal`. Détails dans [Serveur de jeux LANCommander](features/lancommander.md).

#### 🖥️ Avec Dockge, Portainer ou Unraid Compose Manager (sans SSH)
Comme `docker-compose.prod.yml` n'a besoin d'aucun fichier annexe, le déploiement dans **Dockge** (PC, mini-PC, Raspberry Pi 5…) se fait entièrement dans l'interface web :
1. Créez un stack et collez le contenu de `docker-compose.prod.yml` dans l'éditeur YAML.
2. Dans la zone `.env`, renseignez l'adresse LAN et les profils voulus via `COMPOSE_PROFILES`, par exemple :
   ```dotenv
   ALANBIX_LAN_IP=192.168.1.50
   COMPOSE_PROFILES=searxng,lancommander
   # Pour activer aussi le frontal Caddy (niveau Complet) :
   # COMPOSE_PROFILES=searxng,frontal
   # LANCOMMANDER_PORT=1339
   ```
3. Cliquez sur **Deploy** : Docker crée automatiquement les dossiers de données, génère une clé aléatoire pour SearXNG et injecte le `Caddyfile` sans aucun fichier annexe.

Ou directement via `docker run` (Alanbix seul) :
```bash
docker run -d \
  -p 41481:41481 \
  -p 42424:42424/udp \
  -e ALANBIX_LAN_IP=192.168.1.50 \
  -v alanbix_data:/app/data \
  --name alanbix \
  aschefr/alanbix:latest
```

* L'application tourne sur le port unique `41481` (qui sert à la fois le frontend et le backend).
* **Application mobile** : le port UDP `42424` et `ALANBIX_LAN_IP` (l'adresse de cette machine sur le LAN, à remplacer par la vôtre) lui permettent de trouver le serveur toute seule. Dans un conteneur, Alanbix ne voit que son adresse interne : sans cette variable, il annonce une adresse injoignable. Avec `docker-compose.prod.yml`, mettez `ALANBIX_LAN_IP` dans le fichier `.env` posé à côté (voir `.env.example`).
* Les données de la base SQLite et des téléversements de fichiers sont conservées dans le volume `./data` (ou `alanbix_data` avec `docker run`).
* **Clé secrète des connexions** : au premier démarrage, Alanbix génère une clé aléatoire unique et la conserve dans le volume (`/app/data/.secret_key`). Conservez ce volume : s'il est perdu, tout le monde devra simplement se reconnecter. Pour fournir votre propre clé, définissez la variable d'environnement `SECRET_KEY`.
* **Accès depuis d'autres sites (CORS)** : par défaut, seuls la machine elle-même, l'application mobile, le réseau local et Tailscale sont autorisés. Pour une autre adresse (nom de domaine, reverse proxy…), définissez `CORS_ORIGINS` (liste séparée par des virgules, ou `*` pour tout autoriser).
* **Derrière un reverse proxy ou un tunnel** (Nginx Proxy Manager, Caddy, Cloudflare Tunnel…) : définissez `FORWARDED_ALLOW_IPS` avec l'adresse du proxy telle qu'Alanbix la voit, ou son réseau (`192.168.1.10`, `172.16.0.0/12` pour un proxy dans un autre conteneur Docker ; plusieurs valeurs séparées par des virgules). Sans elle, tous les visiteurs passent pour l'adresse du proxy, et le blocage après plusieurs mots de passe faux (20 essais ratés en 15 minutes) les touche tous ensemble. L'onglet **Administration → Diagnostic** signale un proxy non reconnu et donne la ligne à ajouter. Ne mettez pas `*` si Alanbix est aussi joignable sans passer par le proxy : n'importe qui pourrait alors se faire passer pour une autre adresse.
* **Compte utilisé dans le conteneur** : depuis la version 1.37, l'application ne tourne plus en administrateur (root) mais avec un compte ordinaire, `1000:1000` par défaut. Au démarrage, le dossier de données lui est confié automatiquement, y compris celui d'une ancienne installation. Pour un autre compte, définissez `PUID` et `PGID` (sur Unraid : `PUID=99` et `PGID=100`).

#### 🔍 (Optionnel) Déployer SearXNG à part avec `docker run`
Si vous n'utilisez pas `docker-compose.prod.yml --profile searxng` (par exemple avec `docker run`) et souhaitez la recherche automatique de jaquettes :
1. Créez un fichier `settings.yml` en activant le format de sortie JSON (requis par le backend) et en choisissant une `secret_key` aléatoire :
   ```yaml
   use_default_settings: true
   server:
     secret_key: "remplacez_ceci_par_une_cle_securisee_aleatoire"
   search:
     formats:
       - html
       - json
   ```
2. Lancez le conteneur SearXNG :
   ```bash
   docker run -d \
     -p 8888:8080 \
     -v /chemin/vers/votre/settings.yml:/etc/searxng/settings.yml \
     --name alanbix_searxng \
     searxng/searxng:latest
   ```
3. Dans **Administration › Réglages › Général › Services**, renseignez l'URL de votre API SearXNG (ex: `http://<IP_DE_VOTRE_SERVEUR>:8888`), puis cliquez sur **Tester la connexion**.

---

### Option B : Clonage du Dépôt (Pour le Développement et la modification du code)
Si vous souhaitez modifier le code ou exécuter le projet en local avec le rechargement automatique (HMR) :

1. Clonez le dépôt git :
   ```bash
   git clone https://github.com/Aschefr/Alanbix.git
   cd Alanbix
   ```
2. **(Optionnel - Pour l'accès réseau LAN)** : pour y accéder depuis d'autres appareils de votre réseau local, indiquez aux navigateurs où trouver l'API :
   * Copiez le fichier de configuration d'exemple :
     ```bash
     cp .env.example .env
     ```
   * Ajoutez dans `.env` l'adresse de votre machine hôte : `VITE_API_URL=http://192.168.1.50:8000`.
3. Lancez les conteneurs :
   ```bash
   docker compose up -d --build
   ```
4. L'application est alors accessible sur :
   * **Interface Web (Frontend)** : `http://localhost:41481` (ou `http://<IP_DE_VOTRE_PC>:41481` depuis le LAN)
   * **Documentation de l'API (Backend)** : `http://localhost:8000/docs`

---

### Option C : Sur Unraid (Community Applications / Modèle XML)
Alanbix est disponible dans le store **Community Applications** d'Unraid :

1. Ouvrez l'onglet **Apps** de votre interface Unraid et cherchez **Alanbix**.
2. Cliquez sur **Install**, vérifiez le port `41481` et le dossier `appdata`. Passez en **Advanced View** pour renseigner `ALANBIX_LAN_IP` (le port UDP `42424`, `PUID=99` et `PGID=100` y sont déjà préremplis) ; si Alanbix est derrière un reverse proxy, ajoutez une variable `FORWARDED_ALLOW_IPS`. Cliquez sur **Apply**.

*(Sans le store)* : copiez le modèle [`alanbix.xml`](https://github.com/Aschefr/unraid-templates/blob/master/alanbix.xml) du dépôt `Aschefr/unraid-templates` dans `/boot/config/plugins/dockerMan/templates-user/` sur votre clé USB Unraid, puis choisissez **Add Container > User Templates > Alanbix**.

#### 🔍 (Optionnel) Configurer SearXNG sur Unraid
Si vous hébergez Alanbix sur Unraid et souhaitez activer la recherche automatique de jaquettes :
1. Allez dans l'onglet **Apps** (Community Applications) d'Unraid, recherchez **SearXNG** et installez-le.
2. Éditez le fichier de configuration `/mnt/user/appdata/searxng/settings.yml` depuis le **File Manager** (ou le terminal) d'Unraid *(SearXNG crée ce fichier sous l'UID `977`, non modifiable par défaut via un partage SMB)*.
3. Ajoutez le bloc `search.formats` en activant `json` :
   ```yaml
   search:
     formats:
       - html
       - json
   ```
4. Redémarrez le conteneur SearXNG depuis l'interface Unraid.
5. Dans **Administration › Réglages › Général › Services**, renseignez l'URL de votre API SearXNG (ex : `http://<IP_DE_VOTRE_UNRAID>:<PORT_SEARXNG>`).

#### 🎮 (Optionnel) Ajouter LANCommander (et le frontal Caddy) sur Unraid
Avec le magasin **Apps** d'Unraid, chaque service tourne dans son propre conteneur sur le réseau `bridge` par défaut (si vous préférez un seul stack clé en main, vous pouvez aussi utiliser le plugin **Docker Compose Manager** d'Unraid avec `docker-compose.prod.yml` et `COMPOSE_PROFILES` — voir Option A) :

1. **Conteneur LANCommander** (**Docker › Add Container** ou **Apps**, image `lancommander/lancommander:v2.2.1`) :
   * Mappez **impérativement les deux chemins** :
     * `/app/Data` → `/mnt/user/appdata/lancommander/data` *(ou un share dédié avec l'espace pour vos jeux ; ses sous-dossiers comme `Launcher` sont créés en `root`, utilisez le File Manager d'Unraid pour y déposer les archives du lanceur)*
     * `/root/.aspnet/DataProtection-Keys` → `/mnt/user/appdata/lancommander/keys` *(sans ce chemin, chaque clic **Apply** dans Unraid recrée le conteneur et casse le webhook de suivi des installations)*
   * Publiez le port TCP `1337:1337` (ou `1339:1337` si vous placez Caddy devant) ainsi que les ports de vos éventuels serveurs de match dédiés (`26000:26000/udp`, etc.).
2. **Liaison dans Alanbix** : renseignez `http://<IP_DE_VOTRE_UNRAID>:1337` (ou `:1339` avec frontal). Pour le webhook dans LANCommander, utilisez `http://<IP_DE_VOTRE_UNRAID>:41481/lancommander/webhook` (sur le réseau `bridge` par défaut d'Unraid, les noms de conteneurs ne se résolvent pas, mais l'adresse IP de l'Unraid fonctionne entre conteneurs).
3. **Frontal Caddy (uniquement pour le partage niveau Complet)** : créez le dossier `/mnt/user/appdata/alanbix-frontal/` et déposez-y un fichier `Caddyfile` contenant les lignes **générées dans Alanbix** (**Administration → Réglages → Services → Mettre en place le frontal**, qui utilisent l'IP de votre Unraid). Ajoutez ensuite un conteneur `caddy:2-alpine` (port TCP `1337:1337`, chemin du **dossier** `/etc/caddy` → `/mnt/user/appdata/alanbix-frontal` en lecture seule — monter le dossier plutôt que le fichier évite que Docker ne crée un dossier `Caddyfile/` vide). Puis cliquez sur **Vérifier le lien** dans Alanbix.

---

---

## 👑 Étape 2 : Créer le Compte Administrateur

Alanbix attribue automatiquement les droits d'administration globale au **premier utilisateur créé** sur l'application.

1. Rendez-vous sur `http://localhost:41481`.
2. Cliquez sur **S'inscrire** (Register).
3. Remplissez le formulaire (nom d'utilisateur et mot de passe).
4. Vous arrivez sur la **configuration guidée du serveur** : nom de la LAN et langue, Wi-Fi et adresse des joueurs (avec un avertissement si Alanbix est derrière un reverse proxy qu'il ne reconnaît pas encore), page Infos (modèle prérempli), jeux et premier tournoi (avec le barème de points et sa simulation), serveur de jeux LANCommander (facultatif, avec le niveau de partage des jeux entre PC), assistant IA (local ou service en ligne avec clé d'API), base de connaissances (modèle de recherche intégré à installer, premières fiches), plan de salle, puis invitation des joueurs (adresse, QR code et affiche à imprimer). Chaque étape peut être passée ; la configuration se reprend depuis l'administration (**Réglages › Général › Configuration guidée**).
5. L'onglet **Administration** apparaît ensuite dans votre menu latéral gauche.

**Se connecter ensuite** : saisissez le pseudo, **Suivant**, puis le mot de passe (l'icône en forme d'œil l'affiche). Une session dure 3 jours et se renouvelle à l'usage ; quand elle se termine, l'application revient à l'écran de connexion.

![Alanbix Dashboard](../../screenshots/fr/dashboard.png)

---

## ⚙️ Étape 3 : Configuration Globale

Allez dans **Administration › Réglages**. Les modifications y sont enregistrées automatiquement :

* **Nom de la LAN** : Personnalisez l'en-tête de l'application (ex: *Retro LAN 2026*).
* **Mode de Calcul d'Équipe** :
  * *Raw (Brut)* : Somme totale des points.
  * *Weighted (Pondéré)* : Somme divisée par la taille de l'équipe (évite de pénaliser les petites équipes).
* **Consignes de l'assistant** (**Réglages › Assistant IA › Consignes**) : Personnalisez la personnalité de l'IA (ex: *"Tu es le commentateur officiel d'une LAN party fun"*).

---

## 🎮 Étape 4 : Jeux, Plan de Salle & IA

Pour que les fonctionnalités soient exploitables, l'administrateur doit préparer l'environnement :

1. **Ajout de Jeux** : Dans **Administration › Tournois et jeux**, section **Bibliothèque**, cliquez sur **Ajouter un Jeu**. Utilisez la recherche SearXNG intégrée pour télécharger automatiquement les jaquettes de jeux directement sur votre serveur pour l'offline-first.
2. **Dessin de la Salle** : Ouvrez la page **Plan Salle**, puis **Éditer** : ajoutez les tables (avec leurs sièges) et les éléments (porte, bar, toilettes, borne Wi-Fi…), déplacez-les, puis **Sauvegarder**. Les joueurs pourront ensuite cliquer sur ces sièges pour réserver leur emplacement physique dans la pièce.
3. **Activation de l'IA** : Dans **Administration › Réglages › Assistant IA › Serveurs**, ajoutez l'URL de votre instance Ollama ou compatible OpenAI (ex : `http://192.168.1.100:11434` pour Ollama, ou `http://192.168.1.100:8080/v1` pour OpenAI/LocalAI), assignez-lui un modèle et vérifiez son statut.

---

## 🏆 Étape 5 : Lancement du Premier Tournoi

1. Allez dans **Administration › Tournois et jeux**, bouton **Créer un tournoi**.
2. Suivez le wizard en 3 étapes :
   * **Général** : Nommez le tournoi, associez le jeu pré-configuré.
   * **Format** : Choisissez si c'est individuel ou en équipe (et définissez la taille de l'équipe).
   * **Déroulement et points** : Choisissez le format (ex: *Double Élimination*) et configurez les points attribués.
3. Le tournoi créé apparaît alors au statut **OPEN** (Ouvert). Vos joueurs peuvent s'y inscrire depuis la page **Tournois** !

---

Prochaine étape : Consultez le guide sur le **[Moteur de Tournois](features/tournaments.md)** pour apprendre à piloter et clôturer le bracket.
