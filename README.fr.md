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

## Tests

Les tests Robot Framework de [tests/](tests/) s'exécutent en CI sur un nœud NS8 neuf, un
fichier par thème. Le nœud installe et configure le module, puis joue le rôle de son propre
client : il exécute le script d'enrôlement de poste dans un conteneur kopia, sauvegarde 150M de
données aléatoires et les restaure avec une somme de contrôle. Les tests vérifient aussi qu'une
machine ne peut pas supprimer ses instantanés, que le serveur applique la rétention, que chaque
motif exclu intégré ignore bien ses fichiers dans un instantané réel, que les erreurs de
lecture sont signalées. Ils contrôlent aussi les dossiers d'une machine, la réinitialisation du
mot de passe et la sortie d'enrôlement scellée. Une seconde instance fonctionne en mode S3 avec un serveur RustFS
local : sauvegarde et restauration à travers le bucket, le verrouillage du type de stockage, les
mauvaises clés et un bucket injoignable. Une dernière suite sauvegarde les deux instances avec
la sauvegarde du cluster, les supprime et les restaure : l'instance locale démarre seule,
l'instance S3 attend à l'arrêt, même après une mise à jour, jusqu'à l'enregistrement de ses
paramètres. Les modules sont ensuite supprimés.

La CI exécute la suite deux fois. Le scénario d'installation part de l'image testée. Le
scénario de mise à jour installe la version publiée dans la forge stephdl, sauvegarde une
machine avec elle, la met à jour vers l'image testée, et vérifie que les paramètres, le compte
de la machine, son dossier et son instantané survivent avant que le reste de la suite
s'exécute.

Le script pour serveur Linux n'est pas couvert : sa minuterie utilisateur systemd a besoin
d'une vraie session de connexion. Testez-le à la main sur une machine Linux.

### Vérifications

`.github/workflows/checks.yml` exécute trois jobs sur chaque pull request et chaque push vers
main. Les tests unitaires s'exécutent aussi à chaque push avant la construction de l'image :
quand l'un d'eux échoue, aucune image n'est publiée. Les workflows contiennent les versions des
outils, que Renovate suit. Pour lancer les vérifications à la main :

```
# Shell and Python lint: the scripts are found by their shebang
pip install shellcheck-py ruff
git grep -lIE '^#!.*(ba)?sh( |$)' | xargs shellcheck
git grep -lIE '^#!.*python' | xargs ruff check .

# UI lint, on Node 26
(cd ui && yarn install --immutable && yarn lint --no-fix --max-warnings 0)

# Unit tests, on Python 3.11
pip install pytest
pytest tests/unit
```

Les tests unitaires de [tests/unit/](tests/unit/) exécutent le véritable `kopia-check` avec de
fausses données Kopia et de faux mails. Robot ne les lit pas.
`test_restart.py` exécute `kopia-restart-server` et `update-module.d/20restart` avec de faux
`systemctl` et `runagent`.

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais,
portugais du Brésil et basque, dans `ui/public/i18n/<lang>/translation.json`. Ce README et les
pages de `docs/` sont traduits en français, espagnol, italien et allemand, dans
`README.<lang>.md` et `docs/<lang>/`.
