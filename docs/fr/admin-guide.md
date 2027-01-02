# Guide de l'administrateur

[English](../admin-guide.md) · **Français** · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Ce guide s'adresse à l'administrateur NS8 qui gère le module et enrôle les machines. La
personne qui utilise une machine a son propre [guide de l'utilisateur](user-guide.md). Le
fonctionnement interne du module est décrit dans [architecture](architecture.md).

Les exemples utilisent l'instance `kopia1`.

## Installer

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

La commande renvoie le nom de l'instance, par exemple `kopia1`.

Une instance sert une seule entreprise : des ACL séparent les machines à l'intérieur d'un même
dépôt. N'exécutez plusieurs instances sur un nœud que pour héberger plusieurs clients, chacune
avec son propre dépôt, mot de passe, disque et port.

## Pages du module

**Statut** affiche les services, le disque du dépôt avec une barre d'utilisation, le dernier
contrôle d'intégrité et les états des machines. Cliquez sur le nombre d'un état pour ouvrir les
machines dans cet état. Un avertissement apparaît quand le disque est plein à 85 %, et quand le
dernier contrôle d'intégrité a échoué ou ne s'est pas terminé. Les avertissements de disque et
de contrôle non terminé renvoient à la page Politiques. À 85 %, les destinataires admins
reçoivent aussi un mail (voir [Alertes](#alertes)).

**Machines** liste les machines avec leur dernière sauvegarde et leur état. Recherchez par nom
ou par propriétaire, et filtrez par état. De là, vous ajoutez une machine, réinitialisez son
mot de passe, consultez ses détails de connexion ou la supprimez. **Modifier le propriétaire**,
dans le menu de la page de la machine, change l'adresse qui reçoit le premier mail quand la
machine ne sauvegarde plus. Cliquez sur une machine pour ouvrir sa page, où vous choisissez ses
dossiers et ce que chacun d'eux laisse de côté.

**Paramètres** contient l'hôte, Let's Encrypt pour l'interface web d'administration, le port
client, le mot de passe admin, et le choix de copier ou non le dépôt avec la sauvegarde du
cluster.

**Politiques** contient la politique globale de toutes les machines (planification, rétention,
compression, exclusions) et la part des données lues par le contrôle d'intégrité hebdomadaire.
Chaque champ de rétention indique jusqu'où il remonte, et un résumé donne l'âge du plus ancien
instantané conservé. Ces durées supposent un instantané à chaque intervalle.

**Alertes** contient les seuils du propriétaire et des admins, les destinataires, l'expéditeur
et la langue. Un avertissement apparaît quand aucun destinataire admin n'est défini. Le mail de
test se trouve dans sa propre tuile sous le formulaire et utilise l'expéditeur et la langue
enregistrés : enregistrez vos modifications avant de l'envoyer.

Tant que l'hôte n'est pas défini, Politiques et Alertes n'affichent qu'un lien vers les
Paramètres.

Chaque page n'enregistre que ses propres champs. Un enregistrement ou une mise à jour du module
ne redémarre le serveur que si l'hôte, le port, l'image, la taille du cache, un mot de passe,
le certificat ou une unité systemd du serveur a changé, car un redémarrage interrompt les
sauvegardes en cours. Une mise à jour démarre aussi un serveur arrêté. La première mise à jour
depuis la version 1.5.3 ou antérieure le redémarre une fois. Pour garder un serveur arrêté,
voir [Arrêter un serveur volontairement](#arrêter-un-serveur-volontairement).

## Première configuration

Remplissez les **Paramètres**, ou depuis la ligne de commande envoyez au moins `host` et
`admin_password` :

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "client_port": 51515, "admin_password": "Admin-pass-2026", "admin_recipients": ["it@example.org"]}'
```

Les appels suivants n'envoient que les champs à modifier. Let's Encrypt exige pour `host` un
nom de domaine public valide, qui pointe vers le nœud. Ne mettez `lets_encrypt` à `true` que
dans ce cas, sinon la demande de certificat échoue.

Le dépôt est créé à la première configuration. Son mot de passe est généré à l'installation et
conservé dans la sauvegarde du module. Une restauration le ramène donc avec le dépôt. Personne
n'a besoin de le saisir. Le secret à conserver hors du serveur est le mot de passe de la
sauvegarde du cluster : sans lui, aucune sauvegarde de module ne peut être restaurée. La
sauvegarde du module contient à la fois le dépôt et son mot de passe. Toute personne qui
possède le mot de passe de la sauvegarde du cluster peut lire les sauvegardes de toutes les
machines.

Vous n'avez besoin du mot de passe du dépôt que pour ouvrir le dépôt sans NS8, par exemple à
partir d'une copie du volume. Lisez-le sur le nœud :

```sh
runagent -m kopia1 grep KOPIA_PASSWORD secrets/kopia.env
```

Il ne change jamais. S'il fuite, installez une nouvelle instance et enrôlez à nouveau les
machines.

Choisissez l'hôte et le port client avant la première machine. Les deux figurent dans l'URL de
chaque machine enrôlée. Le module refuse donc de les changer tant que des machines existent.

L'utilisateur de l'interface web est toujours `admin`. L'interface web Kopia répond à
l'adresse `https://<host>/`.

### Réseau

Les machines se connectent au port client, 51515 par défaut, et non au port 443. Le module
l'ouvre dans le pare-feu NS8. Si le serveur est derrière un NAT, redirigez ce port sur le
routeur. Les machines n'établissent que des connexions sortantes. N'ouvrez donc rien chez
elles. Un portable sur un réseau qui n'autorise que les ports 80 et 443 ne peut pas y
sauvegarder. Il rattrape son retard plus tard, et l'alerte de sauvegarde en retard couvre
l'intervalle.

### Champs

| Champ | Page | Défaut | Valeurs autorisées |
| --- | --- | --- | --- |
| `host` | Paramètres | | un nom pleinement qualifié |
| `lets_encrypt` | Paramètres | `false` | pour l'interface web d'administration seulement |
| `client_port` | Paramètres | 51515, ou le prochain libre | 1024 à 65535, libre sur le nœud, hors de la plage 20000 à 45000 |
| `admin_password` | Paramètres | | 12 à 64 caractères, avec une majuscule, une minuscule, un chiffre et un symbole. Les lettres accentuées sont refusées. L'espace est accepté mais n'est pas un symbole |
| `snapshot_interval` | Politiques | 4 | heures entre les instantanés : 0, 1, 2, 4, 6, 8, 12 ou 24. 0 signifie manuel uniquement |
| `keep_latest`, `keep_hourly`, `keep_daily`, `keep_weekly`, `keep_monthly` | Politiques | 10, 48, 14, 8, 12 | 0 à 1000 |
| `keep_annual` | Politiques | 2 | 0 à 100 |
| `compression` | Politiques | `zstd` | `none`, `zstd`, `zstd-fastest`, `zstd-better-compression`, `s2-default`, `pgzip` |
| `excludes` | Politiques | aucun | une règle gitignore par ligne, ajoutée aux motifs intégrés : caches, dossiers temporaires, corbeille, `node_modules`, fichiers d'échange Windows, fichiers Windows verrouillés pendant une session. Les motifs intégrés s'appliquent toujours et les mises à jour du module les tiennent à jour |
| `verify_percent` | Politiques | 10 | 0 à 100 |
| `backup_repository` | Paramètres | `true` | `false` exclut le dépôt de la sauvegarde du cluster. Ignoré en mode S3 |
| `repository_backend` | Paramètres | `filesystem` | `filesystem` ou `s3`, défini à la première configuration puis fixé |
| `s3_endpoint` | Paramètres | | nom d'hôte du service S3 avec un port facultatif. `http://` désactive TLS |
| `s3_region` | Paramètres | vide | lettres, chiffres et tirets |
| `s3_bucket` | Paramètres | | un bucket existant |
| `s3_prefix` | Paramètres | vide | dossier dans le bucket. Le module ajoute le `/` final quand il manque |
| `s3_access_key`, `s3_secret_key` | Paramètres | | en écriture seule, omettez-les pour garder celles enregistrées |
| `s3_tls_verify` | Paramètres | `true` | `false` ignore la vérification du certificat |
| `s3_ca_pem` | Paramètres | vide | PEM de l'autorité de certification d'un service S3 local |
| `cache_size_gb` | Paramètres | 10 | 1 à 1000 |
| `owner_alert_hours` | Alertes | 48 | 1 à 8760 |
| `admin_alert_hours` | Alertes | 96 | 1 à 8760, supérieur à `owner_alert_hours` |
| `admin_recipients` | Alertes | aucun | adresses mail |
| `alert_sender` | Alertes | `noreply@<host>` | une adresse mail |
| `alert_language` | Alertes | `en` | en, fr, it, de, es, pt, pt_BR, eu |

Le schéma complet se trouve dans
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

### Contrôle d'intégrité

Le contrôle d'intégrité hebdomadaire s'exécute le dimanche à 03:00. Il vérifie toujours l'index
et l'existence de chaque pack, puis télécharge et vérifie la part des données définie sur la
page Politiques. À 10 %, l'ensemble du dépôt est relu en quelques mois. À 0 %, aucune donnée
n'est lue et une corruption silencieuse passe inaperçue. Un contrôle s'arrête au bout de
6 jours et 23 heures : la page Statut l'affiche alors comme non terminé, sans mail d'erreur, et
vous devriez réduire la part.

## Stockage S3

Par défaut, le dépôt se trouve dans le volume `kopia-repository`, sur le disque du nœud. En
mode S3, il se trouve dans un bucket et le nœud ne garde que le volume `kopia-cache`. Les
machines ne voient aucune différence : elles parlent au même serveur, sur le même port, avec le
même certificat.

Choisissez-le quand le disque du nœud est petit ou coûteux à agrandir, par exemple sur un VPS,
ou quand un serveur S3 local héberge déjà le stockage, comme RustFS, Garage, Ceph ou un NAS.

Le stockage est choisi au premier enregistrement des Paramètres et ne peut plus être changé
depuis l'interface ensuite. L'URL S3 est elle aussi grisée, seules les clés restent
modifiables. Un nouveau bucket ou préfixe ne contient aucun dépôt, et l'enregistrer laisserait
les machines face à un serveur vide pendant que leurs instantanés restent à l'ancien
emplacement. Le module refuse un emplacement vide dès qu'un dépôt existe. Les données doivent
d'abord être déplacées, avec le serveur arrêté pour la dernière passe.
Pour déplacer un dépôt existant, suivez
[Déplacer le dépôt à la main](#déplacer-le-dépôt-à-la-main).
Les mêmes étapes le déplacent d'un bucket à un autre : exécutez `sync-to s3` vers le nouveau
bucket.

Depuis la ligne de commande :

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "admin_password": "Admin-pass-2026", "repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
```

Créez d'abord le bucket chez le fournisseur. Le module ne le crée pas. Prenez-en un dans la
même région que le nœud : chaque blob de chaque sauvegarde passe par cette liaison. Un préfixe
permet à plusieurs serveurs de partager un même bucket. Les clés sont stockées dans les secrets
du module et conservées dans la sauvegarde du cluster. Elles ont besoin des droits de lecture,
d'écriture, de listage et de suppression sur le bucket.

Dans les Paramètres, choisissez **Bucket S3** et renseignez une seule URL avec l'hôte, le bucket
et le dossier, par exemple `s3.example.org/kopia-backups/kopia1`, comme dans le formulaire S3 de
la sauvegarde du cluster. Puis les deux clés et la taille du cache. La région et les options de
certificat se trouvent sous **Avancé**.

Écrivez le point d'accès du fournisseur, puis le bucket. Certaines consoles affichent aussi un
hôte qui commence par le nom du bucket, comme `kopia-backups.s3.rbx.io.cloud.ovh.net` : ne
l'utilisez pas. Le module ne peut pas y distinguer le bucket de l'hôte.

- OVHcloud : prenez le **Endpoint** (point d'accès) du bucket, `s3.rbx.io.cloud.ovh.net` pour
  Roubaix, et écrivez `s3.rbx.io.cloud.ovh.net/kopia-backups`.
- Contabo : la colonne **Bucket URL** (URL du bucket) a déjà la bonne forme, comme
  `https://eu2.contabostorage.com/kopia-backups` pour l'Europe. Copiez-la telle quelle.

Pour un serveur local avec un certificat auto-signé, collez son autorité de certification sous
**Avancé**.
Désactiver la vérification du certificat fonctionne aussi, mais toute personne placée sur le
chemin peut alors lire les clés.
Un point d'accès qui commence par `http://` désactive TLS : utilisez-le seulement sur un réseau
de confiance.

À savoir avant de le choisir :

- Chaque sauvegarde de machine est limitée par le débit montant du nœud. Le cache accélère les
  lectures, pas les écritures. Plusieurs premières sauvegardes simultanées partagent la même
  liaison.
- Si le bucket ne répond pas, les sauvegardes échouent. La page Statut l'affiche et les admins
  reçoivent un mail, puis un autre quand il est de retour.
- Une restauration complète s'exécute à la vitesse de téléchargement du bucket. Un fichier ou un
  dossier revient vite.
- La maintenance et le contrôle d'intégrité lisent des blobs. Certains fournisseurs facturent ce
  trafic.
- Le bucket détient la seule copie des sauvegardes. Préférez un fournisseur avec plusieurs
  zones, ou activez le versionnage sur le bucket. Object Lock n'est pas encore géré par le
  module.
- Le mot de passe du dépôt ouvre le bucket. Gardez-en une copie hors du serveur.
- Contabo Object Storage était limité à environ 80 Mbit/s au moment de la rédaction. Une
  première sauvegarde de 1 To prend alors environ 30 heures. Vérifiez la limite actuelle auprès
  du fournisseur.

Un cache plus grand, défini dans les Paramètres, limite les téléchargements depuis le bucket.
Il se trouve sur le disque du nœud. La page Statut affiche l'utilisation de ce disque au lieu
du disque du dépôt, et les mails de disque des [Alertes](#alertes) concernent aussi ce disque.

### Déplacer le dépôt à la main

Cette procédure déplace un dépôt local vers un bucket, ou l'inverse. C'est le même dépôt, avec
le même ID et le même mot de passe. L'historique reste donc en place et les machines n'ont pas
besoin d'un nouveau script. Elle se déroule en deux passes pour n'arrêter le serveur que
quelques minutes. Remplacez `kopia1`, le bucket et le point d'accès par les vôtres, et placez
les clés dans l'environnement des commandes. Ajoutez à chaque commande Kopia les options dont
votre service a besoin : `--disable-tls` pour un point d'accès `http://`, `--region=...`, ou
`--disable-tls-verification` pour un certificat auto-signé.

1. Avec le serveur en marche, copiez le dépôt. C'est la partie longue. Les sauvegardes
   continuent.

   ```sh
   runagent -m kopia1 podman exec -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       kopia-server kopia repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8
   ```

2. Arrêtez le serveur et les minuteries.

   ```sh
   runagent -m kopia1 systemctl --user stop kopia-check.timer kopia-verify.timer kopia-server.service
   ```

3. Copiez ce qui a changé depuis l'étape 1. C'est court. Exécutez la commande dans un conteneur
   ponctuel, puisque le serveur est arrêté :

   ```sh
   runagent -m kopia1 sh -c 'podman run --rm --env-file secrets/kopia.env \
       -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       -v kopia-repository:/repo -v kopia-config:/app/config -v kopia-cache:/app/cache \
       --entrypoint kopia $KOPIA_IMAGE repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8 --delete'
   ```

4. Connectez le serveur au bucket, avec le même conteneur ponctuel et
   `repository connect s3 --bucket=kopia-backups --prefix=kopia1/ --endpoint=s3.example.org
   --override-username=server --override-hostname=kopia` comme commande. Démarrez ensuite le
   serveur :

   ```sh
   runagent -m kopia1 systemctl --user start kopia-server.service
   ```

5. Enregistrez les paramètres S3, avec les clés. Le module vérifie que le serveur en marche
   utilise déjà le bucket et accepte le changement, puis redémarre les minuteries.

   ```sh
   api-cli run module/kopia1/configure-module --data '{"repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
   ```

6. Vérifiez les instantanés, puis ne videz l'ancien volume qu'une fois que vous faites
   confiance au bucket.

   ```sh
   runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
   ```

Le retour suit les mêmes étapes avec `sync-to filesystem --path=/repo/data` et
`connect filesystem --path=/repo/data`, sans les clés, puis un enregistrement avec
`"repository_backend": "filesystem"`. Vérifiez d'abord que le disque local a la place pour
l'ensemble du dépôt. Une instance créée en mode S3 n'a pas encore de dossier `data` dans son
volume. Créez-le donc avant l'étape 1 :

```sh
runagent -m kopia1 podman exec kopia-server mkdir -p /repo/data
```

## Enrôler une machine

### 1. Installer le client Kopia

Suivez le guide d'installation de Kopia : <https://kopia.io/docs/installation/>. Utilisez la
même version que le serveur quand c'est possible (0.23.1 aujourd'hui).

| Système | Installation | Ce dont le script du module a besoin |
| --- | --- | --- |
| Windows | KopiaUI ([guide](https://kopia.io/docs/installation/#windows-gui-installation)) ou `winget install -e --id Kopia.KopiaUI` | rien : le script installe KopiaUI avec winget quand il manque. Sans winget, installez d'abord KopiaUI |
| Poste Linux | KopiaUI depuis les [dépôts APT ou RPM](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | rien sur Debian, Ubuntu et Fedora : le script ajoute le dépôt Kopia et installe KopiaUI avec sudo. Ailleurs, KopiaUI. Avec la commande `kopia` seule, utilisez le script pour serveur Linux |
| Serveur Linux | `kopia` depuis les [dépôts APT ou RPM](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | une session utilisateur systemd, et le lingering (`loginctl enable-linger <user>` en root si le script ne peut pas l'activer). Sur Debian, Ubuntu et Fedora, le script installe `kopia` avec sudo, ailleurs il a besoin de `kopia` dans le PATH |
| macOS | KopiaUI ([guide](https://kopia.io/docs/installation/#macos-gui-installer)) ou `brew install kopiaui` | rien quand Homebrew est installé : le script installe KopiaUI avec lui. Sinon, KopiaUI dans `/Applications`. Le script pour serveur Linux ne fonctionne pas sur macOS |

KopiaUI et la ligne de commande partagent le même fichier de configuration. KopiaUI affiche
donc une machine enrôlée par le script.

La machine télécharge le script depuis GitHub, au tag de la version du module :
`scripts/enroll.sh` ou `scripts/enroll.ps1` dans <https://github.com/stephdl/ns8-kopia>. Elle
doit pouvoir joindre `raw.githubusercontent.com`, ainsi que les serveurs de téléchargement de
Kopia quand le script installe Kopia.

### 2. Créer le compte de la machine

Sur la page **Machines**, cliquez sur **Ajouter une machine**, et renseignez :

- **Nom d'utilisateur** et **nom d'hôte** : l'identité Kopia de la machine, `user@host`.
  Lettres minuscules, chiffres, point, tiret et tiret bas. Utilisez un compte par machine, par
  exemple `accounting@pc-accounting-01`.
- **Mail du propriétaire** (facultatif) : cette personne reçoit le premier mail quand la machine
  ne sauvegarde plus.

Cliquez sur **Ajouter**. Quand le nom a encore des instantanés d'une machine supprimée, un
avertissement donne leur nombre et leurs dates, et le bouton devient
**Ajouter et garder les instantanés**. Cliquez dessus pour les attribuer volontairement à la
nouvelle machine, ou choisissez un autre nom.

La page affiche alors la commande d'enrôlement, avec trois onglets : Windows (PowerShell),
poste Linux et macOS (shell), et serveur Linux (shell, pour une machine sans KopiaUI).
**Copiez-la maintenant** : elle contient le mot de passe de la machine et n'est affichée qu'une
seule fois. Ensuite, **Détails de connexion** affiche l'URL, l'empreinte du certificat et
l'identité, sans le mot de passe. Pour obtenir à nouveau un script, réinitialisez le mot de
passe.

Ne placez jamais le script en clair dans une GPO ou dans Intune. Toute personne qui le lit peut
lire et restaurer les sauvegardes de cette machine.

### 3. Exécuter le script sur la machine

Envoyez le script avec le [guide de l'utilisateur](user-guide.md), ou exécutez-le vous-même. Il
doit s'exécuter avec l'utilisateur qui possède les fichiers, dans la session de cet
utilisateur. Pas en administrateur, root ou SYSTEM : la configuration et le mot de passe
atterriraient dans un autre profil, et KopiaUI dans la session de l'utilisateur ne verrait
rien.

- Windows : ouvrez PowerShell avec le compte de l'utilisateur, collez la commande et appuyez sur
  Entrée.
- Poste Linux et macOS, serveur Linux : ouvrez un terminal avec le compte de l'utilisateur,
  collez la commande et appuyez sur Entrée. Sous fish, tapez d'abord `sh`, puis collez. Quand le
  script installe Kopia sur Linux, sudo demande le mot de passe de l'utilisateur. Sur macOS, il
  utilise Homebrew, sans sudo.
  Si l'utilisateur n'a pas les droits sudo, installez d'abord le paquet vous-même : `kopia-ui` sur
  un poste, `kopia` sur un serveur. Le script n'a alors plus besoin de sudo. Lancez-le quand même
  avec le compte de l'utilisateur.
- Serveur Linux : connectez-vous avec le compte de l'utilisateur par SSH ou sur la console.
  `su - <user>` et `sudo -u <user>` n'ouvrent aucune session utilisateur systemd. Le script
  s'arrête donc avec « No systemd user session » avant d'ajouter la minuterie.

Une étape en échec arrête la suite du script mais laisse le terminal ouvert. L'erreur reste
donc à l'écran.

Une commande collée reste dans l'historique du shell de l'utilisateur, mot de passe compris :
PowerShell, `~/.bash_history` ou `~/.zsh_history`. Traitez cet historique comme le script. S'il
a pu fuiter, réinitialisez le mot de passe de la machine.

Le script se connecte à `https://<host>:<client port>`, épingle l'empreinte du certificat du
module, et enregistre le mot de passe dans le trousseau du système (ou dans le dossier de
configuration de Kopia sur un Linux sans trousseau).

Le certificat du module est auto-signé pour 10 ans. Les machines épinglent son empreinte et
ignorent ses dates. Son expiration n'arrête donc pas les sauvegardes.

Sur un poste, le script ne prend aucun instantané, et seul un KopiaUI en marche en prend. Le
script arrête KopiaUI avant de se connecter, car KopiaUI ne lit ses réglages qu'à son
démarrage. Il active ensuite **Launch At Startup** (lancer au démarrage) et redémarre KopiaUI.
Sur Linux sans session graphique, l'utilisateur démarre KopiaUI depuis le menu du bureau.
Passez à l'étape 4.

Sur un serveur Linux, il sauvegarde tout le répertoire personnel. Il ajoute une minuterie
utilisateur systemd `kopia-snapshot.timer` à l'intervalle de la politique (aucune en mode
manuel), et active le lingering pour qu'elle continue de fonctionner après la déconnexion.
L'intervalle est écrit dans la minuterie : après l'avoir changé sur la page Politiques,
réinitialisez le mot de passe du serveur et exécutez le nouveau script.

La minuterie ne sauvegarde que le répertoire personnel. Un dossier que vous ajoutez à une telle
machine sur la page Machines n'est jamais sauvegardé. Il passe donc en retard. Pour le
sauvegarder, planifiez votre propre `kopia snapshot create <folder>` sur le serveur.

Volume Shadow Copy sous Windows exige les droits administrateur. Le script par défaut s'exécute
avec l'utilisateur et sauvegarde les fichiers de l'utilisateur. Pour une sauvegarde de toute la
machine, enrôlez-la plutôt dans une session élevée avec un compte dédié.

### 4. Ajouter les dossiers d'un poste

Un poste ne peut pas choisir ses propres dossiers : **New Snapshot** (nouvel instantané) dans
KopiaUI échoue avec un accès refusé, parce que cela écrit une politique et qu'une machine ne
fait que lire ses politiques. C'est vous qui les ajoutez.

Sur la page **Machines**, cliquez sur la machine, ou sur le nombre de dossiers dans la colonne
**Dossiers**. Sa page liste les dossiers qu'elle sauvegarde et la date de leur dernier
instantané. Pour en ajouter un, saisissez son chemin absolu tel que la machine le voit, comme
`/home/anna/Documents` ou `C:\Users\anna\Documents`, et cliquez sur
**Ajouter le dossier**. Le dossier reçoit sa propre politique, qui hérite de la politique
globale. Les chemins Windows gardent leurs barres obliques inverses. Pour modifier un réglage
pour ce dossier seulement, cliquez sur **Modifier dans Kopia** et connectez-vous avec `admin`.

KopiaUI sur la machine voit le nouveau dossier à son prochain rafraîchissement, dans les
4 heures, ou immédiatement avec le bouton de rafraîchissement de son onglet **Snapshots**
(instantanés). Il prend ensuite un instantané de chaque dossier à l'intervalle de la politique
tant qu'il fonctionne. Le serveur ne peut pas lancer un instantané sur une machine : pour en
obtenir un tout de suite, l'utilisateur clique sur **Snapshot Now** (instantané maintenant) à
côté du dossier dans KopiaUI.

Un nouveau dossier n'est pas en retard immédiatement. Le délai compte à partir du premier
contrôle horaire qui le voit. La machine dispose donc de tout le délai du propriétaire pour le
sauvegarder.

Chaque dossier affiche ce que le serveur sait de lui, avec ces étiquettes :

- **OK** : le dossier a une sauvegarde et n'est pas en retard. Un dossier avec des erreurs de
  lecture ne l'affiche pas.
- **En retard** et **Très en retard** : la dernière sauvegarde est plus ancienne que le délai du
  propriétaire ou des admins.
- **Jamais sauvegardé** : le dossier n'a pas encore de sauvegarde, et il n'est pas encore en
  retard. Une fois en retard, il affiche **En retard** ou **Très en retard**. La colonne
  **Dernière sauvegarde** indique toujours « Jamais sauvegardé ».
- **Désactivé** : le dossier est coupé. Voir **Désactiver** ci-dessous.
- **Horloge en avance** : le dossier a une sauvegarde datée du futur. Voir [Alertes](#alertes).
- Une étiquette rouge avec le nombre d'erreurs : la dernière sauvegarde a ignoré des fichiers.

Les erreurs de lecture et le retard s'affichent ensemble sur un même dossier. La page affiche
aussi un avertissement au-dessus du tableau quand un dossier a une horloge en avance.

Chaque dossier a un menu avec ces entrées :

- **Afficher les erreurs** : seulement quand le dernier instantané du dossier n'a pas pu lire
  certains fichiers. Il liste leurs chemins et la raison, erreurs ignorées par une politique
  comprises. Voir [Alertes](#alertes) pour savoir quoi en faire. Dans cette liste, **Exclure**
  laisse un chemin hors des prochaines sauvegardes, et **Tout exclure** tous les chemins listés.
- **Modifier dans Kopia** : modifier un réglage pour ce dossier seulement.
- **Désactiver** : la machine arrête de sauvegarder le dossier et il affiche **Désactivé**. Ses
  instantanés restent restaurables et expirent selon la rétention. Un dossier désactivé n'est
  jamais en retard. Une machine dont tous les dossiers sont désactivés affiche **Désactivée**
  sur les pages Machines et Statut. Sur un dossier désactivé, l'entrée devient **Activer**, qui
  le sauvegarde à nouveau. Le dossier dispose alors à nouveau de tout le délai du propriétaire
  avant d'être en retard.
- **Retirer** : ses instantanés et sa politique sont supprimés, et la machine oublie le dossier.
  La maintenance libère l'espace en un jour ou deux. Cette action est irréversible. KopiaUI
  garde son ancienne liste de dossiers jusqu'à son prochain rafraîchissement : un instantané
  pris avant cela fait revenir le dossier. Pour en être sûr, désactivez d'abord le dossier,
  laissez la machine se rafraîchir, puis retirez-le.

Supprimer seulement la politique dans l'interface web Kopia n'arrête pas les sauvegardes :
KopiaUI continue de prendre des instantanés de chaque dossier qui en a déjà un. La machine
applique un retrait à son prochain rafraîchissement, comme pour un dossier ajouté.

Le module ouvre l'éditeur de politiques par son URL parce que le formulaire Policies
(politiques) de l'interface web Kopia rejette les cibles `user@host:/path` dans Kopia 0.23.1
(kopia/kopia#5815).

Un dossier supprimé sur la machine reste ici, et passe en retard : le serveur ne peut pas le
distinguer d'un dossier qui ne se sauvegarde plus. Désactivez-le ou retirez-le ici aussi.

Sauvegardez les dossiers importants, comme un dossier de comptabilité partagé, depuis un
serveur, et non depuis la machine d'un utilisateur. L'utilisateur d'un poste peut arrêter
KopiaUI ou exclure des dossiers.

### 5. Vérifier

La machine affiche **Jamais vue** sur la page Machines jusqu'à son premier instantané, puis
**OK**. Un dossier n'affiche **OK** que s'il a une sauvegarde, aucune erreur de lecture et
n'est pas en retard. L'admin voit les instantanés de toutes les machines dans l'interface web
Kopia à l'adresse `https://<host>/`.

## Exclure des fichiers et des dossiers

Une exclusion est une règle qui demande à Kopia d'ignorer certains fichiers ou dossiers. Pendant
un instantané, Kopia parcourt le dossier, et quand un nom correspond à une règle il l'ignore,
avec tout son contenu s'il s'agit d'un dossier. Les règles utilisent la syntaxe gitignore, une
règle par ligne :

- `*.iso` ignore tous les fichiers `.iso`, partout ;
- `Downloads/` ignore tous les dossiers nommés `Downloads`, à tous les niveaux ;
- `/Downloads/` ignore seulement le dossier `Downloads` à la racine du dossier sauvegardé ;
- `**/.local/share/containers` ignore ce chemin à n'importe quelle profondeur.

Il y a trois façons d'exclure quelque chose.

1. **Toutes les machines** : la page **Politiques** du module.
   **Afficher les motifs intégrés**, sous le champ **Motifs exclus**, liste les règles que le
   module applique toujours, parmi lesquelles `repository.config.kopia-password`, le fichier où
   un client Linux enregistre son mot de passe. La liste est en lecture seule, et les mises à
   jour du module la tiennent à jour. Une règle intégrée ne peut pas être désactivée. Ajoutez
   vos propres règles dans le champ **Motifs exclus**, qui est vide au départ. Par exemple,
   `**/*.iso` ignore les images de disque.
2. **Un dossier** : sur la page de la machine, cliquez sur les exclusions d'un dossier, ou sur
   **Exclusions** dans son menu. Choisissez **Un chemin dans ce dossier** et saisissez la suite
   du chemin, comme `Videos` pour `/home/anna/Videos`, afin de laisser de côté ce seul fichier
   ou dossier. Ou choisissez **Un nom ou un motif, n'importe où dans ce dossier**, comme
   `*.iso` ou `node_modules`, pour l'ignorer à toute profondeur dans ce dossier. Les règles de
   la première façon s'appliquent toujours en plus. Les autres dossiers de la machine ne sont
   pas concernés.
3. **Sur la machine** : un fichier `.kopiaignore` dans le dossier sauvegardé, ou dans n'importe
   quel dossier en dessous. Il s'applique à son dossier et à tout son contenu, en plus des
   règles de la page Politiques. Pour une machine qui sauvegarde `C:\Users\anna\Documents`, le
   fichier va dans ce dossier, et non dans le dossier personnel au-dessus. C'est la seule façon
   pour l'utilisateur d'une machine d'exclure quelque chose, puisque la machine ne peut pas
   modifier ses politiques. Le [guide de l'utilisateur](user-guide.md#exclure-des-fichiers) le lui
   explique.

Kopia n'additionne pas les règles des politiques globale, de machine et de dossier : la
politique la plus spécifique qui a une liste l'utilise seule. Le module écrit donc la liste
entière dans chaque dossier qui a ses propres règles : les règles intégrées, les règles de
toutes les machines, puis les siennes. Il les réécrit à chaque enregistrement de la page
Politiques.

Ne modifiez pas la liste **Ignore Files** (fichiers ignorés) de l'éditeur de politiques de
Kopia, ouvert avec **Modifier dans Kopia** : le module la réécrit au prochain enregistrement.
Une règle ajoutée là par une ancienne version est reprise dans le dossier à la première mise à
jour, et une règle définie sur la machine entière va dans chacun de ses dossiers. Une telle
règle s'affiche avec une étiquette **Règle** et est conservée exactement telle qu'elle était :
elle peut seulement être retirée. Le module ne peut pas distinguer une ancienne règle de toutes
les machines restée dans une politique de dossier d'une règle définie sur ce dossier. Il la
garde donc comme règle du dossier. Retirez-la là si vous n'en voulez plus.

Sous Windows, les règles par défaut ignorent aussi les fichiers que Windows et les applications
en cours d'exécution gardent verrouillés pendant une session. Kopia ne peut pas les lire sans
une copie fantôme, qui exige les droits administrateur. Chaque instantané se terminerait donc
avec des erreurs de lecture sur eux :

```
[nN][tT][uU][sS][eE][rR].[dD][aA][tT]*
[uU][sS][rR][cC][lL][aA][sS][sS].[dD][aA][tT]*
**/AppData/Local/Microsoft/Windows/WebCache/
**/AppData/Local/Microsoft/Windows/WebCacheLock.dat
**/AppData/Local/Packages/*/Settings/
**/AppData/Local/Packages/*/SystemAppData/
**/AppData/Local/Packages/**/EBWebView/
**/AppData/Local/Comms/UnistoreDB/
**/AppData/Roaming/kopia-ui/
```

Les deux premières sont les ruches de registre de l'utilisateur, `NTUSER.DAT` et
`UsrClass.dat`, avec leurs journaux. Une restauration ramène les fichiers du profil, pas ses
réglages de registre. Kopia compare les règles en tenant compte de la casse. Les crochets
couvrent donc les deux casses. Les autres sont le cache du moteur web de Windows, les réglages
et le registre privé de chaque application du Store, les données WebView2 des applications du
Store comme Teams et les widgets, la base locale de la synchronisation Courrier, Calendrier et
Contacts de Windows, que Windows reconstruit depuis le serveur, et le profil de KopiaUI. Elles
fonctionnent pour une sauvegarde d'un profil et de `C:\Users`.

Sous Linux, les règles par défaut ignorent les couches d'images des conteneurs rootless, que
l'utilisateur ne peut pas lire, et le cache des applications Flatpak :

```
**/.local/share/containers/storage/overlay*/
**/.local/share/containers/storage/vfs*/
**/.local/share/docker/overlay2/
**/.local/share/docker/vfs/
**/.var/app/*/cache/
```

Les fichiers des couches d'images appartiennent aux ID utilisateur des conteneurs. Chaque
instantané se terminerait donc avec des erreurs de permission. Les volumes de Podman et Docker
restent dans la sauvegarde, puisqu'ils contiennent des données utilisateur. Un volume dont les
fichiers appartiennent à un utilisateur de conteneur provoque tout de même des erreurs de
permission : excluez-le sur la page Politiques s'il n'a pas besoin de sauvegarde. Ce sont les
emplacements par défaut sur toutes les distributions. Un stockage déplacé avec
`XDG_DATA_HOME`, le fichier `storage.conf` de Podman ou le `data-root` de Docker a besoin de sa
propre règle sur la page Politiques.

**Ignore Well-Known Cache Directories** (ignorer les répertoires de cache connus) est activé par
défaut : Kopia ignore tout dossier qui contient un fichier `CACHEDIR.TAG`.

Une exclusion ne s'applique qu'aux instantanés suivants. Les fichiers déjà enregistrés restent
dans les anciens instantanés jusqu'à ce que la rétention les supprime.

## Gérer les machines

### Réinstaller une machine ou remplacer un script divulgué

Cliquez sur **Réinitialiser le mot de passe** sur la machine, exécutez le nouveau script
dessus, puis supprimez le script. L'ancien mot de passe cesse de fonctionner immédiatement.
L'identité ne change pas. La machine retrouve donc ses anciens instantanés.

Le script redémarre un KopiaUI en marche, qui prend ainsi le nouveau mot de passe. Le script
pour serveur Linux n'a besoin de rien de plus : sa minuterie lit la nouvelle configuration au
prochain instantané.

### Supprimer une machine

**Supprimer** efface le compte. Par défaut, ses instantanés et ses dossiers restent dans
le dépôt. Une machine ajoutée plus tard avec le même `user@host` les retrouve et peut les
restaurer. C'est ainsi que l'on remplace une machine hors service. Cochez
**Supprimer aussi tous ses instantanés** pour effacer plutôt les instantanés et les dossiers.
La machine ne peut pas le faire elle-même, et la maintenance libère l'espace en un jour ou
deux.

### Restaurer des fichiers

L'utilisateur restaure depuis KopiaUI ou la commande `kopia`, voir le
[guide de l'utilisateur](user-guide.md#restaurer-des-fichiers). Une machine ne voit que ses propres
instantanés. L'admin voit toutes les machines dans l'interface web Kopia à l'adresse
`https://<host>/`, avec l'utilisateur `admin`, et peut restaurer depuis là.

## Alertes

`kopia-check` s'exécute toutes les heures. Sans destinataire admin, seuls les propriétaires
reçoivent les mails de retard, et personne ne reçoit les échecs de vérification ni les mails du
serveur, du disque ou du stockage S3. Les mails du serveur, du disque et du stockage S3
attendent alors : ils partent au premier contrôle après la définition d'un destinataire admin,
si le problème est toujours là.

Chaque dossier est contrôlé séparément. Un dossier compte à partir de sa dernière sauvegarde,
ou à partir du premier contrôle qui l'a vu activé si celui-ci est plus récent. Un nouveau
dossier, ou un dossier réactivé, dispose ainsi de tout le délai avant d'être en retard. Un
dossier désactivé ne compte jamais. Le dossier le plus en retard donne l'état de la machine.
Une machine qui n'a jamais sauvegardé compte à partir du jour de la création de son compte. Un
poste sans dossier ne sauvegarde rien. Il reçoit donc aussi les mails de retard. Une machine
dont tous les dossiers sont désactivés n'est jamais en retard.

| Mail | Objet (en anglais) | Envoyé à | Quand |
| --- | --- | --- | --- |
| Retard propriétaire | `Backup late: <machine>` | adresse du propriétaire de la machine | un dossier atteint le seuil du propriétaire (48 h par défaut) |
| Retard admin | `Backup late: <machine>` | destinataires admins | un dossier atteint le seuil des admins (96 h par défaut) |
| Retour à la normale | `Backup back to normal: <machine>` | le propriétaire et les admins, chacun seulement s'il a reçu un mail de retard | plus aucun dossier n'est en retard pour le propriétaire : une nouvelle sauvegarde, ou le dossier en retard a été désactivé ou retiré |
| Sauvegarde avec erreurs | `Backup with errors: <machine>` | propriétaire et destinataires admins | la sauvegarde la plus récente d'un dossier n'a pas pu lire certains fichiers |
| Erreurs résolues | `No backup errors anymore: <machine>` | propriétaire et destinataires admins | plus aucun dossier activé n'a d'erreurs dans sa sauvegarde la plus récente : une sauvegarde sans erreur, ou le dossier a été désactivé ou retiré |
| Échec de vérification | `Backup verification failed on <host>` | destinataires admins | le contrôle d'intégrité hebdomadaire trouve des erreurs |
| Stockage S3 injoignable | `S3 storage unreachable on <host>` | destinataires admins | en mode S3, le contrôle horaire ne peut pas lire le bucket |
| Stockage S3 de retour | `S3 storage back on <host>` | destinataires admins | le bucket répond à nouveau |
| Serveur en panne | `Kopia server down on <host>` | destinataires admins | le serveur Kopia ne répond pas |
| Serveur de retour | `Kopia server back on <host>` | destinataires admins | le serveur répond à nouveau |
| Disque presque plein | `Backup disk almost full on <host>` | destinataires admins | le disque du dépôt est plein à 85 % |
| Disque de retour | `Backup disk back to normal on <host>` | destinataires admins | ce disque est à nouveau sous 80 % |
| Disque de cache presque plein | `Cache disk almost full on <host>` | destinataires admins | en mode S3, le disque du cache local est plein à 85 % |
| Disque de cache de retour | `Cache disk back to normal on <host>` | destinataires admins | ce disque est à nouveau sous 80 % |
| Test | `Kopia test mail from <host>` | l'adresse saisie sur la page Alertes | l'admin clique sur « Envoyer un mail de test » |

Un mail de retard liste les dossiers en retard avec leur dernière sauvegarde, les nouveaux
d'abord, puis les autres. Le mail aux admins donne aussi l'adresse du propriétaire. Il affiche
au maximum 10 dossiers, puis le nombre des autres. Un mail part quand un dossier passe en
retard, jamais un par exécution. Si un autre dossier passe en retard alors que la machine est
toujours en retard, le propriétaire et les admins reçoivent chacun un nouveau mail, au plus tôt
24 heures après leur dernier. Une machine qui redescend du niveau admin au niveau propriétaire
ne reçoit aucun mail. Si un dossier atteint à nouveau le niveau admin plus tard, les admins
reçoivent un nouveau mail. Après un mail concernant la machine entière, qui n'avait jamais
sauvegardé, les dossiers encore en retard lors de sa première sauvegarde ne provoquent pas de
nouveau mail.

Une sauvegarde datée de plus de 1 heure dans le futur vient d'une horloge mal réglée sur la
machine. Elle ne compte pas : c'est la sauvegarde précédente qui compte, et le mail de retard
le signale à côté du dossier. Cela dure jusqu'à ce que cette date arrive. Supprimez donc cet
instantané dans l'interface web Kopia. Réglez d'abord l'horloge de la machine. Le dossier
affiche une étiquette **Horloge en avance** sur la page de la machine, avec un avertissement
qui dit la même chose.

Le premier contrôle après la mise à jour vers la version 1.6.0 ou ultérieure enregistre les dossiers en retard.
Une machine qui a déjà reçu ses mails de retard n'en reçoit pas de nouveau, y compris pour un
dossier qui n'a jamais été sauvegardé : il compte à partir de la dernière sauvegarde de la
machine, ou de sa date de création, comme avant. Une machine avec un dossier en retard que
l'ancienne version ne voyait pas, parce qu'un autre dossier était à l'heure, reçoit ses mails
de retard à ce contrôle.

Le propriétaire et les admins sont indépendants. Si le smarthost refuse l'adresse du
propriétaire, les admins reçoivent quand même leur mail, et inversement. Un mail refusé est
retenté à chaque contrôle horaire, seulement pour le propriétaire ou les admins qui ne l'ont
pas reçu. Un propriétaire qui est aussi destinataire admin reçoit un seul mail de retour à la
normale. Pour une machine sans adresse de propriétaire, le mail de retard du propriétaire part dès
qu'une adresse est définie.

Un mail refusé pour certains destinataires seulement parvient quand même aux autres. Les
adresses refusées figurent dans le journal de `kopia-check`, et les admins ne reçoivent pas ce
mail une seconde fois. Un propriétaire qui est aussi destinataire admin fait exception : si
l'adresse du propriétaire a été refusée, l'envoi au propriétaire est retenté au contrôle
suivant. Beaucoup de smarthosts acceptent d'abord un mail et le rejettent plus tard. Le module
ne peut pas voir ce rejet : vérifiez le smarthost.

Une sauvegarde qui ignore des fichiers compte quand même comme une sauvegarde. Un fichier
ouvert dans un autre programme, un dossier sans accès en lecture, ou un Mac sans accès complet
au disque provoquent ce type d'erreurs. La machine affiche alors une étiquette rouge d'erreurs
sur la page Machines, à la place du OK vert. Un état En retard ou Très en retard reste affiché
à côté. Un clic sur l'étiquette ouvre les dossiers de la machine, ou directement les erreurs
quand un seul dossier en a. « Afficher les erreurs » dans le menu d'un dossier liste chaque
fichier et la raison, avec un champ de recherche. Seule la sauvegarde la plus récente de chaque
dossier compte, et un dossier désactivé ne compte pas. Un fichier qui échoue à chaque
sauvegarde maintient la machine en erreur jusqu'à ce qu'il soit exclu ou réparé. Voir
[Exclure des fichiers et des dossiers](#exclure-des-fichiers-et-des-dossiers).

Quand le serveur Kopia ne répond pas, le contrôle l'attend d'abord, environ 2 minutes. Un
redémarrage normal ne provoque donc aucun mail. S'il ne répond toujours pas, les admins
reçoivent un mail. Le contrôle ne regarde alors rien d'autre : les machines, les dossiers et le
bucket S3 gardent leur état jusqu'à ce que le serveur réponde à nouveau. Un serveur qui
fonctionne mais ne répond pas compte aussi comme en panne. Les mails du serveur et du stockage
S3 sont retentés à chaque contrôle jusqu'à ce que l'un d'eux parte. Si tous les destinataires
admins sont retirés après un tel mail, le module oublie qu'il a été envoyé, et aucun mail de
retour ne part.

Le contrôle de disque lit le volume `kopia-repository`, ou le volume `kopia-cache` en mode S3.
Sur un disque supplémentaire, il lit ce disque. Il s'exécute même quand le serveur est en panne.
Il utilise le pourcentage affiché par la page Statut, arrondi à une décimale. Le mail de retour
attend que le disque soit sous 80 %. Un disque qui oscille autour de 85 % n'envoie donc pas un
mail toutes les heures. Un disque que le contrôle ne peut pas lire n'envoie rien et garde son
état. Les mails de disque sont retentés à chaque contrôle jusqu'à ce que l'un d'eux parte,
comme les mails du serveur. Aucun rappel ne part tant que le disque reste plein : le contrôle
le consigne à la place toutes les heures dans le journal.

Les mails passent par le smarthost du cluster, dans la langue choisie sur la page Alertes. Sans
smarthost, aucun mail ne part, et les états restent visibles sur les pages Machines et Statut.

### Arrêter un serveur volontairement

Un serveur arrêté à la main avec `systemctl --user stop` provoque quand même son mail de panne,
puisque les sauvegardes échouent, et la prochaine mise à jour du module le redémarre. Pour
l'arrêter longtemps sans mails, désactivez-le :

```sh
runagent -m kopia1 systemctl --user disable --now kopia.service
```

Le contrôle horaire n'envoie alors plus rien pour cette instance, mails de retard compris. Une
mise à jour du module la laisse arrêtée. L'enregistrement des paramètres de l'instance l'active
et la démarre à nouveau.

## Sauvegarde, restauration, clonage et déplacement

La sauvegarde du module contient la configuration, les secrets et le volume `kopia-repository`,
donc l'historique de toutes les machines. Choisissez une destination hors site dans la
sauvegarde du cluster, comme S3, et exécutez-la au moins une fois par jour : une restauration
perd tous les instantanés pris depuis la dernière sauvegarde. Les packs Kopia ne changent
jamais une fois écrits. Chaque sauvegarde n'envoie donc que les nouveaux. La destination a
besoin de la taille du dépôt, plus les données que Kopia a fait expirer tant que la sauvegarde
du cluster les conserve. La maintenance de Kopia supprime les anciens packs, mais restic les
garde jusqu'à ce que la rétention de la sauvegarde du cluster oublie le dernier instantané qui
les contient. Une rétention courte garde la destination proche de la taille du dépôt. Une
sauvegarde de cluster dédiée, contenant seulement cette instance, vous permet de lui donner sa
propre rétention et sa propre destination.

Les machines continuent de sauvegarder pendant que la sauvegarde du cluster s'exécute. La
maintenance de Kopia est suspendue pendant ce temps et reprend après la sauvegarde, ou au bout
de 24 heures quand une sauvegarde échoue.

**Sauvegarder le dépôt avec la sauvegarde du cluster**, dans les Paramètres, est activé par
défaut. Désactivez-le pour garder les instantanés hors de la sauvegarde du cluster, comme le
pool de BackupPC. La sauvegarde du cluster contient alors les paramètres, les secrets, les
comptes des machines et les politiques des machines et de leurs dossiers, soit quelques
kilo-octets. Elle ne suspend plus la maintenance de Kopia. Le dépôt n'a alors aucune copie hors
du nœud : si son disque tombe en panne, l'historique de toutes les machines est perdu.

La sauvegarde ne protège pas contre un attaquant qui est root sur le nœud : restic doit pouvoir
supprimer dans la destination pour élaguer. Le même accès permet donc de l'effacer.

En mode S3, la sauvegarde du cluster ne contient jamais le dépôt, quel que soit le réglage : le
bucket est le dépôt. Elle contient les paramètres, les secrets avec les clés S3, les comptes
des machines et les politiques, soit quelques kilo-octets. La maintenance de Kopia n'est pas
suspendue. Envoyez la sauvegarde du cluster chez un autre fournisseur que celui du bucket, pour
qu'une seule panne ou un seul compte volé n'emporte pas les deux.

### Restaurer

Une restauration sur le même nœud ou sur un autre redonne le même certificat, les mêmes mots de
passe et le même dépôt. Les comptes des machines reviennent à partir de leurs empreintes
enregistrées. Faites pointer le nom d'hôte vers le nouveau nœud, et les machines se
reconnectent avec leur ancienne configuration et gardent leur historique.

Après la restauration, le module parcourt chaque instantané. Un instantané terminé pendant que
la sauvegarde copiait le dépôt peut manquer de données dans la copie restaurée. Le contrôle le
signale sur la page Statut et envoie un mail aux admins.

Une machine perdue elle aussi est enrôlée à nouveau avec le même `user@host` : réinitialisez
son mot de passe dans Machines, exécutez le nouveau script, et restaurez ses fichiers depuis
KopiaUI.

Une sauvegarde prise avec **Sauvegarder le dépôt avec la sauvegarde du cluster** désactivé
restaure un dépôt vide. Le module en crée un nouveau avec le même mot de passe, les comptes des
machines avec les mêmes empreintes, et les dossiers de chaque machine à partir des politiques
enregistrées dans la sauvegarde. Les machines se reconnectent sans nouveau script, voient leurs
dossiers au prochain rafraîchissement, et sauvegardent à nouveau tout. Leur ancien historique
est perdu.

Une sauvegarde prise avant que le dépôt fasse partie de la sauvegarde du module restaure aussi
un dépôt vide, mais sans les dossiers : ajoutez-les à nouveau dans Machines.

Un poste ne démarre pas cette sauvegarde complète tout de suite. KopiaUI attend le prochain
intervalle d'instantané de la politique, 4 heures par défaut. Pour sauvegarder immédiatement,
l'utilisateur clique sur le bouton de rafraîchissement de l'onglet **Snapshots**, puis sur
**Snapshot Now** à côté de chaque dossier. Attendez-vous à une forte charge sur le réseau et le
serveur pendant que toutes les machines renvoient toutes leurs données.

En mode S3, l'instance restaurée reste toujours arrêtée, sur n'importe quel nœud, parce que
l'instance d'origine utilise peut-être encore le bucket. Supprimez l'instance d'origine si elle
fonctionne toujours, puis enregistrez les paramètres de l'instance restaurée : elle se connecte
au bucket et les machines reviennent avec leur historique.

La restauration conserve le port client. Sur un nœud où une autre instance l'occupe,
l'instance restaurée reste arrêtée. Supprimez l'autre instance, enregistrez les paramètres de
l'instance restaurée pour la démarrer, puis lancez à la main le contrôle des instantanés :

```sh
runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
```

### Cloner et déplacer

Le clonage et le déplacement copient aussi le volume `kopia-repository`. L'historique est donc
conservé, quel que soit le réglage de sauvegarde. Un clone est une copie complète : même hôte,
même port client, même certificat, mêmes comptes de machine. Sur un autre nœud, il démarre
immédiatement. Sur le même nœud, la source occupe toujours le port et la route. Le clone reste
donc arrêté. Supprimez l'ancienne instance, puis enregistrez les paramètres du clone pour le
démarrer. C'est la façon de déplacer le dépôt vers un disque supplémentaire plus grand. Les
machines continuent de fonctionner sans aucun changement.

Un déplacement vers un autre nœud conserve tout en mode local. Les machines joignent le serveur
par son nom d'hôte. Faites donc pointer l'enregistrement DNS, ou la redirection de port du
routeur, vers le nouveau nœud.

En mode S3, le clone utilise le même bucket que la source. Deux serveurs ne doivent jamais
écrire dans le même dépôt. Le clone reste donc arrêté sur n'importe quel nœud. Supprimez la
source, puis enregistrez les paramètres du clone pour le démarrer. Un déplacement fonctionne de
la même façon : le core supprime la source à la fin, et la nouvelle instance reste arrêtée.
Faites pointer le DNS vers le nouveau nœud, puis enregistrez les paramètres de la nouvelle
instance pour la démarrer.

Une restauration, un clonage et un déplacement désactivent Let's Encrypt, parce que le DNS peut
encore pointer vers l'ancien nœud. Réactivez-le dans les Paramètres quand le nom d'hôte pointe
vers le nouveau.

## Désinstaller

```sh
remove-module --no-preserve kopia1
```

Cette commande supprime le volume du dépôt et toutes les sauvegardes qu'il contient.

## Dépannage

**Une machine reste sur Jamais vue.** Un poste n'a encore aucun dossier : ajoutez-en un sur la
page de la machine. Ou KopiaUI ne fonctionne pas dessus : il doit rester dans la zone de
notification, avec **Launch At Startup** coché (le script le coche). Ou la machine ne peut pas
joindre le port client : vérifiez le pare-feu de son réseau, et la redirection de port quand
NS8 est derrière un NAT. Une machine en veille ou éteinte ne prend aucun instantané non plus.

**KopiaUI indique un accès refusé sur New Snapshot.** C'est normal. La machine ne peut pas
créer de politiques. Ajoutez le dossier depuis la page Machines.

**Une machine est sur Inconnu.** Le serveur Kopia n'a pas répondu à `list-clients`. Vérifiez
sur la page Statut s'il y a un service en échec.

**Les instantanés se terminent avec des erreurs de permission.** Un dossier que l'utilisateur
ne peut pas lire, souvent un volume de conteneur ou un dossier de données en montage lié (bind mount) sur Linux, ou
un dossier protégé sur macOS. Excluez-le sur la page Politiques, ou sur macOS accordez à
KopiaUI l'accès complet au disque (voir le [guide de l'utilisateur](user-guide.md#macos)).

**Le contrôle d'intégrité ne s'est pas terminé.** Il a manqué de temps. Réduisez la part des
données sur la page Politiques.

**Le disque est plein.** Les admins ont reçu `Backup disk almost full on <host>` à 85 %.
Libérez de l'espace hors du volume `kopia-repository`, ou déplacez le dépôt vers un disque
supplémentaire plus grand (voir [Cloner et déplacer](#cloner-et-déplacer)). Ne supprimez jamais à
la main les autres fichiers de ce volume : ce sont les sauvegardes. Un disque plein peut
endommager un dépôt sur système de fichiers.

Une rétention plus faible sur la page Politiques aide aussi, mais l'espace ne revient qu'après
quelques jours. Kopia le libère lors de sa maintenance complète quotidienne, avec des délais de
sécurité d'un jour entre les étapes.

Seulement si le disque est déjà plein, supprimez `RESERVED-SPACE-delete-if-disk-full` à la
racine du volume `kopia-repository`. Ce fichier de 1 Go donne de la place pour peu de temps :
libérez davantage d'espace immédiatement, les machines le remplissent à nouveau. Il n'existe
que si le volume avait plus de 3 Go libres à sa création.

En mode S3, le mail est `Cache disk almost full on <host>`. Il concerne le disque du nœud qui
héberge le cache. Libérez de l'espace sur ce disque, ou réduisez la taille du cache dans les
Paramètres.

**Le serveur est en panne.** Les admins ont reçu `Kopia server down on <host>`. Consultez la
page Statut, puis le journal du contrôle horaire et celui du serveur :

```sh
runagent -m kopia1 systemctl --user status kopia.service kopia-server.service
journalctl _UID=$(id -u kopia1) SYSLOG_IDENTIFIER=kopia-check
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server
```

Le contrôle consigne `the Kopia server does not answer, kopia-server.service is <state>` toutes
les heures tant que la panne dure. `active` signifie que le serveur fonctionne mais ne répond
pas.

**L'instance est arrêtée après une restauration ou un clonage.** Une autre instance du nœud
occupe le port client, ou le dépôt est dans un bucket S3 que la source utilise peut-être encore. Une mise à jour du module la laisse arrêtée. Voir [Restaurer](#restaurer).

**Journaux.** Ouvrez la page System logs (journaux système) de cluster-admin et filtrez sur
l'instance. L'état des services :

```sh
runagent -m kopia1 systemctl --user status kopia-server kopia-check.timer kopia-verify.timer
```

Chaque ligne de l'instance porte l'uid de son utilisateur : l'agent, les minuteries et le
serveur Kopia. La seconde commande ne garde que le serveur :

```sh
journalctl _UID=$(id -u kopia1) -f
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server -f
```

Elle affiche le démarrage du serveur, chaque session ouverte par une machine (`starting session
for user "anna@laptop" from <address>`) et les erreurs du serveur lui-même. Elle n'affiche pas
ce qui se passe sur une machine : une erreur de lecture, un instantané en échec ou un mot de
passe refusé restent sur la machine, dans la sortie de KopiaUI ou de `kopia`. Une connexion
refusée ne laisse aucune ligne sur le serveur. Les erreurs de lecture du dernier instantané de
chaque dossier se trouvent sur la page de la machine.

Quand une action du module échoue, l'erreur de Kopia se trouve dans la première commande, sur
les lignes de `agent@kopia1`, et non sur les lignes du serveur.
