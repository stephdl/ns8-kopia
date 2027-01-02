# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona ns8-kopia al suo interno, per gli sviluppatori. Per l'uso quotidiano del modulo, vedere
la [guida per l'amministratore](admin-guide.md).

Questa pagina dà le idee principali e le loro ragioni. I casi particolari sono spiegati nel codice,
accanto alle righe che li gestiscono. Ogni sezione nomina i file da leggere.

## Panoramica

- Ogni macchina esegue Kopia e invia i suoi backup a un solo server Kopia, sul nodo NS8.
- Il server li conserva in un solo repository: un volume locale o un bucket S3.
- Lo stato del modulo contiene le impostazioni, gli account delle macchine e i segreti. Il modulo li
  scrive in Kopia. Le cartelle di cui fare il backup sono criteri di Kopia, conservati nel repository.
- Sono le macchine ad avviare i backup. Il modulo non può avviarne uno, può solo notare che ne manca
  uno.
- Due timer sorvegliano i backup: un controllo ogni ora, che invia le mail di avviso, e un controllo di
  integrità ogni settimana.

## Rete

```mermaid
flowchart LR
    subgraph Internet["Macchine, ovunque"]
        D["Windows, macOS, desktop Linux<br/>KopiaUI"]
        L["Server Linux<br/>comando kopia + timer"]
    end
    A[Browser dell'admin]
    subgraph NS8["Nodo NS8"]
        T["Traefik :443"]
        FW["firewall"]
        K["Server Kopia<br/>porta client"]
        V[("repository")]
    end
    D & L -- "porta 51515<br/>certificato verificato con l'impronta" --> FW --> K
    A -- "https://host/<br/>interfaccia web di amministrazione" --> T --> K
    K --- V
```

**Le macchine si connettono direttamente a Kopia**, sulla sua porta pubblica, 51515 per impostazione
predefinita. Non passano da Traefik, perché Kopia tiene aperta una connessione per tutto il backup e
Traefik la interrompe dopo 60 secondi.

**La porta client usa un certificato del modulo**, autofirmato e valido 10 anni. Ogni macchina ne
controlla l'impronta SHA256 e nient'altro. Quindi un nuovo nome host, un rinnovo di Let's Encrypt o la
fine dei 10 anni non fermano i backup.

**Traefik serve solo l'interfaccia web di amministrazione**, sulla porta 443. La stessa interfaccia
risponde anche sulla porta client, dietro lo stesso accesso admin.

La porta client deve essere fuori dall'intervallo da 20000 a 45000. NS8 assegna le porte di
quell'intervallo ad altri moduli.

## Componenti

```mermaid
flowchart TB
    UI["Interfaccia del modulo"] -- azioni --> STATE["Stato del modulo<br/>impostazioni, account, segreti"]
    STATE --> APPLY["kopia-apply-config"]
    APPLY -- "account, regole di accesso, criterio globale" --> K["Server Kopia"]
    K --- REPO[("repository<br/>volume o bucket S3")]
    CHECK["kopia-check<br/>ogni ora"] --> K
    CHECK -- "mail di avviso" --> SMTP["smarthost del cluster"]
    VERIFY["kopia-verify<br/>ogni settimana"] --> K
```

### Stato del modulo

| File in `state/` | Contenuto |
| --- | --- |
| `secrets/kopia.env` | password del repository, dell'admin e di controllo, chiavi S3 |
| `secrets/client-hashes.json` | l'hash della password di ogni macchina |
| `certs/` | il certificato del modulo e la sua chiave, l'autorità di certificazione S3 |
| `clients.json` | le macchine, con l'email del loro proprietario |
| `alerts.json` | le mail di avviso già inviate |
| `policies.json` | una copia dei criteri delle macchine e delle cartelle, fatta a ogni backup |

Lo stato del modulo è la fonte di riferimento. Kopia conserva i suoi account nel repository, ma in un
repository ripristinato possono mancarne alcuni. `bin/kopia-apply-config` li rimette: crea gli account
mancanti dal loro hash, reimposta le regole di accesso e scrive il criterio globale. Viene eseguito dopo
`configure-module`, un aggiornamento e un ripristino. Non elimina mai un account, lo fa solo
`remove-client`.

### Repository

Il primo `configure-module` crea il repository, nel volume `kopia-repository` o nel bucket S3. Un
repository esistente viene solo connesso, mai cancellato.

Il server Kopia esegue da solo la manutenzione, con l'identità fissa `server@kopia`. Quindi un nuovo nome
host non la ferma.

Un disco pieno può danneggiare un repository locale. Quando sono liberi più di 3 GB, il volume riceve un
file da 1 GB chiamato `RESERVED-SPACE-delete-if-disk-full`. Eliminarlo dà a Kopia lo spazio per finire il
suo lavoro.

Da leggere: `configure-module/40repository`.

### Modalità S3

- **Le nuove impostazioni vengono provate prima di essere salvate.** `05validate_storage` si connette al
  bucket in un container temporaneo. Chiavi errate o un bucket sbagliato vengono rifiutati, e il server in
  esecuzione mantiene la sua connessione.
- **Un repository non viene mai sostituito da uno vuoto.** Un bucket vuoto è accettato solo alla prima
  configurazione.
- **Il tipo di archiviazione è bloccato** quando esiste un repository. Spostarlo è un lavoro manuale,
  descritto nella [guida per l'amministratore](admin-guide.md#spostare-il-repository-a-mano).
- **Due server non condividono mai un bucket.** Un clone o un ripristino resta fermo finché l'admin non
  salva le sue impostazioni, perché l'origine potrebbe usare ancora il bucket.

`state/.s3-connected` indica un'istanza connessa al suo bucket. Contiene un hash delle impostazioni di
connessione, quindi una modifica fa riconnettere `40repository`. Senza questo file, un aggiornamento non
avvia l'istanza.

### Unità systemd

Tutte le unità sono unità utente del modulo.

| Unità | Ruolo |
| --- | --- |
| `kopia.service` | il pod rootless |
| `kopia-server.service` | il server Kopia, in quel pod |
| `kopia-check.timer` | controllo ogni ora, vedere [Avvisi](#avvisi). Viene eseguito anche senza il server, per segnalare che è fermo |
| `kopia-verify.timer` | controllo settimanale, vedere [Controllo di integrità](#controllo-di-integrità) |
| `kopia-verify-snapshots.service` | controllo di tutti gli snapshot, avviato dopo un ripristino |

**Un riavvio interrompe i backup in corso**, quindi il modulo lo evita. `bin/kopia-restart-server` riavvia
il server solo quando è fermo, o quando è cambiato qualcosa che legge all'avvio. Confronta un hash di
questi file e impostazioni con quello dell'ultimo avvio, in `state/.server-config`. Se si aggiunge un file
che il server legge all'avvio, aggiungerlo a quell'hash.

**Un aggiornamento non avvia mai un'istanza che deve restare ferma**: una non ancora configurata, un clone
o un ripristino che attende l'admin, o un server disabilitato a mano. Solo `configure-module` abilita
`kopia.service`. Da leggere: `update-module.d/20restart`.

## Macchine

```mermaid
sequenceDiagram
    actor Admin
    participant Mod as Modulo
    participant K as Server Kopia
    actor User as Utente della macchina
    Admin->>Mod: aggiungere una macchina
    Mod->>K: creare l'account user@host
    Mod-->>Admin: comando di registrazione, mostrato una sola volta
    Admin->>User: inviare il comando
    User->>K: eseguirlo: connettere la macchina
    Note over Admin,User: desktop: l'admin aggiunge le cartelle<br/>server: lo script salva la cartella home
    loop secondo la pianificazione
        User->>K: eseguire il backup
    end
    Mod->>K: controllare i backup ogni ora
    Mod-->>Admin: mail quando una macchina è in ritardo
```

### Password

Ogni macchina ha il proprio account `user@host` e la propria password casuale. Il modulo ne conserva solo
un hash. La password appare una sola volta, nel comando di registrazione.

NS8 conserva l'output di ogni attività in Redis per circa 8 ore. Per tenerne fuori la password,
l'interfaccia invia una chiave pubblica con `add-client` e `reset-client-password`, e l'azione cifra il suo
output per quella chiave. Solo la pagina aperta può leggerlo. Senza quella chiave, l'output è in chiaro. È
il caso di `api-cli`, o di una pagina non servita in HTTPS.

Una reimpostazione dà una nuova password allo stesso account. La macchina ritrova i suoi vecchi backup
appena esegue il nuovo comando.

### Controllo degli accessi

| Una macchina può | Una macchina non può |
| --- | --- |
| aggiungere backup al repository | eliminare direttamente un backup |
| vedere e ripristinare i propri backup | vedere i backup di un'altra macchina |
| leggere i propri criteri e quello globale | modificare un criterio o il proprio account |

**L'admin sceglie le cartelle.** In KopiaUI, **New Snapshot** scrive un criterio, cosa che una macchina non
può fare. Quindi l'admin crea un criterio per cartella, e KopiaUI esegue il backup di ogni cartella che ne
ha uno.

**I vecchi backup scadono comunque.** Dopo ogni backup, la macchina chiede al server di applicare la
conservazione. Una macchina che smette di eseguire il backup mantiene i suoi ultimi backup.

Queste regole hanno due limiti:

- Chi ha il comando di registrazione può leggere i backup di quella macchina. Può anche inviare backup
  falsi con date scelte, che spingono quelli veri fuori dalla conservazione. Il backup del cluster protegge
  da questo.
- Le regole proteggono il repository, non la macchina. Il suo utente può fermare KopiaUI, o escludere dei
  file con un file `.kopiaignore`.

Le regole sono in `bin/kopia-apply-config`.

## Avvisi

`bin/kopia-check` viene eseguito ogni ora. Cerca i problemi e invia una mail quando un problema inizia e una
quando è finito. La [guida per l'amministratore](admin-guide.md#avvisi) elenca tutte le mail, chi le riceve e
quando.

### Stato di una macchina

Ogni cartella ha il proprio stato. La cartella abilitata nello stato peggiore dà lo stato della macchina.

| Stato | Significato |
| --- | --- |
| `ok` | ogni cartella abilitata ha un backup recente |
| `late` | una cartella ha raggiunto la soglia del proprietario, 48 ore per impostazione predefinita |
| `late_admin` | una cartella ha raggiunto la soglia degli admin, 96 ore per impostazione predefinita |
| `never_seen` | ancora nessun backup. La macchina riceve comunque le mail di ritardo, contate dalla sua creazione |
| `disabled` | tutte le cartelle sono disabilitate. Mai in ritardo |
| `unknown` | Kopia non ha dato l'elenco dei backup o dei criteri |

L'età di una cartella si conta dal suo ultimo backup, o dal primo controllo che l'ha vista abilitata se è
successivo. Quindi una cartella nuova ha tutto l'intervallo prima di essere in ritardo. Quella prima data è
il valore `since` di `alerts.json`.

Un backup datato più di 1 ora nel futuro non conta: l'orologio della macchina è sbagliato. La cartella viene
segnata come `clock_ahead`.

I file che non è stato possibile leggere non mettono una macchina in ritardo. Sono seguiti a parte, con le
loro mail.

Da leggere: `folder_states()` e `client_reports()` in `kopia_module.py`.

### Passi del controllo

1. Fermarsi se `kopia.service` non è abilitato: l'istanza è ferma di proposito.
2. Attendere circa 2 minuti se il server non risponde, così un normale riavvio non invia mail.
3. Controllare il server, poi il disco.
4. Fermarsi se il server continua a non rispondere. Non si sa nulla delle macchine, quindi il loro stato non
   cambia.
5. Riprendere una manutenzione lasciata in pausa da un backup del cluster fallito.
6. Controllare il bucket S3, poi le macchine.

### Nessuna mail persa, nessuna mail ripetuta

`alerts.json` registra chi è stato avvisato e di cosa. Vi si applicano tre regole:

- **Una mail viene registrata solo quando lo smarthost l'ha accettata.** Una mail rifiutata viene ritentata
  al controllo successivo.
- **Il proprietario e gli admin hanno registrazioni separate.** Un indirizzo del proprietario sbagliato non
  trattiene mai la mail per gli admin.
- **Solo `kopia-check` scrive il file.** Le azioni lo leggono.

Il file si trova su un disco che può riempirsi, ed è proprio allora che la mail sul disco conta di più. Se
non può essere scritto, il suo contenuto va in un file in memoria, così la stessa mail non parte ogni ora.

L'avviso sul disco inizia all'85 % e finisce sotto l'80 %. Lo scarto evita una mail ogni ora quando il disco
resta intorno a uno stesso valore.

Le mail passano dallo smarthost del cluster. Le notifiche di Kopia stesso non vengono usate: falliscono con
uno smarthost che ha un certificato autofirmato.

Le regole sono in `kopia_alerts.py`, che non ha altre dipendenze, e sono testate in
`tests/unit/test_alerts.py`.

## Controllo di integrità

`bin/kopia-verify` viene eseguito ogni domenica alle 03:00. Controlla che non manchi nessun file di dati, poi
scarica e controlla una quota dei dati, impostata in `verify_percent`. Se non ha finito, si ferma appena prima
dell'esecuzione della settimana successiva e lo registra.

Dopo un ripristino, viene eseguito una volta con `--snapshots` e legge invece l'albero di ogni snapshot. A un
backup finito durante il backup del cluster possono mancare dei dati nella copia ripristinata, e solo questo
controllo lo scopre.

## Backup e ripristino

Il backup del cluster contiene i file dello stato del modulo e il volume `kopia-repository`. L'elenco è in
[state-include.conf](../../imageroot/etc/state-include.conf). L'admin può lasciare fuori il repository. In
modalità S3 è sempre fuori, perché si trova nel bucket.

Prima del backup, `bin/module-dump-state` fa tre cose:

1. Riscrive `state-exclude.conf`, per includere o meno il repository. NS8 non ha un'opzione per questo.
2. Salva i criteri delle macchine e delle cartelle in `policies.json`. Si trovano nel repository, e senza di
   essi un desktop non ha nulla di cui fare il backup.
3. Mette in pausa la manutenzione di Kopia quando il repository è nel backup. La manutenzione elimina dei
   file, il che rovinerebbe la copia. Le macchine possono continuare i loro backup: aggiungono solo file.

Dopo il backup, `bin/module-cleanup-state` riprende la manutenzione. Se il backup è fallito, `kopia-check` la
riprende dopo 24 ore.

Un ripristino riporta lo stato e il repository, poi `kopia-apply-config` ricrea gli account delle macchine. Se
il repository non era nel backup, importa anche i criteri salvati. Le macchine si riconnettono senza alcuna
modifica.

Un ripristino o un clone mantiene la porta client della sua origine. Se un'altra istanza del nodo usa quella
porta, la nuova resta ferma. In modalità S3 resta sempre ferma, come spiegato in
[Modalità S3](#modalità-s3).

## Azioni

Ogni azione controlla il suo input con il `validate-input.json` che ha accanto, quando ne riceve uno. Le
impostazioni sono in
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

| Azione | Scopo |
| --- | --- |
| **Modulo** | |
| `create-module` | crea le password e il certificato del modulo |
| `configure-module` | salva le impostazioni, crea o connette il repository, avvia il server |
| `get-configuration` | dà le impostazioni, mai una password |
| `get-health` | dà lo stato del server, del disco, del bucket S3 e dell'ultimo controllo di integrità |
| `send-test-mail` | invia una mail di prova |
| `restore-module`, `clone-module` | avvia l'istanza ripristinata o clonata, o la lascia ferma |
| `destroy-module` | chiude la porta client nel firewall |
| **Macchine** | |
| `list-clients` | elenca le macchine con stato, ultimo backup, dimensione ed errori |
| `add-client` | crea una macchina e dà il suo comando di registrazione |
| `reset-client-password` | dà una nuova password e un nuovo comando di registrazione |
| `get-client-enrollment` | dà l'URL, l'impronta e l'identità, senza la password |
| `set-client-owner` | cambia l'email del proprietario |
| `count-snapshots` | conta gli snapshot rimasti sotto un nome, prima di riutilizzarlo |
| `remove-client` | rimuove l'account, e i suoi snapshot se richiesto |
| **Cartelle** | |
| `list-client-folders` | elenca le cartelle di una macchina con stato, ultimo backup ed errori |
| `add-client-folder` | aggiunge una cartella di cui fare il backup |
| `disable-client-folder` | ferma i backup di una cartella e ne conserva gli snapshot |
| `enable-client-folder` | li riprende |
| `set-client-excludes` | imposta ciò che una cartella lascia fuori dai suoi backup |
| `remove-client-folder` | rimuove una cartella e tutti i suoi snapshot |
