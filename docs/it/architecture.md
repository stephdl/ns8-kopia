# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona ns8-kopia al suo interno. Per l'uso quotidiano del modulo, vedere la
[guida per l'amministratore](admin-guide.md).

## Rete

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

Le macchine si collegano direttamente a Kopia sulla sua porta pubblica, 51515 per impostazione
predefinita. Non passano mai da Traefik: il suo timeout di lettura di 60 secondi interrompe
qualsiasi backup più lungo di un minuto, perché Kopia mantiene un unico flusso gRPC per
l'intero backup.

Su quella porta Kopia offre TLS con un certificato del modulo, autofirmato, valido 10 anni. Le
macchine ne fissano l'impronta SHA256 e ignorano le sue date, quindi la sua scadenza non
interrompe i backup, e un cambio di nome host o un rinnovo di Let's Encrypt non li
compromettono mai. Traefik pubblica solo l'interfaccia web di amministrazione sulla porta 443,
con Let's Encrypt se richiesto. La stessa interfaccia web risponde anche sulla porta client,
dietro lo stesso accesso di amministratore.

I client si collegano solo in uscita. Sul lato NS8, il modulo apre la porta client nel
firewall. La porta deve essere fuori dall'intervallo dell'allocatore di porte di NS8 (da 20000
a 45000), così l'allocatore non la assegna mai a un altro modulo.

## Componenti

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

Lo stato del modulo è la fonte di riferimento. Kopia conserva i suoi utenti nel repository, ma
al repository ne può mancare qualcuno: un account creato mentre il backup copiava il
repository, o un backup fatto prima che il repository vi fosse incluso. Per questo
`kopia-apply-config` trasferisce lo stato in Kopia: crea gli account mancanti con il loro hash
salvato, reimposta le ACL se sono cambiate e imposta il criterio globale. Non elimina mai un
account. Solo `remove-client` lo fa. Viene eseguito dopo `configure-module`, `update-module` e
un ripristino.

Il repository è un repository Kopia su filesystem nel volume `kopia-repository`, oppure un
repository S3 quando `REPOSITORY_BACKEND=s3`. Viene creato al primo `configure-module`, con la
password generata da `create-module`. Il server esegue la manutenzione da sé, con l'identità
fissa `server@kopia` impostata alla creazione del repository, così un cambio di host non la
ferma.

Quando alla creazione ci sono più di 3 GB liberi, il volume riceve un file di 1 GB,
`RESERVED-SPACE-delete-if-disk-full`. Eliminandolo, Kopia ha lo spazio per completare il
proprio lavoro quando il disco è pieno. Un disco pieno può danneggiare un repository su
filesystem.

### Modalità S3

`05validate_storage` prova prima le nuove impostazioni S3 in un container temporaneo, con un
file di configurazione temporaneo, prima che `10save` salvi qualcosa. Chiavi errate, un bucket
errato o un certificato non valido vengono rifiutati in questa fase e il server in esecuzione
mantiene la sua connessione. Una posizione senza repository è accettata solo per il primo: una
volta che un repository esiste, un nuovo bucket o prefisso deve già contenerlo. `40repository`
si connette poi con `kopia repository connect s3`, e crea il repository solo alla prima
configurazione, quando Kopia risponde che la posizione non ne contiene nessuno. Le chiavi S3 si
trovano in `secrets/kopia.env` come `AWS_ACCESS_KEY_ID` e `AWS_SECRET_ACCESS_KEY`, che Kopia
legge, e un'autorità di certificazione in `certs/s3-ca.pem`. `kopia repository connect` copia
tutto in `repository.config` nel volume `kopia-config`. Quel volume non è incluso nel backup,
quindi un ripristino si connette di nuovo a partire dallo stato.

`state/.s3-connected` contiene un hash delle opzioni, delle chiavi e dell'autorità usate per
l'ultima connessione. Quando non corrisponde più, `40repository` ferma il server e si connette
di nuovo. Se non ci riesce, avvia il server con la connessione precedente. La dimensione della
cache viene salvata con `kopia cache set`, e `kopia-restart-server` riavvia il server quando
`CACHE_SIZE_GB` è cambiato.

`05validate_storage` rifiuta un cambio di `REPOSITORY_BACKEND` una volta che un repository
esiste, a meno che il server in esecuzione non usi già il backend richiesto. È così che si
conclude lo spostamento manuale della guida per l'amministratore. Un repository esiste quando il
volume locale contiene `data/kopia.repository.f`, quando è presente `state/.s3-connected`, o
quando `restore-module` o `clone-module` hanno scritto `state/.restored`. Il clone di
un'istanza S3 elimina il file `.s3-connected` copiato, e `update-module` lascia ferma
un'istanza S3 senza quel file, così non si avvia mai sul bucket della sorgente prima che
l'amministratore ne salvi le impostazioni.

### Unità systemd

Tutte le unità sono unità utente del modulo.

| Unità | Ruolo |
| --- | --- |
| `kopia.service` | il pod rootless |
| `kopia-server.service` | il container `kopia server start` |
| `kopia-check.timer` | ogni ora, esegue `bin/kopia-check`: controllo del server, controllo del disco, stati delle cartelle, mail di ritardo e di errore, ripresa della manutenzione, controllo del bucket S3. Si avvia senza il server |
| `kopia-verify.timer` | domenica alle 03:00, esegue `bin/kopia-verify`: controllo di integrità settimanale |
| `kopia-verify-snapshots.service` | avviato dopo un ripristino, esegue `bin/kopia-verify --snapshots` |

`configure-module` e `update-module` chiamano `bin/kopia-restart-server`, poiché un riavvio
interrompe i backup in corso. Riavvia il server quando `kopia-server.service` non è attivo, o
quando l'impronta in `state/.server-config` è cambiata. L'impronta è uno SHA256 di
`TRAEFIK_HOST`, `CLIENT_PORT`, `KOPIA_IMAGE` e `CACHE_SIZE_GB`, di `secrets/kopia.env` e
`certs/client.pem`, e di `systemctl --user cat kopia.service kopia-server.service`, drop-in
inclusi. Le righe vuote e le righe di commento delle unità vengono scartate, quindi conta solo
una modifica di direttiva. Un file che il server legge all'avvio deve far parte dell'impronta.
Esegue prima `systemctl --user daemon-reload`, così systemd riavvia con i file di unità di cui
ha calcolato l'hash, anche dopo una modifica a mano. Se il reload o una lettura fallisce, lo
script lo registra ed esce con 1: non riavvia nulla e mantiene la vecchia impronta, così
l'esecuzione successiva riprova. Scrive la nuova impronta solo dopo un riavvio riuscito.
Riavvia `kopia.service`, poi avvia `kopia-server.service`: un'unica richiesta per entrambe le
unità termina il pod mentre si sta avviando. La versione 1.5.3 non calcolava l'hash di alcuna
unità, quindi il primo aggiornamento da quella versione riavvia il server una volta.

`update-module.d/20restart` non fa nulla quando `kopia.service` non è abilitato. Solo
`configure-module` lo abilita, dopo che l'host è stato salvato. Quindi un aggiornamento lascia
ferme un'istanza mai configurata, un clone o un ripristino in attesa e un server disabilitato a
mano. Lascia ferma anche un'istanza S3 senza `.s3-connected`. Altrimenti abilita i timer, chiama
`kopia-restart-server` ed esegue `kopia-apply-config`.

## Macchine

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

Ogni macchina ha il proprio account `user@host` e la propria password casuale. Il modulo
conserva solo l'hash scrypt di quella password. La password compare una sola volta, all'interno
dello script di registrazione restituito quando la macchina viene aggiunta o quando la sua
password viene reimpostata.

Il core conserva l'output dei task in Redis per circa 8 ore. L'interfaccia invia la chiave
pubblica di una coppia di chiavi RSA che esiste solo nella pagina, nel campo `public_key` di
`add-client` e `reset-client-password`. L'azione cifra il proprio output per quella chiave,
così in Redis arriva solo testo cifrato e da lì la password non può essere riletta. Se chiamate
da `api-cli` senza `public_key`, le due azioni restituiscono testo in chiaro. L'interfaccia fa
lo stesso quando il browser non dispone di WebCrypto, cosa che accade solo quando la pagina non
è servita tramite HTTPS.

Una reimpostazione assegna alla stessa identità una nuova password. La macchina ritrova i suoi
vecchi snapshot dopo aver eseguito il nuovo script. Fino ad allora, la vecchia password nel suo
portachiavi non funziona più.

### Controllo degli accessi

ACL predefinite: una macchina vede e crea solo i propri snapshot, e non può eliminarne nessuno.
Legge i propri criteri, il criterio dell'host e il criterio globale. Può aggiungere contenuti al
repository, cosa necessaria a ogni backup. Non può modificare alcun criterio né il proprio
account.

Per questo un desktop non può scegliere le proprie cartelle. In KopiaUI, **New Snapshot**
(nuovo snapshot) scrive un criterio, e la macchina può solo leggere i propri criteri.
L'amministratore crea invece un criterio per ogni cartella, e KopiaUI esegue lo snapshot di
ogni cartella che ha un criterio.

I vecchi snapshot scadono comunque: dopo ogni snapshot la macchina chiede al server di applicare
la conservazione del criterio, e il server li elimina. Una macchina che smette di eseguire il
backup conserva i suoi ultimi snapshot.

Chiunque possieda lo script può leggere e ripristinare i backup di quella macchina, da
qualsiasi luogo, ma non eliminarli direttamente. Non è una protezione completa: è la macchina a
stabilire l'orario dei propri snapshot, quindi uno script rubato può crearne di falsi che
spingono quelli veri fuori dalla conservazione. Il backup del cluster, con la sua conservazione,
è la soluzione di ripiego.

Le ACL proteggono i criteri nel repository, non la macchina stessa. Il suo utente può comunque
escludere qualsiasi cartella con un file `.kopiaignore`, che non passa mai dal server. Lo stesso
utente può anche chiudere KopiaUI o disconnettersi dal repository. Il modulo non può costringere
una macchina a eseguire il backup, può solo accorgersene.

## Avvisi

`kopia-check` viene eseguito ogni ora e calcola lo stato di ogni cartella di ogni macchina con
`folder_states()` in `kopia_module.py`. Una cartella è qualsiasi percorso con un criterio o uno
snapshot, snapshot incompleti compresi. I percorsi devono coincidere esattamente, come in Kopia:
`C:\Users\X` e `c:\users\x` sono due cartelle. Una cartella il cui criterio proprio ha una
pianificazione manuale è disabilitata e non è mai in ritardo. Una pianificazione manuale
sull'intera macchina non conta.

L'età di una cartella abilitata è l'ora attuale meno la più recente di due date: il suo ultimo
snapshot utilizzabile, e `since`, il momento in cui `kopia-check` ha visto per la prima volta la
cartella abilitata. Uno snapshot utilizzabile è completo e termina al massimo 1 ora nel futuro.
Uno che termina più avanti proviene da un orologio errato sulla macchina: non conta per l'età, la
dimensione o gli errori, e la cartella riceve `clock_ahead` finché quello snapshot esiste. La
peggiore cartella abilitata determina lo stato della macchina. Una macchina senza alcuno
snapshot utilizzabile è `never_seen` e il suo conteggio parte dal giorno di creazione del suo
account, quindi anche un desktop rimasto senza cartelle riceve le mail di ritardo. Una macchina
le cui cartelle sono tutte disabilitate non è mai in ritardo e ha lo stato `disabled`.

`since` si trova in `alerts.json`, sotto `folders`, e solo `kopia-check` lo scrive. Le azioni lo
leggono con gli stessi valori predefiniti, quindi una cartella che `kopia-check` non ha ancora
visto viene contata da adesso ovunque. Una cartella disabilitata perde il suo `since`: una volta
riabilitata, ottiene di nuovo l'intero intervallo. `kopia-check` non può accorgersi di una
cartella disabilitata e poi riabilitata, o rimossa e poi aggiunta di nuovo, tra due esecuzioni.
In questo caso il vecchio `since` rimane, e la cartella può risultare subito in ritardo.

Ogni macchina ha due record sotto `machines`, `owner` e `admin`. Ognuno ha `at`, l'ora
dell'ultima mail di ritardo a quel ruolo, e `folders`, le cartelle di cui quel ruolo è stato
informato. Una cartella esce dall'elenco non appena non è più in ritardo per quel ruolo, senza
alcuna mail. Un ruolo riceve una mail di ritardo quando una delle sue cartelle in ritardo non è
nel suo elenco: subito se non c'è un record, altrimenti non prima di 24 ore dopo `at`. Un `at`
nel futuro non è considerato attendibile e non trattiene la mail. La mail nomina tutte le
cartelle in ritardo per quel ruolo, prima quelle nuove, e tutte risultano così comunicate. Non
indica alcuna età: l'elenco mostra l'ultimo backup di ogni cartella. Un ruolo informato
sull'intera macchina, il percorso vuoto, è considerato informato di tutte le cartelle ancora in
ritardo all'esecuzione in cui compare il primo backup. Queste cartelle sostituiscono il percorso
vuoto, senza alcuna mail. Una macchina che torna dal livello admin al livello proprietario non
riceve mail. Se in seguito una cartella supera di nuovo il livello admin, gli amministratori
ricevono una nuova mail. La mail di ritorno alla normalità parte quando nessuna cartella è in
ritardo per il proprietario, a ogni ruolo che ha un record, e lo rimuove.

Un record esiste solo quando quel ruolo ha ricevuto la sua mail di ritardo, quindi il rifiuto
dell'indirizzo del proprietario non blocca mai gli amministratori. Le regole si trovano in
`kopia_alerts.py`, che non importa codice dell'agent, di SMTP o di Kopia. `kopia-check` salva il
file dopo ogni mail partita. Se si interrompe tra lo smarthost e quel salvataggio, l'ultima mail
parte di nuovo all'esecuzione successiva. Un ruolo senza alcun indirizzo non ha record: riceve
la sua mail una volta impostato un indirizzo. Un proprietario che è anche amministratore riceve
solo la mail di ritorno alla normalità degli amministratori, che cancella entrambi i record. Una
mail agli amministratori è considerata consegnata quando almeno uno di loro l'ha accettata.
`send_mail()` registra nel log gli indirizzi rifiutati.

Per impostazione predefinita `alerts.json` si trova sullo stesso disco del volume
`kopia-repository`, quindi quel disco può essere pieno. Un salvataggio non interrompe mai
l'esecuzione. Quando non si riesce a scrivere `alerts.json`, `State` registra un avviso, rimuove
il file parziale `alerts.json.tmp` e scrive lo stesso contenuto in `kopia-alerts.json` nella
directory runtime dell'utente dell'istanza: `XDG_RUNTIME_DIR`, oppure `/run/user/<uid>`. Quella
directory è in memoria, quindi la mail di disco pieno non viene inviata di nuovo ogni ora.
`State.load()` preferisce quel file, che esiste solo finché è più recente, e lo ignora se è
danneggiato. Le azioni lo leggono allo stesso modo e non scrivono nulla. Il primo salvataggio
riuscito di `alerts.json` lo rimuove. Un riavvio della macchina lo fa perdere: torna lo stato di
`alerts.json`, e una mail può essere inviata di nuovo. Quando non si riesce a scrivere nessuno
dei due file, l'esecuzione continua e lo registra nel log, e le mail di quell'esecuzione possono
ripetersi alla successiva.

Un file senza la chiave di primo livello `folders` proviene da una versione precedente. Alla
prima esecuzione, prima di qualsiasi mail, ogni `since` è l'ultimo snapshot utilizzabile della
cartella. Una cartella che non ne ha viene contata da adesso, tranne su una macchina che ha un
record. In quel caso viene contata dall'ultimo snapshot utilizzabile della macchina, cartelle
disabilitate comprese, o dalla data di creazione se non ce n'è nessuno: la data da cui contava
la versione precedente. Le azioni leggono il file con la stessa regola. Ogni record esistente
riceve le cartelle ora in ritardo per il suo ruolo, e mantiene il suo `at`. Una macchina già
avvisata non riceve nuove mail. Una macchina indicata per errore come in orario riceve le sue
mail di ritardo. I vecchi valori vengono convertiti in lettura: `"ok"` non produce alcun record,
`"owner"` il record del proprietario, `"admin"` entrambi, con `at` impostato al momento della
conversione. Quando `policy list` fallisce, non viene valutato nulla, non parte alcuna mail,
`since` e i record restano invariati, e l'esecuzione successiva è ancora la prima. Una versione
precedente del modulo non può leggere il nuovo formato.

Gli errori di lettura sono tracciati a parte, sotto `errors` in `alerts.json`. Una macchina è in
errore quando l'ultimo snapshot utilizzabile di una delle sue cartelle abilitate ha un
`stats.errorCount` diverso da zero. Kopia memorizza il percorso e il motivo di ogni errore in
`rootEntry.summ.errors` del manifest, quindi `snapshot list` fornisce tutto senza aprire lo
snapshot. Quell'elenco contiene anche gli errori ignorati da un criterio, senza nulla che li
distingua, quindi il conteggio proviene solo da `stats.errorCount`. Il proprietario e gli
amministratori ricevono una mail quando la macchina entra in errore e una quando torna pulita.

`kopia-check` viene eseguito in questo ordine:

1. Se `kopia.service` non è abilitato, si ferma qui e non scrive nulla. Questo copre un'istanza
   mai configurata, un clone in attesa e un ripristino in attesa. Il test viene prima di
   qualsiasi test sulla porta: su un clone in attesa la porta risponde 401, ma per l'istanza
   sorgente. Un avviso chiede di salvare le impostazioni quando `kopia-server.service` è
   comunque in esecuzione. `update-module.d/20restart` si ferma allo stesso test, quindi un
   aggiornamento del modulo non avvia nessuna istanza di questo tipo.
2. Se la radice del server non risponde 401, attende con `wait_server()`: 60 tentativi a
   distanza di 2 secondi, circa 2 minuti quando la porta rifiuta la connessione, di più quando
   la connessione resta appesa. Un normale riavvio rientra in questo tempo.
3. Legge `alerts.json` e le impostazioni, dopo l'attesa.
4. Invia la mail di server non disponibile o di server di nuovo disponibile.
5. Controlla il disco, con il server attivo o no.
6. Con il server non disponibile si ferma qui, exit 0, e non salva altro che `server_up` e
   `disk_full`. Un vecchio file non viene convertito, e non viene creata la chiave `folders`,
   così l'esecuzione successiva con il server è ancora la prima. Anche la pausa di manutenzione
   scaduta attende il server.
7. Con il server attivo: ripresa della manutenzione, controllo del bucket S3, macchine, poi un
   salvataggio completo.

`kopia-check.service` ha `After=kopia-server.service` e nessun `Requisite=`, quindi viene
eseguito anche senza il server. Entrambe le unità di verifica mantengono `Requisite=`: hanno
bisogno del server, e un comando fallito invierebbe una falsa mail di "verifica fallita".

`server_up` e `storage_reachable` seguono un'unica regola, `admin_mail_due()` in
`kopia_alerts.py`. `false` significa che gli amministratori sono stati informati. Una chiave
assente vale `true`. Senza destinatari amministratori la chiave torna a `true`, "non
informati", e non parte alcuna mail, così la mail parte una volta impostato un amministratore.
Altrimenti una mail parte quando lo stato è diverso da quello memorizzato, e il nuovo stato
viene salvato solo dopo che una mail è stata accettata. Una mail rifiutata viene ritentata
all'esecuzione successiva. Una mail di ritorno alla normalità non attende mai gli
amministratori: nessuno era stato informato del problema. Un `storage_reachable: false` scritto
da una versione precedente, che lo salvava con o senza mail, è considerato comunicato quando ci
sono amministratori impostati.

`disk_full` segue la stessa regola, con `false` come valore normale. Il disco è il volume
`kopia-repository`, o `kopia-cache` in modalità S3, letto con `podman volume inspect` e
`statvfs`, quindi non serve alcun container. Un volume montato con bind viene letto sul
suo dispositivo. Entrambe le soglie confrontano `percent` di `disk_usage()`, arrotondato a un
decimale come lo mostra la pagina Stato. Il disco è pieno a partire dall'85 %, normale sotto
l'80 %, e tra i due mantiene il valore memorizzato: `disk_full()` in `kopia_alerts.py`. Una chiave
assente vale `false`, e un disco normale non la aggiunge. Quando non si riesce a leggere il
volume, o il suo totale è 0, `disk_usage()` restituisce `None`: nessuna mail, e la chiave resta
com'è, anche senza amministratori. Finché il disco resta pieno non parte alcun promemoria: il
controllo registra invece un errore a ogni esecuzione. La soglia proviene da
`km.DISK_WARNING_PERCENT`, che `get-health` fornisce anche alla pagina Stato.

In modalità S3 il controllo legge anche un piccolo blob del bucket tramite il server. Quando la
lettura fallisce, richiede di nuovo lo stato del server: se nel frattempo il server si è
fermato, lo stato del bucket resta invariato e non parte alcuna mail.

Le mail passano dallo smarthost del cluster, da `noreply@<host>` a meno che non sia impostato un
mittente. I profili di notifica nativi di Kopia non vengono usati: verificano il certificato del
server SMTP e falliscono con uno smarthost che ha un certificato autofirmato.

## Controllo di integrità

`kopia-verify` viene eseguito ogni domenica alle 03:00. Controlla sempre l'indice e che ogni
pack esista, poi scarica e controlla la quota di dati impostata in `verify_percent`. Si ferma
dopo 6 giorni e 23 ore, poco prima dell'esecuzione settimanale successiva, e registra
l'esecuzione come non terminata.

Con `--snapshots` percorre invece l'albero di ogni snapshot (`kopia snapshot verify`). Viene
eseguito una volta dopo un ripristino: uno snapshot terminato mentre il backup copiava il
repository può avere dati mancanti nella copia ripristinata, e solo un attraversamento degli
snapshot lo rileva.

## Backup e ripristino

Il backup del modulo contiene `state/secrets`, `state/certs`, `state/clients.json`,
`state/alerts.json`, `state/policies.json` e il volume `kopia-repository`
([state-include.conf](../../imageroot/etc/state-include.conf)). Esclude il file dello spazio
riservato e i blob `*.tmp.*` che Kopia sta ancora scrivendo
([state-exclude.conf](../../imageroot/etc/state-exclude.conf)).

Il core non offre un'opzione per escludere un volume in fase di esecuzione, ma chiama
`module-dump-state` prima di leggere `state-exclude.conf`. Quindi `module-dump-state` riscrive
quel file nella directory di installazione a ogni backup: con `BACKUP_REPOSITORY=False` aggiunge
`volumes/kopia-repository/data`, altrimenti rimuove quella riga. `update-module` ripristina il
file fornito, e il backup successivo lo riscrive. `transfer-state` usa le proprie regole rsync,
quindi clonazione e spostamento copiano sempre il volume.

`module-dump-state` salva anche tutti i criteri tranne quello globale in `state/policies.json`,
con `kopia policy export`. I criteri delle cartelle si trovano nel repository, e senza di essi
un desktop non ha nulla di cui fare il backup.

La manutenzione di Kopia riscrive gli indici ed elimina i pack, cosa che danneggerebbe restic
mentre legge il volume. Quindi, quando il volume è incluso nel backup, `module-dump-state` mette
in pausa la manutenzione e `module-cleanup-state` la riprende dopo. Se il backup fallisce prima
della pulizia, `kopia-check` riprende una pausa più vecchia di 24 ore. Le macchine continuano a
eseguire il backup durante il backup del cluster: i pack di Kopia non cambiano mai una volta
scritti.

In modalità S3 `module-dump-state` esclude sempre il volume e non mette mai in pausa la
manutenzione: il repository si trova nel bucket e restic non lo legge.

`restore-module` ripristina lo stato e il volume, poi `kopia-apply-config` ricrea gli account
delle macchine a partire dai loro hash e importa i criteri salvati che mancano nel repository:
tutti, dopo un backup senza repository. `kopia-verify-snapshots.service` controlla poi ogni
snapshot. La porta client viene mantenuta: quando un'altra istanza sul nodo la occupa,
l'istanza ripristinata resta ferma. `clone-module` segue la stessa regola. In modalità S3
entrambe restano ferme su qualsiasi nodo, poiché la sorgente potrebbe ancora scrivere nello
stesso bucket.

## Azioni

| Azione | Scopo |
| --- | --- |
| `create-module` | genera le password del repository e di controllo e il certificato del modulo |
| `configure-module` | impostazioni, poi creazione del repository e `kopia-apply-config` |
| `get-configuration` | impostazioni, mai una password |
| `add-client` | crea `user@host`, restituisce gli script con la password |
| `reset-client-password` | nuova password, restituisce i nuovi script |
| `get-client-enrollment` | URL, impronta e identità, senza la password |
| `list-clients` | macchine con ultimo backup, `folder_count`, `total_size` dell'ultimo snapshot utilizzabile di ogni cartella abilitata, `error_count`, e lo stato della peggiore cartella abilitata: `ok`, `late`, `late_admin`, `never_seen` senza alcuno snapshot utilizzabile, oppure `unknown` quando `snapshot list` o `policy list` fallisce. Una macchina con almeno una cartella, tutte disabilitate, è `disabled`, con o senza backup |
| `list-client-folders` | cartelle di una macchina, con `state` (`ok`, `late`, `late_admin` o `disabled`), `clock_ahead`, e la data, la dimensione e gli errori di lettura del loro ultimo snapshot utilizzabile (al massimo 1000 elencati, errori ignorati da un criterio compresi). Legge `alerts.json` e non lo scrive mai |
| `remove-client` | rimuove l'account, e i suoi snapshot con `delete_snapshots` |
| `count-snapshots` | conta gli snapshot rimasti per un `user@host`, prima che venga aggiunto di nuovo |
| `get-health` | server, uso del disco (il disco della cache in modalità S3) con la soglia di avviso `warning_percent`, o `null` quando non è leggibile, ultimo controllo di integrità, e il bucket S3 con l'indicazione se risponde |
| `send-test-mail` | invia una mail di prova a `recipient` tramite lo smarthost |
| `restore-module` | ripristina lo stato, ricrea gli account, controlla gli snapshot. In modalità S3 resta ferma in attesa di un salvataggio |
| `clone-module` | avvia un'istanza clonata a meno che la sua porta non sia occupata. In modalità S3 resta sempre ferma in attesa di un salvataggio |
| `destroy-module` | chiude la porta client nel firewall |

Ogni azione valida il proprio input con un file `validate-input.json` accanto. Tutti i campi di
configurazione sono in [configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).
