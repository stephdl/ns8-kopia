# ns8-kopia

[English](README.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Un serveur de dépôt [Kopia](https://kopia.io) pour [NethServer 8](https://github.com/NethServer/ns8-core).
Vos machines Windows, Linux et macOS se sauvegardent sur NS8 avec le client Kopia ou KopiaUI.
Le module ajoute ce qui manque à Kopia : des comptes de machine gérés depuis l'interface, des
politiques de sauvegarde centralisées, un état par machine et des alertes par mail quand une
machine ne sauvegarde plus.

Une instance sert une seule entreprise : des ACL séparent les machines à l'intérieur d'un même
dépôt. N'exécutez plusieurs instances sur un nœud que pour héberger plusieurs clients, chacune
avec son propre dépôt, mot de passe, disque et port.

```mermaid
flowchart LR
    M["Machines<br/>KopiaUI or kopia CLI"] -- "HTTPS gRPC :51515<br/>pinned certificate" --> K
    A[Admin browser] -- "https://host/" --> T["Traefik :443"] --> K
    subgraph NS8["NS8 node"]
        T
        K["Kopia server<br/>rootless pod"] --- V[("repository<br/>in the module backup")]
    end
```

Les machines se connectent directement à Kopia sur son propre port, 51515 par défaut, sans
passer par Traefik. Chaque machine a son propre compte et ne voit que ses propres instantanés.
Elle ne peut ni les supprimer ni modifier ses politiques. L'administrateur choisit ce que
chaque poste sauvegarde.

## Documentation

- [Guide de l'administrateur](docs/fr/admin-guide.md) : configurer le module, enrôler des
  machines, alertes, sauvegarde et restauration, dépannage.
- [Guide de l'utilisateur](docs/fr/user-guide.md) : pour la personne qui utilise la machine.
  Lancer le script, laisser KopiaUI en marche, exclure des fichiers, restaurer.
- [Architecture](docs/fr/architecture.md) : réseau, état du module, contrôle d'accès, minuteries
  et actions.
- [Développement](docs/fr/development.md) : tests, lint et traductions.

## Démarrage rapide

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

La commande renvoie le nom de l'instance, par exemple `kopia1`. Remplissez ensuite la page
Paramètres, ou exécutez :

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "admin_password": "Admin-pass-2026"}'
```

Let's Encrypt exige pour `host` un nom de domaine public valide, qui pointe vers le nœud. Ne
mettez `lets_encrypt` à `true` que dans ce cas, sinon la demande de certificat échoue.

Le mot de passe du dépôt est généré à l'installation et conservé dans la sauvegarde du module,
à côté du dépôt qu'il ouvre. Toute personne qui possède le mot de passe de la sauvegarde du
cluster peut lire les sauvegardes de toutes les machines. Conservez ce mot de passe hors du
serveur, et ne le confiez qu'aux personnes autorisées à les lire.

Le dépôt fait partie de la sauvegarde du cluster par défaut. Pour garder une destination de
sauvegarde de petite taille, désactivez **Sauvegarder le dépôt avec la sauvegarde du cluster**
dans les Paramètres : la sauvegarde ne garde alors que les paramètres, les comptes des machines
et leurs dossiers, et une restauration démarre un nouvel historique. Consultez le guide de
l'administrateur.

Le dépôt peut aussi se trouver dans un bucket S3, chez un fournisseur cloud ou sur un serveur
local comme RustFS. Le nœud ne garde alors qu'un cache. Choisissez-le au premier
enregistrement des Paramètres : il ne peut plus être changé depuis l'interface ensuite. Voir
[Stockage S3](docs/fr/admin-guide.md#stockage-s3).

Choisissez l'hôte et le port client avant la première machine : ils ne peuvent pas changer tant
que des machines existent. Installez ensuite Kopia sur chaque machine et ajoutez-la sur la page
Machines, qui fournit la commande d'enrôlement à exécuter sur la machine. Voir
[Enrôler une machine](docs/fr/admin-guide.md#enrôler-une-machine).

## Limites connues

- Les profils de notification natifs de Kopia vérifient le certificat du serveur SMTP et n'ont
  aucune option pour ignorer cette vérification. Ils échouent avec un smarthost dont le
  certificat est auto-signé. Les alertes du module ne dépendent pas d'eux.
- Les actions de politique (`--before-snapshot-root-action`) ne se sont pas exécutées en mode
  serveur lors de mes tests.
- Kopia est plus jeune que restic ou Borg. De rares corruptions de dépôt ont été signalées en
  amont. La commande hebdomadaire `kopia content verify` lit la part des blobs définie dans
  Politiques, 10 % par défaut.
- Le module ne peut pas forcer une machine à sauvegarder. Il remarque seulement quand une
  machine ne le fait plus.
