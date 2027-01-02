# Benutzerhandbuch

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · **Deutsch**

Dieses Handbuch ist für die Person, die einen Rechner nutzt, der auf den Kopia-Server
gesichert wird. Ihr Administrator gibt Ihnen einen Registrierungsbefehl und diese Seite.

Ihr Rechner sichert selbst auf den Server, in einem festen Intervall, solange Kopia läuft. Sie
sehen nur Ihre eigenen Backups. Niemand sonst, der den Server nutzt, kann sie sehen, außer
dem Administrator.

## Den Registrierungsbefehl ausführen

Führen Sie den Befehl einmal aus, als Sie selbst angemeldet, in Ihrer eigenen Sitzung. Führen
Sie ihn nicht als Administrator, root oder SYSTEM aus: Das Backup würde für ein anderes Konto
eingerichtet, und Sie würden nichts sehen.

- **Windows**: Öffnen Sie PowerShell (nicht als Administrator), fügen Sie den Befehl ein und
  drücken Sie die Eingabetaste. Er installiert KopiaUI, wenn es fehlt.
- **Linux und macOS**: Öffnen Sie ein Terminal, fügen Sie den Befehl ein und drücken Sie die
  Eingabetaste. Ist Ihre Shell fish, geben Sie zuerst `sh` ein und fügen Sie dann ein. Auf
  Debian, Ubuntu und Fedora installiert er KopiaUI, wenn es fehlt: sudo fragt nach Ihrem
  Passwort. Auf macOS installiert er KopiaUI mit Homebrew, wenn Homebrew vorhanden ist.
  Andernfalls installieren Sie zuerst KopiaUI, von
  <https://kopia.io/docs/installation/#macos-gui-installer>.
  Wenn Sie auf Linux sudo nicht verwenden dürfen, bricht der Befehl mit einer Meldung ab. Bitten
  Sie den Administrator Ihres Computers, das Paket `kopia-ui` zu installieren, und führen Sie
  den Befehl dann erneut mit Ihrem eigenen Konto aus.

Der Befehl enthält ein Passwort. Senden Sie ihn niemals an jemanden. Alle, die ihn haben,
können Ihre Backups lesen. Das Passwort bleibt im Verlauf Ihres Terminals. Falls jemand
anderes es gelesen haben könnte, bitten Sie Ihren Administrator, es zurückzusetzen.

## KopiaUI laufen lassen

Auf einem Desktop erstellt KopiaUI die Backups. Ohne KopiaUI kein Backup.

KopiaUI läuft im Infobereich, bei den kleinen Symbolen neben der Uhr. Nach der Registrierung
startet es versteckt: Klicken Sie auf sein Symbol, um es zu öffnen. Das Skript schaltet
**Launch At Startup** (beim Start ausführen) im Menü des Symbols ein, damit KopiaUI nach jeder
Anmeldung wieder startet. Lassen Sie die Option eingeschaltet. Auf Windows kann sich das
Symbol hinter dem Pfeil `^` neben der Uhr verbergen.

Ihr Administrator wählt die zu sichernden Ordner aus. KopiaUI zeigt sie bei der nächsten
Aktualisierung an, innerhalb von 4 Stunden. Um sie sofort zu sehen, öffnen Sie KopiaUI:
Klicken Sie im Menü des Symbols auf die erste Zeile, **API Server** (API-Server). Klicken Sie
auf der Registerkarte **Snapshots** oben rechts auf die Schaltfläche zum Aktualisieren. Wenn
Sie selbst auf **New Snapshot** (Neuer Snapshot) klicken, wird Ihnen der Zugriff verweigert.
Das ist so vorgesehen: Bitten Sie Ihren Administrator, den Ordner hinzuzufügen.

KopiaUI sichert jeden Ordner nach seinem eigenen Zeitplan, angezeigt unter **Next Snapshot**
(Nächster Snapshot). Um einen Ordner sofort zu sichern, klicken Sie in seiner Zeile auf
**Snapshot Now** (Jetzt Snapshot erstellen).

Ein Rechner, der schläft oder ausgeschaltet bleibt, erstellt kein Backup. Ein Laptop sichert
von überall aus, wo er den Server erreicht, auch zu Hause. Ihr Administrator erhält eine
E-Mail, wenn ein Ordner Ihres Rechners seit einigen Tagen nicht gesichert wurde, und
vielleicht erhalten Sie zuerst eine.

Die E-Mail listet die verspäteten Ordner mit dem Datum ihres letzten Backups auf. Schalten
Sie den Rechner ein, verbinden Sie ihn mit dem Netzwerk und lassen Sie KopiaUI laufen. Wenn
ein aufgeführter Ordner auf Ihrem Rechner nicht mehr existiert, sagen Sie es Ihrem
Administrator: Der Ordner bleibt verspätet, bis der Administrator ihn entfernt.
Wenn der Backup-Server selbst anhält oder seine Festplatte fast voll ist, erhält Ihr
Administrator darüber eine E-Mail: Sie müssen nichts tun.

Wenn in der E-Mail steht, dass ein Backup ein Datum in der Zukunft hat, geht die Uhr Ihres
Rechners falsch. Stellen Sie Datum und Uhrzeit richtig ein und informieren Sie dann Ihren
Administrator.

### Linux mit GNOME

GNOME hat keinen Infobereich, daher läuft KopiaUI, ohne dass man es öffnen kann. Ubuntu
liefert die Erweiterung AppIndicator mit, die den Infobereich zurückbringt. Auf Fedora, Debian
und anderen GNOME-Systemen installieren und aktivieren Sie sie:

```sh
sudo dnf install gnome-shell-extension-appindicator   # Fedora, Rocky
sudo apt install gnome-shell-extension-appindicator   # Debian
# log out and back in, GNOME Shell only sees new extensions in a new session
gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com
```

### macOS

macOS verbietet Apps, geschützte Ordner im Home-Verzeichnis zu lesen (Mail, Nachrichten,
Safari, Teile von `~/Library` sowie Schreibtisch oder Dokumente, wenn iCloud sie
synchronisiert), bis sie **Full Disk Access** (Festplattenvollzugriff) erhalten. Ohne diesen
Zugriff lassen Backups diese Ordner aus oder enden mit Fehlern. Jedes Backup-Werkzeug außer
Time Machine benötigt diese Berechtigung.

1. Öffnen Sie System Settings, Privacy & Security, Full Disk Access (Systemeinstellungen,
   Datenschutz & Sicherheit, Festplattenvollzugriff) und aktivieren Sie **KopiaUI**.
2. Starten Sie KopiaUI neu.

Der Registrierungsbefehl sorgt bereits dafür, dass KopiaUI bei jeder Anmeldung startet.

### Linux-Server

Melden Sie sich als Sie selbst über SSH oder an der Konsole an, bevor Sie das Skript einfügen,
nicht mit `su` oder `sudo -u`: Der Timer benötigt eine systemd-Benutzersitzung. Das Skript
für Linux-Server sichert Ihr ganzes Home-Verzeichnis mit einem systemd-Benutzer-Timer,
`kopia-snapshot.timer`. Es aktiviert Lingering, damit der Timer nach dem Abmelden
weiterläuft. Wenn das Skript es nicht aktivieren kann, bitten Sie root,
`loginctl enable-linger <user>` auszuführen. Prüfen Sie den Timer mit:

```sh
systemctl --user list-timers kopia-snapshot.timer
```

Der Timer sichert nur Ihr Home-Verzeichnis. Wenn Ihr Administrator einen anderen Ordner
hinzufügt, wird dieser nicht gesichert und gilt als verspätet. Fragen Sie Ihren
Administrator, wie Sie ihn sichern.

## Dateien auslassen

Ihr Administrator kann für Sie einen Ordner auslassen, zum Beispiel `C:\Users\anna\Videos`:
Fragen Sie einfach. Sie können es auch selbst tun. Legen Sie eine `.kopiaignore`-Datei in
einen gesicherten Ordner oder in einen beliebigen Ordner darunter. Sie enthält eine Regel pro
Zeile, in der gitignore-Syntax:

```
*.iso
Downloads/
/Videos/
```

`*.iso` überspringt jede `.iso`-Datei, `Downloads/` überspringt jeden Ordner namens
`Downloads`, und `/Videos/` überspringt nur den Ordner `Videos` auf der obersten Ebene. Die
Datei gilt für ihren Ordner und alles darin. Wenn Ihr Administrator
`C:\Users\anna\Documents` sichert, gehört die Datei in diesen Ordner `Documents`, nicht in
`C:\Users\anna`.

Sie wirkt nur auf die nächsten Backups. Bereits gespeicherte Dateien bleiben eine Weile in den
älteren Backups.

## Dateien wiederherstellen

Öffnen Sie in KopiaUI **Snapshots**, wählen Sie einen Ordner und dann ein Datum. **Restore**
(Wiederherstellen) kopiert Dateien zurück. **Mount** (Einbinden) öffnet das Backup als Ordner,
sodass Sie Dateien mit Ihrem Dateimanager herauskopieren können.

Stellen Sie immer in einen neuen Ordner wieder her, niemals in einen vorhandenen. Kopia setzt
den obersten Ordner einer Wiederherstellung auf schreibgeschützt und datiert ihn auf 1970
(kopia/kopia#4324). Die Dateien darin behalten ihre Berechtigungen und Daten. Bei einer
Wiederherstellung in `~/Images` würde auch Ihr `~/Images` schreibgeschützt.

Um einen normalen Ordner zu erhalten, wählen Sie eine dieser Möglichkeiten:

- Binden Sie das Backup mit **Mount** ein und kopieren Sie das Benötigte mit Ihrem
  Dateimanager. Kopierte Ordner sind normale Ordner.
- Stellen Sie in eine ZIP-Datei wieder her: Geben Sie ein Ziel an, das auf `.zip` endet, etwa
  `~/restore-photos.zip`, und entpacken Sie die Datei dann mit Ihrem Dateimanager.
- Deaktivieren Sie **Restore Permissions** (Berechtigungen wiederherstellen) in den Optionen
  der Wiederherstellung. Der Ordner kann geändert werden, und die Dateien sind dann nur für
  Sie lesbar.
- Stellen Sie wie gewohnt wieder her und machen Sie den Ordner dann wieder beschreibbar:
  `chmod u+w ~/restore-photos`.

Von der Befehlszeile aus:

```sh
kopia snapshot list
kopia snapshot restore <snapshot id> /path/to/restore
```

## Neuer Computer

Wenn Ihr Computer ersetzt oder neu installiert wird, bitten Sie Ihren Administrator um einen
neuen Befehl.

Das neue Skript startet KopiaUI neu, wenn es läuft, damit es das neue Passwort übernimmt. Auf
Windows, Debian, Ubuntu und Fedora installiert es KopiaUI außerdem, wenn es fehlt. Führen Sie
es aus, und Ihre alten Backups erscheinen wieder in KopiaUI.
