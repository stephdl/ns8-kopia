# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-kopia. Pour l'usage quotidien du module, voir le
[guide de l'administrateur](admin-guide.md).

## Réseau

```mermaid
flowchart LR
    subgraph Internet["Machines, anywhere"]
        W[Windows<br/>KopiaUI]
        L[Linux<br/>kopia CLI + timer]
        M[macOS<br/>KopiaUI]
    end
    A[Admin browser]
    subgraph NS8["NS8 node"]
        T["Traefik :443<br/>Let's Encrypt"]
        FW["firewall<br/>service kopiaN"]
        subgraph Pod["rootless pod of kopiaN"]
            K["kopia server start<br/>0.0.0.0:CLIENT_PORT<br/>module certificate"]
        end
        V[("volume<br/>kopia-repository")]
    end
    W & L & M -- "HTTPS gRPC :51515<br/>pinned SHA256 fingerprint" --> FW --> K
    A -- "https://host/<br/>admin web UI" --> T -- "https://127.0.0.1:CLIENT_PORT<br/>skip_cert_verify" --> K
    K --- V
```

Les machines se connectent directement à Kopia sur son propre port public, 51515 par défaut.
Elles ne passent jamais par Traefik : son délai de lecture de 60 secondes coupe toute
sauvegarde de plus d'une minute, parce que Kopia garde un seul flux gRPC pendant toute la
sauvegarde.

Sur ce port, Kopia sert TLS avec un certificat du module, auto-signé, valable 10 ans. Les
machines épinglent son empreinte SHA256 et ignorent ses dates. Son expiration n'arrête donc pas
les sauvegardes, et un changement de nom d'hôte ou un renouvellement Let's Encrypt ne les casse
jamais. Traefik ne sert que l'interface web d'administration sur le port 443, avec Let's
Encrypt si vous le demandez. La même interface web répond aussi sur le port client, derrière la
même connexion admin.

Les clients n'établissent que des connexions sortantes. Côté NS8, le module ouvre le port
client dans le pare-feu. Le port doit être hors de la plage de l'allocateur de ports NS8
(20000 à 45000), pour que l'allocateur ne le donne jamais à un autre module.

## Composants

```mermaid
flowchart TB
    UI["Module UI<br/>Status, Machines, Settings,<br/>Policies, Alerts"] -- actions --> ACT
    subgraph State["module state (backed up)"]
        S1["secrets/kopia.env<br/>repository, admin, control passwords,<br/>S3 keys"]
        S2["secrets/client-hashes.json<br/>scrypt hash per machine"]
        S3["certs/client.pem<br/>client-key.pem, s3-ca.pem"]
        S4["clients.json<br/>machine list, owner email"]
        S5["alerts.json<br/>mails already sent"]
        S6["policies.json<br/>machine and folder policies,<br/>copied at each backup"]
    end
    ACT["actions<br/>configure-module, add-client,<br/>reset-client-password, ..."] --> State
    ACT --> APPLY["bin/kopia-apply-config"]
    APPLY -- "users, ACLs, global policy" --> K[Kopia server]
    T1["kopia-check.timer<br/>hourly"] --> CHECK["bin/kopia-check"]
    CHECK -- "snapshot list --all" --> K
    CHECK -- "stale backup mails" --> SMTP["cluster smarthost"]
    T2["kopia-verify.timer<br/>Sunday 03:00"] --> VERIFY["bin/kopia-verify<br/>content verify,<br/>share set in Policies"]
    VERIFY --> K
    K --- REPO[("kopia-repository<br/>in the module backup")]
```

L'état du module est la source de vérité. Kopia garde ses utilisateurs dans le dépôt, mais le
dépôt peut en manquer certains : un compte créé pendant que la sauvegarde copiait le dépôt, ou
une sauvegarde prise avant que le dépôt en fasse partie. `kopia-apply-config` pousse donc l'état
dans Kopia : il crée les comptes manquants avec leur empreinte enregistrée, réinitialise les ACL
si elles ont dérivé, et définit la politique globale. Il ne supprime jamais un compte. Seul
`remove-client` le fait. Il s'exécute après `configure-module`, `update-module` et une
restauration.

Le dépôt est un dépôt Kopia sur système de fichiers dans le volume `kopia-repository`, ou un
dépôt S3 quand `REPOSITORY_BACKEND=s3`. Il est créé au premier `configure-module`, avec le mot
de passe généré par `create-module`. Le serveur exécute lui-même la maintenance, sous
l'identité fixe `server@kopia` définie à la création du dépôt. Un changement d'hôte ne l'arrête
donc pas.

Quand plus de 3 Go sont libres à la création, le volume reçoit un fichier de 1 Go,
`RESERVED-SPACE-delete-if-disk-full`. Le supprimer donne à Kopia la place de terminer son
travail quand le disque est plein. Un disque plein peut endommager un dépôt sur système de
fichiers.

### Mode S3

`05validate_storage` essaie d'abord les nouveaux paramètres S3 dans un conteneur jetable, avec
un fichier de configuration temporaire, avant que `10save` n'enregistre quoi que ce soit. De
mauvaises clés, un mauvais bucket ou un certificat invalide sont refusés à cette étape et le
serveur en marche garde sa connexion. Un emplacement sans dépôt n'est accepté que pour le
premier : dès qu'un dépôt existe, un nouveau bucket ou préfixe doit déjà le contenir.
`40repository` se connecte ensuite avec `kopia repository connect s3`, et ne crée le dépôt qu'à
la première configuration, quand Kopia répond que l'emplacement n'en contient aucun. Les clés
S3 se trouvent dans `secrets/kopia.env` sous les noms `AWS_ACCESS_KEY_ID` et
`AWS_SECRET_ACCESS_KEY`, que Kopia lit, et l'autorité de certification dans `certs/s3-ca.pem`.
`kopia repository connect` copie tout cela dans `repository.config` du volume `kopia-config`.
Ce volume n'est pas sauvegardé. Une restauration se reconnecte donc à partir de l'état.

`state/.s3-connected` contient une empreinte des options, des clés et de l'autorité utilisées
pour la dernière connexion. Quand elle ne correspond plus, `40repository` arrête le serveur et
se reconnecte. Si cela échoue, il démarre le serveur avec la connexion précédente. La taille du
cache est enregistrée avec `kopia cache set`, et `kopia-restart-server` redémarre le serveur
quand `CACHE_SIZE_GB` a changé.

`05validate_storage` refuse un changement de `REPOSITORY_BACKEND` dès qu'un dépôt existe, sauf
si le serveur en marche utilise déjà le stockage demandé. C'est ainsi que se termine le
déplacement manuel du guide d'administration. Un dépôt existe quand le volume local contient
`data/kopia.repository.f`, quand `state/.s3-connected` est présent, ou quand `restore-module`
ou `clone-module` a écrit `state/.restored`. Le clone d'une instance S3 supprime le
`.s3-connected` copié, et `update-module` laisse arrêtée une instance S3 sans ce fichier. Elle
ne démarre donc jamais sur le bucket de sa source avant que l'admin enregistre ses paramètres.

### Unités systemd

Toutes les unités sont des unités utilisateur du module.

| Unité | Rôle |
| --- | --- |
| `kopia.service` | le pod rootless |
| `kopia-server.service` | le conteneur `kopia server start` |
| `kopia-check.timer` | toutes les heures, exécute `bin/kopia-check` : contrôle du serveur, contrôle du disque, états des dossiers, mails de retard et d'erreur, reprise de la maintenance, contrôle du bucket S3. Démarre sans le serveur |
| `kopia-verify.timer` | le dimanche à 03:00, exécute `bin/kopia-verify` : contrôle d'intégrité hebdomadaire |
| `kopia-verify-snapshots.service` | démarré après une restauration, exécute `bin/kopia-verify --snapshots` |

`configure-module` et `update-module` appellent `bin/kopia-restart-server`, car un redémarrage
interrompt les sauvegardes en cours. Il redémarre le serveur quand `kopia-server.service` n'est
pas actif, ou quand l'empreinte de `state/.server-config` a changé. L'empreinte est un SHA256
de `TRAEFIK_HOST`, `CLIENT_PORT`, `KOPIA_IMAGE` et `CACHE_SIZE_GB`, de `secrets/kopia.env` et
`certs/client.pem`, et de `systemctl --user cat kopia.service kopia-server.service`, fichiers
drop-in compris. Les lignes vides et les lignes de commentaire des unités sont écartées. Seul un
changement de directive compte donc. Un fichier lu par le serveur au démarrage doit entrer dans
l'empreinte. Le script exécute d'abord `systemctl --user daemon-reload`, pour que systemd
redémarre avec les fichiers d'unité qui ont été hachés, même après une modification à la main.
Si le rechargement ou une lecture échoue, le script le consigne et sort avec le code 1 : il ne
redémarre rien et garde l'ancienne empreinte. L'exécution suivante essaie donc à nouveau. Il
n'écrit la nouvelle empreinte qu'après un redémarrage réussi. Il redémarre `kopia.service`,
puis démarre `kopia-server.service` : une seule demande pour les deux unités tue le pod pendant
son démarrage. La version 1.5.3 ne hachait aucune unité. La première mise à jour depuis cette
version redémarre donc le serveur une fois.

`update-module.d/20restart` ne fait rien quand `kopia.service` n'est pas activé. Seul
`configure-module` l'active, après l'enregistrement de l'hôte. Une mise à jour laisse donc
arrêtés une instance jamais configurée, un clone ou une restauration en attente, et un serveur
désactivé à la main. Elle laisse aussi arrêtée une instance S3 sans `.s3-connected`. Sinon,
elle active les minuteries, appelle `kopia-restart-server` et exécute `kopia-apply-config`.

## Machines

```mermaid
sequenceDiagram
    actor Admin
    participant UI as Module UI
    participant Mod as Module
    participant K as Kopia server
    actor User as Machine user
    Admin->>UI: Add a machine (user, host, owner email)
    UI->>Mod: add-client
    Mod->>K: server user add user@host (password hash)
    Mod-->>UI: enrollment commands with the password
    Note over UI: shown once, copy it now
    Admin->>User: give the script
    User->>K: repository connect server<br/>--server-cert-fingerprint, --override-username/hostname
    Note over User: password goes to the OS keyring
    Note over User: desktop: the admin adds folders as policies<br/>server: the script backs up the home
    loop every N hours (KopiaUI or systemd timer)
        User->>K: snapshot create
    end
    Mod->>K: hourly snapshot list --all
    Mod-->>Admin: mail when a machine is late
```

Chaque machine a son propre compte `user@host` et son propre mot de passe aléatoire. Le module
ne garde que l'empreinte scrypt de ce mot de passe. Le mot de passe apparaît une seule fois,
dans le script d'enrôlement renvoyé à l'ajout de la machine ou à la réinitialisation de son mot
de passe.

Le core garde la sortie des tâches dans Redis pendant environ 8 heures. L'interface envoie la
clé publique d'une paire de clés RSA qui n'existe que dans la page, dans le champ `public_key`
de `add-client` et `reset-client-password`. L'action chiffre sa sortie pour cette clé. Seul du
texte chiffré arrive donc dans Redis et le mot de passe ne peut pas y être relu. Appelées depuis
`api-cli` sans `public_key`, les deux actions renvoient du texte en clair. L'interface fait de
même quand le navigateur n'a pas WebCrypto, ce qui n'arrive que quand la page n'est pas servie
en HTTPS.

Une réinitialisation donne un nouveau mot de passe à la même identité. La machine retrouve ses
anciens instantanés après avoir exécuté le nouveau script. D'ici là, l'ancien mot de passe de
son trousseau ne fonctionne plus.

### Contrôle d'accès

ACL par défaut : une machine voit et crée seulement ses propres instantanés, et ne peut en
supprimer aucun. Elle lit ses politiques, la politique de l'hôte et la politique globale. Elle
peut ajouter du contenu au dépôt, ce dont chaque sauvegarde a besoin. Elle ne peut modifier
aucune politique ni son propre compte.

C'est pourquoi un poste ne peut pas choisir ses propres dossiers. Dans KopiaUI,
**New Snapshot** (nouvel instantané) écrit une politique, et la machine ne fait que lire ses
politiques. L'admin crée à la place une politique pour chaque dossier, et KopiaUI prend un
instantané de chaque dossier qui a une politique.

Les anciens instantanés expirent quand même : après chaque instantané, la machine demande au
serveur d'appliquer la rétention de la politique, et le serveur les supprime. Une machine qui
arrête de sauvegarder garde ses derniers instantanés.

Toute personne qui détient le script peut lire et restaurer les sauvegardes de cette machine,
depuis n'importe où, mais pas les supprimer directement. Ce n'est pas une protection complète :
une machine fixe la date de ses propres instantanés. Un script volé peut donc en créer de faux
qui poussent les vrais hors de la rétention. La sauvegarde du cluster, avec sa propre
rétention, est le recours.

Les ACL protègent les politiques du dépôt, pas la machine elle-même. Son utilisateur peut
toujours exclure n'importe quel dossier avec un fichier `.kopiaignore`, qui ne passe jamais par
le serveur. Le même utilisateur peut aussi arrêter KopiaUI ou se déconnecter du dépôt. Le
module ne peut pas forcer une machine à sauvegarder. Il peut seulement le remarquer.

## Alertes

`kopia-check` s'exécute toutes les heures et calcule l'état de chaque dossier de chaque machine
avec `folder_states()` dans `kopia_module.py`. Un dossier est tout chemin qui a une politique ou
un instantané, instantanés incomplets compris. Les chemins doivent correspondre exactement,
comme dans Kopia : `C:\Users\X` et `c:\users\x` sont deux dossiers. Un dossier dont la
politique propre a une planification manuelle est désactivé et jamais en retard. Une
planification manuelle sur la machine entière ne compte pas.

L'âge d'un dossier activé est l'instant présent moins la plus récente de deux dates : son
instantané utilisable le plus récent, et `since`, l'heure à laquelle `kopia-check` a vu le
dossier activé pour la première fois. Un instantané utilisable est complet et se termine au
plus 1 heure dans le futur. Un instantané plus tardif vient d'une horloge mal réglée sur la
machine : il ne compte ni pour l'âge, ni pour la taille, ni pour les erreurs, et le dossier
reçoit `clock_ahead` tant que cet instantané existe. Le dossier activé dans le plus mauvais état
donne l'état de la machine. Une machine sans aucun instantané utilisable est `never_seen` et
compte à partir du jour de la création de son compte. Un poste resté sans dossier reçoit donc
aussi les mails de retard. Une machine dont tous les dossiers sont désactivés n'est jamais en
retard et a l'état `disabled`.

`since` se trouve dans `alerts.json`, sous `folders`, et `kopia-check` est le seul à l'écrire.
Les actions le lisent avec les mêmes valeurs par défaut. Un dossier que `kopia-check` n'a pas
encore vu compte donc partout à partir de maintenant. Un dossier désactivé perd son `since` :
réactivé, il obtient un délai complet. `kopia-check` ne peut pas voir un dossier désactivé puis
activé, ou retiré puis ajouté à nouveau, entre deux exécutions. L'ancien `since` reste alors, et
le dossier peut être en retard immédiatement.

Chaque machine a deux enregistrements sous `machines`, `owner` et `admin`. Chacun contient
`at`, l'heure du dernier mail de retard envoyé à ce rôle, et `folders`, les dossiers signalés à
ce rôle. Un dossier quitte la liste dès qu'il n'est plus en retard pour ce rôle, sans mail. Un
rôle reçoit un mail de retard quand l'un de ses dossiers en retard n'est pas dans sa liste :
immédiatement s'il n'a pas d'enregistrement, sinon au plus tôt 24 heures après `at`. Un `at`
situé dans le futur n'est pas jugé fiable et ne retient pas le mail. Le mail nomme tous les
dossiers en retard pour ce rôle, les nouveaux d'abord, et tous sont alors considérés comme
signalés. Il ne donne aucun âge : la liste montre la dernière sauvegarde de chaque dossier. Un
rôle informé au sujet de la machine entière, le chemin vide, est considéré comme informé de tous
les dossiers encore en retard à l'exécution où la première sauvegarde apparaît. Ces dossiers
remplacent le chemin vide, sans mail. Une machine qui redescend du niveau admin au niveau
propriétaire ne reçoit aucun mail. Si un dossier franchit à nouveau le niveau admin plus tard,
les admins reçoivent un nouveau mail. Le mail de retour à la normale part quand plus aucun
dossier n'est en retard pour le propriétaire, à chaque rôle qui a un enregistrement, et supprime
cet enregistrement.

Un enregistrement n'existe que quand ce rôle a reçu son mail de retard. Un propriétaire refusé
ne retient donc jamais les admins. Les règles se trouvent dans `kopia_alerts.py`, qui n'importe
aucun code d'agent, de SMTP ou de Kopia. `kopia-check` enregistre le fichier après chaque mail
parti. S'il meurt entre le smarthost et cet enregistrement, le dernier mail repart à
l'exécution suivante. Un rôle sans aucune adresse n'a pas d'enregistrement : il reçoit son mail
dès qu'une adresse est définie. Un propriétaire qui est aussi admin reçoit seulement le mail de
retour des admins, et celui-ci efface les deux enregistrements. Un mail aux admins compte comme
remis quand l'un d'eux l'a accepté. `send_mail()` consigne les adresses refusées.

`alerts.json` se trouve par défaut sur le même disque que le volume `kopia-repository`. Ce
disque peut donc être plein. Un enregistrement n'arrête jamais l'exécution. Quand `alerts.json`
ne peut pas être écrit, `State` consigne un avertissement, supprime le fichier partiel
`alerts.json.tmp`, et écrit le même contenu dans `kopia-alerts.json` dans le répertoire
d'exécution de l'utilisateur de l'instance : `XDG_RUNTIME_DIR`, ou `/run/user/<uid>`. Ce
répertoire est en mémoire. Le mail de disque plein n'est donc pas renvoyé toutes les heures.
`State.load()` préfère ce fichier, qui n'existe que tant qu'il est plus récent, et l'ignore
quand il est cassé. Les actions le lisent de la même façon et n'écrivent rien. Le premier
enregistrement réussi sur `alerts.json` le supprime. Un redémarrage du nœud le perd :
l'état de `alerts.json` revient, et un mail peut être renvoyé. Quand aucun des deux fichiers ne
peut être écrit, l'exécution continue et le consigne, et les mails de cette exécution peuvent se
répéter à l'exécution suivante.

Un fichier sans clé `folders` au niveau supérieur vient d'une ancienne version. À cette
première exécution, avant tout mail, chaque `since` est le dernier instantané utilisable du
dossier. Un dossier qui n'en a pas compte à partir de maintenant, sauf sur une machine qui a un
enregistrement. Il y compte alors à partir de l'instantané utilisable le plus récent de la
machine, dossiers désactivés compris, ou à partir de la date de création s'il n'y en a aucun :
la date à partir de laquelle comptait l'ancienne version. Les actions lisent le fichier avec la
même règle. Chaque enregistrement existant reçoit les dossiers actuellement en retard pour son
rôle, et garde son `at`. Une machine déjà avertie ne reçoit pas de nouveau mail. Une machine
affichée à tort comme à jour reçoit ses mails de retard. Les anciennes valeurs sont converties à
la lecture : `"ok"` ne donne aucun enregistrement, `"owner"` l'enregistrement du propriétaire,
`"admin"` les deux, avec `at` fixé à l'heure de la conversion. Quand `policy list` échoue, rien
n'est évalué, aucun mail ne part, `since` et les enregistrements restent tels quels, et
l'exécution suivante est toujours la première. Une version plus ancienne du module ne peut pas
lire le nouveau format.

Les erreurs de lecture sont suivies à part, sous `errors` dans `alerts.json`. Une machine est
en erreur quand l'instantané utilisable le plus récent d'un de ses dossiers activés a un
`stats.errorCount` non nul. Kopia enregistre le chemin et la raison de chaque erreur dans
`rootEntry.summ.errors` du manifeste. `snapshot list` donne donc tout sans ouvrir
l'instantané. Cette liste contient aussi les erreurs qu'une politique ignore, sans rien pour
les distinguer. Le décompte vient donc seulement de `stats.errorCount`. Le propriétaire et les
admins reçoivent un mail quand la machine passe en erreur et un autre quand elle est à nouveau
propre.

`kopia-check` s'exécute dans cet ordre :

1. Si `kopia.service` n'est pas activé, il s'arrête là et n'écrit rien. Cela couvre une
   instance jamais configurée, un clone en attente et une restauration en attente. Le test
   précède tout test de port : sur un clone en attente, le port répond 401, mais pour
   l'instance source. Un avertissement demande d'enregistrer les paramètres quand
   `kopia-server.service` fonctionne malgré tout. `update-module.d/20restart` s'arrête au même
   test. Une mise à jour du module ne démarre donc aucune instance de ce type.
2. Si la racine du serveur ne répond pas 401, il attend avec `wait_server()` : 60 essais
   espacés de 2 secondes, environ 2 minutes quand le port refuse, plus longtemps quand la
   connexion reste bloquée. Un redémarrage normal y tient.
3. Il lit `alerts.json` et les paramètres, après l'attente.
4. Il envoie le mail de serveur en panne ou de retour.
5. Il contrôle le disque, que le serveur soit en marche ou non.
6. Avec le serveur en panne, il s'arrête là, code de sortie 0, et n'enregistre que `server_up`
   et `disk_full`. Un ancien fichier n'est pas converti, et aucune clé `folders` n'est créée.
   L'exécution suivante avec le serveur est donc toujours la première. La suspension de
   maintenance périmée attend aussi le serveur.
7. Avec le serveur en marche : reprise de la maintenance, contrôle du bucket S3, machines, puis
   un enregistrement complet.

`kopia-check.service` a `After=kopia-server.service` et pas de `Requisite=`. Il s'exécute donc
sans le serveur. Les deux unités de vérification gardent `Requisite=` : elles ont besoin du
serveur, et une commande en échec y enverrait un faux mail « verification failed ».

`server_up` et `storage_reachable` suivent une seule règle, `admin_mail_due()` dans
`kopia_alerts.py`. `false` signifie que les admins ont été prévenus. Une clé absente vaut
`true`. Sans destinataire admin, la clé revient à `true`, « non prévenus », et aucun mail ne
part. Le mail part donc dès qu'un admin est défini. Sinon, un mail part quand l'état diffère de
celui enregistré, et le nouvel état n'est enregistré qu'une fois un mail accepté. Un mail
refusé est retenté à l'exécution suivante. Un mail de retour n'attend jamais les admins :
personne n'a été prévenu du problème. Un `storage_reachable: false` écrit par une ancienne
version, qui l'enregistrait avec ou sans mail, compte comme signalé quand des admins sont
définis.

`disk_full` suit la même règle, avec `false` comme valeur normale. Le disque est le volume
`kopia-repository`, ou `kopia-cache` en mode S3, lu avec `podman volume inspect` et `statvfs`.
Aucun conteneur n'est donc nécessaire. Un volume lié est lu sur son périphérique. Les deux
seuils comparent le `percent` de `disk_usage()`, arrondi à une décimale comme l'affiche la page
Statut. Le disque est plein à partir de 85 %, normal sous 80 %, et garde sa valeur enregistrée
entre les deux : `disk_full()` dans `kopia_alerts.py`. Une clé absente vaut `false`, et un
disque normal ne l'ajoute pas. Quand le volume ne peut pas être lu, ou que sa taille totale est
0, `disk_usage()` donne `None` : aucun mail, et la clé reste telle quelle, même sans admins.
Aucun rappel ne part tant que le disque reste plein : le contrôle consigne à la place une erreur
à chaque exécution. Le seuil vient de `km.DISK_WARNING_PERCENT`, que `get-health` transmet aussi
à la page Statut.

En mode S3, le contrôle lit aussi un petit blob du bucket à travers le serveur. Quand cette
lecture échoue, il redemande le statut du serveur : si le serveur s'est arrêté entre-temps,
l'état du bucket reste tel quel et aucun mail ne part.

Les mails passent par le smarthost du cluster, depuis `noreply@<host>` sauf si un expéditeur
est défini. Les profils de notification natifs de Kopia ne sont pas utilisés : ils vérifient le
certificat du serveur SMTP et échouent avec un smarthost dont le certificat est auto-signé.

## Contrôle d'intégrité

`kopia-verify` s'exécute chaque dimanche à 03:00. Il vérifie toujours l'index et l'existence de
chaque pack, puis télécharge et vérifie la part des données définie dans `verify_percent`. Il
s'arrête au bout de 6 jours et 23 heures, juste avant l'exécution hebdomadaire suivante, et
enregistre l'exécution comme non terminée.

Avec `--snapshots`, il parcourt à la place chaque arborescence d'instantané
(`kopia snapshot verify`). Cela s'exécute une fois après une restauration : un instantané
terminé pendant que la sauvegarde copiait le dépôt peut manquer de données dans la copie
restaurée, et seul un parcours des instantanés le détecte.

## Sauvegarde et restauration

La sauvegarde du module contient `state/secrets`, `state/certs`, `state/clients.json`,
`state/alerts.json`, `state/policies.json` et le volume `kopia-repository`
([state-include.conf](../../imageroot/etc/state-include.conf)). Elle laisse de côté le fichier
d'espace réservé et les blobs `*.tmp.*` que Kopia est encore en train d'écrire
([state-exclude.conf](../../imageroot/etc/state-exclude.conf)).

Le core ne fournit aucune option pour exclure un volume à l'exécution, mais il appelle
`module-dump-state` avant de lire `state-exclude.conf`. `module-dump-state` réécrit donc ce
fichier dans le répertoire d'installation à chaque sauvegarde : avec `BACKUP_REPOSITORY=False`,
il ajoute `volumes/kopia-repository/data`, sinon il retire cette ligne. `update-module` rétablit
le fichier livré, et la sauvegarde suivante le réécrit. `transfer-state` utilise ses propres
règles rsync. Le clonage et le déplacement copient donc toujours le volume.

`module-dump-state` enregistre aussi toutes les politiques sauf la politique globale dans
`state/policies.json`, avec `kopia policy export`. Les politiques de dossier se trouvent dans le
dépôt, et sans elles un poste n'a rien à sauvegarder.

La maintenance de Kopia réécrit les index et supprime des packs, ce qui casserait restic
pendant qu'il lit le volume. Quand le volume fait partie de la sauvegarde, `module-dump-state`
suspend donc la maintenance et `module-cleanup-state` la reprend ensuite. Si la sauvegarde
échoue avant le nettoyage, `kopia-check` reprend une suspension de plus de 24 heures. Les
machines continuent de sauvegarder pendant la sauvegarde : les packs Kopia ne changent jamais
une fois écrits.

En mode S3, `module-dump-state` exclut toujours le volume et ne suspend jamais la maintenance :
le dépôt est dans le bucket et restic ne le lit pas.

`restore-module` restaure l'état et le volume, puis `kopia-apply-config` recrée les comptes des
machines à partir de leurs empreintes et importe les politiques enregistrées qui manquent au
dépôt : toutes, après une sauvegarde sans le dépôt. `kopia-verify-snapshots.service` vérifie
ensuite chaque instantané. Le port client est conservé : quand une autre instance du nœud
l'occupe, l'instance restaurée reste arrêtée. `clone-module` suit la même règle. En mode S3,
les deux restent arrêtées sur n'importe quel nœud, puisque la source peut encore écrire dans le
même bucket.

## Actions

| Action | Rôle |
| --- | --- |
| `create-module` | générer les mots de passe du dépôt et de contrôle et le certificat du module |
| `configure-module` | paramètres, puis création du dépôt et `kopia-apply-config` |
| `get-configuration` | paramètres, jamais un mot de passe |
| `add-client` | créer `user@host`, renvoyer les scripts avec le mot de passe |
| `reset-client-password` | nouveau mot de passe, renvoyer les nouveaux scripts |
| `get-client-enrollment` | URL, empreinte et identité, sans le mot de passe |
| `list-clients` | machines avec la dernière sauvegarde, `folder_count`, `total_size` du dernier instantané utilisable de chaque dossier activé, `error_count`, et l'état du dossier activé dans le plus mauvais état : `ok`, `late`, `late_admin`, `never_seen` sans aucun instantané utilisable, ou `unknown` quand `snapshot list` ou `policy list` échoue. Une machine avec au moins un dossier, tous désactivés, est `disabled`, avec ou sans sauvegarde |
| `list-client-folders` | dossiers d'une machine, avec `state` (`ok`, `late`, `late_admin` ou `disabled`), `clock_ahead`, ainsi que la date, la taille et les erreurs de lecture de leur dernier instantané utilisable (1000 listées au maximum, erreurs ignorées par une politique comprises). Elle lit `alerts.json` et ne l'écrit jamais |
| `remove-client` | supprimer le compte, et ses instantanés avec `delete_snapshots` |
| `count-snapshots` | compter les instantanés restants pour un `user@host`, avant de l'ajouter à nouveau |
| `get-health` | serveur, utilisation du disque (le disque du cache en mode S3) avec le seuil d'alerte `warning_percent`, ou `null` quand il est illisible, dernier contrôle d'intégrité, et le bucket S3 en indiquant s'il répond |
| `send-test-mail` | envoyer un mail de test à `recipient` via le smarthost |
| `restore-module` | restaurer l'état, recréer les comptes, vérifier les instantanés. En mode S3, attend à l'arrêt un enregistrement |
| `clone-module` | démarrer une instance clonée sauf si son port est pris. En mode S3, attend toujours à l'arrêt un enregistrement |
| `destroy-module` | fermer le port client dans le pare-feu |

Chaque action valide son entrée avec un `validate-input.json` placé à côté d'elle. Tous les
champs de configuration sont dans
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).
