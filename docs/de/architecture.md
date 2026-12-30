# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-kopia intern funktioniert. Für die tägliche Nutzung des Moduls siehe das
[Administratorhandbuch](admin-guide.md).

## Netzwerk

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

Die Rechner verbinden sich direkt mit Kopia auf dessen eigenem öffentlichen Port,
standardmäßig 51515. Sie gehen nie über Traefik: Dessen Lese-Timeout von 60 Sekunden bricht
jedes Backup ab, das länger als eine Minute dauert, weil Kopia für das gesamte Backup einen
einzigen gRPC-Stream offen hält.

Auf diesem Port stellt Kopia TLS mit einem Modulzertifikat bereit, selbstsigniert und 10
Jahre gültig. Die Rechner hinterlegen seinen SHA256-Fingerabdruck fest und ignorieren seine
Datumsangaben, sodass sein Ablauf die Backups nicht stoppt, und eine Änderung des Hostnamens
oder eine Erneuerung durch Let's Encrypt unterbricht sie nie. Traefik stellt nur die
Weboberfläche des Administrators auf 443 bereit, mit Let's Encrypt, wenn Sie es anfordern.
Dieselbe Weboberfläche antwortet auch auf dem Client-Port, hinter derselben
Administrator-Anmeldung.

Die Clients verbinden sich nur ausgehend. Auf der NS8-Seite öffnet das Modul den Client-Port
in der Firewall. Der Port muss außerhalb des Bereichs der NS8-Portvergabe (20000 bis 45000)
liegen, damit die Vergabe ihn nie an ein anderes Modul weitergibt.

## Komponenten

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

Der Modulzustand ist die maßgebliche Quelle. Kopia führt seine Benutzer im Repository, aber
dem Repository können einige fehlen: ein Konto, das angelegt wurde, während das Backup das
Repository kopierte, oder ein Backup, das erstellt wurde, bevor das Repository darin
enthalten war. Deshalb überträgt `kopia-apply-config` den Zustand in Kopia: Es legt fehlende
Konten mit ihrem gespeicherten Hash an, setzt die ACLs zurück, wenn sie abgewichen sind, und
setzt die globale Richtlinie. Es löscht nie ein Konto. Das tut nur `remove-client`. Es läuft
nach `configure-module`, `update-module` und einer Wiederherstellung.

Das Repository ist ein Kopia-Dateisystem-Repository im Volume `kopia-repository`, oder ein
S3-Repository, wenn `REPOSITORY_BACKEND=s3` gesetzt ist. Es wird beim ersten
`configure-module` angelegt, mit dem von `create-module` erzeugten Passwort. Der Server führt
die Wartung selbst durch, unter der festen Identität `server@kopia`, die beim Anlegen des
Repositorys gesetzt wird, sodass ein Wechsel des Hosts sie nicht stoppt.

Wenn beim Anlegen mehr als 3 GB frei sind, erhält das Volume eine 1 GB große Datei,
`RESERVED-SPACE-delete-if-disk-full`. Sie zu löschen verschafft Kopia Platz, um seine Arbeit
abzuschließen, wenn die Festplatte voll ist. Eine volle Festplatte kann ein
Dateisystem-Repository beschädigen.

### S3-Modus

`05validate_storage` probiert die neuen S3-Einstellungen zuerst in einem Wegwerf-Container mit
einer temporären Konfigurationsdatei aus, bevor `10save` irgendetwas speichert. Falsche
Schlüssel, ein falscher Bucket oder ein fehlerhaftes Zertifikat werden dort abgewiesen, und
der laufende Server behält seine Verbindung. Ein Ort ohne Repository wird nur beim ersten
akzeptiert: Sobald ein Repository existiert, muss ein neuer Bucket oder ein neues Präfix es
bereits enthalten. `40repository` verbindet sich dann mit `kopia repository connect s3` und
legt das Repository nur bei der ersten Konfiguration an, wenn Kopia antwortet, dass der Ort
keines enthält. Die S3-Schlüssel liegen in `secrets/kopia.env` als `AWS_ACCESS_KEY_ID` und
`AWS_SECRET_ACCESS_KEY`, die Kopia liest, und eine Zertifizierungsstelle in
`certs/s3-ca.pem`. `kopia repository connect` kopiert all dies in `repository.config` im
Volume `kopia-config`. Dieses Volume wird nicht gesichert, daher verbindet sich eine
Wiederherstellung erneut aus dem Zustand.

`state/.s3-connected` enthält einen Hash der Optionen, der Schlüssel und der
Zertifizierungsstelle der letzten Verbindung. Passt er nicht mehr, hält `40repository` den
Server an und verbindet erneut. Schlägt das fehl, startet es den Server mit der vorherigen
Verbindung. Die Cache-Größe wird mit `kopia cache set` gespeichert, und
`kopia-restart-server` startet den Server neu, wenn sich `CACHE_SIZE_GB` geändert hat.

`05validate_storage` verweigert eine Änderung von `REPOSITORY_BACKEND`, sobald ein Repository
existiert, außer wenn der laufende Server bereits das gewünschte Backend verwendet. So endet
das manuelle Verschieben aus dem Administratorhandbuch. Ein Repository existiert, wenn das
lokale Volume `data/kopia.repository.f` enthält, wenn `state/.s3-connected` vorhanden ist
oder wenn `restore-module` oder `clone-module` `state/.restored` geschrieben hat. Das Klonen
einer S3-Instanz verwirft die kopierte Datei `.s3-connected`, und `update-module` lässt eine
S3-Instanz ohne diese Datei angehalten, sodass sie nie auf dem Bucket ihrer Quelle startet,
bevor der Administrator ihre Einstellungen speichert.

### Systemd-Units

Alle Units sind Benutzer-Units des Moduls.

| Unit | Aufgabe |
| --- | --- |
| `kopia.service` | der rootless Pod |
| `kopia-server.service` | der Container `kopia server start` |
| `kopia-check.timer` | stündlich, führt `bin/kopia-check` aus: Serverprüfung, Festplattenprüfung, Ordnerzustände, Verspätungs- und Fehler-E-Mails, Fortsetzen der Wartung, Prüfung des S3-Buckets. Startet ohne den Server |
| `kopia-verify.timer` | sonntags 03:00, führt `bin/kopia-verify` aus: wöchentliche Integritätsprüfung |
| `kopia-verify-snapshots.service` | nach einer Wiederherstellung gestartet, führt `bin/kopia-verify --snapshots` aus |

`configure-module` und `update-module` rufen `bin/kopia-restart-server` auf, da ein Neustart
die laufenden Backups abbricht. Es startet den Server neu, wenn `kopia-server.service` nicht
aktiv ist oder wenn sich der Fingerabdruck in `state/.server-config` geändert hat. Der
Fingerabdruck ist ein SHA256 von `TRAEFIK_HOST`, `CLIENT_PORT`, `KOPIA_IMAGE` und
`CACHE_SIZE_GB`, von `secrets/kopia.env` und `certs/client.pem` sowie von
`systemctl --user cat kopia.service kopia-server.service`, Drop-ins eingeschlossen.
Leerzeilen und Kommentarzeilen der Units werden verworfen, sodass nur eine geänderte
Direktive zählt. Eine Datei, die der Server beim Start liest, muss in den Fingerabdruck
einfließen. Zuerst läuft `systemctl --user daemon-reload`, damit systemd mit den gehashten
Unit-Dateien neu startet, auch nach einer Änderung von Hand. Schlägt das Neuladen oder ein
Lesen fehl, protokolliert das Skript dies und beendet sich mit 1: Es startet nichts neu und
behält den alten Fingerabdruck, sodass der nächste Durchlauf es erneut versucht. Den neuen
Fingerabdruck schreibt es erst nach einem erfolgreichen Neustart. Es startet `kopia.service`
neu und startet dann `kopia-server.service`: Eine einzige Anforderung für beide Units beendet
den Pod, während er startet. Version 1.5.3 hat keine Unit gehasht, daher startet das erste
Update von dieser Version den Server einmal neu.

`update-module.d/20restart` tut nichts, wenn `kopia.service` nicht aktiviert ist. Nur
`configure-module` aktiviert ihn, nachdem der Host gespeichert wurde. Ein Update lässt also
eine nie konfigurierte Instanz, einen wartenden Klon oder eine wartende Wiederherstellung und
einen von Hand deaktivierten Server angehalten. Es lässt auch eine S3-Instanz ohne
`.s3-connected` angehalten. Andernfalls aktiviert es die Timer, ruft `kopia-restart-server`
auf und führt `kopia-apply-config` aus.

## Rechner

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

Jeder Rechner hat ein eigenes Konto `user@host` und ein eigenes zufälliges Passwort. Das
Modul speichert nur den scrypt-Hash dieses Passworts. Das Passwort erscheint nur einmal, im
Registrierungsskript, das beim Hinzufügen des Rechners oder beim Zurücksetzen seines
Passworts zurückgegeben wird.

Der Core behält die Ausgabe von Aufgaben etwa 8 Stunden lang in Redis. Die Oberfläche sendet
den öffentlichen Schlüssel eines RSA-Schlüsselpaars, das nur in der Seite existiert, im Feld
`public_key` von `add-client` und `reset-client-password`. Die Aktion verschlüsselt ihre
Ausgabe für diesen Schlüssel, sodass nur Chiffretext in Redis landet und das Passwort von
dort nicht zurückgelesen werden kann. Bei einem Aufruf mit `api-cli` ohne `public_key` geben
die beiden Aktionen Klartext zurück. Die Oberfläche tut dasselbe, wenn der Browser kein
WebCrypto hat, was nur vorkommt, wenn die Seite nicht über HTTPS ausgeliefert wird.

Ein Zurücksetzen gibt derselben Identität ein neues Passwort. Der Rechner findet seine alten
Snapshots, nachdem er das neue Skript ausgeführt hat. Bis dahin funktioniert das alte Passwort
in seinem Schlüsselbund nicht mehr.

### Zugriffskontrolle

Standard-ACLs: Ein Rechner sieht und erstellt nur seine eigenen Snapshots und kann keine
löschen. Er liest seine Richtlinien, die Host-Richtlinie und die globale Richtlinie. Er kann
Inhalte an das Repository anhängen, was jedes Backup benötigt. Er kann weder eine Richtlinie
noch sein eigenes Konto ändern.

Deshalb kann ein Desktop seine Ordner nicht selbst wählen. In KopiaUI schreibt
**New Snapshot** eine Richtlinie, und der Rechner liest seine Richtlinien nur. Stattdessen
erstellt der Administrator für jeden Ordner eine Richtlinie, und KopiaUI erstellt Snapshots
von jedem Ordner, der eine Richtlinie hat.

Alte Snapshots verfallen trotzdem: Nach jedem Snapshot bittet der Rechner den Server, die
Aufbewahrung der Richtlinie anzuwenden, und der Server löscht sie. Ein Rechner, der nicht
mehr sichert, behält seine letzten Snapshots.

Wer das Skript hat, kann die Backups dieses Rechners von überall aus lesen und
wiederherstellen, sie aber nicht direkt löschen. Das ist kein vollständiger Schutz: Ein
Rechner legt die Zeit seiner eigenen Snapshots selbst fest, sodass ein gestohlenes Skript
gefälschte erstellen kann, die die echten aus der Aufbewahrung verdrängen. Das
Cluster-Backup mit seiner eigenen Aufbewahrung ist die Rückfallebene.

Die ACLs schützen die Richtlinien im Repository, nicht den Rechner selbst. Dessen Benutzer
kann weiterhin mit einer `.kopiaignore`-Datei, die nie über den Server läuft, jeden Ordner
auslassen. Derselbe Benutzer kann auch KopiaUI beenden oder die Verbindung zum Repository
trennen. Das Modul kann einen Rechner nicht zum Sichern zwingen, es kann dies nur bemerken.

## Warnungen

`kopia-check` läuft jede Stunde und berechnet den Zustand jedes Ordners jedes Rechners mit
`folder_states()` in `kopia_module.py`. Ein Ordner ist jeder Pfad mit einer Richtlinie oder
einem Snapshot, unvollständige Snapshots eingeschlossen. Pfade müssen exakt übereinstimmen,
wie in Kopia: `C:\Users\X` und `c:\users\x` sind zwei Ordner. Ein Ordner, dessen eigene
Richtlinie einen manuellen Zeitplan hat, ist deaktiviert und nie verspätet. Ein manueller
Zeitplan auf dem ganzen Rechner zählt nicht.

Das Alter eines aktivierten Ordners ist die aktuelle Zeit minus dem späteren von zwei Zeitpunkten: seinem
neuesten verwendbaren Snapshot und `since`, dem Zeitpunkt, an dem `kopia-check` den Ordner
erstmals aktiviert gesehen hat. Ein verwendbarer Snapshot ist vollständig und endet
höchstens 1 Stunde in der Zukunft. Ein späterer stammt von einer falsch gehenden Uhr auf dem
Rechner: Er zählt weder für das Alter noch für die Größe noch für die Fehler, und der Ordner
erhält `clock_ahead`, solange dieser Snapshot existiert. Der schlechteste aktivierte Ordner
bestimmt den Zustand des Rechners. Ein Rechner ohne verwendbaren Snapshot ist `never_seen`
und zählt ab dem Tag, an dem sein Konto angelegt wurde, sodass ein ohne Ordner gebliebener
Desktop ebenfalls die Verspätungs-E-Mails erhält. Ein Rechner, dessen Ordner alle
deaktiviert sind, ist nie verspätet und hat den Zustand `disabled`.

`since` liegt in `alerts.json` unter `folders`, und nur `kopia-check` schreibt es. Die
Aktionen lesen es mit denselben Standardwerten, sodass ein Ordner, den `kopia-check` noch
nicht gesehen hat, überall ab jetzt zählt. Ein deaktivierter Ordner verliert sein `since`:
Wird er wieder aktiviert, erhält er die volle Frist. `kopia-check` kann nicht sehen, wenn ein
Ordner zwischen zwei Durchläufen deaktiviert und wieder aktiviert, oder entfernt und erneut
hinzugefügt wurde. Dann bleibt das alte `since` erhalten, und der Ordner kann sofort
verspätet sein.

Jeder Rechner hat unter `machines` zwei Einträge, `owner` und `admin`. Jeder hat `at`, den
Zeitpunkt der letzten Verspätungs-E-Mail an diese Rolle, und `folders`, die Ordner, über die
diese Rolle informiert wurde. Ein Ordner verlässt die Liste, sobald er für diese Rolle nicht
mehr verspätet ist, ohne E-Mail. Eine Rolle erhält eine Verspätungs-E-Mail, wenn einer ihrer
verspäteten Ordner nicht in ihrer Liste steht: ohne Eintrag sofort, andernfalls frühestens 24
Stunden nach `at`. Einem `at` in der Zukunft wird nicht vertraut, und es hält die E-Mail
nicht zurück. Die E-Mail nennt jeden für diese Rolle verspäteten Ordner, die neuen zuerst,
und alle gelten dann als gemeldet. Sie gibt kein Alter an: Die Liste zeigt das letzte Backup
jedes Ordners. Eine über den ganzen Rechner, den leeren Pfad, informierte Rolle gilt als
informiert über jeden Ordner, der bei dem Durchlauf, in dem das erste Backup auftaucht, noch
verspätet ist. Diese Ordner ersetzen den leeren Pfad, ohne E-Mail. Ein Rechner, der von der
Stufe des Administrators zur Stufe des Besitzers zurückkehrt, erhält keine E-Mail.
Überschreitet ein Ordner später erneut die Stufe des Administrators, erhalten die Admins eine
neue E-Mail. Die E-Mail "wieder normal" geht hinaus, wenn für den Besitzer kein Ordner
verspätet ist, an jede Rolle, die einen Eintrag hat, und entfernt ihn.

Ein Eintrag existiert nur, wenn diese Rolle ihre Verspätungs-E-Mail erhalten hat, sodass ein
abgelehnter Besitzer die Admins nie zurückhält. Die Regeln liegen in `kopia_alerts.py`, das
weder Agent-, SMTP- noch Kopia-Code importiert. `kopia-check` speichert die Datei nach jeder
hinausgegangenen E-Mail. Bricht es zwischen dem Smarthost und diesem Speichern ab, geht die
letzte E-Mail beim nächsten Durchlauf erneut hinaus. Eine Rolle ohne jede Adresse hat keinen
Eintrag: Sie erhält ihre E-Mail, sobald eine Adresse gesetzt ist. Ein Besitzer, der auch
Admin ist, erhält nur die Entwarnungs-E-Mail der Admins, und sie löscht beide Einträge. Eine
E-Mail an die Admins gilt als zugestellt, wenn einer von ihnen sie angenommen hat.
`send_mail()` protokolliert die abgelehnten Adressen.

`alerts.json` liegt standardmäßig auf derselben Festplatte wie das Volume `kopia-repository`,
sie kann also voll sein. Ein Speichern bricht den Durchlauf nie ab. Kann `alerts.json` nicht
geschrieben werden, protokolliert `State` eine Warnung, entfernt die unvollständige
`alerts.json.tmp` und schreibt denselben Inhalt nach `kopia-alerts.json` im
Laufzeitverzeichnis des Instanzbenutzers: `XDG_RUNTIME_DIR` oder `/run/user/<uid>`. Dieses
Verzeichnis liegt im Arbeitsspeicher, sodass die E-Mail zur vollen Festplatte nicht jede
Stunde erneut gesendet wird. `State.load()` bevorzugt diese Datei, die nur existiert, solange
sie neuer ist, und ignoriert sie, wenn sie beschädigt ist. Die Aktionen lesen sie auf
dieselbe Weise und schreiben nichts. Das erste erfolgreiche Speichern in `alerts.json`
entfernt sie. Ein Neustart des Systems verliert sie: Der Zustand von `alerts.json` kehrt
zurück, und eine E-Mail kann erneut gesendet werden. Kann keine der beiden Dateien geschrieben
werden, läuft der Durchlauf weiter und protokolliert dies, und die E-Mails dieses Durchlaufs
können sich beim nächsten wiederholen.

Eine Datei ohne Schlüssel `folders` auf oberster Ebene stammt von einer älteren Version. Bei
diesem ersten Durchlauf ist vor jeder E-Mail jedes `since` der letzte verwendbare Snapshot des
Ordners. Ein Ordner ohne einen solchen zählt ab jetzt, außer auf einem Rechner, der einen
Eintrag hat. Dort zählt er ab dem neuesten verwendbaren Snapshot des Rechners, deaktivierte
Ordner eingeschlossen, oder ohne einen solchen ab dem Erstellungsdatum: dem Datum, ab dem die
alte Version gezählt hat. Die Aktionen lesen die Datei nach derselben Regel. Jeder vorhandene
Eintrag erhält die jetzt für seine Rolle verspäteten Ordner und behält sein `at`. Ein bereits
gewarnter Rechner erhält keine neue E-Mail. Ein fälschlich als rechtzeitig angezeigter
Rechner erhält seine Verspätungs-E-Mails. Alte Werte werden beim Lesen umgewandelt: `"ok"`
ergibt keinen Eintrag, `"owner"` den Eintrag des Besitzers, `"admin"` beide, wobei `at` auf
den Zeitpunkt der Umwandlung gesetzt wird. Schlägt `policy list` fehl, wird nichts bewertet,
es geht keine E-Mail hinaus, `since` und die Einträge bleiben unverändert, und der nächste
Durchlauf ist weiterhin der erste. Eine ältere Modulversion kann das neue Format nicht lesen.

Lesefehler werden getrennt verfolgt, unter `errors` in `alerts.json`. Ein Rechner ist im
Fehlerzustand, wenn der neueste verwendbare Snapshot eines seiner aktivierten Ordner ein
`stats.errorCount` ungleich null hat. Kopia speichert Pfad und Grund jedes Fehlers in
`rootEntry.summ.errors` des Manifests, sodass `snapshot list` alles liefert, ohne den
Snapshot zu öffnen. Diese Liste enthält auch die Fehler, die eine Richtlinie ignoriert, ohne
sie unterscheidbar zu machen, daher stammt die Anzahl nur aus `stats.errorCount`. Der
Besitzer und die Admins erhalten eine E-Mail, wenn der Rechner in den Fehlerzustand geht, und
eine, wenn er wieder sauber ist.

`kopia-check` läuft in dieser Reihenfolge:

1. Ist `kopia.service` nicht aktiviert, bricht es dort ab und schreibt nichts. Das gilt für
   eine nie konfigurierte Instanz, einen wartenden Klon und eine wartende Wiederherstellung.
   Dieser Test kommt vor jedem Porttest: Bei einem wartenden Klon antwortet der Port mit 401,
   aber für die Quellinstanz. Eine Warnung fordert dazu auf, die Einstellungen zu speichern,
   wenn `kopia-server.service` trotzdem läuft. `update-module.d/20restart` bricht beim selben
   Test ab, sodass ein Modul-Update keine solche Instanz startet.
2. Antwortet die Server-Wurzel nicht mit 401, wartet es mit `wait_server()`: 60 Versuche im
   Abstand von 2 Sekunden, etwa 2 Minuten, wenn der Port die Verbindung ablehnt, länger, wenn
   die Verbindung hängt. Ein normaler Neustart passt in diese Zeit.
3. Es liest nach dem Warten `alerts.json` und die Einstellungen.
4. Es sendet die E-Mail zum Ausfall oder zur Rückkehr des Servers.
5. Es prüft die Festplatte, ob der Server läuft oder nicht.
6. Ist der Server ausgefallen, bricht es dort ab, mit Exit-Code 0, und speichert nichts außer
   `server_up` und `disk_full`. Eine alte Datei wird nicht umgewandelt, und es wird kein
   Schlüssel `folders` angelegt, sodass der nächste Durchlauf mit Server weiterhin der erste
   ist. Auch die veraltete Wartungspause wartet auf den Server.
7. Läuft der Server: Fortsetzen der Wartung, Prüfung des S3-Buckets, Rechner, dann ein
   vollständiges Speichern.

`kopia-check.service` hat `After=kopia-server.service` und kein `Requisite=`, sodass er ohne
den Server läuft. Beide Prüf-Units behalten `Requisite=`: Sie benötigen den Server, und ein
dort fehlgeschlagener Befehl würde eine falsche E-Mail "Prüfung fehlgeschlagen" senden.

`server_up` und `storage_reachable` folgen einer Regel, `admin_mail_due()` in
`kopia_alerts.py`. `false` bedeutet, dass die Admins informiert wurden. Ein fehlender
Schlüssel ist `true`. Ohne Admin-Empfänger geht der Schlüssel auf `true` zurück, "nicht
informiert", und es geht keine E-Mail hinaus, sodass die E-Mail hinausgeht, sobald ein Admin
gesetzt ist. Andernfalls geht eine E-Mail hinaus, wenn sich der Zustand vom gespeicherten
unterscheidet, und der neue Zustand wird erst gespeichert, wenn eine E-Mail angenommen wurde.
Eine abgelehnte E-Mail wird beim nächsten Durchlauf erneut versucht. Eine
Entwarnungs-E-Mail wartet nie auf Admins: Niemand wurde über das Problem informiert. Ein von
einer älteren Version geschriebenes `storage_reachable: false`, das diese mit oder ohne
E-Mail gespeichert hat, gilt als gemeldet, wenn Admins gesetzt sind.

`disk_full` folgt derselben Regel, mit `false` als Normalwert. Die Festplatte ist das Volume
`kopia-repository`, oder im S3-Modus `kopia-cache`, gelesen mit `podman volume inspect` und
`statvfs`, sodass kein Container nötig ist. Ein gebundenes Volume wird an seinem Gerät
gelesen. Beide Stufen vergleichen `percent` von `disk_usage()`, auf eine Dezimalstelle
gerundet, wie es die Seite Status anzeigt. Die Festplatte ist ab 85 % voll, unter 80 % normal
und behält dazwischen den gespeicherten Wert: `disk_full()` in `kopia_alerts.py`. Ein
fehlender Schlüssel ist `false`, und eine normale Festplatte fügt ihn nicht hinzu. Kann das
Volume nicht gelesen werden oder ist seine Gesamtgröße 0, liefert `disk_usage()` `None`:
keine E-Mail, und der Schlüssel bleibt, wie er ist, auch ohne Admins. Es geht keine
Erinnerung hinaus, solange die Festplatte voll bleibt: Stattdessen protokolliert die Prüfung
bei jedem Durchlauf einen Fehler. Der Schwellwert stammt aus `km.DISK_WARNING_PERCENT`, den
`get-health` auch an die Seite Status übergibt.

Im S3-Modus liest die Prüfung außerdem einen kleinen Blob des Buckets über den Server. Schlägt
dieses Lesen fehl, fragt sie erneut den Serverstatus ab: Wurde der Server inzwischen
angehalten, bleibt der Bucket-Zustand unverändert, und es geht keine E-Mail hinaus.

E-Mails gehen über den Smarthost des Clusters, von `noreply@<host>`, sofern kein Absender
gesetzt ist. Die nativen Benachrichtigungsprofile von Kopia werden nicht verwendet: Sie prüfen
das Zertifikat des SMTP-Servers und schlagen bei einem Smarthost mit selbstsigniertem
Zertifikat fehl.

## Integritätsprüfung

`kopia-verify` läuft jeden Sonntag um 03:00. Es prüft immer den Index und dass jedes Pack
existiert, lädt dann den in `verify_percent` festgelegten Anteil der Daten herunter und prüft
ihn. Es endet nach 6 Tagen und 23 Stunden, kurz vor dem nächsten wöchentlichen Durchlauf, und
vermerkt den Durchlauf als nicht beendet.

Mit `--snapshots` durchläuft es stattdessen jeden Snapshot-Baum (`kopia snapshot verify`).
Dies läuft einmal nach einer Wiederherstellung: Einem Snapshot, der endete, während das
Backup das Repository kopierte, können in der wiederhergestellten Kopie Daten fehlen, und nur
ein Durchlauf der Snapshots findet dies.

## Backup und Wiederherstellung

Das Modul-Backup enthält `state/secrets`, `state/certs`, `state/clients.json`,
`state/alerts.json`, `state/policies.json` und das Volume `kopia-repository`
([state-include.conf](../../imageroot/etc/state-include.conf)). Es lässt die Datei mit dem
reservierten Platz und die `*.tmp.*`-Blobs weg, die Kopia noch schreibt
([state-exclude.conf](../../imageroot/etc/state-exclude.conf)).

Der Core bietet keinen Schalter, um ein Volume zur Laufzeit wegzulassen, aber er ruft
`module-dump-state` auf, bevor er `state-exclude.conf` liest. Deshalb schreibt
`module-dump-state` diese Datei im Installationsverzeichnis bei jedem Backup neu: Mit
`BACKUP_REPOSITORY=False` fügt es `volumes/kopia-repository/data` hinzu, andernfalls entfernt
es diese Zeile. `update-module` bringt die ausgelieferte Datei zurück, und das nächste Backup
schreibt sie erneut. `transfer-state` verwendet eigene rsync-Regeln, daher kopieren Klonen
und Verschieben das Volume immer.

`module-dump-state` speichert außerdem jede Richtlinie außer der globalen in
`state/policies.json`, mit `kopia policy export`. Ordnerrichtlinien liegen im Repository, und
ohne sie hat ein Desktop nichts zu sichern.

Die Kopia-Wartung schreibt Indizes neu und löscht Packs, was restic stören würde, während es
das Volume liest. Ist das Volume im Backup, pausiert `module-dump-state` daher die Wartung,
und `module-cleanup-state` setzt sie danach fort. Schlägt das Backup vor dem Aufräumen fehl,
setzt `kopia-check` eine Pause fort, die älter als 24 Stunden ist. Die Rechner sichern während
des Backups weiter: Kopia-Packs ändern sich nach dem Schreiben nie.

Im S3-Modus lässt `module-dump-state` das Volume immer weg und pausiert die Wartung nie: Das
Repository liegt im Bucket, und restic liest ihn nicht.

`restore-module` stellt den Zustand und das Volume wieder her, dann legt `kopia-apply-config`
die Rechnerkonten aus ihren Hashes neu an und importiert die gespeicherten Richtlinien, die
dem Repository fehlen: nach einem Backup ohne Repository alle. Danach prüft
`kopia-verify-snapshots.service` jeden Snapshot. Der Client-Port bleibt erhalten: Belegt ihn
eine andere Instanz auf dem Knoten, bleibt die wiederhergestellte Instanz angehalten.
`clone-module` folgt derselben Regel. Im S3-Modus bleiben beide auf jedem Knoten angehalten,
da die Quelle noch in denselben Bucket schreiben kann.

## Aktionen

| Aktion | Zweck |
| --- | --- |
| `create-module` | die Repository- und Control-Passwörter und das Modulzertifikat erzeugen |
| `configure-module` | Einstellungen, dann Anlegen des Repositorys und `kopia-apply-config` |
| `get-configuration` | Einstellungen, nie ein Passwort |
| `add-client` | `user@host` anlegen, die Skripte mit dem Passwort zurückgeben |
| `reset-client-password` | neues Passwort, die neuen Skripte zurückgeben |
| `get-client-enrollment` | URL, Fingerabdruck und Identität, ohne das Passwort |
| `list-clients` | Rechner mit letztem Backup, `folder_count`, `total_size` des letzten verwendbaren Snapshots jedes aktivierten Ordners, `error_count` und dem Zustand des schlechtesten aktivierten Ordners: `ok`, `late`, `late_admin`, `never_seen` ohne verwendbaren Snapshot, oder `unknown`, wenn `snapshot list` oder `policy list` fehlschlägt. Ein Rechner mit mindestens einem Ordner, alle deaktiviert, ist `disabled`, mit oder ohne Backup |
| `list-client-folders` | Ordner eines Rechners, mit `state` (`ok`, `late`, `late_admin` oder `disabled`), `clock_ahead` sowie Datum, Größe und Lesefehlern ihres letzten verwendbaren Snapshots (höchstens 1000 aufgelistet, von einer Richtlinie ignorierte Fehler eingeschlossen). Liest `alerts.json` und schreibt sie nie |
| `remove-client` | das Konto entfernen, mit `delete_snapshots` auch seine Snapshots |
| `count-snapshots` | die für einen `user@host` verbliebenen Snapshots zählen, bevor er erneut hinzugefügt wird |
| `get-health` | Server, Festplattenbelegung (im S3-Modus die Cache-Festplatte) mit dem Warnschwellwert `warning_percent`, oder `null`, wenn nicht lesbar, letzte Integritätsprüfung und der S3-Bucket mit der Angabe, ob er antwortet |
| `send-test-mail` | eine Testmail über den Smarthost an `recipient` senden |
| `restore-module` | den Zustand wiederherstellen, die Konten neu anlegen, die Snapshots prüfen. Im S3-Modus wartet es angehalten auf ein Speichern |
| `clone-module` | eine geklonte Instanz starten, sofern ihr Port nicht belegt ist. Im S3-Modus wartet sie immer angehalten auf ein Speichern |
| `destroy-module` | den Client-Port in der Firewall schließen |

Jede Aktion validiert ihre Eingabe mit einer `validate-input.json` daneben. Alle
Konfigurationsfelder stehen in
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).
