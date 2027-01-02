# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-kopia, pour les développeurs. Pour l'usage quotidien du module,
voir le [guide de l'administrateur](admin-guide.md).

Cette page donne les idées principales et leurs raisons. Les cas particuliers sont expliqués dans
le code, à côté des lignes qui les traitent. Chaque section nomme les fichiers à lire.

## Vue d'ensemble

- Chaque machine exécute Kopia et envoie ses sauvegardes à un seul serveur Kopia, sur le nœud NS8.
- Le serveur les range dans un seul dépôt : un volume local ou un bucket S3.
- L'état du module contient les paramètres, les comptes des machines et les secrets. Le module les
  écrit dans Kopia. Les dossiers à sauvegarder sont des politiques Kopia, gardées dans le dépôt.
- Ce sont les machines qui lancent les sauvegardes. Le module ne peut pas en lancer une, il peut
  seulement remarquer qu'il en manque une.
- Deux minuteries surveillent les sauvegardes : un contrôle toutes les heures, qui envoie les mails
  d'alerte, et un contrôle d'intégrité chaque semaine.

## Réseau

```mermaid
flowchart LR
    subgraph Internet["Machines, n'importe où"]
        D["Windows, macOS, poste Linux<br/>KopiaUI"]
        L["Serveur Linux<br/>commande kopia + minuterie"]
    end
    A[Navigateur de l'admin]
    subgraph NS8["Nœud NS8"]
        T["Traefik :443"]
        FW["pare-feu"]
        K["Serveur Kopia<br/>port client"]
        V[("dépôt")]
    end
    D & L -- "port 51515<br/>certificat épinglé" --> FW --> K
    A -- "https://host/<br/>interface web d'admin" --> T --> K
    K --- V
```

**Les machines se connectent directement à Kopia**, sur son propre port public, 51515 par défaut.
Elles ne passent pas par Traefik : Kopia garde une connexion ouverte pendant toute la sauvegarde,
et Traefik la coupe au bout de 60 secondes.

**Le port client utilise un certificat du module**, auto-signé et valable 10 ans. Chaque machine
vérifie son empreinte SHA256 et rien d'autre. Un nouveau nom d'hôte, un renouvellement Let's Encrypt
ou la fin des 10 ans n'arrêtent donc pas les sauvegardes.

**Traefik ne sert que l'interface web d'admin**, sur le port 443. La même interface répond aussi sur
le port client, derrière la même connexion admin.

Le port client doit être en dehors de la plage 20000 à 45000. NS8 donne les ports de cette plage à
d'autres modules.

## Composants

```mermaid
flowchart TB
    UI["Interface du module"] -- actions --> STATE["État du module<br/>paramètres, comptes, secrets"]
    STATE --> APPLY["kopia-apply-config"]
    APPLY -- "comptes, règles d'accès, politique globale" --> K["Serveur Kopia"]
    K --- REPO[("dépôt<br/>volume ou bucket S3")]
    CHECK["kopia-check<br/>toutes les heures"] --> K
    CHECK -- "mails d'alerte" --> SMTP["smarthost du cluster"]
    VERIFY["kopia-verify<br/>chaque semaine"] --> K
```

### État du module

| Fichier dans `state/` | Contenu |
| --- | --- |
| `secrets/kopia.env` | mots de passe du dépôt, de l'admin et de contrôle, clés S3 |
| `secrets/client-hashes.json` | le hash du mot de passe de chaque machine |
| `certs/` | le certificat du module et sa clé, l'autorité de certification S3 |
| `clients.json` | les machines, avec le mail de leur propriétaire |
| `alerts.json` | les mails d'alerte déjà envoyés |
| `policies.json` | une copie des politiques des machines et des dossiers, faite à chaque sauvegarde |

L'état du module fait foi. Kopia garde ses comptes dans le dépôt, mais il peut en manquer dans un
dépôt restauré. `bin/kopia-apply-config` les remet : il crée les comptes manquants à partir de leur
hash, rétablit les règles d'accès et écrit la politique globale. Il s'exécute après
`configure-module`, une mise à jour et une restauration. Il ne supprime jamais un compte, seul
`remove-client` le fait.

### Dépôt

Le premier `configure-module` crée le dépôt, dans le volume `kopia-repository` ou dans le bucket S3.
Un dépôt existant est seulement connecté, jamais effacé.

Le serveur Kopia fait lui-même la maintenance, sous l'identité fixe `server@kopia`. Un nouveau nom
d'hôte ne l'arrête donc pas.

Un disque plein peut abîmer un dépôt local. Quand plus de 3 Go sont libres, le volume reçoit un
fichier de 1 Go nommé `RESERVED-SPACE-delete-if-disk-full`. Le supprimer donne à Kopia la place de
finir son travail.

À lire : `configure-module/40repository`.

### Mode S3

- **Les nouveaux paramètres sont essayés avant d'être enregistrés.** `05validate_storage` se connecte
  au bucket dans un conteneur temporaire. De mauvaises clés ou un mauvais bucket sont refusés, et le
  serveur en marche garde sa connexion.
- **Un dépôt n'est jamais remplacé par un emplacement vide.** Un bucket vide n'est accepté qu'à la
  première configuration.
- **Le type de stockage est verrouillé** dès qu'un dépôt existe. Le déplacer est une opération
  manuelle, décrite dans le
  [guide de l'administrateur](admin-guide.md#déplacer-le-dépôt-à-la-main).
- **Deux serveurs ne partagent jamais un bucket.** Un clone ou une restauration reste arrêté jusqu'à
  ce que l'admin enregistre ses paramètres, car la source utilise peut-être encore le bucket.

`state/.s3-connected` marque une instance connectée à son bucket. Il contient un hash des paramètres
de connexion : après un changement, `40repository` se connecte à nouveau. Sans ce fichier, une mise à
jour ne démarre pas l'instance.

### Unités systemd

Toutes les unités sont des unités utilisateur du module.

| Unité | Rôle |
| --- | --- |
| `kopia.service` | le pod rootless |
| `kopia-server.service` | le serveur Kopia, dans ce pod |
| `kopia-check.timer` | contrôle toutes les heures, voir [Alertes](#alertes). Il s'exécute aussi sans le serveur, pour signaler qu'il est arrêté |
| `kopia-verify.timer` | contrôle chaque semaine, voir [Contrôle d'intégrité](#contrôle-dintégrité) |
| `kopia-verify-snapshots.service` | contrôle de tous les instantanés, lancé après une restauration |

**Un redémarrage coupe les sauvegardes en cours**, donc le module l'évite.
`bin/kopia-restart-server` ne redémarre le serveur que s'il est arrêté, ou si quelque chose qu'il lit
au démarrage a changé. Il compare un hash de ces fichiers et paramètres avec celui du dernier
démarrage, dans `state/.server-config`. Si vous ajoutez un fichier que le serveur lit au démarrage,
ajoutez-le à ce hash.

**Une mise à jour ne démarre jamais une instance qui doit rester arrêtée** : une instance pas encore
configurée, un clone ou une restauration qui attend l'admin, ou un serveur désactivé à la main. Seul
`configure-module` active `kopia.service`. À lire : `update-module.d/20restart`.

## Machines

```mermaid
sequenceDiagram
    actor Admin
    participant Mod as Module
    participant K as Serveur Kopia
    actor User as Utilisateur de la machine
    Admin->>Mod: ajouter une machine
    Mod->>K: créer le compte user@host
    Mod-->>Admin: commande d'enrôlement, affichée une seule fois
    Admin->>User: envoyer la commande
    User->>K: l'exécuter : connecter la machine
    Note over Admin,User: poste : l'admin ajoute les dossiers<br/>serveur : le script sauvegarde le dossier personnel
    loop selon la planification
        User->>K: sauvegarder
    end
    Mod->>K: contrôler les sauvegardes toutes les heures
    Mod-->>Admin: mail quand une machine est en retard
```

### Mots de passe

Chaque machine a son propre compte `user@host` et son propre mot de passe aléatoire. Le module n'en
garde qu'un hash. Le mot de passe apparaît une seule fois, dans la commande d'enrôlement.

NS8 garde la sortie de chaque tâche dans Redis pendant environ 8 heures. Pour que le mot de passe n'y
figure pas, l'interface envoie une clé publique avec `add-client` et `reset-client-password`, et
l'action chiffre sa sortie pour cette clé. Seule la page ouverte peut la lire. Sans cette clé, la
sortie est en clair. C'est le cas avec `api-cli`, ou quand la page n'est pas servie en HTTPS.

Une réinitialisation donne un nouveau mot de passe au même compte. La machine retrouve ses anciennes
sauvegardes dès qu'elle exécute la nouvelle commande.

### Contrôle d'accès

| Une machine peut | Une machine ne peut pas |
| --- | --- |
| ajouter des sauvegardes au dépôt | supprimer directement une sauvegarde |
| voir et restaurer ses propres sauvegardes | voir les sauvegardes d'une autre machine |
| lire ses propres politiques et la politique globale | changer une politique ou son propre compte |

**L'admin choisit les dossiers.** Dans KopiaUI, **New Snapshot** écrit une politique, ce qu'une
machine ne peut pas faire. L'admin crée donc une politique par dossier, et KopiaUI sauvegarde chaque
dossier qui en a une.

**Les anciennes sauvegardes expirent quand même.** Après chaque sauvegarde, la machine demande au
serveur d'appliquer la rétention. Une machine qui ne sauvegarde plus garde ses dernières sauvegardes.

Ces règles ont deux limites :

- Toute personne qui a la commande d'enrôlement peut lire les sauvegardes de cette machine. Elle peut
  aussi envoyer de fausses sauvegardes avec des dates choisies, qui poussent les vraies hors de la
  rétention. La sauvegarde du cluster protège contre cela.
- Les règles protègent le dépôt, pas la machine. Son utilisateur peut arrêter KopiaUI, ou écarter des
  fichiers avec un fichier `.kopiaignore`.

Les règles sont dans `bin/kopia-apply-config`.

## Alertes

`bin/kopia-check` s'exécute toutes les heures. Il cherche les problèmes et envoie un mail quand un
problème commence, et un autre quand il est terminé. Le
[guide de l'administrateur](admin-guide.md#alertes) liste tous les mails, leurs destinataires et le
moment de leur envoi.

### État d'une machine

Chaque dossier a son propre état. Le dossier activé dans le plus mauvais état donne l'état de la
machine.

| État | Signification |
| --- | --- |
| `ok` | chaque dossier activé a une sauvegarde récente |
| `late` | un dossier a atteint le seuil du propriétaire, 48 heures par défaut |
| `late_admin` | un dossier a atteint le seuil des admins, 96 heures par défaut |
| `never_seen` | pas encore de sauvegarde. La machine reçoit quand même les mails de retard, comptés depuis sa création |
| `disabled` | tous les dossiers sont désactivés. Jamais en retard |
| `unknown` | Kopia n'a pas donné la liste des sauvegardes ou des politiques |

L'âge d'un dossier se compte depuis sa dernière sauvegarde, ou depuis le premier contrôle qui l'a vu
activé si cette date est plus récente. Un nouveau dossier a donc tout le délai avant d'être en retard.
Cette première date est la valeur `since` de `alerts.json`.

Une sauvegarde datée de plus d'une heure dans le futur ne compte pas : l'horloge de la machine est
fausse. Le dossier est marqué `clock_ahead`.

Les fichiers qui n'ont pas pu être lus ne mettent pas une machine en retard. Ils sont suivis à part,
avec leurs propres mails.

À lire : `folder_states()` et `client_reports()` dans `kopia_module.py`.

### Étapes du contrôle

1. S'arrêter si `kopia.service` n'est pas activé : l'instance est arrêtée volontairement.
2. Attendre environ 2 minutes si le serveur ne répond pas, pour qu'un redémarrage normal n'envoie
   aucun mail.
3. Contrôler le serveur, puis le disque.
4. S'arrêter si le serveur ne répond toujours pas. On ne sait rien des machines, donc leur état ne
   change pas.
5. Reprendre une maintenance laissée en pause par une sauvegarde du cluster qui a échoué.
6. Contrôler le bucket S3, puis les machines.

### Aucun mail perdu, aucun mail répété

`alerts.json` note qui a été prévenu de quoi. Trois règles s'y appliquent :

- **Un mail n'est noté que lorsque le smarthost l'a accepté.** Un mail refusé est retenté au contrôle
  suivant.
- **Le propriétaire et les admins sont suivis séparément.** Une mauvaise adresse de propriétaire ne
  retient jamais le mail destiné aux admins.
- **Seul `kopia-check` écrit ce fichier.** Les actions le lisent.

Le fichier est sur un disque qui peut être plein, et c'est justement là que le mail sur le disque
compte le plus. S'il ne peut pas être écrit, son contenu va dans un fichier en mémoire, pour que le
même mail ne parte pas toutes les heures.

L'alerte sur le disque commence à 85 % et se termine sous 80 %. Cet écart évite un mail par heure
quand le disque reste autour d'une même valeur.

Les mails passent par le smarthost du cluster. Les notifications de Kopia lui-même ne sont pas
utilisées : elles échouent avec un smarthost qui a un certificat auto-signé.

Les règles sont dans `kopia_alerts.py`, qui n'a aucune autre dépendance, et sont testées dans
`tests/unit/test_alerts.py`.

## Contrôle d'intégrité

`bin/kopia-verify` s'exécute chaque dimanche à 03:00. Il vérifie qu'aucun fichier de données ne
manque, puis télécharge et contrôle une part des données, réglée dans `verify_percent`. S'il n'a pas
fini, il s'arrête juste avant l'exécution de la semaine suivante et le note.

Après une restauration, il s'exécute une fois avec `--snapshots` et lit à la place l'arborescence de
chaque instantané. Une sauvegarde terminée pendant la sauvegarde du cluster peut avoir des données
manquantes dans la copie restaurée, et seul ce contrôle le trouve.

## Sauvegarde et restauration

La sauvegarde du cluster contient les fichiers de l'état du module et le volume `kopia-repository`.
La liste est dans [state-include.conf](../../imageroot/etc/state-include.conf). L'admin peut laisser
le dépôt de côté. En mode S3, il n'y est jamais, puisqu'il est dans le bucket.

Avant la sauvegarde, `bin/module-dump-state` fait trois choses :

1. Il réécrit `state-exclude.conf`, pour inclure le dépôt ou le laisser de côté. NS8 n'a pas d'option
   pour cela.
2. Il enregistre les politiques des machines et des dossiers dans `policies.json`. Elles sont dans le
   dépôt, et sans elles un poste n'a rien à sauvegarder.
3. Il met la maintenance de Kopia en pause quand le dépôt est dans la sauvegarde. La maintenance
   supprime des fichiers, ce qui casserait la copie. Les machines peuvent continuer leurs sauvegardes :
   elles ne font qu'ajouter des fichiers.

Après la sauvegarde, `bin/module-cleanup-state` reprend la maintenance. Si la sauvegarde a échoué,
`kopia-check` la reprend au bout de 24 heures.

Une restauration ramène l'état et le dépôt, puis `kopia-apply-config` recrée les comptes des machines.
Si le dépôt n'était pas dans la sauvegarde, il importe aussi les politiques enregistrées. Les machines
se reconnectent sans aucun changement.

Une restauration ou un clone garde le port client de sa source. Si une autre instance du nœud utilise
ce port, la nouvelle reste arrêtée. En mode S3, elle reste toujours arrêtée, comme expliqué dans
[Mode S3](#mode-s3).

## Actions

Chaque action vérifie son entrée avec le `validate-input.json` placé à côté d'elle, quand elle en
attend une. Les paramètres sont dans
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

| Action | Rôle |
| --- | --- |
| **Module** | |
| `create-module` | créer les mots de passe et le certificat du module |
| `configure-module` | enregistrer les paramètres, créer ou connecter le dépôt, démarrer le serveur |
| `get-configuration` | donner les paramètres, jamais un mot de passe |
| `get-health` | donner l'état du serveur, du disque, du bucket S3 et du dernier contrôle d'intégrité |
| `send-test-mail` | envoyer un mail de test |
| `restore-module`, `clone-module` | démarrer l'instance restaurée ou clonée, ou la laisser arrêtée |
| `destroy-module` | fermer le port client dans le pare-feu |
| **Machines** | |
| `list-clients` | lister les machines avec leur état, leur dernière sauvegarde, leur taille et leurs erreurs |
| `add-client` | créer une machine et donner sa commande d'enrôlement |
| `reset-client-password` | donner un nouveau mot de passe et une nouvelle commande d'enrôlement |
| `get-client-enrollment` | donner l'URL, l'empreinte et l'identité, sans le mot de passe |
| `set-client-owner` | changer le mail du propriétaire |
| `count-snapshots` | compter les instantanés restants sous un nom, avant de le réutiliser |
| `remove-client` | supprimer le compte, et ses instantanés si on le demande |
| **Dossiers** | |
| `list-client-folders` | lister les dossiers d'une machine avec leur état, leur dernière sauvegarde et leurs erreurs |
| `add-client-folder` | ajouter un dossier à sauvegarder |
| `disable-client-folder` | arrêter les sauvegardes d'un dossier et garder ses instantanés |
| `enable-client-folder` | les reprendre |
| `set-client-excludes` | définir ce qu'un dossier laisse hors de ses sauvegardes |
| `remove-client-folder` | supprimer un dossier et tous ses instantanés |
