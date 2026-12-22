# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- Always read the project rules (section 9 below) before planning or writing code.
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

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

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
