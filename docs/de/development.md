# Entwicklung

[English](../development.md) · [Français](../fr/development.md) · [Español](../es/development.md) · [Italiano](../it/development.md) · **Deutsch**

Wie man ns8-kopia testet und prüft, für Entwickler. Wie das Modul intern funktioniert, steht in der
[Architektur](architecture.md).

## Tests

Die Robot-Framework-Tests in [tests/](../../tests/) laufen in der CI auf einem frischen NS8-Knoten,
eine Datei je Thema. Der Knoten installiert und konfiguriert das Modul und tritt dann als
sein eigener Client auf: Er führt das Registrierungsskript für Desktops in einem
kopia-Container aus, sichert 150M Zufallsdaten und stellt sie mit einer Prüfsumme wieder her.
Die Tests prüfen außerdem, dass ein Rechner seine Snapshots nicht löschen kann, dass der
Server die Aufbewahrung anwendet, dass jedes integrierte Ausschlussmuster seine Dateien in
einem echten Snapshot überspringt und dass Lesefehler gemeldet werden. Geprüft werden auch
die Ordner eines Rechners, das Zurücksetzen des Passworts und die versiegelte Ausgabe der
Registrierung. Eine zweite Instanz läuft im S3-Modus gegen einen lokalen RustFS-Server: Backup und
Wiederherstellung über den Bucket, die Sperre des Backends, falsche Schlüssel und ein nicht
erreichbarer Bucket. Eine letzte Suite sichert beide Instanzen mit dem Cluster-Backup,
entfernt sie und stellt sie wieder her: Die lokale startet von selbst, die S3-Instanz wartet
angehalten, auch nach einem Update, bis ihre Einstellungen gespeichert werden. Danach
entfernen die Tests die Module.

Die CI führt die Suite zweimal aus. Das Installationsszenario beginnt mit dem zu testenden
Image. Das Update-Szenario installiert das in der stephdl-Forge veröffentlichte Release,
sichert damit einen Rechner, aktualisiert auf das zu testende Image und prüft, dass die
Einstellungen, das Rechnerkonto, sein Ordner und sein Snapshot erhalten bleiben, bevor der
Rest der Suite läuft.

Das Skript für Linux-Server ist nicht abgedeckt: Sein systemd-Benutzer-Timer benötigt eine
echte Anmeldesitzung. Testen Sie es von Hand auf einem Linux-Rechner.

### Prüfungen

`.github/workflows/checks.yml` führt bei jedem Pull Request und jedem Push auf main drei Jobs
aus. Die Unit-Tests laufen außerdem bei jedem Push vor dem Bau des Images: Schlägt einer
fehl, wird kein Image veröffentlicht. Die Workflows enthalten die Versionen der Werkzeuge,
denen Renovate folgt. Um die Prüfungen von Hand auszuführen:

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

Die Unit-Tests in [tests/unit/](../../tests/unit/) führen das echte `kopia-check` mit
Kopia-Testdaten und E-Mail-Attrappen aus. Robot liest sie nicht.
`test_restart.py` führt `kopia-restart-server` und `update-module.d/20restart` mit
Attrappen von `systemctl` und `runagent` aus.

## Übersetzungen

Die Oberfläche ist ins Englische, Französische, Italienische, Deutsche, Spanische,
Portugiesische und Baskische übersetzt, in `ui/public/i18n/<lang>/translation.json`. Die
README und die Seiten in `docs/` sind ins Französische, Spanische, Italienische und Deutsche
übersetzt, in `README.<lang>.md` und `docs/<lang>/`.
