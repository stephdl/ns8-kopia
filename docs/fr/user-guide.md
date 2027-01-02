# Guide de l'utilisateur

[English](../user-guide.md) · **Français** · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Ce guide s'adresse à la personne qui utilise une machine sauvegardée sur le serveur Kopia.
Votre administrateur vous fournit une commande d'enrôlement et cette page.

Votre machine se sauvegarde toute seule sur le serveur, à intervalle fixe, tant que Kopia
fonctionne. Vous ne voyez que vos propres sauvegardes. Aucun autre utilisateur du serveur ne
peut les voir, à l'exception de l'administrateur.

## Exécuter la commande d'enrôlement

Exécutez la commande une seule fois, connecté avec votre compte, dans votre propre session. Ne
l'exécutez pas en administrateur, root ou SYSTEM : la sauvegarde serait configurée pour un autre
compte et vous ne verriez rien.

- **Windows** : ouvrez PowerShell (pas en administrateur), collez la commande et appuyez sur
  Entrée. Elle installe KopiaUI quand il manque.
- **Linux et macOS** : ouvrez un terminal, collez la commande et appuyez sur Entrée. Si votre
  shell est fish, tapez d'abord `sh`, puis collez. Sur Debian, Ubuntu et Fedora, elle installe
  KopiaUI quand il manque : sudo demande votre mot de passe. Sur macOS, elle installe KopiaUI
  avec Homebrew quand Homebrew est présent. Sinon, installez d'abord KopiaUI, depuis
  <https://kopia.io/docs/installation/#macos-gui-installer>.
  Sur Linux, si vous ne pouvez pas utiliser sudo, la commande s'arrête et vous le dit. Demandez
  à l'administrateur de votre poste d'installer le paquet `kopia-ui`, puis relancez la commande
  avec votre propre compte.

La commande contient un mot de passe. Ne l'envoyez jamais à personne. Toute personne qui la
possède peut lire vos sauvegardes. Le mot de passe reste dans l'historique de votre terminal.
Si quelqu'un d'autre a pu le lire, demandez à votre administrateur de le réinitialiser.

## Laisser KopiaUI en marche

Sur un poste de travail, c'est KopiaUI qui effectue les sauvegardes. Sans KopiaUI, pas de
sauvegarde.

KopiaUI vit dans la zone de notification, les petites icônes à côté de l'horloge. Après
l'enrôlement, il démarre masqué : cliquez sur son icône pour l'ouvrir. Le script active
**Launch At Startup** (lancer au démarrage) dans le menu de l'icône. KopiaUI redémarre donc
après chaque ouverture de session. Laissez cette option activée. Sous Windows, l'icône peut se
cacher derrière la flèche `^` à côté de l'horloge.

Votre administrateur choisit les dossiers à sauvegarder. KopiaUI les affiche à son prochain
rafraîchissement, dans les 4 heures. Pour les voir immédiatement, ouvrez KopiaUI : dans le menu
de l'icône, cliquez sur la première ligne, **API Server** (serveur d'API). Dans l'onglet
**Snapshots** (instantanés), cliquez sur le bouton de rafraîchissement, en haut à droite. Si
vous cliquez vous-même sur **New Snapshot** (nouvel instantané), vous obtenez un accès refusé.
C'est normal : demandez à votre administrateur d'ajouter le dossier.

KopiaUI sauvegarde chaque dossier selon sa propre planification, affichée sous
**Next Snapshot** (prochain instantané). Pour sauvegarder un dossier tout de suite, cliquez sur
**Snapshot Now** (instantané maintenant) sur sa ligne.

Une machine en veille ou éteinte n'effectue aucune sauvegarde. Un portable se sauvegarde depuis
n'importe quel endroit d'où il peut joindre le serveur, y compris à la maison. Votre
administrateur reçoit un mail quand un dossier de votre machine n'a pas été sauvegardé depuis
quelques jours, et il se peut que vous en receviez un d'abord.

Le mail liste les dossiers en retard, avec la date de leur dernière sauvegarde. Allumez la
machine, connectez-la au réseau et laissez KopiaUI en marche. Si un dossier de la liste
n'existe plus sur votre machine, prévenez votre administrateur : il reste en retard jusqu'à ce
que l'administrateur le retire.
Si le serveur de sauvegarde lui-même s'arrête, ou si son disque est presque plein, votre
administrateur reçoit un mail à ce sujet : vous n'avez rien à faire.

Si le mail indique qu'une sauvegarde est datée du futur, l'horloge de votre machine est mal
réglée. Réglez la date et l'heure correctes, puis prévenez votre administrateur.

### Linux avec GNOME

GNOME n'a pas de zone de notification. KopiaUI fonctionne donc sans aucun moyen de l'ouvrir.
Ubuntu fournit l'extension AppIndicator qui rétablit la zone de notification. Sur Fedora,
Debian et les autres systèmes GNOME, installez-la et activez-la :

```sh
sudo dnf install gnome-shell-extension-appindicator   # Fedora, Rocky
sudo apt install gnome-shell-extension-appindicator   # Debian
# log out and back in, GNOME Shell only sees new extensions in a new session
gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com
```

### macOS

macOS empêche les applications de lire les dossiers protégés du répertoire personnel (Mail,
Messages, Safari, certaines parties de `~/Library`, et Bureau ou Documents quand iCloud les
synchronise) tant qu'elles n'ont pas **Full Disk Access** (accès complet au disque). Sans lui,
les sauvegardes ignorent ces dossiers ou se terminent avec des erreurs. Tous les outils de
sauvegarde, sauf Time Machine, ont besoin de cette autorisation.

1. Ouvrez System Settings, Privacy & Security, Full Disk Access (Réglages Système,
   Confidentialité et sécurité, Accès complet au disque), et activez **KopiaUI**.
2. Redémarrez KopiaUI.

La commande d'enrôlement fait déjà démarrer KopiaUI à chaque ouverture de session.

### Serveur Linux

Connectez-vous avec votre compte par SSH ou sur la console avant de coller le script, et non
avec `su` ou `sudo -u` : la minuterie a besoin d'une session utilisateur systemd. Le script
pour serveur Linux sauvegarde l'ensemble de votre répertoire personnel avec une minuterie
utilisateur systemd, `kopia-snapshot.timer`. Il active le lingering. La minuterie continue donc
de fonctionner après votre déconnexion. Si le script ne peut pas l'activer, demandez à root
d'exécuter `loginctl enable-linger <user>`. Vérifiez la minuterie avec :

```sh
systemctl --user list-timers kopia-snapshot.timer
```

La minuterie ne sauvegarde que votre répertoire personnel. Si votre administrateur ajoute un
autre dossier, il n'est pas sauvegardé et passe en retard. Demandez à votre administrateur
comment le sauvegarder.

## Exclure des fichiers

Votre administrateur peut exclure un dossier pour vous, comme `C:\Users\anna\Videos` : il suffit
de le demander. Vous pouvez aussi le faire vous-même. Placez un fichier `.kopiaignore` dans un
dossier sauvegardé, ou dans n'importe quel dossier en dessous. Il contient une règle par ligne,
dans la syntaxe gitignore :

```
*.iso
Downloads/
/Videos/
```

`*.iso` ignore tous les fichiers `.iso`, `Downloads/` ignore tous les dossiers nommés
`Downloads`, et `/Videos/` ignore seulement le dossier `Videos` à la racine. Le fichier
s'applique à son dossier et à tout son contenu. Quand votre administrateur sauvegarde
`C:\Users\anna\Documents`, le fichier va dans ce dossier `Documents`, et non dans
`C:\Users\anna`.

Il ne s'applique qu'aux sauvegardes suivantes. Les fichiers déjà enregistrés restent quelque
temps dans les anciennes sauvegardes.

## Restaurer des fichiers

Dans KopiaUI, ouvrez **Snapshots**, choisissez un dossier, puis une date. **Restore**
(restaurer) recopie les fichiers. **Mount** (monter) ouvre la sauvegarde comme un dossier. Vous
pouvez ainsi en copier des fichiers avec votre gestionnaire de fichiers.

Restaurez toujours dans un nouveau dossier, jamais dans un dossier existant. Kopia met le
dossier racine d'une restauration en lecture seule et le date de 1970 (kopia/kopia#4324). Les
fichiers à l'intérieur gardent leurs permissions et leurs dates. En restaurant dans
`~/Images`, votre `~/Images` passerait lui aussi en lecture seule.

Pour obtenir un dossier normal, choisissez l'une de ces méthodes :

- Montez la sauvegarde avec **Mount** et copiez ce dont vous avez besoin avec votre
  gestionnaire de fichiers. Les dossiers copiés sont normaux.
- Restaurez dans un fichier ZIP : saisissez une destination qui se termine par `.zip`, comme
  `~/restore-photos.zip`, puis extrayez-le avec votre gestionnaire de fichiers.
- Décochez **Restore Permissions** (restaurer les permissions) dans les options de
  restauration. Le dossier peut être modifié, et les fichiers ne sont alors lisibles que par
  vous.
- Restaurez comme d'habitude, puis rendez le dossier à nouveau accessible en écriture :
  `chmod u+w ~/restore-photos`.

Depuis la ligne de commande :

```sh
kopia snapshot list
kopia snapshot restore <snapshot id> /path/to/restore
```

## Nouvel ordinateur

Quand votre ordinateur est remplacé ou réinstallé, demandez une nouvelle commande à votre
administrateur.

Le nouveau script redémarre KopiaUI s'il fonctionne. Il prend ainsi le nouveau mot de passe.
Sous Windows, Debian, Ubuntu et Fedora, il installe aussi KopiaUI quand il manque. Exécutez-le,
et vos anciennes sauvegardes réapparaissent dans KopiaUI.
