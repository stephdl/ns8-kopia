# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-kopia intern funktioniert, für Entwickler. Für die tägliche Nutzung des Moduls siehe das
[Administratorhandbuch](admin-guide.md).

Diese Seite nennt die Grundgedanken und ihre Gründe. Die Sonderfälle sind im Code erklärt, neben den
Zeilen, die sie behandeln. Jeder Abschnitt nennt die Dateien, die man lesen sollte.

## Überblick

- Jeder Rechner führt Kopia aus und sendet seine Backups an einen einzigen Kopia-Server auf dem
  NS8-Knoten.
- Der Server legt sie in einem einzigen Repository ab: einem lokalen Volume oder einem S3-Bucket.
- Der Modulzustand enthält die Einstellungen, die Konten der Rechner und die Geheimnisse. Das Modul
  schreibt sie in Kopia. Die zu sichernden Ordner sind Kopia-Richtlinien, die im Repository liegen.
- Die Rechner starten die Backups. Das Modul kann keines starten, es kann nur bemerken, dass eines
  fehlt.
- Zwei Timer überwachen die Backups: eine stündliche Prüfung, die die Warn-E-Mails sendet, und eine
  wöchentliche Integritätsprüfung.

## Netzwerk

```mermaid
flowchart LR
    subgraph Internet["Rechner, überall"]
        D["Windows, macOS, Linux-Desktop<br/>KopiaUI"]
        L["Linux-Server<br/>Befehl kopia + Timer"]
    end
    A[Browser des Admins]
    subgraph NS8["NS8-Knoten"]
        T["Traefik :443"]
        FW["Firewall"]
        K["Kopia-Server<br/>Client-Port"]
        V[("Repository")]
    end
    D & L -- "Port 51515<br/>Zertifikat per Fingerabdruck geprüft" --> FW --> K
    A -- "https://host/<br/>Admin-Weboberfläche" --> T --> K
    K --- V
```

**Die Rechner verbinden sich direkt mit Kopia**, auf einem eigenen öffentlichen Port, standardmäßig 51515.
Sie gehen nicht über Traefik, weil Kopia während des ganzen Backups eine Verbindung offen hält und Traefik
sie nach 60 Sekunden trennt.

**Der Client-Port verwendet ein Modulzertifikat**, selbstsigniert und 10 Jahre gültig. Jeder Rechner prüft
dessen SHA256-Fingerabdruck und sonst nichts. Ein neuer Hostname, eine Erneuerung von Let's Encrypt oder
das Ende der 10 Jahre halten die Backups also nicht an.

**Traefik liefert nur die Admin-Weboberfläche aus**, auf Port 443. Dieselbe Weboberfläche antwortet auch
auf dem Client-Port, hinter derselben Admin-Anmeldung.

Der Client-Port muss außerhalb des Bereichs 20000 bis 45000 liegen. NS8 vergibt die Ports dieses Bereichs
an andere Module.

## Komponenten

```mermaid
flowchart TB
    UI["Moduloberfläche"] -- Aktionen --> STATE["Modulzustand<br/>Einstellungen, Konten, Geheimnisse"]
    STATE --> APPLY["kopia-apply-config"]
    APPLY -- "Konten, Zugriffsregeln, globale Richtlinie" --> K["Kopia-Server"]
    K --- REPO[("Repository<br/>Volume oder S3-Bucket")]
    CHECK["kopia-check<br/>stündlich"] --> K
    CHECK -- "Warn-E-Mails" --> SMTP["Smarthost des Clusters"]
    VERIFY["kopia-verify<br/>wöchentlich"] --> K
```

### Modulzustand

| Datei in `state/` | Inhalt |
| --- | --- |
| `secrets/kopia.env` | Repository-, Admin- und Control-Passwort, S3-Schlüssel |
| `secrets/client-hashes.json` | der Passwort-Hash jedes Rechners |
| `certs/` | das Modulzertifikat und sein Schlüssel, die S3-Zertifizierungsstelle |
| `clients.json` | die Rechner, mit der E-Mail-Adresse ihres Besitzers |
| `alerts.json` | die bereits gesendeten Warn-E-Mails |
| `policies.json` | eine Kopie der Richtlinien der Rechner und Ordner, bei jedem Backup erstellt |

Der Modulzustand ist maßgeblich. Kopia speichert seine Konten im Repository, aber in einem
wiederhergestellten Repository können einige fehlen. `bin/kopia-apply-config` ergänzt sie: Es legt die
fehlenden Konten aus ihren Hashes an, setzt die Zugriffsregeln zurück und schreibt die globale Richtlinie.
Es läuft nach `configure-module`, einem Update und einer Wiederherstellung. Es löscht nie ein Konto, das
tut nur `remove-client`.

### Repository

Das erste `configure-module` legt das Repository an, im Volume `kopia-repository` oder im S3-Bucket. Ein
vorhandenes Repository wird nur verbunden, nie gelöscht.

Der Kopia-Server führt die Wartung selbst aus, unter der festen Identität `server@kopia`. Ein neuer
Hostname hält sie also nicht an.

Eine volle Festplatte kann ein lokales Repository beschädigen. Wenn mehr als 3 GB frei sind, erhält das
Volume eine 1 GB große Datei namens `RESERVED-SPACE-delete-if-disk-full`. Wird sie gelöscht, hat Kopia
genug Platz, um seine Arbeit zu beenden.

Siehe `configure-module/40repository`.

### S3-Modus

- **Neue Einstellungen werden vor dem Speichern ausprobiert.** `05validate_storage` verbindet sich in einem
  temporären Container mit dem Bucket. Falsche Schlüssel oder ein falscher Bucket werden abgelehnt, und der
  laufende Server behält seine Verbindung.
- **Ein Repository wird nie durch ein leeres ersetzt.** Ein leerer Bucket wird nur bei der ersten
  Konfiguration akzeptiert.
- **Die Art des Speichers ist gesperrt**, sobald ein Repository existiert. Das Verschieben ist Handarbeit und
  im [Administratorhandbuch](admin-guide.md#das-repository-von-hand-verschieben) beschrieben.
- **Zwei Server teilen sich nie einen Bucket.** Ein Klon oder eine Wiederherstellung bleibt angehalten, bis
  der Admin die Einstellungen speichert, weil die Quelle den Bucket vielleicht noch nutzt.

`state/.s3-connected` kennzeichnet eine Instanz, die mit ihrem Bucket verbunden ist. Die Datei enthält einen
Hash der Verbindungseinstellungen. Nach einer Änderung verbindet sich `40repository` deshalb neu. Ohne diese
Datei startet ein Update die Instanz nicht.

### Systemd-Units

Alle Units sind Benutzer-Units des Moduls.

| Unit | Aufgabe |
| --- | --- |
| `kopia.service` | der Rootless-Pod |
| `kopia-server.service` | der Kopia-Server in diesem Pod |
| `kopia-check.timer` | stündliche Prüfung, siehe [Warnungen](#warnungen). Sie läuft auch ohne den Server, um seinen Ausfall zu melden |
| `kopia-verify.timer` | wöchentliche Prüfung, siehe [Integritätsprüfung](#integritätsprüfung) |
| `kopia-verify-snapshots.service` | Prüfung aller Snapshots, nach einer Wiederherstellung gestartet |

**Ein Neustart bricht die laufenden Backups ab**, deshalb vermeidet ihn das Modul. `bin/kopia-restart-server`
startet den Server nur neu, wenn er angehalten ist oder wenn sich etwas geändert hat, das er beim Start
liest. Es vergleicht einen Hash dieser Dateien und Einstellungen mit dem des letzten Starts in
`state/.server-config`. Wenn Sie eine Datei hinzufügen, die der Server beim Start liest, nehmen Sie sie in
diesen Hash auf.

**Ein Update startet nie eine Instanz, die angehalten bleiben muss**: eine noch nicht konfigurierte, einen
Klon oder eine Wiederherstellung, die auf den Admin wartet, oder einen von Hand deaktivierten Server. Nur
`configure-module` aktiviert `kopia.service`. Siehe `update-module.d/20restart`.

## Rechner

```mermaid
sequenceDiagram
    actor Admin
    participant Mod as Modul
    participant K as Kopia-Server
    actor User as Benutzer des Rechners
    Admin->>Mod: einen Rechner hinzufügen
    Mod->>K: das Konto user@host anlegen
    Mod-->>Admin: Registrierungsbefehl, nur einmal angezeigt
    Admin->>User: den Befehl senden
    User->>K: ihn ausführen: den Rechner verbinden
    Note over Admin,User: Desktop: Der Admin fügt die Ordner hinzu<br/>Server: Das Skript sichert das Home-Verzeichnis
    loop nach Zeitplan
        User->>K: sichern
    end
    Mod->>K: die Backups stündlich prüfen
    Mod-->>Admin: E-Mail, wenn ein Rechner verspätet ist
```

### Passwörter

Jeder Rechner hat sein eigenes Konto `user@host` und sein eigenes zufälliges Passwort. Das Modul speichert nur
einen Hash davon. Das Passwort erscheint ein einziges Mal, im Registrierungsbefehl.

NS8 bewahrt die Ausgabe jeder Aufgabe etwa 8 Stunden in Redis auf. Damit das Passwort dort nicht steht, sendet
die Oberfläche mit `add-client` und `reset-client-password` einen öffentlichen Schlüssel, und die Aktion
verschlüsselt ihre Ausgabe dafür. Nur die geöffnete Seite kann sie lesen. Ohne diesen Schlüssel ist die Ausgabe
Klartext. Das ist bei `api-cli` der Fall oder wenn die Seite nicht über HTTPS ausgeliefert wird.

Ein Zurücksetzen gibt demselben Konto ein neues Passwort. Der Rechner findet seine alten Backups wieder, sobald
er den neuen Befehl ausführt.

### Zugriffskontrolle

| Ein Rechner kann | Ein Rechner kann nicht |
| --- | --- |
| dem Repository Backups hinzufügen | ein Backup direkt löschen |
| seine eigenen Backups sehen und wiederherstellen | die Backups eines anderen Rechners sehen |
| seine eigenen Richtlinien und die globale lesen | eine Richtlinie oder sein eigenes Konto ändern |

**Der Admin wählt die Ordner.** In KopiaUI schreibt **New Snapshot** eine Richtlinie, was ein Rechner nicht darf.
Der Admin legt deshalb eine Richtlinie je Ordner an, und KopiaUI sichert jeden Ordner, der eine hat.

**Alte Backups laufen trotzdem ab.** Nach jedem Backup bittet der Rechner den Server, die Aufbewahrung
anzuwenden. Ein Rechner, der nicht mehr sichert, behält seine letzten Backups.

Diese Regeln haben zwei Grenzen:

- Wer den Registrierungsbefehl hat, kann die Backups dieses Rechners lesen. Er kann auch gefälschte Backups mit
  frei gewähltem Datum senden, die die echten aus der Aufbewahrung verdrängen. Das Cluster-Backup schützt davor.
- Die Regeln schützen das Repository, nicht den Rechner. Dessen Benutzer kann KopiaUI beenden oder mit einer Datei
  `.kopiaignore` Dateien auslassen.

Die Regeln stehen in `bin/kopia-apply-config`.

## Warnungen

`bin/kopia-check` läuft stündlich. Es sucht Probleme und sendet eine E-Mail, wenn ein Problem beginnt, und eine,
wenn es vorbei ist. Das [Administratorhandbuch](admin-guide.md#warnungen) listet alle E-Mails auf, wer sie erhält
und wann.

### Zustand eines Rechners

Jeder Ordner hat seinen eigenen Zustand. Der aktivierte Ordner mit dem schlechtesten Zustand bestimmt den Zustand
des Rechners.

| Zustand | Bedeutung |
| --- | --- |
| `ok` | jeder aktivierte Ordner hat ein aktuelles Backup |
| `late` | ein Ordner hat die Schwelle des Besitzers erreicht, standardmäßig 48 Stunden |
| `late_admin` | ein Ordner hat die Schwelle der Admins erreicht, standardmäßig 96 Stunden |
| `never_seen` | noch kein Backup. Der Rechner erhält trotzdem die Verspätungs-E-Mails, gezählt ab seiner Erstellung |
| `disabled` | alle Ordner sind deaktiviert. Nie verspätet |
| `unknown` | Kopia hat die Liste der Backups oder Richtlinien nicht geliefert |

Das Alter eines Ordners zählt ab seinem letzten Backup oder ab der ersten Prüfung, die ihn aktiviert gesehen hat,
falls diese später liegt. Ein neuer Ordner hat also die ganze Frist, bevor er verspätet ist. Dieses erste Datum ist
der Wert `since` in `alerts.json`.

Ein Backup, dessen Datum mehr als 1 Stunde in der Zukunft liegt, zählt nicht: Die Uhr des Rechners geht falsch. Der
Ordner wird als `clock_ahead` markiert.

Dateien, die nicht gelesen werden konnten, machen einen Rechner nicht verspätet. Sie werden getrennt verfolgt, mit
eigenen E-Mails.

Siehe `folder_states()` und `client_reports()` in `kopia_module.py`.

### Schritte der Prüfung

1. Aufhören, wenn `kopia.service` nicht aktiviert ist: Die Instanz ist absichtlich angehalten.
2. Etwa 2 Minuten warten, wenn der Server nicht antwortet, damit ein normaler Neustart keine E-Mail auslöst.
3. Den Server prüfen, dann die Festplatte.
4. Aufhören, wenn der Server weiterhin nicht antwortet. Über die Rechner ist nichts bekannt, also ändert sich ihr
   Zustand nicht.
5. Eine Wartung fortsetzen, die ein fehlgeschlagenes Cluster-Backup pausiert hinterlassen hat.
6. Den S3-Bucket prüfen, dann die Rechner.

### Keine E-Mail verloren, keine E-Mail doppelt

`alerts.json` hält fest, wer worüber informiert wurde. Dafür gelten drei Regeln:

- **Eine E-Mail wird erst festgehalten, wenn der Smarthost sie angenommen hat.** Eine abgelehnte E-Mail wird bei der
  nächsten Prüfung erneut versucht.
- **Der Besitzer und die Admins haben getrennte Einträge.** Eine falsche Adresse des Besitzers hält die E-Mail an die
  Admins nie zurück.
- **Nur `kopia-check` schreibt die Datei.** Die Aktionen lesen sie.

Die Datei liegt auf einer Festplatte, die voll sein kann, und gerade dann ist die E-Mail zur Festplatte am
wichtigsten. Kann sie nicht geschrieben werden, kommt ihr Inhalt in eine Datei im Arbeitsspeicher, damit dieselbe
E-Mail nicht jede Stunde hinausgeht.

Die Festplattenwarnung beginnt bei 85 % und endet unter 80 %. Der Abstand vermeidet eine E-Mail pro Stunde, wenn die
Festplatte um einen Wert herum schwankt.

Die E-Mails gehen über den Smarthost des Clusters. Die Benachrichtigungen von Kopia selbst werden nicht verwendet: Sie
scheitern an einem Smarthost mit selbstsigniertem Zertifikat.

Die Regeln stehen in `kopia_alerts.py`, das keine weiteren Abhängigkeiten hat, und werden in
`tests/unit/test_alerts.py` getestet.

## Integritätsprüfung

`bin/kopia-verify` läuft jeden Sonntag um 03:00. Es prüft, dass keine Datendatei fehlt, lädt dann einen Teil der Daten
herunter und prüft ihn. Der Anteil steht in `verify_percent`. Wird es nicht fertig, hört es kurz vor dem Lauf der
nächsten Woche auf und hält das fest.

Nach einer Wiederherstellung läuft es einmal mit `--snapshots` und liest stattdessen den Baum jedes Snapshots. Einem
Backup, das während des Cluster-Backups endete, können in der wiederhergestellten Kopie Daten fehlen, und nur diese
Prüfung findet das.

## Backup und Wiederherstellung

Das Cluster-Backup enthält die Dateien des Modulzustands und das Volume `kopia-repository`. Die Liste steht in
[state-include.conf](../../imageroot/etc/state-include.conf). Der Admin kann das Repository auslassen. Im S3-Modus
fehlt es immer, da es im Bucket liegt.

Vor dem Backup tut `bin/module-dump-state` drei Dinge:

1. Es schreibt `state-exclude.conf` neu, um das Repository ein- oder auszuschließen. NS8 hat dafür keine Option.
2. Es speichert die Richtlinien der Rechner und Ordner in `policies.json`. Sie liegen im Repository, und ohne sie hat
   ein Desktop nichts zu sichern.
3. Es pausiert die Kopia-Wartung, wenn das Repository im Backup ist. Die Wartung löscht Dateien, was die Kopie
   unbrauchbar machen würde. Die Rechner können weiter sichern: Sie fügen nur Dateien hinzu.

Nach dem Backup setzt `bin/module-cleanup-state` die Wartung fort. Ist das Backup fehlgeschlagen, setzt `kopia-check`
sie nach 24 Stunden fort.

Eine Wiederherstellung bringt den Zustand und das Repository zurück, dann legt `kopia-apply-config` die Konten der
Rechner neu an. War das Repository nicht im Backup, importiert es auch die gespeicherten Richtlinien. Die Rechner
verbinden sich ohne jede Änderung wieder.

Eine Wiederherstellung oder ein Klon behält den Client-Port seiner Quelle. Nutzt eine andere Instanz des Knotens diesen
Port, bleibt die neue angehalten. Im S3-Modus bleibt sie immer angehalten, wie unter [S3-Modus](#s3-modus) erklärt.

## Aktionen

Jede Aktion prüft ihre Eingabe mit der `validate-input.json` neben ihr, sofern sie eine erwartet. Die Einstellungen
stehen in
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

| Aktion | Zweck |
| --- | --- |
| **Modul** | |
| `create-module` | die Passwörter und das Modulzertifikat erzeugen |
| `configure-module` | die Einstellungen speichern, das Repository anlegen oder verbinden, den Server starten |
| `get-configuration` | die Einstellungen ausgeben, nie ein Passwort |
| `get-health` | den Zustand des Servers, der Festplatte, des S3-Buckets und der letzten Integritätsprüfung ausgeben |
| `send-test-mail` | eine Testmail senden |
| `restore-module`, `clone-module` | die wiederhergestellte oder geklonte Instanz starten oder angehalten lassen |
| `destroy-module` | den Client-Port in der Firewall schließen |
| **Rechner** | |
| `list-clients` | die Rechner mit Zustand, letztem Backup, Größe und Fehlern auflisten |
| `add-client` | einen Rechner anlegen und seinen Registrierungsbefehl ausgeben |
| `reset-client-password` | ein neues Passwort und einen neuen Registrierungsbefehl ausgeben |
| `get-client-enrollment` | URL, Fingerabdruck und Identität ausgeben, ohne das Passwort |
| `set-client-owner` | die E-Mail-Adresse des Besitzers ändern |
| `count-snapshots` | die unter einem Namen verbliebenen Snapshots zählen, bevor er wieder verwendet wird |
| `remove-client` | das Konto entfernen, auf Wunsch auch seine Snapshots |
| **Ordner** | |
| `list-client-folders` | die Ordner eines Rechners mit Zustand, letztem Backup und Fehlern auflisten |
| `add-client-folder` | einen zu sichernden Ordner hinzufügen |
| `disable-client-folder` | die Backups eines Ordners anhalten und seine Snapshots behalten |
| `enable-client-folder` | sie wieder aufnehmen |
| `set-client-excludes` | festlegen, was ein Ordner aus seinen Backups auslässt |
| `remove-client-folder` | einen Ordner und alle seine Snapshots entfernen |
