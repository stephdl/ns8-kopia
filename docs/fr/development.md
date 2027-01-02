# Développement

[English](../development.md) · **Français** · [Español](../es/development.md) · [Italiano](../it/development.md) · [Deutsch](../de/development.md)

Comment tester et vérifier ns8-kopia, pour les développeurs. Le fonctionnement interne du module est
décrit dans [architecture](architecture.md).

## Tests

Les tests Robot Framework de [tests/](../../tests/) s'exécutent en CI sur un nœud NS8 neuf, un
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

Les tests unitaires de [tests/unit/](../../tests/unit/) exécutent le véritable `kopia-check` avec de
fausses données Kopia et de faux mails. Robot ne les lit pas.
`test_restart.py` exécute `kopia-restart-server` et `update-module.d/20restart` avec de faux
`systemctl` et `runagent`.

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais et
basque, dans `ui/public/i18n/<lang>/translation.json`. Le README et les pages de `docs/` sont
traduits en français, espagnol, italien et allemand, dans `README.<lang>.md` et `docs/<lang>/`.
