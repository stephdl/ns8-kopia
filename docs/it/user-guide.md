# Guida utente

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · **Italiano** · [Deutsch](../de/user-guide.md)

Questa guida è per chi usa una macchina il cui backup va sul server Kopia. L'amministratore
fornisce un comando di registrazione e questa pagina.

La macchina esegue il backup sul server da sola, a intervalli fissi, mentre Kopia è in
esecuzione. Ognuno vede solo i propri backup. Nessun altro tra quanti usano il server può
vederli, tranne l'amministratore.

## Eseguire il comando di registrazione

Eseguire il comando una sola volta, dopo aver effettuato l'accesso con il proprio utente, nella
propria sessione. Non eseguirlo come amministratore, root o SYSTEM: il backup verrebbe
configurato per un altro account e non si vedrebbe nulla.

- **Windows**: aprire PowerShell (non come amministratore), incollare il comando e premere
  Invio. Il comando installa KopiaUI se manca.
- **Linux e macOS**: aprire un terminale, incollare il comando e premere Invio. Se la shell è
  fish, digitare prima `sh`, poi incollare. Su Debian, Ubuntu e Fedora il comando installa
  KopiaUI se manca: sudo chiede la password. Su macOS installa KopiaUI con Homebrew se
  Homebrew è presente. Altrimenti installare prima KopiaUI, da
  <https://kopia.io/docs/installation/#macos-gui-installer>.
  Su Linux, se non è possibile usare sudo, il comando si ferma e lo segnala. Chiedere
  all'amministratore del computer di installare il pacchetto `kopia-ui`, poi eseguire di nuovo
  il comando con il proprio utente.

Il comando contiene una password. Non inviarlo mai a nessuno. Chiunque ne sia in possesso può
leggere i backup. La password resta nella cronologia del terminale. Se qualcun altro potrebbe
averla letta, chiedere all'amministratore di reimpostarla.

## Lasciare KopiaUI in esecuzione

Su un desktop, è KopiaUI a eseguire i backup. Senza KopiaUI, nessun backup.

KopiaUI si trova nell'area di notifica, tra le piccole icone accanto all'orologio. Dopo la
registrazione si avvia nascosto: fare clic sulla sua icona per aprirlo. Lo script attiva
**Launch At Startup** (avvio automatico all'accesso) nel menu dell'icona, così KopiaUI riparte
dopo ogni accesso. Lasciare l'opzione attiva. Su Windows l'icona può essere nascosta dietro la
freccia `^` accanto all'orologio.

L'amministratore sceglie le cartelle di cui fare il backup. KopiaUI le mostra al suo prossimo
aggiornamento, entro 4 ore. Per vederle subito, aprire KopiaUI: nel menu dell'icona, fare clic
sulla prima riga, **API Server** (server API). Nella scheda **Snapshots** (snapshot), fare clic
sul pulsante di aggiornamento, in alto a destra. Se si fa clic su **New Snapshot** (nuovo
snapshot) di propria iniziativa, l'accesso viene negato. È previsto: chiedere
all'amministratore di aggiungere la cartella.

KopiaUI esegue il backup di ogni cartella secondo la sua pianificazione, mostrata sotto
**Next Snapshot** (prossimo snapshot). Per eseguire subito il backup di una cartella, fare clic
su **Snapshot Now** (snapshot ora) sulla sua riga.

Una macchina in sospensione o spenta non esegue alcun backup. Un portatile esegue il backup da
qualsiasi luogo in cui raggiunge il server, anche da casa. L'amministratore riceve una mail
quando una cartella della macchina non ha un backup da alcuni giorni, e l'utente può riceverne
una prima di lui.

La mail elenca le cartelle in ritardo, con la data del loro ultimo backup. Accendere la
macchina, collegarla alla rete e lasciare KopiaUI in esecuzione. Se una cartella elencata non
esiste più sulla macchina, avvisare l'amministratore: resta in ritardo finché non la rimuove.
Se il server di backup si ferma, o se il suo disco è quasi pieno, è l'amministratore a
ricevere una mail: l'utente non deve fare nulla.

Se la mail dice che un backup ha una data futura, l'orologio della macchina è sbagliato.
Impostare data e ora corrette, poi avvisare l'amministratore.

### Linux con GNOME

GNOME non ha un'area di notifica, quindi KopiaUI è in esecuzione senza che si possa aprirlo.
Ubuntu include l'estensione AppIndicator che ripristina l'area di notifica. Su Fedora, Debian e
altri sistemi GNOME, installarla e abilitarla:

```sh
sudo dnf install gnome-shell-extension-appindicator   # Fedora, Rocky
sudo apt install gnome-shell-extension-appindicator   # Debian
# log out and back in, GNOME Shell only sees new extensions in a new session
gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com
```

### macOS

macOS impedisce alle app di leggere le cartelle protette nella cartella home (Mail, Messaggi,
Safari, parti di `~/Library`, e Scrivania o Documenti quando iCloud li sincronizza) finché non
ottengono **Full Disk Access** (accesso completo al disco). Senza questo permesso, i backup
saltano queste cartelle o terminano con errori. Tutti gli strumenti di backup, tranne Time
Machine, richiedono questo permesso.

1. Aprire Impostazioni di Sistema, Privacy e sicurezza, Accesso completo al disco, e abilitare
   **KopiaUI**.
2. Riavviare KopiaUI.

Il comando di registrazione fa già in modo che KopiaUI si avvii a ogni accesso.

### Server Linux

Accedere con il proprio utente tramite SSH o dalla console prima di incollare lo script, non
con `su` o `sudo -u`: il timer richiede una sessione utente di systemd. Lo script per server
Linux esegue il backup dell'intera cartella home con un timer utente di systemd,
`kopia-snapshot.timer`. Abilita il lingering, così il timer continua a funzionare dopo la
disconnessione. Se lo script non riesce ad abilitarlo, chiedere a root di eseguire
`loginctl enable-linger <user>`. Controllare il timer con:

```sh
systemctl --user list-timers kopia-snapshot.timer
```

Il timer esegue il backup solo della cartella home. Se l'amministratore aggiunge un'altra
cartella, questa non viene salvata e risulta in ritardo. Chiedere all'amministratore come farne
il backup.

## Escludere file

L'amministratore può escludere una cartella per l'utente, per esempio
`C:\Users\anna\Videos`: basta chiederlo. Si può anche fare da soli. Mettere un file
`.kopiaignore` in una cartella salvata, o in una qualsiasi delle sue sottocartelle. Contiene
una regola per riga, con la sintassi di gitignore:

```
*.iso
Downloads/
/Videos/
```

`*.iso` salta tutti i file `.iso`, `Downloads/` salta tutte le cartelle chiamate `Downloads`, e
`/Videos/` salta solo la cartella `Videos` al primo livello. Il file si applica alla sua
cartella e a tutto il suo contenuto. Se l'amministratore fa il backup di
`C:\Users\anna\Documents`, il file va in quella cartella `Documents`, non in `C:\Users\anna`.

Si applica solo ai backup successivi. I file già salvati restano per un certo tempo nei backup
precedenti.

## Ripristinare file

In KopiaUI, aprire **Snapshots**, scegliere una cartella, poi una data. **Restore**
(ripristina) ricopia i file. **Mount** (monta) apre il backup come una cartella, così si possono
copiare i file con il gestore di file.

Ripristinare sempre in una cartella nuova, mai in una già esistente. Kopia rende di sola
lettura la cartella principale di un ripristino e le assegna una data del 1970
(kopia/kopia#4324). I file al suo interno mantengono permessi e date. Se si ripristina in
`~/Images`, anche `~/Images` diventa di sola lettura.

Per ottenere una cartella normale, scegliere una di queste possibilità:

- Montare il backup con **Mount** e copiare ciò che serve con il gestore di file. Le cartelle
  copiate sono cartelle normali.
- Ripristinare in un file ZIP: digitare una destinazione che termina con `.zip`, per esempio
  `~/restore-photos.zip`, poi estrarlo con il gestore di file.
- Deselezionare **Restore Permissions** (ripristina permessi) nelle opzioni di ripristino. La
  cartella si può modificare, e i file diventano leggibili solo dal proprio utente.
- Ripristinare come al solito, poi rendere di nuovo scrivibile la cartella:
  `chmod u+w ~/restore-photos`.

Dalla riga di comando:

```sh
kopia snapshot list
kopia snapshot restore <snapshot id> /path/to/restore
```

## Nuovo computer

Quando il computer viene sostituito o reinstallato, chiedere all'amministratore un nuovo
comando.

Il nuovo script riavvia KopiaUI se è in esecuzione, così KopiaUI prende la nuova password. Su
Windows, Debian, Ubuntu e Fedora installa anche KopiaUI se manca. Eseguirlo, e i vecchi backup
ricompaiono in KopiaUI.
