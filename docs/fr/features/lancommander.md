# 🎮 Serveur de jeux LANCommander et Alanbix Pilote

[LANCommander](https://github.com/LANCommander/LANCommander) est un serveur libre qui distribue, installe et lance les jeux d'une LAN, avec son propre lanceur de jeux sur chaque PC. Alanbix peut s'y relier : chaque joueur voit alors ce qu'il lui reste à installer pour ses tournois, et **Alanbix Pilote** prépare son PC à sa place.

Ce lien est **facultatif**. Tant qu'aucune adresse de serveur n'est saisie, Alanbix se comporte exactement comme avant.

Qui fait quoi :
* **Alanbix** sait qui est le joueur et à quels tournois il est inscrit, donc quels jeux il lui faut.
* **LANCommander** installe et lance ces jeux.
* **Alanbix Pilote** est un petit programme que le joueur télécharge depuis Alanbix. Il installe le lanceur de LANCommander, le connecte au compte du joueur et lui fait installer les jeux de ses tournois.

Le parcours a été essayé de bout en bout avec LANCommander 2.2.1, sur un PC sous Windows 10 et sur un PC sous Linux (Ubuntu 24.04).

---

## ⚡ Mise en place rapide en 5 étapes

1. **Démarrer LANCommander** avec les inscriptions ouvertes (sans validation manuelle). Sous Docker, montez **les deux volumes** `/app/Data` et `/root/.aspnet/DataProtection-Keys` — ou utilisez directement `docker compose -f docker-compose.prod.yml --profile lancommander up -d` (voir « Ce qu'il faut » et « LANCommander sous Docker : gardez ses clés »). Pour une LAN sans Internet, déposez les archives du lanceur dans `Data/Launcher`.
2. **Relier Alanbix** dans **Administration → Réglages → Services → Serveur de jeux LANCommander** : saisissez l'**adresse IP sur le LAN** (ex. `http://192.168.1.50:1337`, jamais `http://lancommander:1337`) et activez le lien (voir « Relier Alanbix à LANCommander »).
3. **Déclarer le webhook** dans LANCommander (**Settings → Integrations → Webhooks**) en recopiant l'adresse (`http://alanbix:41481/lancommander/webhook` si les deux conteneurs partagent le même Compose), le secret et les trois événements affichés par Alanbix (voir « Suivi des installations »).
4. **Relier vos jeux** dans la liste déroulante sous le webhook ; si vous souhaitez qu'Alanbix démarre des serveurs de match, donnez aussi le rôle `Administrator` au compte `alanbix-service` dans LANCommander (voir « Jeux reliés » et « Serveurs de jeu pour les matchs »).
5. **Contrôler avant la LAN** en cliquant sur **Vérifier le lien**, puis choisissez le niveau de partage entre PC (**Vérifié** par défaut ; si vous voulez le niveau **Complet** avec Caddy, voyez « Les jeux installés depuis le client LANCommander (niveau Complet) » et « Vérifier le lien »).

---

## ✅ Ce qu'il faut

* Un serveur LANCommander joignable par le serveur Alanbix **et** par les PC des joueurs, à la même adresse. Saisissez une adresse en IP (par exemple `http://192.168.1.50:1337`) : en salle, il n'y a souvent pas de DNS.
* Dans LANCommander, les inscriptions ouvertes sans validation par un administrateur : c'est Alanbix qui ouvre les comptes des joueurs.
* Pour une LAN sans Internet, le lanceur doit être stocké sur le serveur LANCommander. Sinon le serveur renvoie les joueurs vers Internet pour le télécharger. Déposez `LANCommander.Launcher-Windows-x64-v<version>.zip` dans le dossier `Data/Launcher` du serveur, et `LANCommander.Launcher-Linux-x64-v<version>.zip` si des joueurs viennent sous Linux, puis redémarrez-le.
* Le serveur LANCommander doit pouvoir joindre Alanbix, pour lui signaler les installations (voir « Suivi des installations »).
* **LANCommander sous Docker** : montez dans un volume, en plus de `/app/Data`, le dossier `/root/.aspnet/DataProtection-Keys`. Sans lui, la première recréation du conteneur (mise à jour, changement de ports) coupe le suivi des installations (voir « LANCommander sous Docker : gardez ses clés »).

---

## 🔗 Relier Alanbix à LANCommander

![Réglages du lien LANCommander](../../../screenshots/fr/lancommander_settings.png)

Dans **Administration**, onglet **Réglages**, section **Services**, bloc **Serveur de jeux LANCommander** (le même bloc est la cinquième étape, facultative, de la configuration guidée du serveur) :

1. Saisissez l'adresse du serveur.
2. Cliquez sur **Lien désactivé** pour l'activer, ou sur **Enregistrer et tester**.
3. Alanbix essaie le serveur et affiche le résultat. Un serveur qui ne répond pas n'empêche pas d'enregistrer l'adresse.

Au premier essai réussi, Alanbix ouvre son propre compte sur LANCommander (`alanbix-service`). Il s'en sert pour lire la liste des jeux et, si vous lui en donnez le droit, pour conduire les serveurs de match (voir « Serveurs de jeu pour les matchs »).

Dès que le lien est activé, l'entrée **Mes jeux** apparaît dans le menu de tous les joueurs.

### Suivi des installations

Pour qu'Alanbix sache quels jeux sont installés, LANCommander doit le prévenir. Le bloc affiche trois informations à recopier dans LANCommander, sous **Settings**, **Integrations**, **Webhooks**, **Add webhook** :

| Dans Alanbix | Dans LANCommander |
| --- | --- |
| Adresse | Endpoint |
| Secret de signature | Signing secret |
| Événements | Event types : `launcher.game.install.completed`, `launcher.game.install.failed`, `launcher.game.uninstall.completed` |

L'adresse affichée est celle par laquelle vous consultez Alanbix. Si LANCommander ne peut pas joindre Alanbix par cette adresse (par exemple quand les deux tournent dans Docker sur la même machine), saisissez celle qui convient, en gardant la fin `/lancommander/webhook`.

Alanbix n'accepte que les appels signés avec ce secret, et vieux de moins de cinq minutes. Sans webhook, tout le reste fonctionne, mais les jeux restent affichés « À installer ».

### Jeux reliés

Sous le suivi des installations, chaque jeu d'Alanbix se relie à son jeu LANCommander par une liste déroulante. Un jeu laissé « Non relié » n'est pas pris en charge par Alanbix Pilote : il s'installe à part, comme indiqué sur votre page Infos.

### Vérifier le lien

Le bouton **Vérifier le lien**, en haut du bloc, passe en revue ce qui doit être prêt avant l'arrivée des joueurs et le dit ligne par ligne :

* LANCommander répond, à une adresse que les PC des joueurs pourront joindre ;
* le lanceur pour Windows et celui pour Linux sont stockés sur le serveur (sinon LANCommander les fait télécharger sur Internet, ou ne les a pas) ;
* les jeux des tournois ouverts ou en cours sont reliés, et aucun n'est relié à un jeu que LANCommander n'a plus ;
* le suivi des installations a déjà reçu un signal, avec sa date ;
* au niveau de partage **Complet**, le frontal répond à une adresse joignable sur le LAN, consulte bien Alanbix avant les téléchargements (`forward_auth`) et joint LANCommander derrière ;
* les serveurs de match : le droit d'Alanbix de les conduire, leur nombre, et l'action Join des jeux concernés.

Une coche verte : c'est en place. Un triangle : ça fonctionne, mais quelque chose gênera des joueurs. Une croix : ça ne fonctionne pas. Un « i » : rien à faire pour l'instant.

---

## 🧑‍💻 Côté joueur : la page « Mes jeux »

Un joueur qui arrive s'inscrit à ses tournois dès l'accueil (étape **Mes Tournois**, où ceux dont le jeu passe par LANCommander portent la mention « Jeu installé par Alanbix Pilote »). À la dernière étape, avant la visite guidée, une carte **Préparez votre PC** mène à cette page avec le nombre de jeux à installer ; s'il n'a aucun jeu à installer, la carte dit simplement que la page **Mes jeux** lui proposera Alanbix Pilote après ses inscriptions. La visite guidée montre aussi l'entrée **Mes jeux** du menu. Ni l'une ni l'autre n'apparaissent quand le lien est coupé.

![Page Mes jeux](../../../screenshots/fr/lancommander_preparation.png)

![Mes jeux sur téléphone](../../../screenshots/fr/mobile_lancommander_preparation.png)

La page **Mes jeux** montre trois blocs :

* **Mes tournois** : le nombre de jeux à préparer. Seuls comptent les tournois ouverts ou en cours auxquels le joueur est inscrit, seul ou en équipe.
* **Mon PC** : le bouton **Télécharger Alanbix Pilote**, puis l'avancement du programme en direct. Dès qu'Alanbix Pilote a tourné, une barre montre le disque des jeux : les jeux de la LAN, les copies gardées pour les autres joueurs, les autres fichiers et la place libre. Si un jeu des tournois du joueur n'y tient pas, la barre dit combien il manque.
* **Les jeux de la LAN** : un tableau de tous les jeux que LANCommander distribue, ceux des tournois du joueur d'abord, puis les autres (les tournois terminés y sont nommés), puis ceux qui s'installent à part. Chaque ligne donne l'état (À installer, Installé, Installation ratée, Désinstallé, À part), la taille du téléchargement, sa **Source** (le PC d'un autre joueur, par la LAN, ou le serveur ; pour un jeu pas encore installé, combien de PC de la LAN l'ont), son **Partage** (copie partagée, combien de fois elle a été envoyée, ou retirée faute de place) et un bouton **Installer**, **Réessayer** ou **Désinstaller**. Des filtres (Tous, Mes tournois, À traiter) et le total qui reste à télécharger sont au-dessus. Sur téléphone, chaque ligne devient une carte.

Le site n'agit jamais lui-même sur le PC : le bouton d'une ligne déplie ce que le joueur peut faire, avec Alanbix Pilote ou avec le lanceur de jeux (**Ouvrir dans le lanceur**).

**Le bouton direct vers Alanbix Pilote.** Sur un PC où Alanbix Pilote a déclaré ses liens (voir « Les liens alanbix-pilote:// »), l'aide dépliée commence par un bouton principal : **Installer avec Alanbix Pilote** pour Installer et Réessayer, **Libérer de la place avec Alanbix Pilote** pour Désinstaller. Le clic ouvre Alanbix Pilote sur ce PC, qui demande au joueur de confirmer. Le bouton n'apparaît pas sur téléphone, ni tant qu'Alanbix Pilote n'a pas déclaré ses liens ; il disparaît après le nettoyage d'après la LAN.

La page se met à jour seule : une installation terminée passe à « Installé » sans rechargement.

Les boutons **Ouvrir dans le lanceur** fonctionnent dès qu'Alanbix Pilote a fini, même si le lanceur n'a encore jamais été ouvert. Le navigateur demande d'abord son accord : Firefox affiche « Autoriser ce site à ouvrir le lien lancommander avec LANCommander.Launcher ? ». Cochez « Toujours autoriser » pour ne plus avoir la question.

---

## 🎚️ Côté organisateurs : « Préparation des joueurs »

![Régie : préparation des joueurs et serveurs de match](../../../screenshots/fr/lancommander_regie.png)

Dans **Administration**, onglet **Régie**, le bloc **Préparation des joueurs** apparaît dès que le lien est activé. Il liste les joueurs inscrits à un tournoi ouvert ou en cours dont le jeu est relié à LANCommander, ceux qui ont besoin d'un organisateur en premier :

| État | Ce que ça veut dire |
| --- | --- |
| **Bloqué** | L'installation d'un jeu a raté, ou une étape d'Alanbix Pilote a échoué. La ligne dit laquelle, avec le message du programme. |
| **En cours** | Alanbix Pilote travaille sur le PC du joueur. La ligne montre l'étape. |
| **Pas prêt** | Il reste des jeux à installer. La ligne distingue le joueur qui n'a jamais lancé Alanbix Pilote de celui qui a commencé. |
| **Prêt** | Tous ses jeux reliés sont installés. Ces joueurs sont masqués tant que vous ne cliquez pas sur **Afficher aussi les joueurs prêts**. |

Chaque ligne montre le nombre de jeux installés sur le nombre à installer. Le pseudo ouvre la fiche du joueur ; l'épingle, quand il a choisi une place, la montre sur le plan de salle. Le bloc se met à jour seul.

À savoir :

* « Installé » vient de LANCommander, par le webhook. Sans webhook, personne ne passe à « Prêt ».
* Une étape ratée d'Alanbix Pilote garde le joueur en « Bloqué » même si ses jeux sont installés : sans l'étape réseau, les autres risquent de ne pas voir ses parties. Il en sort en relançant Alanbix Pilote, ou au redémarrage d'Alanbix, qui ne garde pas l'avancement du programme.
* Un programme qui n'a plus rien signalé depuis quinze minutes n'est plus compté « En cours ».
* Les jeux non reliés ne sont pas suivis : un joueur qui n'a que des jeux « À part » n'apparaît pas.

---

## 🖥️ Serveurs de jeu pour les matchs

LANCommander sait aussi lancer les serveurs dédiés d'un jeu (son menu **Servers**). Alanbix peut en donner un à chaque match :

1. il choisit un serveur libre du jeu du tournoi et le démarre ;
2. il lui envoie les commandes que vous avez écrites pour ce jeu, avec le nom du match et le nombre de joueurs ;
3. il prévient les joueurs du match et leur montre, sur leur page d'accueil, le serveur et un bouton **Rejoindre le match** ;
4. une fois le score saisi, il arrête le serveur, qui redevient libre pour un autre match.

### Ce qu'il faut dans LANCommander

* **Des serveurs rattachés à leur jeu.** Dans la fiche de chaque serveur, le champ du jeu doit désigner le jeu relié à Alanbix. Le nombre de serveurs d'un jeu fixe le nombre de matchs servis en même temps.
* **Une action de type Join sur le jeu**, dont les arguments contiennent `{ServerHost}` et `{ServerPort}`. C'est elle que le bouton **Rejoindre le match** fait lancer par le lanceur du joueur.
* **Le rôle Administrator pour le compte d'Alanbix.** LANCommander réserve la conduite de ses serveurs à ses administrateurs. Le nom du compte à promouvoir est affiché dans Alanbix (Administration, Réglages, Services, **Serveurs de jeu pour les matchs**) ; donnez-lui le rôle dans LANCommander (Settings, Users). Rien à refaire côté Alanbix ensuite.

À savoir : ce compte peut alors tout ce que peut un administrateur de LANCommander. Son mot de passe est généré par Alanbix et rangé dans sa base de données, comme ceux des comptes des joueurs.

### Les réglages, jeu par jeu

Au même endroit, chaque jeu relié qui a des serveurs montre :

* **le mode** : « Les organisateurs lancent les serveurs depuis la Régie » (par défaut), ou « Un serveur est lancé dès qu'un match est prêt ». Dans le second cas Alanbix sert les matchs prêts dans l'ordre des tours, tant qu'il reste un serveur libre, et n'appelle jamais un joueur sur deux serveurs à la fois : dans un championnat, où tous les matchs sont connus d'avance, chacun n'en a qu'un à la fois ;
* **les commandes** envoyées au serveur au début de chaque match, une par ligne. Une ligne qui commence par `#` est une note. Ces mots sont remplacés :

| Mot | Remplacé par |
| --- | --- |
| `{tournament}` | le nom du tournoi |
| `{match}` | les adversaires, par exemple `Alice vs Bob` |
| `{players}` | le nombre de joueurs du match (les membres des deux équipes dans un tournoi par équipes) |
| `{teams}` | le nombre de camps |
| `{team1}`, `{team2}` | le nom de chaque camp |
| `{server}` | le nom du serveur dans LANCommander |

Exemple, pour un jeu dont la console comprend `hostname` et `maxplayers` :

```
hostname "{tournament} : {match}"
maxplayers {players}
```

Les commandes arrivent sur l'entrée de la console du serveur, ou par sa console RCON s'il en a une dans LANCommander. Les noms sont nettoyés avant l'envoi : il n'en reste que les lettres, les chiffres, les espaces et quelques signes, pour qu'un pseudo ne puisse pas glisser une commande.

### Dans la Régie

Le bloc **Serveurs de match** apparaît dès qu'un jeu relié a un serveur. Il montre chaque serveur (libre, occupé par quel match, en démarrage, arrêté ou en erreur) et, en dessous, les matchs prêts qui n'ont pas de serveur, avec un bouton **Lancer un serveur**. Sur un serveur occupé, deux boutons : renvoyer les réglages du match, et arrêter le serveur pour le libérer.

À savoir :

* un serveur lancé à la main dans LANCommander est marqué comme tel et Alanbix n'y touche pas ;
* un match rejoué avec d'autres joueurs, un tournoi terminé ou supprimé : le serveur est arrêté et libéré ;
* un tournoi masqué ne reçoit pas de serveur de lui-même, et ses serveurs ne sont montrés qu'aux organisateurs ;
* si un serveur s'arrête sous son match (plantage, redémarrage de LANCommander), le bloc l'indique ; arrêtez-le dans le bloc pour libérer le match, il pourra en recevoir un autre ;
* un serveur que LANCommander n'a pas réussi à arrêter reste attribué à son match, marqué « arrêté ou en erreur » : Alanbix retente l'arrêt de lui-même et ne le donne pas à un autre match entre-temps ;
* quand LANCommander ne répond plus, le bloc reste affiché avec le message et les serveurs déjà attribués ;
* une mêlée générale est finie quand tous ses scores sont saisis (un 0 compte), ou quand vous passez au tour suivant ;
* « réglages du match non reçus » : le serveur tourne et peut être rejoint, mais sa console n'a pas pris les commandes, ou LANCommander n'a pas répondu à leur envoi. Le bouton de renvoi les envoie de nouveau ;
* l'adresse montrée aux joueurs est celle saisie dans la fiche du serveur (Host et Port). Sans Host, c'est l'adresse du serveur LANCommander.

### Une adresse donnée à la main

Tous les serveurs ne passent pas par LANCommander : une machine de la salle qui héberge la partie, un serveur lancé ailleurs. Dans le bloc **Serveurs de match**, chaque match prêt a un bouton **Donner une adresse** (une icône de lien à côté de « Lancer un serveur »). Écrivez l'adresse et le port, par exemple `192.168.1.50:27015`, puis validez.

* Les joueurs du match reçoivent l'adresse, la notification et le bouton **Rejoindre le match**, comme pour un serveur de LANCommander.
* Alanbix ne démarre rien, n'envoie aucune commande et n'arrête rien : il retient l'adresse jusqu'à la saisie du score. La croix la retire avant.
* Les matchs prêts d'un jeu relié qui n'a aucun serveur dans LANCommander sont rangés sous une ligne repliée, « Matchs prêts des jeux sans serveur LANCommander » : le bloc apparaît donc aussi pour eux.
* L'adresse est un nom ou une adresse IPv4 suivie de son port. Elle est écrite dans le lien remis au lanceur : Alanbix refuse tout autre caractère.
* La dernière adresse saisie pour un jeu est proposée pour le match suivant, tant que la page reste ouverte.

### Côté joueur

![Bouton Rejoindre le match sur l'accueil](../../../screenshots/fr/lancommander_join.png)

Sous son match prêt, le joueur voit « Votre match se joue sur… », l'adresse du serveur, et le bouton **Rejoindre le match**. Le bouton lance le jeu par le lanceur LANCommander de son PC, directement sur le serveur. Sur un téléphone, seule l'adresse est affichée. Le joueur reçoit aussi une notification « Serveur prêt ».

La page d'un tournoi montre de son côté, au-dessus de l'arbre, les serveurs de ses matchs en cours : tout le monde voit quel match se joue où, et les joueurs d'un match y retrouvent le bouton **Rejoindre le match**.

Sur le **Projecteur**, la vue « Matchs à jouer » montre les matchs appelés, avec le nom et l'adresse du serveur de ceux qui en ont un.

![Projecteur : matchs à jouer](../../../screenshots/fr/spectator_matches.png)

L'assistant IA est au courant lui aussi : sur une LAN reliée à LANCommander, il sait que les jeux passent par la page Mes jeux, combien le joueur en a installé, et sur quel serveur se joue son match. Un joueur peut donc lui demander « où se joue mon match ? ».

### Score lu sur le serveur

Pour certains jeux, Alanbix peut lire le résultat d'un match sur son serveur et le **proposer** : le score s'affiche sous le match, avec sa source, et il entre dans l'arbre quand **un joueur de chaque camp** l'a validé (**Valider ce score**), ou dès qu'un organisateur l'a fait depuis la Régie. Un camp seul ne peut donc pas garder le résultat d'un match que l'autre veut rejouer. Rien n'entre dans l'arbre sans cette validation : une partie d'échauffement, une carte relancée ou un joueur sous un autre nom donneraient sinon un faux résultat.

* Le réglage se fait jeu par jeu, dans **Lire le score sur le serveur** (réglages LANCommander, partie serveurs de jeu) : **Xonotic**, **Quake III** pour les jeux bâtis sur son moteur (OpenArena, Urban Terror, Quake 3…), ou **Half-Life / Source** pour ceux des moteurs de Valve (Counter-Strike 1.6 et Source, Day of Defeat, HL2 Deathmatch, Team Fortress…).
* Alanbix lit ce que le serveur a écrit depuis qu'il a été donné au match (LANCommander garde ses 1 000 dernières lignes) et propose le dernier tableau final complet. Pour Xonotic, il envoie lui-même au serveur les réglages qui font écrire ce tableau (`sv_eventlog 1`, `sv_eventlog_console 1`, `sv_logscores_console 1`), avant les commandes du jeu.
* **Le nom dans le jeu vient d'un script de LANCommander.** Alanbix donne à chaque joueur, dans LANCommander, un pseudo égal à son nom Alanbix ; c'est le script **Name Change** du jeu (fiche du jeu dans LANCommander, onglet Scripts) qui le recopie dans la configuration du jeu, et le lanceur l'exécute au lancement dès que le pseudo a changé. Sans ce script, le joueur garde le nom de sa propre configuration et aucun score n'est proposé (« absent du tableau »). Pour Xonotic, ce script suffit :

  ```powershell
  $cfg = Join-Path (Join-Path $InstallDirectory 'data') 'autoexec.cfg'
  New-Item -ItemType Directory -Force -Path (Split-Path $cfg) | Out-Null
  $keep = @()
  if (Test-Path $cfg) { $keep = @(Get-Content $cfg | Where-Object { $_ -notmatch '^\s*seta?\s+_cl_name\s' }) }
  $name = ($NewPlayerAlias -replace '[";]', '')
  Set-Content -Path $cfg -Value ($keep + ('seta _cl_name "' + $name + '"'))
  ```
* Les joueurs sont reconnus **par leur nom** : le nom dans le jeu doit être le nom Alanbix (les codes de couleur et la casse ne comptent pas). Un joueur du match absent du tableau, une égalité là où elle est interdite, ou un match où personne n'a marqué ne donnent pas de score : la proposition le dit, et le score se saisit à la main.
* **En équipe**, chaque camp du match doit avoir joué dans une seule équipe du jeu, et deux camps dans des équipes différentes. Sinon, pas de score : la proposition montre l'équipe où chaque joueur a joué, et il faut rejouer avec les bonnes équipes (ou saisir le score à la main). Quand le jeu donne un score d'équipe (Xonotic, et les jeux Quake III en mode équipe), c'est lui qui compte (des drapeaux capturés, par exemple) ; sinon, les points des membres s'additionnent.
* Les jeux **Half-Life / Source** n'écrivent pas de tableau final : Alanbix compte les éliminations de chaque joueur (moins les suicides et les tirs sur un coéquipier) et retient le dernier score d'équipe (« Team "CT" scored "3" »), c'est-à-dire les manches gagnées à Counter-Strike. Il envoie au serveur `log on`, `sv_logecho 1` et `mp_logecho 1` pour que ce journal arrive à LANCommander. Le match se termine à l'entracte de fin de partie (`Intermission_…`), ou à la fermeture du journal pour la carte suivante.
* **Relancer un match** qui a mal démarré ne pose pas de problème : un serveur n'écrit son tableau final qu'à la fin réelle d'un match (limite de temps ou de points atteinte). Une relance, un changement de carte ou l'échauffement n'écrivent rien, et le tableau du match rejoué remplace la proposition précédente, avec les validations déjà données (vérifié dans le code de Xonotic 0.8.6 et sur le banc).
* En mode victoire / défaite, le meilleur total gagne. Si le tournoi compte « le plus bas gagne », la proposition donne les places (1 = premier). Un score négatif (suicide) compte 0.
* En mêlée générale, le score entre dès la première validation, mais un joueur ne fixe que sa propre ligne ; un organisateur valide tout depuis la Régie.
* Essayé avec LANCommander 2.2.1 : un vrai joueur dans une machine virtuelle Ubuntu (Alanbix Pilote, « Rejoindre », script Name Change exécuté par le lanceur Linux, partie contre un bot, score proposé puis validé), et avec des bots : Xonotic 0.8.6 de bout en bout (serveur lancé par Alanbix, tableau lu, score validé, serveur arrêté), OpenArena 0.8.8 et Urban Terror 4.3.4 pour le format Quake III (les deux écrivent le même tableau). Les autres jeux de cette famille, comme Call of Duty, écrivent des variantes qui n'ont pas été essayées. Counter-Strike: Source avec des bots (2 contre 2, 3 manches) pour Half-Life / Source ; Counter-Strike 1.6 et HL2 Deathmatch n'ont pas été essayés, faute de bots dans leurs serveurs dédiés, mais ils écrivent le même journal standard de Valve.

---

## 🚀 Alanbix Pilote

Le fichier téléchargé contient déjà l'adresse d'Alanbix, la langue du joueur et un code valable dix minutes, une seule fois. Le joueur n'a rien à saisir. Alanbix propose celui du système du joueur :

* **Windows** : `Alanbix-Pilote.cmd`, un script PowerShell. Le joueur le lance par un double-clic ; il n'a rien à taper.
* **Linux** : `Alanbix-Pilote.sh`, un script Python. Le joueur ouvre un terminal dans le dossier du fichier et tape `bash Alanbix-Pilote.sh` (voir « Sous Linux »).

Les deux se lisent dans n'importe quel éditeur de texte et font la même chose, avec la même fenêtre.

Ce qu'il fait, dans l'ordre :

1. **Connexion à Alanbix** : il obtient la session du joueur et la liste de ses jeux, avec le code du fichier, ou sans lui sur un PC déjà préparé (voir plus bas).
2. **Réseau de la LAN** : il liste ce qu'il propose de changer et attend l'accord du joueur (voir plus bas).
3. **Lanceur de jeux** : il le télécharge depuis le serveur LANCommander, l'installe dans le profil du joueur, demande où ranger les jeux et pose un raccourci sur le Bureau.
4. **Jeux de vos tournois** : il connecte le lanceur au compte du joueur, sans mot de passe, et lui fait installer chaque jeu. La fenêtre affiche l'avancement de chaque jeu en pourcentage, et « Mes jeux » le suit de dix en dix.

**Sans code à saisir.** Un PC qu'Alanbix Pilote a déjà préparé garde de quoi revenir seul : relancer le fichier, même des jours plus tard, repart sans rien demander. Ce jeton est rangé à côté du lanceur, qui garde déjà la session du joueur ; le nettoyage qui retire le lanceur le retire aussi, et il cesse de valoir après trente jours sans usage.

Quand le code du fichier ne vaut plus et que le PC n'a jamais été préparé (fichier lancé plus de dix minutes après son téléchargement, par exemple), Alanbix Pilote ouvre la page « Mes jeux » dans le navigateur : le joueur y tape le mot de quatre caractères affiché dans la fenêtre de Pilote, puis clique **Autoriser ce PC**, et la fenêtre repart. La page ne montre jamais ce mot : un lien d'autorisation envoyé par quelqu'un d'autre ne peut donc pas relier son PC au compte du joueur. Après cinq mots faux, la demande est refusée. Si la page demande de se connecter, le joueur se connecte puis clique **Rouvrir la page** dans la fenêtre. Sans fenêtre (terminal sous Linux), l'adresse à ouvrir et le mot s'affichent dans le terminal.

Le mot sert de garde : un joueur qui reçoit un lien vers cette page sans avoir lancé Alanbix Pilote ne voit ce mot nulle part chez lui, et doit refuser. La demande vaut dix minutes et ne sert qu'une fois.

Le joueur peut relancer Alanbix Pilote quand il veut, par exemple après s'être inscrit à un autre tournoi : les jeux déjà installés ne sont pas retéléchargés.

### Les liens alanbix-pilote://

À la fin de l'étape « Lanceur de jeux », Alanbix Pilote garde une copie de lui-même à côté du lanceur et déclare les liens `alanbix-pilote://` pour le compte du joueur, sans droits d'administrateur :

* **Windows** : sous `HKCU\Software\Classes\alanbix-pilote`. La copie et un petit script de démarrage sont dans `%LOCALAPPDATA%\LANCommander\AlanbixPilote`.
* **Linux** : une entrée de bureau `alanbix-pilote-link.desktop` pour `x-scheme-handler/alanbix-pilote`. La copie est dans `~/.local/share/LANCommander/AlanbixPilote`.

Il le signale à Alanbix, qui affiche alors les boutons directs de la page « Mes jeux ». La copie ne contient aucun code de connexion : elle revient avec le jeton rangé à côté du lanceur (voir « Sans code à saisir »).

Deux liens seulement sont acceptés, tout autre est ignoré :

* `alanbix-pilote://install/<identifiant du jeu dans LANCommander>` : installe ce jeu ;
* `alanbix-pilote://free-space` : ouvre « Libérer de la place ».

Un lien n'agit jamais seul : Alanbix Pilote ouvre sa fenêtre et demande au joueur de confirmer (**Installer** ou **Annuler**). Un jeu que la LAN ne connaît pas est refusé. Une exécution lancée par un lien ne touche pas au réseau et laisse sur la page « Mes jeux » l'avancement de la dernière préparation complète.

Alanbix Pilote ne s'ouvre qu'une fois par PC : si sa fenêtre est déjà ouverte, un clic sur un lien lui passe la demande et la ramène au premier plan. Le navigateur demande d'abord son accord : « Ce site tente d'ouvrir Alanbix Pilote » (Edge), « Autoriser ce site à ouvrir le lien alanbix-pilote avec Alanbix Pilote ? » (Firefox).

Le navigateur demande d'abord son accord, comme pour les liens du lanceur. Le nettoyage d'après la LAN retire les liens et la copie.

### Libérer de la place

Le lien **Libérer de la place**, sous la liste des étapes de la fenêtre, apparaît dès que des jeux du lanceur sont installés. Il ouvre la même liste que le lien `alanbix-pilote://free-space` : les jeux de la LAN installés sur ce PC avec leur place sur le disque, ceux dont les tournois sont terminés en premier, puis les autres, puis ceux des tournois à venir du joueur. La place libre du disque des jeux est rappelée. Quand le PC garde des copies pour la LAN, la liste commence par **Copies partagées avec la LAN**, cochée : elles partent avant tout jeu.

Le joueur coche les jeux à retirer, puis **Désinstaller** : Alanbix Pilote ferme le lanceur s'il est ouvert, lui fait désinstaller chaque jeu, supprime ce qui reste du dossier, et Alanbix les affiche « Désinstallé ».

### Un jeu retiré n'est pas réinstallé en douce

Alanbix Pilote retient les jeux qui ont disparu du PC (désinstallés par « Libérer de la place », par le lanceur ou à la main). Quand il est relancé, il ne réinstalle pas un jeu des tournois du joueur qui en fait partie : la fenêtre le signale par une ligne, avec un bouton **Les réinstaller**. Un lien `alanbix-pilote://install/…` vers ce jeu le réinstalle aussi, et le jeu redevient un jeu comme les autres.

### Partager les jeux entre les PC de la LAN

Un serveur de LAN n'a pas toujours la carte réseau ou les disques pour servir trente PC à la fois. Alanbix Pilote peut prendre un jeu sur le PC d'un autre joueur plutôt que sur le serveur, et garder une copie pour les suivants. C'est facultatif, et rien ne change pour un joueur qui ne partage pas.

**Prendre un jeu à la LAN.** Pendant qu'Alanbix Pilote installe les jeux, le lanceur passe par un petit relais sur le PC (`127.0.0.1`, ports 47100 à 47119), puis retrouve l'adresse du serveur une fois les jeux faits. Pour chaque jeu, le relais demande à Alanbix d'où le prendre : un PC qui partage ce jeu, sinon le serveur. Tout le reste va au serveur, comme avant. Les jeux installés plus tard depuis le lanceur viennent du serveur, sauf si l'organisateur a mis un frontal (voir plus bas).

**Reprendre ses propres zips.** Un joueur qui a déjà les zips des jeux sur son PC (pris avant la LAN, par un torrent ou une clé USB) indique leur dossier avec le bouton **Choisir le dossier** de la fenêtre : Alanbix Pilote installe ces jeux depuis les fichiers, sans les retélécharger. Un zip n'est repris que s'il est exactement l'archive du serveur : même taille, puis même empreinte SHA-256, qu'Alanbix calcule à la première demande (pour un gros jeu, l'attente dure le temps que le serveur relise l'archive, dix minutes au plus). Les noms des fichiers ne comptent pas ; les sous-dossiers sont lus sur deux niveaux ; un zip encore en cours de téléchargement par aria2 est ignoré. Dans tous les autres cas, le jeu vient de la LAN comme d'habitude. Le dossier est retenu pour les lancements suivants ; en mode terminal sous Linux, il est demandé avec le dossier des jeux, ou donné par `--zips-dir`.

**Une copie vérifiée.** Alanbix calcule une fois l'empreinte SHA-256 de l'archive du jeu sur le serveur. Le relais calcule celle de ce qu'il reçoit au fil du téléchargement et ne donne au lanceur le dernier mégaoctet qu'une fois l'empreinte identique. Une copie abîmée ou modifiée fait donc échouer l'installation : le lanceur réessaie, et Alanbix désigne une autre source, le serveur au besoin. Le PC fautif n'est plus proposé pour ce jeu. Une copie coupée en route (la fenêtre de l'autre PC fermée, ou ce PC parti du réseau) ne compte pas comme abîmée : ce PC cesse seulement d'être proposé jusqu'à son prochain signe de vie.

**Partager ses jeux.** La case **Partager mes jeux avec les autres PC de la LAN**, dans la fenêtre d'Alanbix Pilote, est cochée de base : en LAN, partager est l'usage (comme les jeux qu'on s'échange déjà en P2P). Cochée, Alanbix Pilote garde une copie de chaque jeu qu'il installe, dans le dossier `.alanbix-partage` du disque des jeux, et la sert aux autres PC tant que sa fenêtre est ouverte (port 47200). Un PC n'envoie pas plus de deux jeux à la fois. Chaque envoi demande un ticket qu'Alanbix donne au PC qui reçoit, valable une fois et dix minutes. Décocher la case retire les copies, et ce choix reste sur le PC pour les lancements suivants.

![Fenêtre Alanbix Pilote : case de partage cochée et rappel de garder la fenêtre ouverte](../../../screenshots/fr/pilote_share.png)

* **Windows** : Alanbix Pilote n'écoute sur le port 47200 qu'une fois la règle « Alanbix Pilote - partage » posée par l'étape réseau, qui l'ouvre au seul réseau de la LAN ; avant, la fenêtre demande d'accepter les réglages réseau, et Windows ne pose pas sa question sur PowerShell. Une réponse « Annuler » donnée un jour à cette question laisse des règles de blocage sur Windows PowerShell qui l'emportent sur celle du partage : la fenêtre le dit, et l'étape réseau les désactive (le nettoyage les réactive).
* **Linux** : l'étape réseau ouvre déjà le pare-feu au réseau de la LAN ; sans pare-feu actif, la case est proposée directement. En mode terminal, Alanbix Pilote ne partage pas.

**La place.** Les copies passent en premier : quand la place manque pour un jeu, Alanbix Pilote retire d'abord des copies (les plus anciennes), et la page « Mes jeux » affiche « Retiré (place) ». Une nouvelle copie n'est gardée que s'il reste ensuite au moins 10 % du disque libre (1 Go au minimum).

**Les PC en Wi-Fi.** Un PC relié à la LAN par le Wi-Fi prend les jeux des autres PC mais ne partage pas les siens : le serveur, sur un câble, envoie un jeu bien plus vite (5 à 10 Mo/s mesurés en Wi-Fi 2,4 GHz). La fenêtre Alanbix Pilote le dit sous la case, et le partage démarre seul dès qu'un câble réseau est branché.

**Garder la fenêtre ouverte.** Un PC ne partage que tant que sa fenêtre Alanbix Pilote est ouverte. Une fois les jeux prêts, au moment où l'on ferme d'habitude la fenêtre, une ligne sous la case le rappelle : on peut la réduire, et la laisser ouverte permet aux autres joueurs d'installer leurs jeux plus vite (rien n'est dit quand le PC ne partage pas : case décochée, partage désactivé par l'organisateur, Wi-Fi). **Ouvrir le lanceur** réduit alors la fenêtre au lieu de la fermer. La fermer pendant que le PC garde des copies demande d'abord, dans la fenêtre, de choisir entre **Réduire** (le choix par défaut) et **Fermer**. Une seconde demande de fermeture passe sans question : une fermeture de session n'est jamais retenue, et le nettoyage, qui retire les copies, non plus.

![Fermeture pendant le partage : choisir entre Réduire et Fermer](../../../screenshots/fr/pilote_close.png)

**Pendant un match du joueur.** Dès qu'un serveur est donné à un match du joueur (par Alanbix ou à la main dans la Régie), Alanbix ne propose plus son PC aux autres et refuse les tickets donnés juste avant. Sa fenêtre Alanbix Pilote l'apprend en deux minutes au plus : elle coupe l'envoi en cours, que l'autre PC reprend ailleurs (une copie coupée ne compte pas comme abîmée), et affiche « Partage en pause pendant votre match ». Le partage reprend une fois le score saisi ; pendant la pause, la fenêtre demande à Alanbix toutes les trente secondes. Un match sans serveur ne met rien en pause : Alanbix ne sait pas quand il se joue (en championnat, tous les matchs sont prêts dès le départ). C'est une précaution : l'effet d'un envoi sur la partie en cours (réseau, disque) n'a pas été mesuré.

![Partage en pause pendant le match du joueur](../../../screenshots/fr/pilote_paused.png)

### Le niveau de partage choisi par l'organisateur

Dans **Administration → Réglages → Services**, sous le bloc **Serveur de jeux LANCommander**, partie **Partage des jeux entre PC**, l'organisateur choisit jusqu'où va le partage :

* **Désactivé** : tous les jeux viennent du serveur, Alanbix Pilote ne propose pas le partage ;
* **Vérifié** (par défaut, conseillé) : les jeux installés par Alanbix Pilote peuvent venir d'un PC qui les partage, avec l'empreinte vérifiée (voir plus haut) ;
* **Complet** : en plus, les jeux installés depuis le client LANCommander, par un frontal (voir ci-dessous). Sur ce chemin, l'empreinte n'est pas vérifiée : seul le lanceur contrôle les fichiers du zip, et une copie modifiée exprès par un joueur malveillant passerait. À réserver à une LAN entre personnes de confiance, pas à une LAN publique.

![Administration : niveau de partage des jeux entre PC](../../../screenshots/fr/lancommander_share_level.png)

**Changer de niveau pendant la LAN.** Le fichier Alanbix Pilote ne garde aucun réglage de partage : à chaque lancement, il demande à Alanbix. Passer à **Désactivé** vaut tout de suite côté Alanbix : plus aucun PC n'est proposé, et la page « Mes jeux » ne les compte plus. Les fenêtres Alanbix Pilote déjà ouvertes l'apprennent en deux minutes au plus : elles cessent de servir, masquent la case et suppriment les copies gardées pour les autres. Revenir à **Vérifié** les fait repartager de la même façon. Les lanceurs réglés sur le frontal (niveau Complet) continuent de passer par Caddy, qui laisse alors tout aller au serveur.

### Les jeux installés depuis le client LANCommander (niveau Complet)

Beaucoup de joueurs installent aussi des jeux eux-mêmes, avec le bouton Installer du client LANCommander. Ces téléchargements ne passent pas par le relais d'Alanbix Pilote : ils vont au serveur. Pour qu'ils puissent eux aussi venir d'un PC de la LAN, l'organisateur place un **frontal** devant LANCommander et choisit le niveau **Complet**.

Ce niveau est provisoire : LANCommander prévoit de partager lui-même les jeux entre ses clients (version 2.3, son ticket n° 150). Ce jour-là, le frontal sera retiré d'Alanbix et d'Alanbix Pilote.

**Comment ça marche.** Le frontal est un [Caddy](https://caddyserver.com/) qui transmet tout à LANCommander, WebSocket compris. Avant chaque téléchargement de jeu (`GET /api/Games/<id>/Download`), il demande à Alanbix où le prendre :

* un PC de la LAN qui partage une copie de l'archive actuelle, avec la bonne empreinte quand il l'a annoncée : Alanbix répond par une redirection vers ce PC, avec un ticket à usage unique dans l'adresse (le lanceur n'envoie pas sa session à une autre adresse). Alanbix vérifie d'abord que ce PC répond (une seconde au plus) : un PC muet ferait abandonner le lanceur tout de suite ;
* sinon le serveur, comme sans frontal : aucun PC ne partage le jeu, Alanbix n'a pas encore l'empreinte de l'archive, l'appel ne vient pas d'un lanceur connecté à LANCommander, ou ce PC a essayé un PC de la LAN pour ce jeu dans les dix dernières minutes sans que l'envoi aille au bout. Quand un envoi est coupé, le lanceur réessaie par l'adresse du frontal ; ce second essai part donc au serveur.

Un PC n'envoie toujours pas plus de deux jeux à la fois, en comptant ceux des relais et ceux du frontal.

**Le mettre en place.** Le plus simple est de laisser aux joueurs l'adresse qu'ils connaissent : Caddy prend le port 1337 et LANCommander passe sur un autre port.

1. Déplacez LANCommander sur un autre port, par exemple 1339 (en Docker, changez seulement le port publié : `1339:1337`).
2. Dans **Administration → Réglages → Services**, bloc **Serveur de jeux LANCommander**, mettez la nouvelle adresse de LANCommander (`http://192.168.1.10:1339`) et enregistrez. Alanbix et Alanbix Pilote parlent à LANCommander directement, jamais par le frontal : Alanbix refuse que les deux adresses soient les mêmes.
3. Bloc **Partage des jeux entre PC** : choisissez **Complet**, indiquez l'adresse du frontal telle que les PC la joignent (`http://192.168.1.10:1337`) et enregistrez. Ouvrez **Mettre en place le frontal** et copiez les lignes pour Caddy : il y écoute sur le port de cette adresse.
4. Lancez Caddy avec ces lignes, sur le port 1337 ouvert au réseau de la LAN.
5. Dans LANCommander, **Paramètres → Beacon**, mettez l'adresse du frontal (`http://192.168.1.10:1337`). Laissée vide, la balise de découverte (UDP 35891) annonce l'adresse et le port de LANCommander lui-même : les lanceurs qui trouvent le serveur ainsi passeraient à côté du frontal.

Les lanceurs déjà réglés sur le port 1337 passent alors par le frontal sans rien changer ; Alanbix Pilote leur donne aussi cette adresse. Une fois le tout démarré, cliquez sur **Vérifier le lien** : Alanbix vérifie que le frontal répond, le consulte bien avant les téléchargements et joint LANCommander derrière.

**Raccourci avec `docker-compose.prod.yml` (`--profile frontal`).** Le fichier `docker-compose.prod.yml` intègre directement le `Caddyfile` câblé sur les noms de services internes (`http://alanbix:41481` et `http://lancommander:1337`, aucun fichier annexe à télécharger ; compatible Docker Compose v2+ et Dockge). Décommentez `LANCOMMANDER_PORT=1339` dans `.env`, puis lancez `docker compose -f docker-compose.prod.yml --profile frontal up -d` (ou dans Dockge / Portainer : ajoutez `COMPOSE_PROFILES=frontal` et `LANCOMMANDER_PORT=1339` dans `.env`) : Caddy prend le port `1337` et LANCommander passe sur `1339` avec ses deux volumes montés (si `docker compose up` indique que le port `1337` est déjà pris, c'est que `LANCOMMANDER_PORT=1339` manque dans `.env`). Côté Alanbix, saisissez toujours les **adresses IP LAN de l'hôte** (`http://192.168.1.50:1339` pour LANCommander et `http://192.168.1.50:1337` pour le frontal — jamais `http://lancommander:1337`, car ces adresses sont envoyées aux PC des joueurs). À noter : dans un réseau bridge Docker, la diffusion UDP de la balise Beacon (`35891`) ne passe pas sur le LAN ; cela ne bloque pas Alanbix Pilote, qui configure directement l'adresse du frontal sur les lanceurs.

**Retour arrière.** Arrêtez Caddy, remettez LANCommander sur le port 1337 (et l'adresse LANCommander d'Alanbix), videz l'adresse de la balise, puis choisissez **Vérifié**. Les lanceurs retrouvent LANCommander à l'adresse qu'ils avaient.

**Limites.**

* Pas d'empreinte sur ce chemin, seulement le contrôle du zip par le lanceur (voir le niveau Complet plus haut). Seuls les PC dont la copie annoncée a la bonne empreinte sont proposés, mais rien ne prouve ce qu'ils envoient.
* Le frontal devient un point de passage obligé : s'il s'arrête, les lanceurs qui l'utilisent ne joignent plus le serveur. Relancez Caddy, ou faites le retour arrière.
* Essayé avec le lanceur LANCommander 2.2.1 sous Windows, en ligne de commande et par son bouton Installer. D'autres versions du lanceur, ou le lanceur sous Linux, peuvent se comporter autrement face à la redirection : en cas de doute, restez au niveau Vérifié.

### Les avertissements de Windows

* **Contrôle intelligent des applications** (Smart App Control, Windows 11) : si cette protection est activée, elle bloque le lanceur de jeux et beaucoup de jeux, qui ne sont pas signés, et empêche Alanbix Pilote d'ouvrir sa fenêtre. « Mes jeux » explique comment la vérifier. Alanbix Pilote le dit dans sa console, ouvre la page de Windows si le joueur appuie sur Entrée, et continue une fois la protection désactivée. Il ne change jamais ce réglage : le joueur décide, et la réactive après la LAN.
* Au téléchargement, le navigateur peut dire que le fichier « risque d'endommager votre appareil » : choisissez **Conserver**. Il lui faut ensuite quelques secondes avant de proposer de l'ouvrir.
* Firefox télécharge le fichier sans rien dire, puis demande « Ouvrir un fichier exécutable ? » quand on l'ouvre depuis sa liste de téléchargements : répondez **OK**.
* Au lancement du fichier, Windows affiche « L'éditeur n'a pas pu être vérifié » (cliquez **Exécuter**) ou « Windows a protégé votre ordinateur » (choisissez **Informations complémentaires**, puis **Exécuter quand même**).
* Pour l'étape réseau, Windows demande les droits d'administrateur. La fenêtre nomme **Windows PowerShell**, éditeur vérifié Microsoft : c'est le programme qui exécute le script.

### L'étape réseau

Elle reprend des réglages éprouvés en LAN, et ne s'applique qu'après un clic sur **Appliquer** :

* les autres cartes réseau sont coupées (Wi-Fi, cartes virtuelles, VPN), sauf Bluetooth et manettes : sinon les jeux cherchent les parties sur la mauvaise carte ;
* la carte de la LAN passe en adresse automatique ;
* NetBIOS est coupé sur cette carte ;
* le réseau passe en « Privé » ;
* le pare-feu laisse entrer le lanceur et les jeux installés, y compris ceux que le joueur installera plus tard depuis le lanceur ;
* sous Windows, le port 47200 du partage des jeux est ouvert au seul réseau de la LAN (règle « Alanbix Pilote - partage »).

Chaque carte à couper a sa case, cochée d'avance : le joueur décoche celles qu'il veut garder allumées, par exemple un VPN dont il a besoin. Le reste de la liste s'applique en bloc.

**Passer** saute l'étape : le lanceur et les jeux s'installent quand même.

Une fois l'étape faite, le lien **Détail des changements** montre, ligne par ligne, ce qui a été changé sur le PC.

L'état d'avant est sauvegardé : le nettoyage d'après la LAN le remet (voir plus bas).

**Les jeux installés plus tard.** Le pare-feu de Windows autorise des programmes, pas des dossiers. Pour qu'un jeu installé après coup depuis le lanceur ne fasse pas apparaître la question du pare-feu à son premier lancement, Alanbix Pilote pose une tâche planifiée, « Alanbix Pilote - pare-feu des jeux ». Chaque minute, elle donne sa règle, pour les réseaux privés seulement, à chaque nouveau programme trouvé dans un dossier de jeu qui porte la marque du lanceur. Son script se lit dans `%ProgramData%\AlanbixPilote`, un dossier que seuls les administrateurs peuvent modifier. Le nettoyage d'après la LAN retire la tâche, son script et les règles.

À savoir : un jeu lancé dans la minute qui suit son installation peut encore faire apparaître la question. Et tout programme déposé dans un dossier de jeu du lanceur reçoit sa règle sans que Windows le demande : c'est le but, le temps de la LAN.

C'est la seule étape qui demande les droits d'administrateur. Le lanceur et les jeux sont installés avec le compte du joueur.

### Sous Linux

Il faut `python3`, présent sur presque toutes les distributions. Alanbix Pilote affiche sa fenêtre quand GTK 3 pour Python est installé, ce qui est le cas de la plupart des bureaux ; sinon tout se passe dans le terminal, avec les mêmes questions.

Ce qui diffère de Windows :

* **Réseau** : l'étape ne fonctionne qu'avec NetworkManager. Elle coupe les autres connexions (Wi-Fi, VPN), une case par connexion, remplace une adresse fixe par une adresse automatique, et ouvre le pare-feu actif, `ufw` ou `firewalld` (zone « trusted »), aux PC du réseau de la LAN. Seul ce dernier point demande le mot de passe d'administration, une fois votre accord donné. Une ouverture que vous aviez déjà réglée vous-même dans le pare-feu n'est pas retirée par le nettoyage. Un pare-feu Linux ne connaît pas les programmes : ouvert au réseau de la LAN, il laisse passer aussi les jeux installés plus tard. Quand il n'y a rien à changer, l'étape le dit et ne demande rien.
* **Lanceur** : il est installé dans `~/.local/share/LANCommander/LANCommander.Launcher`, avec une entrée **LANCommander** dans le menu des applications. Pas de raccourci sur le Bureau.
* **Liens** : les liens `lancommander://` sont déclarés au bureau. Alanbix Pilote protège ce fichier en écriture, parce que le lanceur le réécrit à chaque ouverture d'une façon qui lui fait perdre sa connexion quand il est lancé depuis un navigateur ; le lanceur note alors une erreur sans conséquence dans son journal.
* **Dossier des jeux** : `~/Jeux LAN` par défaut.

Le nettoyage d'après la LAN défait tout cela de la même façon.

À savoir : LANCommander indique lui-même que son lanceur est surtout essayé sous Windows, et la plupart des jeux d'une bibliothèque LANCommander sont des programmes Windows. Alanbix Pilote installe le lanceur et les jeux ; faire tourner un jeu Windows sous Linux reste l'affaire du lanceur et de la distribution.

### Après la LAN : nettoyer le PC

Une fois son travail fini, la fenêtre propose **Après la LAN : nettoyer ce PC**. Le lien ouvre trois cases :

* **Remettre le réseau comme avant** (cochée) : cartes rallumées, adresse et DNS d'origine, NetBIOS, type de réseau, règles de pare-feu et tâche de surveillance des jeux retirées. Windows redemande les droits d'administrateur.
* **Retirer le lanceur LANCommander et son raccourci** (cochée) : son dossier, avec sa session et ses réglages, le raccourci du Bureau, celui que le lanceur ajoute au menu Démarrer, les liens `lancommander://`, ainsi que les liens `alanbix-pilote://` et la copie d'Alanbix Pilote. Alanbix retire alors les boutons directs de la page « Mes jeux ».
* **Supprimer les jeux installés par le lanceur** (décochée) : les dossiers de jeux qui portent la marque du lanceur, nommés dans la case. Les sauvegardes rangées dans le dossier d'un jeu partent avec lui, c'est pourquoi la case n'est pas cochée d'avance.

Les copies gardées pour la LAN partent avec la deuxième ou la troisième case. Seul ce que le lanceur et Alanbix Pilote ont posé sur le PC est retiré. Un dossier de jeux qui contient encore autre chose reste en place.

Le nettoyage fonctionne sans Alanbix, donc aussi une fois rentré chez soi : le joueur relance son fichier Alanbix Pilote. La connexion à Alanbix échoue, ce qui est normal loin de la LAN, et le lien de nettoyage est proposé quand même. Tant que le serveur LANCommander est joignable, les jeux sont désinstallés par le lanceur et Alanbix les affiche « Désinstallé » ; sinon leurs dossiers sont simplement supprimés.

Le nettoyage est signalé à Alanbix : « Mes jeux » affiche les étapes concernées comme « Nettoyé après la LAN ». Sur un PC déjà préparé, relancer le fichier refait d'abord la préparation (quelques secondes quand tout est en place), puis propose le nettoyage. Si Alanbix ne répond plus (de retour chez soi), le nettoyage reste proposé, sans être signalé.

Le compte LANCommander du joueur reste sur le serveur : relancer Alanbix Pilote à la LAN suivante réinstalle tout.

---

## 👤 Les comptes

Alanbix ouvre lui-même le compte LANCommander de chaque joueur, avec un mot de passe qu'il génère. Le joueur ne le tape jamais : Alanbix Pilote reçoit directement une session.

* Le nom affiché dans le lanceur et dans les jeux est le pseudo Alanbix du joueur.
* Si ce pseudo est déjà pris sur LANCommander, Alanbix ouvre le compte sous un autre nom et garde le pseudo comme nom affiché. Le compte existant n'est pas touché.
* Le mot de passe généré est conservé dans la base d'Alanbix, en clair. Il ne sert qu'à renouveler la session auprès de ce serveur LANCommander.

Se connecter à Alanbix ne dépend jamais de LANCommander : si celui-ci est arrêté, Alanbix fonctionne normalement.

---

## 🐳 LANCommander sous Docker : gardez ses clés

LANCommander chiffre le secret du webhook avec des clés rangées **hors** de son dossier de données, dans `/root/.aspnet/DataProtection-Keys`. Si le conteneur est recréé sans elles (mise à jour, changement de ports), son journal affiche « Signing key unavailable » et plus aucune installation ne remonte dans Alanbix. Les sessions d'administration sont perdues aussi.

Montez ce dossier dans un volume, à côté de `/app/Data`. Si les clés sont déjà perdues, ressaisissez le secret de signature dans le webhook de LANCommander.

Le fichier `docker-compose.prod.yml` du dépôt (`--profile lancommander` ou `--profile frontal` en CLI, `COMPOSE_PROFILES=lancommander` ou `frontal` dans `.env` sous Dockge/Portainer) monte déjà ces deux volumes (`./lancommander/data:/app/Data` et `./lancommander/keys:/root/.aspnet/DataProtection-Keys`). Sur ce réseau Compose partagé :

* le webhook dans LANCommander peut viser directement `http://alanbix:41481/lancommander/webhook` ;
* l'adresse de LANCommander saisie dans Alanbix doit en revanche rester l'**IP LAN de la machine hôte** (ex. `http://192.168.1.50:1337`, ou `:1339` avec le frontal), car Alanbix l'envoie aux PC des joueurs ;
* si LANCommander démarre des **serveurs de match** dans son conteneur (voir « Serveurs de jeu pour les matchs »), publiez aussi leurs ports dans la section `ports:` du service `lancommander` (par exemple `"26000:26000/udp"` pour Xonotic), sinon les joueurs ne pourront pas les joindre ;
* la découverte automatique UDP (Beacon, port `35891`) ne traverse pas un réseau bridge Docker : Alanbix Pilote configure directement l'adresse dans le lanceur, ce qui n'empêche pas la mise en place.

---

## 🩺 En cas de problème

| Ce que vous voyez | Ce qu'il faut vérifier |
| --- | --- |
| « LANCommander ne répond pas » à l'enregistrement | Le serveur est allumé, l'adresse est la bonne, et le serveur Alanbix peut la joindre. |
| « LANCommander a refusé la demande » | Les inscriptions sont ouvertes dans LANCommander, sans validation par un administrateur. |
| Les jeux restent « À installer » alors qu'ils sont installés | Le webhook : adresse, secret, les trois événements, et le journal de LANCommander. |
| Le lanceur redemande l'adresse du serveur | Il a été installé autrement que par Alanbix Pilote, dans un autre dossier. Relancez Alanbix Pilote. |
| Le bloc « Serveurs de match » n'apparaît pas dans la Régie | Il apparaît quand un jeu relié a un serveur dans LANCommander, ou un match prêt à jouer. Pour les serveurs : dans LANCommander, le serveur est rattaché au jeu relié ; dans les réglages d'Alanbix, le compte d'Alanbix est bien administrateur de LANCommander. |
| « Rejoindre le match » ouvre le lanceur sans lancer le jeu | Le jeu est installé sur ce PC, et il a dans LANCommander une action de type Join avec `{ServerHost}` et `{ServerPort}`. |
| Sous Linux, un clic sur un lien vers le lanceur ne fait rien | Un navigateur installé en snap ou en flatpak (le Firefox d'Ubuntu) passe par le « portail » du bureau pour ouvrir un autre programme. Installez `xdg-desktop-portal` et son complément pour votre bureau (`xdg-desktop-portal-gtk` par exemple), puis relancez le navigateur. Les bureaux complets l'ont d'origine. |
| Sous Linux, le lanceur s'ouvre mais le jeu ne démarre pas, sans message | Le lanceur LANCommander lit les écrans avec le programme `xrandr` avant de lancer un jeu, et abandonne en silence s'il manque (vu avec LANCommander 2.2.1 sur Fedora 45, où il n'est pas installé d'origine). Alanbix Pilote le signale à la fin de l'installation. Installez-le : `sudo dnf install xrandr` sur Fedora, `sudo apt install x11-xserver-utils` sur Ubuntu et Debian. |
| La fenêtre d'Alanbix Pilote affiche quelque chose d'anormal, ou un bouton ne fait rien | Une erreur dans l'affichage ne ferme plus la fenêtre et n'arrête pas l'installation. Sous Windows, elle est notée dans le fichier `%TEMP%\AlanbixPilote-errors.log` ; sous Linux, elle s'affiche dans le terminal d'où le fichier a été lancé. Joignez ce texte si vous signalez le problème. |
| Alanbix Pilote échoue à l'étape « Lanceur de jeux » sans Internet | Le lanceur n'est pas stocké sur le serveur LANCommander (voir « Ce qu'il faut »). |

---

## ⚠️ Limites connues

* Les serveurs de match ont été essayés avec LANCommander 2.2.1 : démarrage, commandes reçues, arrêt à la saisie du score, mode automatique. D'abord avec de faux serveurs (un programme qui lit sa console), puis avec un vrai jeu, Xonotic 0.8.6 : LANCommander lance son serveur dédié, le serveur prend le nom du match et le nombre de joueurs envoyés par Alanbix, et « Rejoindre le match » ouvre le jeu connecté à ce serveur (essai sous Linux). Par RCON, les commandes arrivent à un serveur qui suit le protocole RCON de Source ; avec le serveur Cuberite, dont le RCON s'en écarte, LANCommander 2.2.1 n'a jamais rendu la main : essayez les commandes de votre jeu avant la LAN. Le bouton « Rejoindre le match » a été essayé avec le vrai lanceur sous Linux (Firefox) et sous Windows 10 (Firefox, Edge et Chrome), lanceur fermé comme ouvert ; le navigateur demande d'abord s'il peut ouvrir le lanceur.
* Sous Linux, l'essai a été fait sur Ubuntu 24.04 (bureau XFCE) et sur Fedora 45 (bureau XFCE, puis GNOME 51 en session Wayland) : depuis un terminal et avec la fenêtre, et depuis Firefox (téléchargement d'Alanbix Pilote, liens vers le lanceur, « Rejoindre le match »). Sur Ubuntu, `firewalld` était installé pour l'essai. Sur Fedora, `firewalld` est le pare-feu d'origine (zone `public`) et SELinux est resté actif. La demande du mot de passe d'administration a été vue sous GNOME, et son refus essayé ; le chemin où le mot de passe est tapé ne l'a été qu'avec un `sudo` qui ne demande rien. Le bureau KDE, les autres navigateurs et le Wi-Fi n'ont pas été essayés.
* Sous Windows, la surveillance du dossier des jeux a été essayée avec des programmes copiés dans le dossier d'un jeu de test, pas avec un second jeu installé depuis le lanceur. Elle ne voit que les dossiers de jeux que le lanceur connaît au moment où Alanbix Pilote tourne : après un changement de dossier dans le lanceur, relancez Alanbix Pilote.
* Le pourcentage d'un jeu est une estimation : le lanceur ne dit rien pendant qu'il installe, Alanbix Pilote compare donc la place prise sur le disque des jeux à la taille annoncée par le serveur. Un autre programme qui écrit sur ce disque au même moment la fausse, et un jeu réinstallé par-dessus ses fichiers reste près de 0 %. Sans taille connue, ou avec des jeux rangés sur un dossier réseau, la fenêtre indique seulement « jeu 2 sur 3 ».
* Alanbix Pilote a installé un jeu de test sans prérequis et, sous Linux, un vrai jeu de 1,2 Go (Xonotic). L'installation de DirectX ou de Visual C++ par LANCommander n'a pas été essayée à travers Alanbix Pilote. Sous Windows, l'étape réseau a été essayée sur un PC à deux cartes réseau : la carte qui mène au serveur est gardée, l'autre coupée, puis rétablie par le nettoyage.
* Le partage des jeux entre PC a été essayé avec LANCommander 2.2.1 et le vrai lanceur : sous Windows sur un seul PC (lanceur Windows, relais de Windows, l'autre PC simulé par le relais de Linux sur le même PC), et entre deux machines virtuelles Linux sur le même réseau, Ubuntu 24.04 sans pare-feu et Fedora 45 avec `firewalld` ouvert au réseau de la LAN, dans les deux sens (Xonotic, 1,2 Go, d'un PC à l'autre en une demi-minute, fichiers installés identiques), et entre une machine virtuelle Windows 10 et celle d'Ubuntu, dans les deux sens, avec la vraie fenêtre d'Alanbix Pilote sous Windows : case de partage, « Libérer de la place » avec une copie gardée, nettoyage. Une copie modifiée d'un octet a été refusée, le PC exclu, et le jeu repris au serveur. Le partage entre deux PC Windows et la case de partage de la fenêtre Linux n'ont pas été essayés.
* Sous Windows, une règle de blocage sur Windows PowerShell posée par une stratégie de groupe (et non par une réponse « Annuler ») n'est pas levée par l'étape réseau : ce PC ne partage pas, les autres prennent les jeux ailleurs.
* Un joueur n'a qu'un Alanbix Pilote connecté à la fois : en lancer un second (sur un autre PC) coupe le partage du premier jusqu'à sa relance.
* LANCommander évolue vite. Après une mise à jour du serveur, refaites un essai complet avec un PC avant la LAN.
