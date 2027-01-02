# Administratorhandbuch

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · **Deutsch**

Dieses Handbuch ist für den NS8-Administrator, der das Modul betreibt und die Rechner
registriert. Wer einen Rechner nutzt, hat ein eigenes [Benutzerhandbuch](user-guide.md). Wie
das Modul intern funktioniert, steht in der [Architektur](architecture.md).

Die Beispiele verwenden die Instanz `kopia1`.

## Installation

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `kopia1`.

Eine Instanz bedient ein Unternehmen: ACLs trennen die Rechner innerhalb eines Repositorys
voneinander. Betreiben Sie nur dann mehrere Instanzen auf einem Knoten, wenn Sie mehrere
Kunden hosten, jeden mit eigenem Repository, Passwort, Datenträger und Port.

## Seiten des Moduls

**Status** zeigt die Dienste, die Repository-Festplatte mit einem Belegungsbalken, die letzte
Integritätsprüfung und die Zustände der Rechner. Klicken Sie auf die Anzahl eines Zustands, um
die Rechner in diesem Zustand zu öffnen. Eine Warnung erscheint, wenn die Festplatte zu 85 %
voll ist und wenn die letzte Integritätsprüfung fehlgeschlagen ist oder nicht beendet wurde.
Die Warnungen zur Festplatte und zur nicht beendeten Prüfung verlinken auf die Seite
Richtlinien. Bei 85 % erhalten auch die Admin-Empfänger eine E-Mail (siehe
[Warnungen](#warnungen)).

**Rechner** listet die Rechner mit ihrem letzten Backup und ihrem Zustand. Suchen Sie nach
Name oder Besitzer und filtern Sie nach Status. Von dort aus fügen Sie einen Rechner hinzu,
setzen sein Passwort zurück, sehen seine Verbindungsdaten oder entfernen ihn.
**Besitzer bearbeiten** im Menü der Rechnerseite ändert die E-Mail-Adresse, die die erste
E-Mail erhält, wenn er nicht mehr sichert. Klicken Sie auf einen Rechner, um seine Seite zu
öffnen, auf der Sie seine Ordner wählen und festlegen, was jeder davon auslässt.

**Einstellungen** enthält den Host, Let's Encrypt für die Weboberfläche des Administrators,
den Client-Port, das Admin-Passwort und die Angabe, ob das Cluster-Backup das Repository
kopiert.

**Richtlinien** enthält die globale Richtlinie jedes Rechners (Zeitplan, Aufbewahrung,
Komprimierung, Ausschlüsse) und den Anteil der Daten, den die wöchentliche Integritätsprüfung
liest. Jedes Aufbewahrungsfeld zeigt, wie weit es zurückreicht, und eine Zusammenfassung
nennt das Alter des ältesten aufbewahrten Snapshots. Diese Zeiträume setzen einen Snapshot in
jedem Intervall voraus.

**Warnungen** enthält die Schwellwerte für Besitzer und Administrator, die Empfänger, den
Absender und die Sprache. Eine Warnung erscheint, wenn kein Admin-Empfänger gesetzt ist. Die
Testmail befindet sich in einer eigenen Kachel unter dem Formular und verwendet den
gespeicherten Absender und die gespeicherte Sprache: Speichern Sie Ihre Änderungen, bevor Sie
sie senden.

Solange der Host nicht gesetzt ist, zeigen Richtlinien und Warnungen nur einen Link zu den
Einstellungen.

Jede Seite speichert nur ihre eigenen Felder. Ein Speichern oder ein Modul-Update startet den
Server nur dann neu, wenn sich der Host, der Port, das Image, die Cache-Größe, ein Passwort,
das Zertifikat oder eine systemd-Unit des Servers geändert hat, denn ein Neustart bricht die
laufenden Backups ab. Ein Update startet außerdem einen angehaltenen Server. Das erste Update
von Version 1.5.3 oder älter startet ihn einmal neu. Wie Sie einen Server angehalten lassen,
steht unter [Einen Server absichtlich anhalten](#einen-server-absichtlich-anhalten).

## Erste Konfiguration

Füllen Sie **Einstellungen** aus, oder senden Sie von der Befehlszeile aus mindestens `host`
und `admin_password`:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "client_port": 51515, "admin_password": "Admin-pass-2026", "admin_recipients": ["it@example.org"]}'
```

Spätere Aufrufe senden nur die zu ändernden Felder. Let's Encrypt benötigt für `host` einen
gültigen öffentlichen Domainnamen, der auf den Knoten zeigt. Setzen Sie `lets_encrypt` nur
dann auf `true`, sonst schlägt die Zertifikatsanforderung fehl.

Das Repository wird bei der ersten Konfiguration angelegt. Sein Passwort wird bei der
Installation erzeugt und im Modul-Backup aufbewahrt, sodass eine Wiederherstellung es
zusammen mit dem Repository zurückbringt. Niemand muss es eintippen. Das Geheimnis, das Sie
außerhalb des Servers aufbewahren müssen, ist das Passwort des Cluster-Backups: Ohne dieses
kann kein Modul-Backup wiederhergestellt werden. Das Modul-Backup enthält das Repository und
sein Passwort zusammen. Wer das Passwort des Cluster-Backups hat, kann also die Backups aller
Rechner lesen.

Das Repository-Passwort benötigen Sie nur, um das Repository ohne NS8 zu öffnen, zum Beispiel
aus einer Kopie des Volumes. Lesen Sie es auf dem Knoten aus:

```sh
runagent -m kopia1 grep KOPIA_PASSWORD secrets/kopia.env
```

Es ändert sich nie. Gelangt es nach außen, installieren Sie eine neue Instanz und registrieren
Sie die Rechner erneut.

Wählen Sie den Host und den Client-Port vor dem ersten Rechner. Beide stehen in der URL jedes
registrierten Rechners, daher verweigert das Modul ihre Änderung, solange Rechner existieren.

Der Benutzer der Weboberfläche ist immer `admin`. Die Weboberfläche von Kopia antwortet unter
`https://<host>/`.

### Netzwerk

Die Rechner verbinden sich mit dem Client-Port, standardmäßig 51515, nicht mit 443. Das Modul
öffnet ihn in der NS8-Firewall. Steht der Server hinter NAT, leiten Sie diesen Port am Router
weiter. Die Rechner verbinden sich nur ausgehend. Öffnen Sie dort also nichts. Ein Laptop in
einem Netzwerk, das nur 80 und 443 erlaubt, kann dort nicht sichern. Er holt es später nach,
und die Warnung bei verspätetem Backup deckt die Lücke ab.

### Felder

| Feld | Seite | Standard | Erlaubte Werte |
| --- | --- | --- | --- |
| `host` | Einstellungen | | ein vollqualifizierter Name |
| `lets_encrypt` | Einstellungen | `false` | nur für die Weboberfläche des Administrators |
| `client_port` | Einstellungen | 51515, oder der nächste freie | 1024 bis 65535, frei auf dem Knoten, außerhalb von 20000 bis 45000 |
| `admin_password` | Einstellungen | | 12 bis 64 Zeichen, mit einem Großbuchstaben, einem Kleinbuchstaben, einer Ziffer und einem Symbol. Buchstaben mit Akzent und Umlaute werden abgelehnt. Ein Leerzeichen ist erlaubt, zählt aber nicht als Symbol |
| `snapshot_interval` | Richtlinien | 4 | Stunden zwischen Snapshots: 0, 1, 2, 4, 6, 8, 12 oder 24. 0 bedeutet nur manuell |
| `keep_latest`, `keep_hourly`, `keep_daily`, `keep_weekly`, `keep_monthly` | Richtlinien | 10, 48, 14, 8, 12 | 0 bis 1000 |
| `keep_annual` | Richtlinien | 2 | 0 bis 100 |
| `compression` | Richtlinien | `zstd` | `none`, `zstd`, `zstd-fastest`, `zstd-better-compression`, `s2-default`, `pgzip` |
| `excludes` | Richtlinien | keine | eine gitignore-Regel pro Zeile, zusätzlich zu den integrierten Mustern: Caches, temporäre Ordner, Papierkorb, `node_modules`, Windows-Auslagerungsdateien, während einer Sitzung gesperrte Windows-Dateien. Die integrierten Muster gelten immer, und Modul-Updates halten sie aktuell |
| `verify_percent` | Richtlinien | 10 | 0 bis 100 |
| `backup_repository` | Einstellungen | `true` | `false` hält das Repository aus dem Cluster-Backup heraus. Im S3-Modus ignoriert |
| `repository_backend` | Einstellungen | `filesystem` | `filesystem` oder `s3`, bei der ersten Konfiguration festgelegt und danach unveränderlich |
| `s3_endpoint` | Einstellungen | | Hostname des S3-Dienstes mit optionalem Port. `http://` schaltet TLS aus |
| `s3_region` | Einstellungen | leer | Buchstaben, Ziffern und Bindestriche |
| `s3_bucket` | Einstellungen | | ein vorhandener Bucket |
| `s3_prefix` | Einstellungen | leer | Ordner im Bucket. Das Modul ergänzt das abschließende `/`, wenn es fehlt |
| `s3_access_key`, `s3_secret_key` | Einstellungen | | nur schreibbar, weglassen, um die gespeicherten zu behalten |
| `s3_tls_verify` | Einstellungen | `true` | `false` überspringt die Zertifikatsprüfung |
| `s3_ca_pem` | Einstellungen | leer | PEM der Zertifizierungsstelle eines lokalen S3-Dienstes |
| `cache_size_gb` | Einstellungen | 10 | 1 bis 1000 |
| `owner_alert_hours` | Warnungen | 48 | 1 bis 8760 |
| `admin_alert_hours` | Warnungen | 96 | 1 bis 8760, größer als `owner_alert_hours` |
| `admin_recipients` | Warnungen | keine | E-Mail-Adressen |
| `alert_sender` | Warnungen | `noreply@<host>` | eine E-Mail-Adresse |
| `alert_language` | Warnungen | `en` | en, fr, it, de, es, pt, pt_BR, eu |

Das vollständige Schema steht in
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

### Integritätsprüfung

Die wöchentliche Integritätsprüfung läuft sonntags um 03:00. Sie prüft immer den Index und
dass jedes Pack existiert, lädt dann den auf der Seite Richtlinien festgelegten Anteil der
Daten herunter und prüft ihn. Bei 10 % wird das gesamte Repository innerhalb weniger Monate
erneut gelesen. Bei 0 % werden keine Daten gelesen, und eine stille Beschädigung bleibt
unbemerkt. Eine Prüfung endet nach 6 Tagen und 23 Stunden: Die Seite Status zeigt sie dann
als nicht beendet an, ohne Fehlermail, und Sie sollten den Anteil verringern.

## S3-Speicher

Standardmäßig liegt das Repository im Volume `kopia-repository`, auf der Festplatte des
Knotens. Im S3-Modus liegt es in einem Bucket, und der Knoten behält nur das Volume
`kopia-cache`. Die Rechner merken keinen Unterschied: Sie sprechen mit demselben Server, auf
demselben Port, mit demselben Zertifikat.

Wählen Sie den S3-Speicher, wenn die Festplatte des Knotens klein oder teuer zu erweitern ist, zum
Beispiel auf einem VPS, oder wenn bereits ein lokaler S3-Server den Speicher bereitstellt,
etwa RustFS, Garage, Ceph oder ein NAS.

Der Speicher wird beim ersten Speichern der Einstellungen gewählt und kann danach nicht mehr
über die Oberfläche geändert werden. Auch die S3-URL ist ausgegraut, nur die Schlüssel
bleiben änderbar. Ein neuer Bucket oder ein neues Präfix enthält kein Repository, und ein
Speichern würde die Rechner mit einem leeren Server zurücklassen, während ihre Snapshots am
alten Ort bleiben. Das Modul verweigert einen leeren Ort, sobald ein Repository existiert.
Die Daten müssen zuerst verschoben werden, wobei der Server für den letzten Durchlauf
angehalten ist.
Um ein vorhandenes Repository zu verschieben, folgen Sie
[Das Repository von Hand verschieben](#das-repository-von-hand-verschieben). Dieselben Schritte
verschieben es von einem Bucket in einen anderen: Führen Sie `sync-to s3` zum neuen Bucket
aus.

Von der Befehlszeile aus:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "admin_password": "Admin-pass-2026", "repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
```

Legen Sie den Bucket zuerst beim Anbieter an. Das Modul legt ihn nicht an. Wählen Sie einen in
derselben Region wie der Knoten: Jeder Blob jedes Backups geht über diese Verbindung. Mit
einem Präfix können sich mehrere Server einen Bucket teilen. Die Schlüssel werden in den
Geheimnissen des Moduls gespeichert und im Cluster-Backup aufbewahrt. Sie benötigen Lese-,
Schreib-, Auflistungs- und Löschrechte auf dem Bucket.

Wählen Sie in den Einstellungen **S3-Bucket, der Knoten behält nur einen Cache** und geben
Sie eine URL mit dem Host, dem Bucket und dem Ordner an, zum Beispiel
`s3.example.org/kopia-backups/kopia1`, wie im S3-Formular des Cluster-Backups. Dann die
beiden Schlüssel und die Cache-Größe. Die Region und die Zertifikatsoptionen finden Sie unter
**Erweitert**.

Geben Sie den Endpunkt des Anbieters an, dann den Bucket. Manche Konsolen zeigen auch einen
Host an, der mit dem Bucket-Namen beginnt, wie `kopia-backups.s3.rbx.io.cloud.ovh.net`:
Verwenden Sie ihn nicht, das Modul kann dort den Bucket nicht vom Host unterscheiden.

- OVHcloud: Nehmen Sie den **Endpoint** (Endpunkt) des Buckets, `s3.rbx.io.cloud.ovh.net` für
  Roubaix, und schreiben Sie `s3.rbx.io.cloud.ovh.net/kopia-backups`.
- Contabo: Die Spalte **Bucket URL** (Bucket-URL) hat bereits die richtige Form, wie
  `https://eu2.contabostorage.com/kopia-backups` für Europa. Kopieren Sie sie unverändert.

Für einen lokalen Server mit einem selbstsignierten Zertifikat fügen Sie dessen
Zertifizierungsstelle unter **Erweitert** ein.
Das Abschalten der Zertifikatsprüfung funktioniert auch, aber dann kann jeder auf dem
Übertragungsweg die Schlüssel lesen.
Ein Endpunkt, der mit `http://` beginnt, schaltet TLS aus: Verwenden Sie ihn nur in einem
vertrauenswürdigen Netzwerk.

Was Sie wissen sollten, bevor Sie den S3-Speicher wählen:

- Jedes Backup eines Rechners wird durch den Upload des Knotens begrenzt. Der Cache
  beschleunigt Lesezugriffe, keine Schreibzugriffe. Mehrere gleichzeitige erste Backups teilen
  sich dieselbe Verbindung.
- Antwortet der Bucket nicht, schlagen Backups fehl. Die Seite Status zeigt es, und die Admins
  erhalten eine E-Mail, dann eine weitere, wenn er wieder da ist.
- Eine vollständige Wiederherstellung läuft mit der Download-Geschwindigkeit des Buckets. Eine
  Datei oder ein Ordner kommt schnell zurück.
- Wartung und Integritätsprüfung lesen Blobs. Manche Anbieter berechnen diesen Datenverkehr.
- Der Bucket enthält die einzige Kopie der Backups. Bevorzugen Sie einen Anbieter mit mehreren
  Zonen, oder aktivieren Sie die Versionierung auf dem Bucket. Object Lock wird vom Modul noch
  nicht unterstützt.
- Das Repository-Passwort öffnet den Bucket. Bewahren Sie eine Kopie außerhalb des Servers auf.
- Contabo Object Storage war zum Zeitpunkt der Erstellung dieses Textes auf etwa 80 Mbit/s
  begrenzt. Ein erstes Backup von 1 TB dauert dann etwa 30 Stunden. Prüfen Sie die aktuelle
  Grenze beim Anbieter.

Ein größerer Cache, in den Einstellungen festgelegt, bedeutet weniger Downloads aus dem
Bucket. Er liegt auf der Festplatte des Knotens. Die Seite Status zeigt die Belegung dieser
Festplatte anstelle der Repository-Festplatte, und auch die Festplatten-E-Mails der
[Warnungen](#warnungen) beziehen sich auf diese Festplatte.

### Das Repository von Hand verschieben

So verschieben Sie ein lokales Repository in einen Bucket oder zurück. Es ist dasselbe
Repository, mit derselben ID und demselben Passwort. Die Historie bleibt also erhalten, und
die Rechner brauchen kein neues Skript. Das Verschieben läuft in zwei Durchläufen, damit der Server nur
wenige Minuten angehalten ist. Ersetzen Sie `kopia1`, den Bucket und den Endpunkt durch Ihre
Werte und legen Sie die Schlüssel in die Umgebung der Befehle. Fügen Sie jedem Kopia-Befehl
die Optionen hinzu, die Ihr Dienst braucht: `--disable-tls` für einen `http://`-Endpunkt,
`--region=...` oder `--disable-tls-verification` für ein selbstsigniertes Zertifikat.

1. Kopieren Sie das Repository bei laufendem Server. Das ist der lange Teil, die Backups laufen
   weiter.

   ```sh
   runagent -m kopia1 podman exec -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       kopia-server kopia repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8
   ```

2. Halten Sie den Server und die Timer an.

   ```sh
   runagent -m kopia1 systemctl --user stop kopia-check.timer kopia-verify.timer kopia-server.service
   ```

3. Kopieren Sie, was sich seit Schritt 1 geändert hat. Das geht schnell. Führen Sie den Befehl
   in einem einmaligen Container aus, da der Server angehalten ist:

   ```sh
   runagent -m kopia1 sh -c 'podman run --rm --env-file secrets/kopia.env \
       -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       -v kopia-repository:/repo -v kopia-config:/app/config -v kopia-cache:/app/cache \
       --entrypoint kopia $KOPIA_IMAGE repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8 --delete'
   ```

4. Verbinden Sie den Server mit dem Bucket, mit demselben einmaligen Container und
   `repository connect s3 --bucket=kopia-backups --prefix=kopia1/ --endpoint=s3.example.org
   --override-username=server --override-hostname=kopia` als Befehl. Starten Sie dann den
   Server:

   ```sh
   runagent -m kopia1 systemctl --user start kopia-server.service
   ```

5. Speichern Sie die S3-Einstellungen mit den Schlüsseln. Das Modul prüft, dass der laufende
   Server den Bucket bereits verwendet, übernimmt die Änderung und startet dann die Timer
   wieder.

   ```sh
   api-cli run module/kopia1/configure-module --data '{"repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
   ```

6. Prüfen Sie die Snapshots und leeren Sie das alte Volume erst, wenn Sie dem Bucket vertrauen.

   ```sh
   runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
   ```

Der Rückweg folgt denselben Schritten mit `sync-to filesystem --path=/repo/data` und
`connect filesystem --path=/repo/data`, ohne die Schlüssel, dann ein Speichern mit
`"repository_backend": "filesystem"`. Prüfen Sie zuerst, dass auf der lokalen Festplatte
Platz für das gesamte Repository ist. Eine im S3-Modus angelegte Instanz hat noch keinen
Ordner `data` in ihrem Volume. Legen Sie ihn daher vor Schritt 1 an:

```sh
runagent -m kopia1 podman exec kopia-server mkdir -p /repo/data
```

## Einen Rechner registrieren

### 1. Den Kopia-Client installieren

Folgen Sie der Installationsanleitung von Kopia: <https://kopia.io/docs/installation/>.
Verwenden Sie nach Möglichkeit dieselbe Version wie der Server (derzeit 0.23.1).

| System | Installation | Was das Modulskript benötigt |
| --- | --- | --- |
| Windows | KopiaUI ([Anleitung](https://kopia.io/docs/installation/#windows-gui-installation)) oder `winget install -e --id Kopia.KopiaUI` | nichts: Das Skript installiert KopiaUI mit winget, wenn es fehlt. Ohne winget installieren Sie KopiaUI vorher selbst |
| Linux-Desktop | KopiaUI aus den [APT- oder RPM-Repositorys](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | nichts auf Debian, Ubuntu und Fedora: Das Skript fügt das Kopia-Repository hinzu und installiert KopiaUI mit sudo. Anderswo KopiaUI. Ist nur der Befehl `kopia` vorhanden, verwenden Sie das Skript für Linux-Server |
| Linux-Server | `kopia` aus den [APT- oder RPM-Repositorys](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | eine systemd-Benutzersitzung und Lingering (`loginctl enable-linger <user>` als root, wenn das Skript es nicht aktivieren kann). Auf Debian, Ubuntu und Fedora installiert das Skript `kopia` mit sudo, anderswo muss `kopia` im PATH liegen |
| macOS | KopiaUI ([Anleitung](https://kopia.io/docs/installation/#macos-gui-installer)) oder `brew install kopiaui` | nichts, wenn Homebrew installiert ist: Das Skript installiert KopiaUI damit. Andernfalls KopiaUI in `/Applications`. Das Skript für Linux-Server läuft nicht auf macOS |

KopiaUI und die CLI verwenden dieselbe Konfigurationsdatei, daher zeigt KopiaUI einen per
Skript registrierten Rechner an.

Der Rechner lädt das Skript von GitHub herunter, am Tag der Modulversion:
`scripts/enroll.sh` oder `scripts/enroll.ps1` in <https://github.com/stephdl/ns8-kopia>. Er
muss `raw.githubusercontent.com` erreichen und, wenn er Kopia installiert, die
Download-Server von Kopia.

### 2. Das Rechnerkonto anlegen

Klicken Sie auf der Seite **Rechner** auf **Rechner hinzufügen** und füllen Sie aus:

- **Benutzername** und **Hostname**: die Kopia-Identität des Rechners, `user@host`.
  Kleinbuchstaben, Ziffern, Punkt, Bindestrich und Unterstrich. Verwenden Sie ein Konto je
  Rechner, zum Beispiel `accounting@pc-accounting-01`.
- **E-Mail des Besitzers (optional)**: Diese Person erhält die erste E-Mail, wenn der Rechner
  nicht mehr sichert.

Klicken Sie auf **Hinzufügen**. Hat der Name noch Snapshots eines entfernten Rechners, nennt
eine Warnung deren Anzahl und Daten, und die Schaltfläche heißt dann
**Hinzufügen und Snapshots behalten**. Klicken Sie darauf, um sie dem neuen Rechner
absichtlich zu geben, oder wählen Sie einen anderen Namen.

Die Seite zeigt dann den Registrierungsbefehl mit drei Registerkarten: Windows (PowerShell),
Linux- und macOS-Desktop (Shell) und Linux-Server (Shell, für einen Rechner ohne KopiaUI).
**Kopieren Sie ihn jetzt**: Er enthält das Passwort des Rechners und wird nur einmal
angezeigt. Später zeigt **Verbindungsdaten** die URL, den Zertifikat-Fingerabdruck und die
Identität, ohne das Passwort. Um erneut ein Skript zu erhalten, setzen Sie das Passwort
zurück.

Legen Sie das Skript niemals im Klartext in einer GPO oder in Intune ab. Wer es liest, kann
die Backups dieses Rechners lesen und wiederherstellen.

### 3. Das Skript auf dem Rechner ausführen

Senden Sie das Skript zusammen mit dem [Benutzerhandbuch](user-guide.md), oder führen Sie es selbst aus.
Es muss als der Benutzer laufen, dem die Dateien gehören, in dessen Sitzung. Nicht als
Administrator, root oder SYSTEM: Die Konfiguration und das Passwort würden in einem anderen
Profil landen, und KopiaUI in der Benutzersitzung würde nichts sehen.

- Windows: Öffnen Sie PowerShell als der Benutzer, fügen Sie den Befehl ein und drücken Sie die
  Eingabetaste.
- Linux- und macOS-Desktop, Linux-Server: Öffnen Sie ein Terminal als der Benutzer, fügen Sie
  den Befehl ein und drücken Sie die Eingabetaste. Unter fish geben Sie zuerst `sh` ein und
  fügen Sie dann ein. Wenn das Skript Kopia auf Linux installiert, fragt sudo nach dem
  Passwort des Benutzers. Auf macOS verwendet es Homebrew, ohne sudo.
  Hat der Benutzer keine sudo-Rechte, installieren Sie das Paket vorher selbst: `kopia-ui` auf
  einem Desktop, `kopia` auf einem Server. Das Skript braucht dann kein sudo. Führen Sie es
  trotzdem als der Benutzer aus.
- Linux-Server: Melden Sie sich als der Benutzer über SSH oder an der Konsole an.
  `su - <user>` und `sudo -u <user>` öffnen keine systemd-Benutzersitzung, daher bricht das
  Skript mit "No systemd user session" ab, bevor es den Timer hinzufügt.

Ein fehlgeschlagener Schritt beendet den Rest des Skripts, lässt aber das Terminal offen,
sodass der Fehler auf dem Bildschirm bleibt.

Ein eingefügter Befehl bleibt im Shell-Verlauf des Benutzers, samt Passwort: PowerShell,
`~/.bash_history` oder `~/.zsh_history`. Behandeln Sie diesen Verlauf wie das Skript. Falls
er nach außen gelangt sein könnte, setzen Sie das Passwort des Rechners zurück.

Das Skript verbindet sich mit `https://<host>:<client port>`, hinterlegt den Fingerabdruck des
Modulzertifikats fest und speichert das Passwort im Schlüsselbund des Betriebssystems (oder
im Kopia-Konfigurationsordner auf Linux ohne Schlüsselbund).

Das Modulzertifikat ist selbstsigniert und 10 Jahre gültig. Die Rechner hinterlegen seinen
Fingerabdruck fest und ignorieren seine Datumsangaben, sodass sein Ablauf die Backups nicht
stoppt.

Auf einem Desktop erstellt das Skript keinen Snapshot. Das tut nur ein laufendes KopiaUI.
Das Skript beendet KopiaUI, bevor es sich verbindet, weil KopiaUI seine Einstellungen nur beim Start
liest. Dann aktiviert es **Launch At Startup** und startet KopiaUI wieder. Auf Linux ohne
grafische Sitzung startet der Benutzer KopiaUI über das Desktop-Menü. Weiter mit Schritt 4.

Auf einem Linux-Server sichert das Skript das ganze Home-Verzeichnis. Es fügt einen
systemd-Benutzer-Timer `kopia-snapshot.timer` im Intervall der Richtlinie hinzu (im manuellen
Modus keinen) und aktiviert Lingering, damit er nach dem Abmelden weiterläuft. Das Intervall
steht im Timer: Nachdem Sie es auf der Seite Richtlinien geändert haben, setzen Sie das
Passwort des Servers zurück und führen Sie das neue Skript aus.

Der Timer sichert nur das Home-Verzeichnis. Ein Ordner, den Sie auf der Seite Rechner zu einem
solchen Rechner hinzufügen, wird nie gesichert und gilt daher als verspätet. Um ihn zu
sichern, planen Sie auf dem Server selbst ein `kopia snapshot create <folder>` ein.

Volume Shadow Copy unter Windows benötigt Administratorrechte. Das Standardskript läuft als
der Benutzer und sichert die Benutzerdateien. Für ein Backup des ganzen Rechners registrieren
Sie ihn stattdessen in einer Sitzung mit erhöhten Rechten unter einem eigenen Konto.

### 4. Die Ordner eines Desktops hinzufügen

Ein Desktop kann seine Ordner nicht selbst wählen: **New Snapshot** (Neuer Snapshot) in
KopiaUI schlägt mit Zugriff verweigert fehl, weil es eine Richtlinie schreibt und ein Rechner
seine Richtlinien nur liest. Sie fügen die Ordner hinzu.

Klicken Sie auf der Seite **Rechner** auf den Rechner oder auf die Ordneranzahl in der Spalte
**Ordner**. Seine Seite listet die gesicherten Ordner und das Datum ihres letzten Snapshots.
Um einen hinzuzufügen, geben Sie seinen absoluten Pfad so ein, wie ihn der Rechner sieht,
etwa `/home/anna/Documents` oder `C:\Users\anna\Documents`, und klicken Sie auf
**Ordner hinzufügen**. Der Ordner erhält eine eigene Richtlinie, die von der globalen erbt.
Windows-Pfade behalten ihre Backslashes. Um eine Einstellung nur für diesen Ordner zu
ändern, klicken Sie auf **In Kopia bearbeiten** und melden Sie sich als `admin` an.

KopiaUI auf dem Rechner sieht den neuen Ordner bei der nächsten Aktualisierung, innerhalb von
4 Stunden, oder sofort mit der Schaltfläche zum Aktualisieren auf seiner Registerkarte
**Snapshots**. Es erstellt dann von jedem Ordner im Intervall der Richtlinie einen Snapshot,
solange es läuft. Der Server kann keinen Snapshot auf einem Rechner starten: Für einen
sofortigen klickt der Benutzer in KopiaUI neben dem Ordner auf **Snapshot Now** (Jetzt
Snapshot erstellen).

Ein neuer Ordner ist nicht sofort verspätet. Er zählt ab der ersten stündlichen Prüfung, die
ihn sieht. Der Rechner hat also die volle Frist des Besitzers, um ihn zu sichern.

Jeder Ordner zeigt, was der Server über ihn weiß, mit diesen Markierungen:

- **OK**: Der Ordner hat ein Backup und ist nicht verspätet. Ein Ordner mit Lesefehlern zeigt
  diese Markierung nicht.
- **Verspätet** und **Stark verspätet**: Das letzte Backup ist älter als die Frist des
  Besitzers oder des Administrators.
- **Nie gesichert**: Der Ordner hat noch kein Backup und ist noch nicht verspätet. Sobald er
  verspätet ist, zeigt er **Verspätet** oder **Stark verspätet**. Die Spalte
  **Letzte Sicherung** zeigt weiterhin "Nie gesichert".
- **Deaktiviert**: Der Ordner ist ausgeschaltet. Siehe **Deaktivieren** unten.
- **Uhr vorgestellt**: Der Ordner hat ein Backup mit einem Datum in der Zukunft. Siehe
  [Warnungen](#warnungen).
- Eine rote Markierung mit der Anzahl der Fehler: Das letzte Backup hat einige Dateien
  übersprungen.

Lesefehler und Verspätung werden am selben Ordner gemeinsam angezeigt. Die Seite zeigt
außerdem eine Warnung über der Tabelle, wenn bei einem Ordner die Uhr vorgestellt ist.

Jeder Ordner hat ein Menü mit diesen Einträgen:

- **Fehler anzeigen**: nur, wenn der letzte Snapshot des Ordners einige Dateien nicht lesen
  konnte. Der Eintrag listet ihre Pfade und den Grund auf, einschließlich der von einer
  Richtlinie ignorierten Fehler. Siehe [Warnungen](#warnungen), was damit zu tun ist. In dieser
  Liste nimmt **Ausschließen** einen Pfad aus den nächsten Backups aus, **Alle ausschließen**
  alle aufgelisteten Pfade.
- **In Kopia bearbeiten**: eine Einstellung nur für diesen Ordner ändern.
- **Deaktivieren**: Der Rechner sichert den Ordner nicht mehr, und dieser zeigt
  **Deaktiviert**. Seine Snapshots bleiben wiederherstellbar und verfallen mit der
  Aufbewahrung. Ein deaktivierter Ordner ist nie verspätet. Ein Rechner, dessen Ordner alle
  deaktiviert sind, zeigt auf den Seiten Rechner und Status **Deaktiviert**. Bei einem
  deaktivierten Ordner wird der Eintrag zu **Aktivieren**, was ihn wieder sichert. Der Ordner
  erhält dann wieder die volle Frist des Besitzers, bevor er verspätet ist.
- **Entfernen**: Seine Snapshots und seine Richtlinie werden gelöscht, und der Rechner vergisst
  den Ordner. Die Wartung gibt den Platz innerhalb von ein oder zwei Tagen frei. Dies kann
  nicht rückgängig gemacht werden. KopiaUI behält seine alte Ordnerliste bis zur nächsten
  Aktualisierung: Ein davor erstellter Snapshot bringt den Ordner zurück. Um sicherzugehen,
  deaktivieren Sie den Ordner zuerst, lassen Sie den Rechner aktualisieren und entfernen Sie
  ihn dann.

Nur die Richtlinie in der Kopia-Weboberfläche zu löschen, stoppt die Backups nicht: KopiaUI
erstellt weiter Snapshots von jedem Ordner, der bereits einen Snapshot hat. Der Rechner
übernimmt eine Entfernung bei seiner nächsten Aktualisierung, wie bei einem hinzugefügten
Ordner.

Das Modul öffnet den Richtlinien-Editor über dessen URL, weil das Policies-Formular der
Kopia-Weboberfläche in Kopia 0.23.1 Ziele der Form `user@host:/path` ablehnt
(kopia/kopia#5815).

Ein auf dem Rechner gelöschter Ordner bleibt hier bestehen und gilt als verspätet: Der Server
kann ihn nicht von einem Ordner unterscheiden, der nicht mehr gesichert wird. Deaktivieren
oder entfernen Sie ihn auch hier.

Sichern Sie wichtige Ordner, etwa einen gemeinsamen Buchhaltungsordner, von einem Server aus,
nicht von einem Benutzerrechner. Der Benutzer eines Desktops kann KopiaUI beenden oder Ordner
ausschließen.

### 5. Prüfen

Der Rechner zeigt auf der Seite Rechner **Nie gesehen** bis zu seinem ersten Snapshot, danach
**OK**. Ein Ordner zeigt **OK** nur, wenn er ein Backup hat, keine Lesefehler hat und nicht
verspätet ist.
Der Administrator sieht die Snapshots aller Rechner in der Kopia-Weboberfläche unter
`https://<host>/`.

## Dateien und Ordner ausschließen

Ein Ausschluss ist eine Regel, die Kopia anweist, bestimmte Dateien oder Ordner zu
überspringen. Während eines Snapshots durchläuft Kopia den Ordner. Passt ein Name auf eine
Regel, wird er übersprungen, bei einem Ordner mit allem darin. Die Regeln verwenden die
gitignore-Syntax, eine Regel pro Zeile:

- `*.iso` überspringt jede `.iso`-Datei, überall;
- `Downloads/` überspringt jeden Ordner namens `Downloads`, auf jeder Ebene;
- `/Downloads/` überspringt nur den Ordner `Downloads` auf der obersten Ebene des gesicherten
  Ordners;
- `**/.local/share/containers` überspringt diesen Pfad in jeder Tiefe.

Es gibt drei Möglichkeiten, etwas auszuschließen.

1. **Alle Rechner**: die Seite **Richtlinien** des Moduls. **Die integrierten Muster anzeigen**
   unter dem Feld **Ausgeschlossene Muster** listet die Regeln auf, die das Modul immer
   anwendet, darunter `repository.config.kopia-password`, die Datei, in der ein Linux-Client
   sein Passwort speichert. Die Liste ist schreibgeschützt, und Modul-Updates halten sie
   aktuell. Eine integrierte Regel kann nicht abgeschaltet werden. Fügen Sie eigene Regeln in
   das Feld **Ausgeschlossene Muster** ein, das anfangs leer ist. Zum Beispiel überspringt
   `**/*.iso` Datenträgerabbilder.
2. **Ein Ordner**: Klicken Sie auf der Seite des Rechners auf die Ausschlüsse eines Ordners
   oder in seinem Menü auf **Ausschlüsse**. Wählen Sie **Ein Pfad in diesem Ordner** und
   geben Sie den Rest des Pfads ein, etwa `Videos` für `/home/anna/Videos`, um diese eine
   Datei oder diesen Ordner auszulassen. Oder wählen Sie
   **Ein Name oder Muster, an beliebiger Stelle in diesem Ordner**, etwa `*.iso` oder
   `node_modules`, um es in jeder Tiefe dieses Ordners zu überspringen. Die Regeln der ersten
   Möglichkeit gelten weiterhin zusätzlich. Die anderen Ordner des Rechners sind nicht
   betroffen.
3. **Auf dem Rechner**: eine `.kopiaignore`-Datei im gesicherten Ordner oder in einem
   beliebigen Ordner darunter. Sie gilt für ihren Ordner und alles darin, zusätzlich zu den
   Regeln der Seite Richtlinien. Bei einem Rechner, der `C:\Users\anna\Documents` sichert,
   gehört die Datei in diesen Ordner, nicht in das Home-Verzeichnis darüber. Dies ist für den
   Benutzer eines Rechners die einzige Möglichkeit, etwas auszuschließen, da der Rechner seine
   Richtlinien nicht ändern kann. Das [Benutzerhandbuch](user-guide.md#dateien-auslassen)
   erklärt es ihm.

Kopia addiert die Regeln der globalen Richtlinie, der Rechner- und der Ordnerrichtlinien
nicht: Die speziellste Richtlinie, die eine Liste hat, verwendet diese allein. Deshalb
schreibt das Modul die gesamte Liste in jeden Ordner mit eigenen Regeln: integrierte Regeln,
Regeln aller Rechner, dann seine eigenen. Es schreibt sie bei jedem Speichern der Seite
Richtlinien erneut.

Bearbeiten Sie nicht die Liste **Ignore Files** (Ignorierte Dateien) im Richtlinien-Editor von
Kopia, der mit **In Kopia bearbeiten** geöffnet wird: Das Modul überschreibt sie beim
nächsten Speichern. Eine dort von einer älteren Version hinzugefügte Regel wird beim ersten
Update in den Ordner übernommen, und eine für den ganzen Rechner festgelegte Regel geht an
jeden seiner Ordner. Eine solche Regel erscheint mit einer Markierung **Regel** und bleibt
genau so, wie sie war: Sie kann nur entfernt werden. Das Modul kann eine alte Regel aller
Rechner, die in einer Ordnerrichtlinie verblieben ist, nicht von einer für diesen Ordner
festgelegten unterscheiden, daher behält es sie als Regel des Ordners. Entfernen Sie sie
dort, wenn Sie sie nicht mehr wollen.

Auf Windows überspringen die Standardregeln auch Dateien, die Windows und laufende Apps
während einer Sitzung gesperrt halten. Kopia kann sie ohne Schattenkopie nicht lesen, und
diese benötigt Administratorrechte. Jeder Snapshot würde also mit Lesefehlern für diese
Dateien enden:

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

Die ersten beiden sind die Registrierungsstrukturen des Benutzers, `NTUSER.DAT` und
`UsrClass.dat`, mit ihren Protokollen. Eine Wiederherstellung bringt die Dateien des Profils
zurück, nicht seine Registrierungseinstellungen. Kopia unterscheidet beim Abgleich der Regeln
Groß- und Kleinschreibung, daher decken die eckigen Klammern beide Schreibweisen ab. Die
übrigen sind der Cache der Windows-Web-Engine, die Einstellungen und die private
Registrierung jeder Store-App, die WebView2-Daten von Store-Apps wie Teams und den Widgets,
die lokale Datenbank der Synchronisierung von Windows Mail, Kalender und Kontakte, die
Windows vom Server neu aufbaut, und das KopiaUI-Profil. Sie wirken bei einem Backup eines
Profils und von `C:\Users`.

Auf Linux überspringen die Standardregeln die Image-Layer von rootless Containern, die der
Benutzer nicht lesen kann, und den Cache von Flatpak-Apps:

```
**/.local/share/containers/storage/overlay*/
**/.local/share/containers/storage/vfs*/
**/.local/share/docker/overlay2/
**/.local/share/docker/vfs/
**/.var/app/*/cache/
```

Die Dateien der Image-Layer gehören den Benutzer-IDs der Container, sodass jeder Snapshot mit
Berechtigungsfehlern enden würde. Die Volumes von Podman und Docker bleiben im Backup, da sie
Benutzerdaten enthalten. Ein Volume, dessen Dateien einem Container-Benutzer gehören, erzeugt
weiterhin Berechtigungsfehler: Schließen Sie es auf der Seite Richtlinien aus, wenn es kein
Backup braucht. Dies sind die Standardorte in jeder Distribution. Ein mit `XDG_DATA_HOME`,
der `storage.conf` von Podman oder dem `data-root` von Docker verlegter Speicher benötigt
eine eigene Regel auf der Seite Richtlinien.

**Ignore Well-Known Cache Directories** (Bekannte Cache-Verzeichnisse ignorieren) ist
standardmäßig aktiviert: Kopia überspringt jeden Ordner, der eine Datei `CACHEDIR.TAG`
enthält.

Ein Ausschluss wirkt nur auf die nächsten Snapshots. Bereits gespeicherte Dateien bleiben in
den älteren Snapshots, bis die Aufbewahrung diese verwirft.

## Rechner verwalten

### Einen Rechner neu installieren oder ein nach außen gelangtes Skript ersetzen

Klicken Sie beim Rechner auf **Passwort zurücksetzen**, führen Sie das neue Skript darauf aus
und löschen Sie dann das Skript. Das alte Passwort funktioniert sofort nicht mehr. Die
Identität ändert sich nicht, der Rechner findet also seine alten Snapshots.

Das Skript startet ein laufendes KopiaUI neu, damit es das neue Passwort übernimmt. Das Skript
für Linux-Server braucht nichts weiter: Sein Timer liest die neue Konfiguration beim nächsten
Snapshot.

### Einen Rechner entfernen

**Entfernen** löscht das Konto. Standardmäßig bleiben seine Snapshots und Ordner im
Repository. Ein später mit demselben `user@host` hinzugefügter Rechner findet sie wieder und kann
sie wiederherstellen. So ersetzen Sie einen defekten Rechner. Aktivieren Sie
**Auch alle seine Snapshots löschen**, um stattdessen die Snapshots und die Ordner zu
löschen. Der Rechner kann das nicht selbst tun, und die Wartung gibt den Platz innerhalb von
ein oder zwei Tagen frei.

### Dateien wiederherstellen

Der Benutzer stellt aus KopiaUI oder mit dem Befehl `kopia` wieder her, siehe das
[Benutzerhandbuch](user-guide.md#dateien-wiederherstellen). Ein Rechner sieht nur seine eigenen
Snapshots. Der Administrator sieht jeden Rechner in der Kopia-Weboberfläche unter
`https://<host>/`, Benutzer `admin`, und kann von dort aus wiederherstellen.

## Warnungen

`kopia-check` läuft jede Stunde. Ohne Admin-Empfänger erhalten nur die Besitzer die
Verspätungs-E-Mails, und niemand erhält die E-Mails zu fehlgeschlagener Prüfung, Server,
Festplatte oder S3-Speicher.
Die E-Mails zu Server, Festplatte und S3-Speicher warten dann: Sie gehen bei der ersten
Prüfung hinaus, nachdem ein Admin-Empfänger gesetzt wurde, wenn das Problem noch besteht.

Jeder Ordner wird einzeln geprüft. Ein Ordner zählt ab seinem letzten Backup oder ab der
ersten Prüfung, die ihn aktiviert gesehen hat, falls diese später liegt. Ein neuer oder
wieder aktivierter Ordner erhält also die volle Frist, bevor er verspätet ist. Ein
deaktivierter Ordner zählt nie. Der am stärksten verspätete Ordner bestimmt den Zustand des
Rechners. Ein Rechner, der nie gesichert hat, zählt ab dem Tag, an dem sein Konto angelegt
wurde. Ein Desktop ohne Ordner sichert nichts, daher erhält auch er die Verspätungs-E-Mails.
Ein Rechner, dessen Ordner alle deaktiviert sind, ist nie verspätet.

| E-Mail | Betreff (Englisch) | Gesendet an | Wann |
| --- | --- | --- | --- |
| Besitzer verspätet | `Backup late: <machine>` | E-Mail-Adresse des Besitzers des Rechners | ein Ordner erreicht den Schwellwert des Besitzers (Standard 48 h) |
| Admin verspätet | `Backup late: <machine>` | Admin-Empfänger | ein Ordner erreicht den Schwellwert des Administrators (Standard 96 h) |
| Wieder normal | `Backup back to normal: <machine>` | Besitzer und Admins, jeweils nur, wenn sie eine Verspätungs-E-Mail erhalten haben | für den Besitzer ist kein Ordner mehr verspätet: ein neues Backup, oder der verspätete Ordner wurde deaktiviert oder entfernt |
| Backup mit Fehlern | `Backup with errors: <machine>` | Besitzer und Admin-Empfänger | das neueste Backup eines Ordners konnte einige Dateien nicht lesen |
| Fehler behoben | `No backup errors anymore: <machine>` | Besitzer und Admin-Empfänger | kein aktivierter Ordner hat in seinem neuesten Backup noch Fehler: ein sauberes Backup, oder der Ordner wurde deaktiviert oder entfernt |
| Prüfung fehlgeschlagen | `Backup verification failed on <host>` | Admin-Empfänger | die wöchentliche Integritätsprüfung findet Fehler |
| S3-Speicher nicht erreichbar | `S3 storage unreachable on <host>` | Admin-Empfänger | im S3-Modus kann die stündliche Prüfung den Bucket nicht lesen |
| S3-Speicher zurück | `S3 storage back on <host>` | Admin-Empfänger | der Bucket antwortet wieder |
| Server ausgefallen | `Kopia server down on <host>` | Admin-Empfänger | der Kopia-Server antwortet nicht |
| Server zurück | `Kopia server back on <host>` | Admin-Empfänger | der Server antwortet wieder |
| Festplatte fast voll | `Backup disk almost full on <host>` | Admin-Empfänger | die Festplatte des Repositorys ist zu 85 % voll |
| Festplatte wieder normal | `Backup disk back to normal on <host>` | Admin-Empfänger | diese Festplatte liegt wieder unter 80 % |
| Cache-Festplatte fast voll | `Cache disk almost full on <host>` | Admin-Empfänger | im S3-Modus ist die Festplatte des lokalen Caches zu 85 % voll |
| Cache-Festplatte wieder normal | `Cache disk back to normal on <host>` | Admin-Empfänger | diese Festplatte liegt wieder unter 80 % |
| Test | `Kopia test mail from <host>` | die auf der Seite Warnungen eingegebene Adresse | der Administrator klickt auf "Testmail senden" |

Eine Verspätungs-E-Mail listet die verspäteten Ordner mit ihrem letzten Backup, zuerst die
neuen, dann die übrigen. Die E-Mail an die Admins nennt auch die Adresse des Besitzers. Sie
zeigt höchstens 10 Ordner, dann die Anzahl der übrigen. Eine E-Mail geht hinaus, wenn ein
Ordner verspätet wird, nie eine pro Durchlauf. Wird ein weiterer Ordner verspätet, während
der Rechner noch verspätet ist, erhalten Besitzer und Admins jeweils eine neue E-Mail,
frühestens 24 Stunden nach ihrer letzten. Ein Rechner, der von der Stufe des Administrators
zur Stufe des Besitzers zurückkehrt, erhält keine E-Mail. Erreicht ein Ordner später erneut
die Stufe des Administrators, erhalten die Admins eine neue E-Mail. Nach einer E-Mail über
den ganzen Rechner, der nie gesichert hat, erhalten die bei seinem ersten Backup noch
verspäteten Ordner keine neue E-Mail.

Ein Backup, das mehr als 1 Stunde in die Zukunft datiert ist, stammt von einer falsch
gehenden Uhr auf dem Rechner. Es zählt nicht: Das Backup davor zählt, und die
Verspätungs-E-Mail nennt dies neben dem Ordner. Das dauert an, bis dieses Datum erreicht
ist. Löschen Sie diesen Snapshot also in der Kopia-Weboberfläche. Stellen Sie zuerst die Uhr
des Rechners richtig. Der Ordner zeigt auf der Rechnerseite eine Markierung
**Uhr vorgestellt**, mit einer Warnung, die dasselbe besagt.

Die erste Prüfung nach dem Update auf Version 1.6.0 oder neuer erfasst die verspäteten Ordner. Ein
Rechner, der seine Verspätungs-E-Mails bereits erhalten hat, bekommt keine neue, auch nicht
für einen Ordner, der nie gesichert wurde: Dieser zählt wie bisher ab dem letzten Backup des
Rechners oder ab seinem Erstellungsdatum. Ein Rechner mit einem verspäteten Ordner, den die
ältere Version übersehen hat, weil ein anderer Ordner rechtzeitig war, erhält seine
Verspätungs-E-Mails bei dieser Prüfung.

Besitzer und Admins sind voneinander unabhängig. Lehnt der Smarthost die Adresse des
Besitzers ab, erhalten die Admins dennoch ihre E-Mail, und umgekehrt. Eine abgelehnte E-Mail
wird bei jeder stündlichen Prüfung erneut versucht, nur für den Besitzer oder die Admins, die
sie nicht erreicht hat. Ein Besitzer, der auch Admin-Empfänger ist, erhält eine einzige
E-Mail "wieder normal". Ein Rechner ohne Adresse des Besitzers erhält die
Verspätungs-E-Mail an den Besitzer, sobald eine Adresse gesetzt ist.

Eine nur für einige Empfänger abgelehnte E-Mail erreicht die anderen trotzdem. Die
abgelehnten Adressen stehen im Protokoll von `kopia-check`, und die Admins erhalten diese
E-Mail nicht erneut. Ein Besitzer, der auch Admin-Empfänger ist, ist die Ausnahme: Wurde die
Adresse des Besitzers abgelehnt, wird der Besitzer bei der nächsten Prüfung erneut versucht.
Viele Smarthosts nehmen eine E-Mail zuerst an und weisen sie später zurück. Das Modul kann
diese Rückläufer nicht sehen: Prüfen Sie den Smarthost.

Ein Backup, das Dateien überspringt, zählt trotzdem als Backup. Eine in einem anderen Programm
geöffnete Datei, ein Ordner ohne Leserecht oder ein Mac ohne Festplattenvollzugriff erzeugen
solche Fehler. Der Rechner zeigt dann auf der Seite Rechner eine rote Fehlermarkierung anstelle
des grünen OK. Ein Zustand Verspätet oder Stark verspätet bleibt daneben. Ein Klick auf die
Markierung öffnet die Ordner des Rechners, oder direkt die Fehler, wenn nur ein Ordner welche
hat. "Fehler anzeigen" im Menü eines Ordners listet jede Datei und den Grund auf, mit einem
Suchfeld. Nur das neueste Backup jedes Ordners zählt, und ein deaktivierter Ordner zählt
nicht. Eine Datei, die bei jedem Backup fehlschlägt, hält den Rechner im Fehlerzustand, bis
sie ausgeschlossen oder repariert wird. Siehe
[Dateien und Ordner ausschließen](#dateien-und-ordner-ausschließen).

Antwortet der Kopia-Server nicht, wartet die Prüfung zuerst auf ihn, etwa 2 Minuten, sodass
ein normaler Neustart keine E-Mail auslöst. Antwortet er weiterhin nicht, erhalten die Admins
eine E-Mail. Die Prüfung betrachtet dann nichts anderes: Die Rechner, die Ordner und der
S3-Bucket behalten ihren Zustand, bis der Server wieder antwortet. Ein Server, der läuft,
aber nicht antwortet, gilt ebenfalls als ausgefallen. Die E-Mails zu Server und S3-Speicher
werden bei jeder Prüfung erneut versucht, bis eine hinausgeht. Werden nach einer solchen
E-Mail alle Admin-Empfänger entfernt, vergisst das Modul, dass sie gesendet wurde, und es geht
keine Entwarnungs-E-Mail hinaus.

Die Festplattenprüfung liest das Volume `kopia-repository`, oder im S3-Modus das Volume
`kopia-cache`. Auf einer zusätzlichen Festplatte liest sie diese. Sie läuft auch, wenn der
Server ausgefallen ist. Sie verwendet den Prozentwert, den die Seite Status anzeigt, auf eine
Dezimalstelle gerundet. Die Entwarnungs-E-Mail wartet, bis die Festplatte unter 80 % liegt,
damit eine um 85 % schwankende Festplatte nicht jede Stunde eine E-Mail auslöst. Eine
Festplatte, die die Prüfung nicht lesen kann, sendet nichts und behält ihren Zustand. Die
Festplatten-E-Mails werden wie die Server-E-Mails bei jeder Prüfung erneut versucht, bis eine
hinausgeht. Es geht keine Erinnerung hinaus, solange die Festplatte voll bleibt: Die Prüfung
protokolliert es stattdessen jede Stunde.

E-Mails gehen über den Smarthost des Clusters, in der auf der Seite Warnungen gewählten
Sprache. Ohne Smarthost geht keine E-Mail hinaus, und die Zustände bleiben auf den Seiten
Rechner und Status sichtbar.

### Einen Server absichtlich anhalten

Ein von Hand mit `systemctl --user stop` angehaltener Server erhält trotzdem seine
Ausfall-E-Mail, da Backups fehlschlagen, und das nächste Modul-Update startet ihn wieder. Um
ihn für längere Zeit ohne E-Mails anzuhalten, deaktivieren Sie ihn:

```sh
runagent -m kopia1 systemctl --user disable --now kopia.service
```

Die stündliche Prüfung sendet dann nichts für diese Instanz, auch keine Verspätungs-E-Mails.
Ein Modul-Update lässt sie angehalten. Das Speichern der Einstellungen der Instanz aktiviert
und startet sie wieder.

## Backup, Wiederherstellung, Klonen und Verschieben

Das Modul-Backup enthält die Konfiguration, die Geheimnisse und das Volume `kopia-repository`,
also die Historie aller Rechner. Wählen Sie im Cluster-Backup ein externes Ziel, etwa S3, und
führen Sie es mindestens einmal am Tag aus: Eine Wiederherstellung verliert jeden Snapshot,
der seit dem letzten Backup erstellt wurde. Die Kopia-Packs ändern sich nach dem Schreiben
nie, daher sendet jedes Backup nur die neuen. Das Ziel benötigt die Größe des Repositorys,
zuzüglich der Daten, die Kopia verfallen ließ, während das Cluster-Backup sie noch
aufbewahrt. Die Kopia-Wartung löscht alte Packs, aber restic behält sie, bis die Aufbewahrung
des Cluster-Backups den letzten Snapshot vergisst, der sie enthält. Eine kurze Aufbewahrung
hält das Ziel nahe an der Größe des Repositorys. Mit einem eigenen Cluster-Backup nur für
diese Instanz können Sie ihr eine eigene Aufbewahrung und ein eigenes Ziel geben.

Die Rechner sichern weiter, während das Cluster-Backup läuft. Die Kopia-Wartung ist während
dieser Zeit pausiert und wird nach dem Backup fortgesetzt, oder nach 24 Stunden, wenn ein
Backup fehlschlägt.

**Repository mit der Cluster-Sicherung sichern** in den Einstellungen ist standardmäßig
aktiviert. Schalten Sie es aus, um die Snapshots aus dem Cluster-Backup herauszuhalten, wie
den Pool von BackupPC. Das Cluster-Backup enthält dann die Einstellungen, die Geheimnisse,
die Rechnerkonten und die Richtlinien der Rechner und ihrer Ordner, wenige Kilobyte. Es
pausiert die Kopia-Wartung nicht mehr. Das Repository hat dann keine Kopie außerhalb des
Knotens: Fällt seine Festplatte aus, ist die Historie aller Rechner verloren.

Das Backup schützt nicht vor einem Angreifer, der auf dem Knoten root ist: restic muss im Ziel
löschen können, um zu bereinigen (prune). Derselbe Zugriff kann es also auch leeren.

Im S3-Modus enthält das Cluster-Backup das Repository nie, unabhängig von der Einstellung:
Der Bucket ist das Repository. Es enthält die Einstellungen, die Geheimnisse mit den
S3-Schlüsseln, die Rechnerkonten und die Richtlinien, wenige Kilobyte. Die Kopia-Wartung wird
nicht pausiert. Senden Sie das Cluster-Backup an einen anderen Anbieter als den des Buckets,
damit ein Ausfall oder ein gestohlenes Konto nicht beides trifft.

### Wiederherstellung

Eine Wiederherstellung auf demselben oder einem anderen Knoten ergibt dasselbe Zertifikat,
dieselben Passwörter und dasselbe Repository. Die Rechnerkonten kommen aus ihren gespeicherten
Hashes zurück. Lassen Sie den Hostnamen auf den neuen Knoten zeigen, und die Rechner
verbinden sich mit ihrer alten Konfiguration erneut und behalten ihre Historie.

Nach der Wiederherstellung durchläuft das Modul jeden Snapshot. Einem Snapshot, der endete,
während das Backup das Repository kopierte, können in der wiederhergestellten Kopie Daten
fehlen. Die Prüfung meldet dies auf der Seite Status und benachrichtigt die Admins per E-Mail.

Ein ebenfalls verlorener Rechner wird mit demselben `user@host` erneut registriert: Setzen Sie
unter Rechner sein Passwort zurück, führen Sie das neue Skript aus und stellen Sie seine
Dateien aus KopiaUI wieder her.

Ein Backup, das mit ausgeschaltetem **Repository mit der Cluster-Sicherung sichern** erstellt
wurde, stellt ein leeres Repository wieder her. Das Modul legt ein neues mit demselben
Passwort an, die Rechnerkonten mit denselben Hashes und die Ordner jedes Rechners aus den im
Backup gespeicherten Richtlinien. Die Rechner verbinden sich ohne neues Skript erneut, sehen
ihre Ordner bei der nächsten Aktualisierung und sichern alles erneut. Ihre alte Historie ist
verloren.

Ein Backup, das erstellt wurde, bevor das Repository Teil des Modul-Backups war, stellt
ebenfalls ein leeres Repository wieder her, jedoch ohne die Ordner: Fügen Sie sie unter
Rechner erneut hinzu.

Ein Desktop startet dieses vollständige Backup nicht sofort. KopiaUI wartet auf das nächste
Snapshot-Intervall der Richtlinie, standardmäßig 4 Stunden. Um sofort zu sichern, klickt der
Benutzer auf die Schaltfläche zum Aktualisieren der Registerkarte **Snapshots** und dann neben
jedem Ordner auf **Snapshot Now**. Rechnen Sie mit einer hohen Last auf Netzwerk und Server,
während jeder Rechner alle seine Daten erneut sendet.

Im S3-Modus bleibt die wiederhergestellte Instanz auf jedem Knoten immer angehalten, weil die
ursprüngliche den Bucket noch verwenden kann. Entfernen Sie die ursprüngliche Instanz, falls
sie noch läuft, und speichern Sie dann die Einstellungen der wiederhergestellten: Sie
verbindet sich mit dem Bucket, und die Rechner kommen mit ihrer Historie zurück.

Die Wiederherstellung behält den Client-Port. Auf einem Knoten, auf dem eine andere Instanz
ihn belegt, bleibt die wiederhergestellte Instanz angehalten. Entfernen Sie die andere
Instanz, speichern Sie die Einstellungen der wiederhergestellten, um sie zu starten, und
führen Sie dann die Snapshot-Prüfung von Hand aus:

```sh
runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
```

### Klonen und Verschieben

Klonen und Verschieben kopieren auch das Volume `kopia-repository`, daher bleibt die Historie
erhalten, unabhängig von der Backup-Einstellung. Ein Klon ist eine vollständige Kopie:
gleicher Host, gleicher Client-Port, gleiches Zertifikat, gleiche Rechnerkonten. Auf einem
anderen Knoten startet er sofort. Auf demselben Knoten belegt die Quelle noch den Port und
die Route, daher bleibt der Klon angehalten. Entfernen Sie die alte Instanz und speichern Sie
dann die Einstellungen des Klons, um ihn zu starten. So verschieben Sie das Repository auf
eine größere zusätzliche Festplatte. Die Rechner arbeiten ohne jede Änderung weiter.

Ein Verschieben auf einen anderen Knoten behält im lokalen Modus alles bei. Die Rechner
erreichen den Server über seinen Hostnamen. Lassen Sie also den DNS-Eintrag oder die
Portweiterleitung des Routers auf den neuen Knoten zeigen.

Im S3-Modus verwendet der Klon denselben Bucket wie die Quelle. Zwei Server dürfen niemals in
dasselbe Repository schreiben, daher bleibt der Klon auf jedem Knoten angehalten. Entfernen
Sie die Quelle und speichern Sie dann die Einstellungen des Klons, um ihn zu starten. Ein
Verschieben funktioniert genauso: Der Core entfernt am Ende die Quelle, und die neue Instanz
bleibt angehalten. Lassen Sie das DNS auf den neuen Knoten zeigen und speichern Sie dann die
Einstellungen der neuen Instanz, um sie zu starten.

Eine Wiederherstellung, ein Klon und eine Verschiebung deaktivieren Let's Encrypt, weil das DNS
möglicherweise noch auf den alten Knoten zeigt. Aktivieren Sie es in den Einstellungen wieder,
wenn der Hostname auf den neuen Knoten zeigt.

## Deinstallieren

```sh
remove-module --no-preserve kopia1
```

Dies löscht das Repository-Volume und jedes darin enthaltene Backup.

## Fehlerbehebung

**Ein Rechner bleibt bei Nie gesehen.** Ein Desktop hat noch keinen Ordner: Fügen Sie einen
auf der Seite des Rechners hinzu. Oder KopiaUI läuft darauf nicht: Es muss im Infobereich bleiben, mit
aktiviertem **Launch At Startup** (das Skript aktiviert es). Oder der Rechner erreicht den
Client-Port nicht: Prüfen Sie die Firewall seines Netzwerks und die Portweiterleitung, wenn
NS8 hinter NAT steht. Ein Rechner, der schläft oder ausgeschaltet bleibt, erstellt ebenfalls
keinen Snapshot.

**KopiaUI meldet bei New Snapshot Zugriff verweigert.** Das ist so vorgesehen. Der Rechner
kann keine Richtlinien erstellen. Fügen Sie den Ordner über die Seite Rechner hinzu.

**Ein Rechner ist Unbekannt.** Der Kopia-Server hat auf `list-clients` nicht geantwortet.
Prüfen Sie die Seite Status auf einen fehlgeschlagenen Dienst.

**Snapshots enden mit Berechtigungsfehlern.** Ein Ordner, den der Benutzer nicht lesen kann,
oft ein Container-Volume oder ein per Bind-Mount eingebundener Datenordner auf Linux, oder
ein geschützter Ordner auf macOS. Schließen Sie ihn auf der Seite Richtlinien aus, oder geben
Sie auf macOS KopiaUI den Festplattenvollzugriff (siehe das
[Benutzerhandbuch](user-guide.md#macos)).

**Die Integritätsprüfung wurde nicht beendet.** Ihre Zeit ist abgelaufen. Verringern Sie den
Datenanteil auf der Seite Richtlinien.

**Die Festplatte ist voll.** Die Admins haben bei 85 % `Backup disk almost full on <host>`
erhalten. Geben Sie Speicherplatz außerhalb des Volumes `kopia-repository` frei, oder
verschieben Sie das Repository auf eine größere zusätzliche Festplatte (siehe
[Klonen und Verschieben](#klonen-und-verschieben)). Löschen Sie niemals die anderen Dateien dieses
Volumes von Hand: Sie sind die Backups. Eine volle Festplatte kann ein
Dateisystem-Repository beschädigen.

Eine kürzere Aufbewahrung auf der Seite Richtlinien hilft ebenfalls, aber der Platz wird erst
nach einigen Tagen wieder frei. Kopia gibt ihn bei seiner täglichen vollständigen Wartung
frei, mit Sicherheitsabständen von einem Tag zwischen den Schritten.

Nur wenn die Festplatte bereits voll ist, löschen Sie
`RESERVED-SPACE-delete-if-disk-full` auf der obersten Ebene des Volumes `kopia-repository`.
Diese 1-GB-Datei schafft für kurze Zeit Platz: Geben Sie sofort weiteren Speicherplatz frei,
die Rechner füllen ihn wieder. Sie existiert nur, wenn das Volume bei seiner Erstellung mehr
als 3 GB freien Platz hatte.

Im S3-Modus lautet die E-Mail `Cache disk almost full on <host>`. Sie betrifft die Festplatte
des Knotens, die den Cache enthält. Geben Sie Speicherplatz auf dieser Festplatte frei, oder
verringern Sie die Cache-Größe in den Einstellungen.

**Der Server ist ausgefallen.** Die Admins haben `Kopia server down on <host>` erhalten. Prüfen
Sie die Seite Status, dann das Protokoll der stündlichen Prüfung und des Servers:

```sh
runagent -m kopia1 systemctl --user status kopia.service kopia-server.service
journalctl _UID=$(id -u kopia1) SYSLOG_IDENTIFIER=kopia-check
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server
```

Die Prüfung protokolliert
`the Kopia server does not answer, kopia-server.service is <state>` jede Stunde, solange der
Zustand andauert. `active` bedeutet, dass der Server läuft, aber nicht antwortet.

**Die Instanz ist nach einer Wiederherstellung oder einem Klonen angehalten.** Eine andere
Instanz auf dem Knoten belegt den Client-Port, oder das Repository liegt in einem S3-Bucket, den die
Quelle vielleicht noch nutzt. Ein Modul-Update lässt sie angehalten. Siehe
[Wiederherstellung](#wiederherstellung).

**Protokolle.** Öffnen Sie in cluster-admin die Seite Systemprotokolle und filtern Sie nach der
Instanz. Der Zustand der Dienste:

```sh
runagent -m kopia1 systemctl --user status kopia-server kopia-check.timer kopia-verify.timer
```

Jede Zeile der Instanz trägt die uid ihres Benutzers: der Agent, die Timer und der
Kopia-Server. Der zweite Befehl beschränkt sich auf den Server:

```sh
journalctl _UID=$(id -u kopia1) -f
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server -f
```

Er zeigt den Start des Servers, jede Sitzung, die ein Rechner öffnet (`starting session for user
"anna@laptop" from <address>`), und Fehler des Servers selbst. Er zeigt nicht, was auf einem
Rechner passiert: Ein Lesefehler, ein fehlgeschlagener Snapshot oder ein abgelehntes Passwort
bleiben auf dem Rechner, in der Ausgabe von KopiaUI oder `kopia`. Eine abgelehnte Anmeldung
hinterlässt auf dem Server überhaupt keine Zeile. Die Lesefehler des letzten Snapshots jedes
Ordners finden Sie auf der Seite des Rechners.

Wenn eine Aktion des Moduls fehlschlägt, steht der Fehler von Kopia in der Ausgabe des ersten
Befehls, in den Zeilen von `agent@kopia1`, nicht in den Zeilen des Servers.
