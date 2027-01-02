# ns8-kopia

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Deutsch**

Ein [Kopia](https://kopia.io)-Repository-Server für [NethServer 8](https://github.com/NethServer/ns8-core).
Ihre Windows-, Linux- und macOS-Rechner sichern mit dem Kopia-Client oder KopiaUI auf NS8.
Das Modul ergänzt, was Kopia fehlt: Rechnerkonten, die über die Oberfläche verwaltet werden,
zentrale Backup-Richtlinien, einen Status je Rechner und E-Mail-Warnungen, wenn ein Rechner
nicht mehr sichert.

Eine Instanz bedient ein Unternehmen: ACLs trennen die Rechner innerhalb eines Repositorys
voneinander. Betreiben Sie nur dann mehrere Instanzen auf einem Knoten, wenn Sie mehrere
Kunden hosten, jeden mit eigenem Repository, Passwort, Datenträger und Port.

```mermaid
flowchart LR
    M["Machines<br/>KopiaUI or kopia CLI"] -- "HTTPS gRPC :51515<br/>pinned certificate" --> K
    A[Admin browser] -- "https://host/" --> T["Traefik :443"] --> K
    subgraph NS8["NS8 node"]
        T
        K["Kopia server<br/>rootless pod"] --- V[("repository<br/>in the module backup")]
    end
```

Die Rechner verbinden sich direkt mit Kopia auf dessen eigenem Port, standardmäßig 51515,
nicht über Traefik. Jeder Rechner hat ein eigenes Konto und sieht nur seine eigenen
Snapshots. Er kann sie weder löschen noch seine Richtlinien ändern. Der Administrator legt
fest, was jeder Desktop sichert.

## Dokumentation

- [Administratorhandbuch](docs/de/admin-guide.md): das Modul konfigurieren, Rechner registrieren,
  Warnungen, Backup und Wiederherstellung, Fehlerbehebung.
- [Benutzerhandbuch](docs/de/user-guide.md): für die Person am Rechner. Das Skript ausführen,
  KopiaUI laufen lassen, Dateien auslassen, wiederherstellen.
- [Architektur](docs/de/architecture.md): Netzwerk, Modulzustand, Zugriffskontrolle, Timer und
  Aktionen.
- [Entwicklung](docs/de/development.md): Tests, Lint und Übersetzungen.

## Schnellstart

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `kopia1`. Füllen Sie dann
die Seite Einstellungen aus, oder:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "admin_password": "Admin-pass-2026"}'
```

Let's Encrypt benötigt für `host` einen gültigen öffentlichen Domainnamen, der auf den Knoten
zeigt. Setzen Sie `lets_encrypt` nur dann auf `true`, sonst schlägt die Zertifikatsanforderung
fehl.

Das Repository-Passwort wird bei der Installation erzeugt und im Modul-Backup aufbewahrt,
neben dem Repository, das es öffnet. Wer das Passwort des Cluster-Backups hat, kann die
Backups aller Rechner lesen. Bewahren Sie dieses Passwort außerhalb des Servers auf und geben
Sie es nur an Personen, die die Backups lesen dürfen.

Das Repository ist standardmäßig Teil des Cluster-Backups. Um das Backup-Ziel klein zu halten,
schalten Sie **Repository mit der Cluster-Sicherung sichern** in den Einstellungen aus: Das
Backup behält dann nur die Einstellungen, die Rechnerkonten und deren Ordner, und eine
Wiederherstellung beginnt eine neue Historie. Siehe das Administratorhandbuch.

Das Repository kann auch in einem S3-Bucket liegen, bei einem Cloud-Anbieter oder auf einem
lokalen Server wie RustFS. Der Knoten behält dann nur einen Cache. Wählen Sie dies beim
ersten Speichern der Einstellungen: Es kann später nicht über die Oberfläche geändert werden.
Siehe [S3-Speicher](docs/de/admin-guide.md#s3-speicher).

Wählen Sie den Host und den Client-Port vor dem ersten Rechner: Sie können nicht geändert
werden, solange Rechner existieren. Installieren Sie dann Kopia auf jedem Rechner und fügen
Sie ihn auf der Seite Rechner hinzu, die den auf dem Rechner auszuführenden
Registrierungsbefehl liefert. Siehe [Einen Rechner registrieren](docs/de/admin-guide.md#einen-rechner-registrieren).

## Bekannte Einschränkungen

- Die nativen Benachrichtigungsprofile von Kopia prüfen das Zertifikat des SMTP-Servers und
  haben keine Option, dies zu überspringen. Bei einem Smarthost mit selbstsigniertem
  Zertifikat schlagen sie fehl. Die Warnungen des Moduls hängen nicht von ihnen ab.
- Policy Actions (Richtlinienaktionen, `--before-snapshot-root-action`) liefen in meinen Tests
  im Servermodus nicht.
- Kopia ist jünger als restic oder Borg. Upstream wurde über seltene Beschädigungen von
  Repositorys berichtet. Das wöchentliche `kopia content verify` liest den in den Richtlinien
  festgelegten Anteil der Blobs, standardmäßig 10 %.
- Das Modul kann einen Rechner nicht zum Sichern zwingen. Es bemerkt nur, wenn einer damit
  aufhört.
