# CLAUDE.md

Règles de travail pour les agents. Les règles propres au projet, plus bas, l'emportent en cas de conflit.

## 1. Décider ou demander

- Lire les règles du projet (sections suivantes) avant de planifier ou d'écrire du code.
- Quand le code, la documentation ou ces règles donnent la réponse, décider seul et signaler le choix dans le compte rendu.
- Demander avant un changement visible qui n'était pas demandé, une action risquée ou irréversible, ou quand deux lectures de la demande mèneraient à des résultats vraiment différents.
- Si une approche plus simple existe, le dire.

## 2. Rester simple

- Écrire le code le plus simple qui répond entièrement au besoin, sans abstraction ni option « au cas où ».
- Gérer les erreurs qui peuvent réellement arriver, pas les cas impossibles.
- Suivre le style du code existant et ne pas reformater ce qu'on ne modifie pas.

## 3. Améliorer au passage

- Dans le code déjà touché, corriger directement les petits défauts (bug évident, doublon, code mort), à part du changement demandé : dans un commit séparé, selon les règles de commit du projet.
- Ailleurs, ou si c'est plus gros, ne pas y toucher : le proposer.
- Terminer par trois améliorations utiles au maximum, chacune avec son intérêt concret, sans les faire d'office. Ne rien proposer si rien n'en vaut la peine.

## 4. Vérifier

- Pour un bug, écrire un test qui le reproduit, puis le corriger. Pour une réorganisation du code, les tests passent avant et après.
- Continuer jusqu'à ce que le résultat soit vérifié, puis dire ce qui a été vérifié et ce qui ne l'a pas été.

---

## 5. Maintenance de la Documentation

**Toute modification de code ou ajout de fonctionnalité doit s'accompagner d'une mise à jour de la documentation.**

- Les guides se trouvent sous `docs/fr/` (guide de démarrage, moteur de tournois, classements, plan de salle, assistant ia, messagerie, page d'infos et administration).
- Si une modification affecte des boutons, des flux utilisateur ou des configurations système, mettez à jour le fichier de fonctionnalité correspondant et assurez-vous que les captures d'écran associées dans `/screenshots` restent fidèles à l'interface.
- Les captures existent en français et en anglais (`screenshots/fr`, `screenshots/en`). Pour les refaire, avec des données inventées et sans toucher au serveur de développement : `python scripts/docs_demo/run.py fr`, puis `python scripts/docs_demo/capture.py fr` (idem avec `en`).
- Le Changelog (`CHANGELOG.md`) doit **toujours** être rédigé en anglais pour les nouvelles versions.

---

## 6. Internationalisation (i18n)

**Toutes les clés de traduction doivent toujours être synchronisées et traduites dans tous les fichiers de langue (`fr.json`, `en.json`, `es.json`...).**

- Ne livrez jamais une version sans vérifier que la structure des fichiers de langue est identique.
- Exécutez systématiquement `python scripts/verify_i18n.py` pour valider l'intégrité de l'i18n avant tout commit, push ou publication.

---

## 7. Outils IA (Tool Calling) & Langue

**Utiliser l'anglais pour la définition et l'usage des outils IA, mais répondre dans la langue de l'utilisateur.**

- Les définitions d'outils, descriptions, schémas de paramètres et messages de retour JSON des outils dans `ia_tools.py` doivent être rédigés en **anglais**.
- L'IA doit toujours formuler sa réponse finale dans la langue de l'utilisateur (ex. français) et ne pas conserver la langue d'usage des outils ou de sa réflexion interne.

## 8. Publication d'une version

**Avant toute publication, lire en entier `BUILD_GUIDE.md` et `release_guide.md`, puis les suivre à la lettre.**

- L'image Docker est multi-architecture : `docker buildx build --platform linux/amd64,linux/arm64 -f Dockerfile.standalone -t aschefr/alanbix:X.Y.Z -t aschefr/alanbix:latest --push .` (comme `publish_release.ps1`). Jamais de `docker build` simple : `latest` ne fonctionnerait plus sur arm64.
- Lancer `python scripts/verify_i18n.py` et `python scripts/verify_production_bundle.py` avant la construction.
- Si la version a déjà été montée à la main, ne pas relancer `publish_release.ps1` (il la monterait une seconde fois) : exécuter ses étapes manuellement.
- Après l'envoi, vérifier avec `docker buildx imagetools inspect aschefr/alanbix:latest` que les deux architectures sont présentes, puis créer la release GitHub sur `master`.
- Après la release, ne pas oublier le site web et la démo publique (dépôt séparé `alanbix-site`) : section 7 de `release_guide.md`.

---

## 9. Règles du projet & choix d'architecture

**Reprises de l'ancien `cahier_des_charges.yaml` (archivé dans `docs/archive/`), mises à jour.**

Règles de développement :
- **Confirmations** : jamais de `window.confirm`. La confirmation s'intègre sous l'élément cliqué (inline) ou dans une modale « glass » personnalisée.
- **Icônes** : composant `Icon` (icônes en traits) plutôt que des emojis dans l'interface. Exceptions voulues : les distinctions (awards) et les pastilles colorées de l'onglet « Conversations IA » de l'administration.
- **Mobile** : tout changement d'interface se contrôle sur téléphone (de 320 à 430 px de large), pas seulement sur ordinateur.
- **Temps réel** : l'interface se met à jour sans F5, par WebSocket ou appels API.
- **Base de données** : toute nouvelle colonne passe par une migration manuelle `ALTER TABLE` dans `init_db()` (`backend/app/database.py`).
- **Colonnes JSON SQLAlchemy** (`bracket`, `config`, `results`) : appeler `flag_modified(objet, 'colonne')` avant le commit, sinon la modification (surtout une mise à `None`) n'est pas enregistrée.
- **Assistant IA** : son prompt est construit en couches dans `backend/app/ia_prompt.py` (personnalité modifiable par l'admin, règles fixes, guide de l'application, contexte en direct). Ne pas remettre de règles ni de noms d'outils dans le texte modifiable.

Choix d'architecture à respecter :
- **SQLite** : un seul fichier, pas de conteneur de base dédié. Attention aux verrous (« database is locked ») sur des requêtes concurrentes.
- **File d'attente IA** : en mémoire Python (`asyncio`), pas de Redis. Elle est perdue au redémarrage, ce qui est acceptable pour une LAN.
- **Recherche de connaissances (RAG)** : similarité cosinus NumPy en mémoire, pas de base vectorielle. Adapté à quelques centaines de documents.
- **Production** : une seule image (API FastAPI + interface statique, port 41481), sans Node.js, qui doit rester légère en mémoire.

---

## 10. Sécurité : règles pour toute nouvelle fonction

**Alanbix est souvent exposé sur Internet avec l'inscription ouverte : n'importe qui peut avoir un compte joueur.** Les failles corrigées en 1.57.1 et 1.57.3 venaient toutes de l'oubli d'une de ces règles.

- **Ne jamais croire le client.** Un identifiant (conversation, message, tournoi, joueur), un chemin de fichier, un rôle ou un score envoyé par le navigateur peut être modifié. Le serveur décide à partir du compte connecté (`user` de `auth.get_current_user`), jamais d'un champ de la requête.
- **Vérifier le droit sur l'objet, pas seulement la connexion.** Toute route qui lit, modifie ou supprime un objet par son id vérifie que le compte connecté en est le propriétaire (ou un administrateur quand c'est voulu). Cette vérification vit dans une seule fonction partagée (exemple : `conversation_for` dans `app/ia_access.py`), jamais recopiée à la main dans chaque route. Une route sans cette vérification répond 404, pas 403, pour ne pas révéler qu'un objet existe.
- **Chemins de fichiers.** Un chemin reçu du client n'est jamais joint tel quel. On ne garde qu'un nom de fichier attendu (format fixe), dans le dossier attendu, et on vérifie le chemin réel (`os.path.realpath`) avant de lire. Le contrôle vaut à l'enregistrement et à la lecture, car la base peut contenir d'anciennes valeurs.
- **N'envoyer que le nécessaire.** Un événement WebSocket qui contient un texte privé part au seul destinataire et aux administrateurs (`send_to_user`, `send_to_users`), jamais à tous (`broadcast`). `broadcast` est réservé aux événements sans contenu privé (« quelque chose a changé, rechargez »). Les fichiers servis sous `/data` restent limités aux dossiers publics de `main.py`.
- **Tester le tricheur.** Toute fonction qui touche des données personnelles a un test avec deux comptes, où l'un essaie de lire, modifier ou supprimer ce qui appartient à l'autre, et ce test doit échouer sur le code sans la vérification. Le cas normal seul ne suffit pas.
- **Administrateur.** Une action réservée aux organisateurs utilise `auth.get_current_admin` (ou la dépendance du routeur), jamais un test fait côté interface.
