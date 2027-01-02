# Guida per l'amministratore

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · **Italiano** · [Deutsch](../de/admin-guide.md)

Questa guida è per l'amministratore NS8 che gestisce il modulo e registra le macchine. La
persona che usa una macchina ha la propria [guida utente](user-guide.md). Il funzionamento
interno del modulo è descritto in [architettura](architecture.md).

Gli esempi usano l'istanza `kopia1`.

## Installazione

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `kopia1`.

Un'istanza serve una sola azienda: le ACL tengono separate le macchine all'interno di un unico
repository. Eseguire più istanze su un nodo solo per ospitare più clienti, ognuno con il
proprio repository, password, disco e porta.

## Pagine del modulo

**Stato** mostra i servizi, il disco del repository con una barra di utilizzo, l'ultimo
controllo di integrità e gli stati delle macchine. Fare clic sul conteggio di uno stato per
aprire le macchine in quello stato. Compare un avviso quando il disco è pieno all'85 %, e
quando l'ultimo controllo di integrità è fallito o non è terminato. Gli avvisi sul disco e sul
controllo non terminato rimandano alla pagina Criteri. All'85 % anche i destinatari
amministratori ricevono una mail (vedere [Avvisi](#avvisi)).

**Macchine** elenca le macchine con il loro ultimo backup e il loro stato. Cercare per nome o
proprietario, e filtrare per stato. Da qui si aggiunge una macchina, si reimposta la sua
password, si vedono i suoi dettagli di connessione o la si rimuove. **Modifica proprietario**
nel menu della pagina della macchina cambia l'indirizzo email che riceve la prima mail quando
la macchina smette di eseguire il backup. Fare clic su una macchina per aprirne la pagina, dove
si scelgono le sue cartelle e cosa ognuna di esse esclude.

**Impostazioni** contiene l'host, Let's Encrypt per l'interfaccia web di amministrazione, la
porta client, la password admin e la scelta se il backup del cluster copia il repository.

**Criteri** contiene il criterio globale di tutte le macchine (pianificazione, conservazione,
compressione, esclusioni) e la quota di dati letta dal controllo di integrità settimanale. Ogni
campo di conservazione mostra fino a quando risale, e un riepilogo indica l'età dello snapshot
più vecchio conservato. Questi periodi presuppongono uno snapshot a ogni intervallo.

**Avvisi** contiene le soglie per proprietario e admin, i destinatari, il mittente e la lingua.
Compare un avviso quando non è impostato alcun destinatario amministratore. La mail di prova si
trova in un riquadro a parte sotto il modulo e usa il mittente e la lingua salvati: salvare le
modifiche prima di inviarla.

Finché l'host non è impostato, Criteri e Avvisi mostrano solo un collegamento alle
Impostazioni.

Ogni pagina salva solo i propri campi. Un salvataggio o un aggiornamento del modulo riavvia il
server solo quando sono cambiati l'host, la porta, l'immagine, la dimensione della cache, una
password, il certificato o un'unità systemd del server, poiché un riavvio interrompe i backup
in corso. Un aggiornamento avvia anche un server fermo. Il primo aggiornamento dalla versione
1.5.3 o precedente lo riavvia una volta. Per mantenere fermo un server, vedere
[Fermare un server di proposito](#fermare-un-server-di-proposito).

## Prima configurazione

Compilare le **Impostazioni**, oppure dalla riga di comando inviare almeno `host` e
`admin_password`:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "client_port": 51515, "admin_password": "Admin-pass-2026", "admin_recipients": ["it@example.org"]}'
```

Le chiamate successive inviano solo i campi da cambiare. Let's Encrypt richiede per `host` un
nome di dominio pubblico valido, che punti al nodo. Impostare `lets_encrypt` a `true` solo in
questo caso, altrimenti la richiesta del certificato fallisce.

Il repository viene creato alla prima configurazione. La sua password viene generata
all'installazione e conservata nel backup del modulo, così un ripristino la riporta insieme al
repository. Nessuno deve digitarla. Il segreto da conservare fuori dal server è la password del
backup del cluster: senza di essa nessun backup del modulo può essere ripristinato. Il backup
del modulo contiene il repository e la sua password insieme, quindi chiunque abbia la password
del backup del cluster può leggere i backup di tutte le macchine.

La password del repository serve solo per aprire il repository senza NS8, per esempio da una
copia del volume. Leggerla sul nodo:

```sh
runagent -m kopia1 grep KOPIA_PASSWORD secrets/kopia.env
```

Non cambia mai. Se viene divulgata, installare una nuova istanza e registrare di nuovo le
macchine.

Scegliere l'host e la porta client prima della prima macchina. Entrambi fanno parte dell'URL di
ogni macchina registrata, quindi il modulo rifiuta di cambiarli finché esistono delle macchine.

L'utente dell'interfaccia web è sempre `admin`. L'interfaccia web di Kopia risponde su
`https://<host>/`.

### Rete

Le macchine si collegano alla porta client, 51515 per impostazione predefinita, non alla 443.
Il modulo la apre nel firewall di NS8. Se il server è dietro NAT, inoltrare quella porta sul
router. Le macchine si collegano solo in uscita, quindi non aprire nulla su di esse. Un
portatile su una rete che consente solo 80 e 443 non può eseguire il backup da lì. Recupera in
seguito, e l'avviso di backup in ritardo copre l'intervallo.

### Campi

| Campo | Pagina | Predefinito | Valori ammessi |
| --- | --- | --- | --- |
| `host` | Impostazioni | | un nome completamente qualificato |
| `lets_encrypt` | Impostazioni | `false` | solo per l'interfaccia web di amministrazione |
| `client_port` | Impostazioni | 51515, o la successiva libera | da 1024 a 65535, libera sul nodo, fuori dall'intervallo da 20000 a 45000 |
| `admin_password` | Impostazioni | | da 12 a 64 caratteri, con una lettera maiuscola, una lettera minuscola, una cifra e un simbolo. Le lettere accentate sono rifiutate. Lo spazio è ammesso ma non è un simbolo |
| `snapshot_interval` | Criteri | 4 | ore tra gli snapshot: 0, 1, 2, 4, 6, 8, 12 o 24. 0 significa solo manuale |
| `keep_latest`, `keep_hourly`, `keep_daily`, `keep_weekly`, `keep_monthly` | Criteri | 10, 48, 14, 8, 12 | da 0 a 1000 |
| `keep_annual` | Criteri | 2 | da 0 a 100 |
| `compression` | Criteri | `zstd` | `none`, `zstd`, `zstd-fastest`, `zstd-better-compression`, `s2-default`, `pgzip` |
| `excludes` | Criteri | nessuna | una regola gitignore per riga, aggiunta ai modelli integrati: cache, cartelle temporanee, cestino, `node_modules`, file di swap di Windows, file di Windows bloccati durante una sessione. I modelli integrati si applicano sempre e gli aggiornamenti del modulo li mantengono aggiornati |
| `verify_percent` | Criteri | 10 | da 0 a 100 |
| `backup_repository` | Impostazioni | `true` | `false` esclude il repository dal backup del cluster. Ignorato in modalità S3 |
| `repository_backend` | Impostazioni | `filesystem` | `filesystem` o `s3`, impostato alla prima configurazione e poi fisso |
| `s3_endpoint` | Impostazioni | | nome host del servizio S3 con una porta facoltativa. `http://` disattiva TLS |
| `s3_region` | Impostazioni | vuoto | lettere, cifre e trattini |
| `s3_bucket` | Impostazioni | | un bucket esistente |
| `s3_prefix` | Impostazioni | vuoto | cartella nel bucket. Il modulo aggiunge la `/` finale quando manca |
| `s3_access_key`, `s3_secret_key` | Impostazioni | | sola scrittura, omettere per mantenere quelle memorizzate |
| `s3_tls_verify` | Impostazioni | `true` | `false` salta il controllo del certificato |
| `s3_ca_pem` | Impostazioni | vuoto | PEM dell'autorità di certificazione di un servizio S3 locale |
| `cache_size_gb` | Impostazioni | 10 | da 1 a 1000 |
| `owner_alert_hours` | Avvisi | 48 | da 1 a 8760 |
| `admin_alert_hours` | Avvisi | 96 | da 1 a 8760, maggiore di `owner_alert_hours` |
| `admin_recipients` | Avvisi | nessuno | indirizzi email |
| `alert_sender` | Avvisi | `noreply@<host>` | un indirizzo email |
| `alert_language` | Avvisi | `en` | en, fr, it, de, es, pt, pt_BR, eu |

Lo schema completo è in
[configure-module/validate-input.json](../../imageroot/actions/configure-module/validate-input.json).

### Controllo di integrità

Il controllo di integrità settimanale viene eseguito la domenica alle 03:00. Controlla sempre
l'indice e che ogni pack esista, poi scarica e controlla la quota di dati impostata nella
pagina Criteri. Al 10 % l'intero repository viene riletto nell'arco di alcuni mesi. Allo 0 %
non viene letto alcun dato e una corruzione silenziosa passa inosservata. Un controllo si ferma
dopo 6 giorni e 23 ore: la pagina Stato lo mostra allora come non terminato, senza mail di
errore, ed è opportuno ridurre la quota.

## Archiviazione S3

Per impostazione predefinita il repository si trova nel volume `kopia-repository`, sul disco del
nodo. In modalità S3 si trova in un bucket e il nodo conserva solo il volume `kopia-cache`. Le
macchine non notano differenze: parlano con lo stesso server, sulla stessa porta, con lo stesso
certificato.

Sceglierla quando il disco del nodo è piccolo o costoso da ampliare, per esempio su un VPS, o
quando un server S3 locale ospita già lo spazio di archiviazione, come RustFS, Garage, Ceph o un
NAS.

L'archiviazione si sceglie al primo salvataggio delle Impostazioni e in seguito non può essere
cambiata dall'interfaccia. Anche l'URL S3 è disabilitato, solo le chiavi restano modificabili.
Un nuovo bucket o prefisso non contiene alcun repository, e salvarlo lascerebbe le macchine con
un server vuoto mentre i loro snapshot rimangono nella vecchia posizione. Il modulo rifiuta una
posizione vuota una volta che un repository esiste. I dati devono essere spostati prima, con il
server fermo per l'ultimo passaggio. Per spostare un repository esistente, seguire
[Spostare il repository a mano](#spostare-il-repository-a-mano). Gli stessi passi lo spostano da
un bucket a un altro: eseguire `sync-to s3` verso il nuovo bucket.

Dalla riga di comando:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "admin_password": "Admin-pass-2026", "repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
```

Creare prima il bucket presso il fornitore. Il modulo non lo crea. Sceglierne uno nella stessa
regione del nodo: ogni blob di ogni backup passa da quel collegamento. Un prefisso consente a
più server di condividere un bucket. Le chiavi sono memorizzate nei segreti del modulo e
conservate nel backup del cluster. Richiedono i diritti di lettura, scrittura, elenco ed
eliminazione sul bucket.

Nelle Impostazioni, scegliere **Bucket S3** e inserire un unico URL con l'host, il bucket e la
cartella, per esempio `s3.example.org/kopia-backups/kopia1`, come nella maschera S3 del backup
del cluster. Poi le due chiavi e la dimensione della cache. La regione e le opzioni del certificato
sono sotto **Avanzate**.

Scrivere l'endpoint del fornitore, poi il bucket. Alcune console mostrano anche un host che
inizia con il nome del bucket, come `kopia-backups.s3.rbx.io.cloud.ovh.net`: non usarlo, in quel
caso il modulo non può distinguere il bucket dall'host.

- OVHcloud: prendere l'**Endpoint** del bucket, `s3.rbx.io.cloud.ovh.net` per Roubaix, e
  scrivere `s3.rbx.io.cloud.ovh.net/kopia-backups`.
- Contabo: la colonna **Bucket URL** (URL del bucket) ha già la forma corretta, come
  `https://eu2.contabostorage.com/kopia-backups` per l'Europa. Copiarlo così com'è.

Per un server locale con un certificato autofirmato, incollare la sua autorità di
certificazione sotto **Avanzate**. Funziona anche disattivare il controllo del certificato, ma
chiunque si trovi sul percorso può allora leggere le chiavi. Un endpoint che inizia con
`http://` disattiva TLS: usarlo solo su una rete fidata.

Cose da sapere prima di sceglierla:

- Ogni backup delle macchine è limitato dalla banda in upload del nodo. La cache velocizza le
  letture, non le scritture. Più primi backup contemporanei condividono lo stesso collegamento.
- Se il bucket non risponde, i backup falliscono. La pagina Stato lo mostra e gli
  amministratori ricevono una mail, poi un'altra quando torna disponibile.
- Un ripristino completo procede alla velocità di download del bucket. Un file o una cartella
  tornano rapidamente.
- La manutenzione e il controllo di integrità leggono i blob. Alcuni fornitori fatturano questo
  traffico.
- Il bucket contiene l'unica copia dei backup. Preferire un fornitore con più zone, oppure
  attivare il versioning sul bucket. Object Lock non è ancora gestito dal modulo.
- La password del repository apre il bucket. Conservarne una copia fuori dal server.
- Al momento della stesura, Contabo Object Storage era limitato a circa 80 Mbit/s. Un primo
  backup di 1 TB richiede allora circa 30 ore. Verificare il limite attuale con il fornitore.

Una cache più grande, impostata nelle Impostazioni, significa meno download dal bucket. Si trova
sul disco del nodo. La pagina Stato mostra l'uso di quel disco al posto del disco del
repository, e anche le mail sul disco degli [Avvisi](#avvisi) riguardano quel disco.

### Spostare il repository a mano

Questa procedura sposta un repository locale in un bucket, o viceversa. È lo stesso repository,
con lo stesso ID e la stessa password, quindi la cronologia rimane e le macchine non hanno
bisogno di un nuovo script. Si svolge in due passaggi, per tenere il server fermo solo pochi
minuti. Sostituire `kopia1`, il bucket e l'endpoint con i propri, e mettere le chiavi
nell'ambiente dei comandi. Aggiungere a ogni comando Kopia le opzioni richieste dal servizio:
`--disable-tls` per un endpoint `http://`, `--region=...`, oppure
`--disable-tls-verification` per un certificato autofirmato.

1. Con il server in esecuzione, copiare il repository. È la parte lunga, i backup continuano.

   ```sh
   runagent -m kopia1 podman exec -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       kopia-server kopia repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8
   ```

2. Fermare il server e i timer.

   ```sh
   runagent -m kopia1 systemctl --user stop kopia-check.timer kopia-verify.timer kopia-server.service
   ```

3. Copiare ciò che è cambiato dal passo 1. È un passaggio breve. Eseguirlo in un container
   temporaneo, poiché il server è fermo:

   ```sh
   runagent -m kopia1 sh -c 'podman run --rm --env-file secrets/kopia.env \
       -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       -v kopia-repository:/repo -v kopia-config:/app/config -v kopia-cache:/app/cache \
       --entrypoint kopia $KOPIA_IMAGE repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8 --delete'
   ```

4. Collegare il server al bucket, con lo stesso container temporaneo e
   `repository connect s3 --bucket=kopia-backups --prefix=kopia1/ --endpoint=s3.example.org
   --override-username=server --override-hostname=kopia` come comando. Poi avviare il server:

   ```sh
   runagent -m kopia1 systemctl --user start kopia-server.service
   ```

5. Salvare le impostazioni S3, con le chiavi. Il modulo verifica che il server in esecuzione
   usi già il bucket e accetta la modifica, poi riavvia i timer.

   ```sh
   api-cli run module/kopia1/configure-module --data '{"repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
   ```

6. Controllare gli snapshot, poi svuotare il vecchio volume solo quando ci si fida del bucket.

   ```sh
   runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
   ```

Il percorso inverso segue gli stessi passi con `sync-to filesystem --path=/repo/data` e
`connect filesystem --path=/repo/data`, senza le chiavi, poi un salvataggio con
`"repository_backend": "filesystem"`. Controllare prima che il disco locale abbia spazio per
l'intero repository. Un'istanza creata in modalità S3 non ha ancora la cartella `data` nel suo
volume, quindi crearla prima del passo 1:

```sh
runagent -m kopia1 podman exec kopia-server mkdir -p /repo/data
```

## Registrare una macchina

### 1. Installare il client Kopia

Seguire la guida di installazione di Kopia: <https://kopia.io/docs/installation/>. Quando
possibile, usare la stessa versione del server (oggi 0.23.1).

| Sistema | Installazione | Cosa richiede lo script del modulo |
| --- | --- | --- |
| Windows | KopiaUI ([guida](https://kopia.io/docs/installation/#windows-gui-installation)) oppure `winget install -e --id Kopia.KopiaUI` | nulla: lo script installa KopiaUI con winget quando manca. Senza winget, installare prima KopiaUI |
| Desktop Linux | KopiaUI dai [repository APT o RPM](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | nulla su Debian, Ubuntu e Fedora: lo script aggiunge il repository di Kopia e installa KopiaUI con sudo. Altrove, KopiaUI. Con il solo comando `kopia`, usare lo script per server Linux |
| Server Linux | `kopia` dai [repository APT o RPM](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | una sessione utente di systemd, e il lingering (`loginctl enable-linger <user>` come root se lo script non riesce ad abilitarlo). Su Debian, Ubuntu e Fedora lo script installa `kopia` con sudo, altrove richiede `kopia` nel PATH |
| macOS | KopiaUI ([guida](https://kopia.io/docs/installation/#macos-gui-installer)) oppure `brew install kopiaui` | nulla quando Homebrew è installato: lo script installa KopiaUI con esso. Altrimenti KopiaUI in `/Applications`. Lo script per server Linux non funziona su macOS |

KopiaUI e la CLI condividono lo stesso file di configurazione, quindi KopiaUI mostra una
macchina registrata dallo script.

La macchina scarica lo script da GitHub, al tag della release del modulo:
`scripts/enroll.sh` o `scripts/enroll.ps1` in <https://github.com/stephdl/ns8-kopia>. Deve
poter raggiungere `raw.githubusercontent.com`, e i server di download di Kopia quando lo script
installa Kopia.

### 2. Creare l'account della macchina

Nella pagina **Macchine**, fare clic su **Aggiungi una macchina**, e compilare:

- **Nome utente** e **nome host**: l'identità Kopia della macchina, `user@host`. Lettere
  minuscole, cifre, punto, trattino e trattino basso. Usare un account per macchina, per
  esempio `accounting@pc-accounting-01`.
- **Email del proprietario** (facoltativa): questa persona riceve la prima mail quando la
  macchina smette di eseguire il backup.

Fare clic su **Aggiungi**. Quando il nome ha ancora degli snapshot di una macchina rimossa, un
avviso ne indica il numero e le date, e il pulsante diventa **Aggiungi e tieni gli snapshot**.
Fare clic per assegnarli di proposito alla nuova macchina, oppure scegliere un altro nome.

La pagina mostra poi il comando di registrazione, con tre schede: Windows (PowerShell), desktop
Linux e macOS (shell) e server Linux (shell, per una macchina senza KopiaUI). **Copiarlo
subito**: contiene la password della macchina e viene mostrato una sola volta. In seguito,
**Dettagli di connessione** mostra l'URL, l'impronta del certificato e l'identità, senza la
password. Per ottenere di nuovo uno script, reimpostare la password.

Non mettere mai lo script in chiaro in una GPO o in Intune. Chiunque lo legga può leggere e
ripristinare i backup di quella macchina.

### 3. Eseguire lo script sulla macchina

Inviare lo script con la [guida utente](user-guide.md), oppure eseguirlo di persona. Deve essere
eseguito dall'utente proprietario dei file, nella sessione di quell'utente. Non come
amministratore, root o SYSTEM: la configurazione e la password finirebbero in un altro profilo,
e KopiaUI nella sessione dell'utente non vedrebbe nulla.

- Windows: aprire PowerShell come utente, incollare il comando e premere Invio.
- Desktop Linux e macOS, server Linux: aprire un terminale come utente, incollare il comando e
  premere Invio. Con fish, digitare prima `sh`, poi incollare. Quando lo script installa Kopia
  su Linux, sudo chiede la password dell'utente. Su macOS usa Homebrew, senza sudo.
  Se l'utente non ha i permessi sudo, installare prima il pacchetto: `kopia-ui` su un desktop,
  `kopia` su un server. Lo script non richiede più sudo. Eseguirlo comunque come utente.
- Server Linux: accedere come utente tramite SSH o dalla console. `su - <user>` e
  `sudo -u <user>` non aprono alcuna sessione utente di systemd, quindi lo script si ferma con
  "No systemd user session" prima di aggiungere il timer.

Un passo fallito interrompe il resto dello script ma lascia il terminale aperto, così l'errore
resta visibile.

Un comando incollato resta nella cronologia della shell dell'utente, password compresa:
PowerShell, `~/.bash_history` o `~/.zsh_history`. Trattare quella cronologia come lo script. Se
potrebbe essere stata divulgata, reimpostare la password della macchina.

Lo script si collega a `https://<host>:<client port>`, fissa l'impronta del certificato del
modulo e memorizza la password nel portachiavi del sistema operativo (o nella cartella di
configurazione di Kopia su Linux senza portachiavi).

Il certificato del modulo è autofirmato per 10 anni. Le macchine ne fissano l'impronta e
ignorano le sue date, quindi la sua scadenza non interrompe i backup.

Su un desktop lo script non esegue alcuno snapshot, e solo KopiaUI in esecuzione li esegue. Lo
script ferma KopiaUI prima di collegarsi, perché KopiaUI legge le proprie impostazioni solo
all'avvio. Poi abilita **Launch At Startup** (avvio automatico all'accesso) e riavvia KopiaUI.
Su Linux senza una sessione grafica, l'utente avvia KopiaUI dal menu del desktop. Passare al
punto 4.

Su un server Linux esegue il backup dell'intera cartella home. Aggiunge un timer utente di
systemd `kopia-snapshot.timer` all'intervallo del criterio (nessuno in modalità manuale), e
abilita il lingering così continua a funzionare dopo la disconnessione. L'intervallo è scritto
nel timer: dopo averlo cambiato nella pagina Criteri, reimpostare la password del server ed
eseguire il nuovo script.

Il timer esegue il backup solo della cartella home. Una cartella aggiunta a una macchina di
questo tipo nella pagina Macchine non viene mai salvata, quindi risulta in ritardo. Per farne il
backup, pianificare un proprio `kopia snapshot create <folder>` sul server.

La Copia Shadow del volume su Windows richiede i diritti di amministratore. Lo script
predefinito viene eseguito come utente e fa il backup dei file dell'utente. Per il backup
dell'intera macchina, registrarla invece in una sessione con privilegi elevati come account
dedicato.

### 4. Aggiungere le cartelle di un desktop

Un desktop non può scegliere le proprie cartelle: **New Snapshot** (nuovo snapshot) in KopiaUI
fallisce con accesso negato, perché scrive un criterio e una macchina può solo leggere i propri
criteri. Le aggiunge l'amministratore.

Nella pagina **Macchine**, fare clic sulla macchina, o sul numero di cartelle nella colonna
**Cartelle**. La sua pagina elenca le cartelle di cui esegue il backup e la data del loro
ultimo snapshot. Per aggiungerne una, digitare il suo percorso assoluto come lo vede la
macchina, per esempio `/home/anna/Documents` o `C:\Users\anna\Documents`, e fare clic su
**Aggiungi cartella**. La cartella riceve un proprio criterio che eredita quello globale. I
percorsi Windows mantengono le barre rovesciate. Per cambiare un'impostazione solo per quella
cartella, fare clic su **Modifica in Kopia** e accedere come `admin`.

KopiaUI sulla macchina vede la nuova cartella al suo prossimo aggiornamento, entro 4 ore, o
subito con il pulsante di aggiornamento della sua scheda **Snapshots** (snapshot). Esegue poi lo
snapshot di ogni cartella all'intervallo del criterio finché è in esecuzione. Il server non può
avviare uno snapshot su una macchina: per averne uno subito, l'utente fa clic su **Snapshot
Now** (snapshot ora) accanto alla cartella in KopiaUI.

Una nuova cartella non è subito in ritardo. Il conteggio parte dal primo controllo orario che la
rileva, quindi la macchina ha l'intero intervallo del proprietario per eseguirne il backup.

Ogni cartella mostra ciò che il server ne sa, con queste etichette:

- **OK**: la cartella ha un backup e non è in ritardo. Una cartella con errori di lettura non
  la mostra.
- **In ritardo** e **Molto in ritardo**: l'ultimo backup è più vecchio dell'intervallo del
  proprietario o dell'admin.
- **Mai salvata**: la cartella non ha ancora un backup, e non è ancora in ritardo. Quando lo è,
  mostra **In ritardo** o **Molto in ritardo**. La colonna **Ultimo backup** continua a
  indicare "Mai salvata".
- **Disabilitata**: la cartella è disattivata. Vedere **Disabilita** più avanti.
- **Orologio in anticipo**: la cartella ha un backup con data futura. Vedere
  [Avvisi](#avvisi).
- Un'etichetta rossa con il numero di errori: l'ultimo backup ha saltato alcuni file.

Errori di lettura e ritardo compaiono insieme sulla stessa cartella. La pagina mostra anche un
avviso sopra la tabella quando una cartella ha l'orologio in anticipo.

Ogni cartella ha un menu con queste voci:

- **Mostra errori**: solo quando l'ultimo snapshot della cartella non è riuscito a leggere
  alcuni file. Elenca i loro percorsi e il motivo, compresi gli errori ignorati da un criterio.
  Vedere [Avvisi](#avvisi) per sapere come trattarli. In quell'elenco, **Escludi** lascia un
  percorso fuori dai prossimi backup, e **Escludi tutto** tutti i percorsi elencati.
- **Modifica in Kopia**: cambia un'impostazione solo per quella cartella.
- **Disabilita**: la macchina smette di eseguire il backup della cartella, che mostra
  **Disabilitata**. I suoi snapshot restano ripristinabili e scadono secondo la conservazione.
  Una cartella disabilitata non è mai in ritardo. Una macchina con tutte le cartelle
  disabilitate mostra **Disabilitata** nelle pagine Macchine e Stato. Su una cartella
  disabilitata la voce diventa **Abilita**, che riprende il backup. La cartella ottiene allora
  di nuovo l'intero intervallo del proprietario prima di essere in ritardo.
- **Rimuovi**: i suoi snapshot e il suo criterio vengono eliminati, e la macchina dimentica la
  cartella. La manutenzione libera lo spazio entro un giorno o due. L'operazione non può essere
  annullata. KopiaUI conserva il vecchio elenco di cartelle fino al prossimo aggiornamento: uno
  snapshot eseguito prima riporta la cartella. Per sicurezza, disabilitare prima la cartella,
  lasciare che la macchina si aggiorni, poi rimuoverla.

Eliminare solo il criterio nell'interfaccia web di Kopia non ferma i backup: KopiaUI continua a
eseguire lo snapshot di ogni cartella che ha già uno snapshot. La macchina applica una
rimozione al suo prossimo aggiornamento, come per una cartella aggiunta.

Il modulo apre l'editor dei criteri tramite il suo URL perché la maschera dei criteri
dell'interfaccia web di Kopia rifiuta le destinazioni `user@host:/path` in Kopia 0.23.1
(kopia/kopia#5815).

Una cartella eliminata sulla macchina resta qui, e diventa in ritardo: il server non può
distinguerla da una cartella che ha smesso di essere salvata. Disabilitarla o rimuoverla anche
qui.

Eseguire il backup delle cartelle importanti, come una cartella di contabilità condivisa, da un
server, non dalla macchina di un utente. L'utente di un desktop può fermare KopiaUI o escludere
cartelle.

### 5. Verifica

La macchina mostra **Mai vista** nella pagina Macchine fino al suo primo snapshot, poi **OK**.
Una cartella mostra **OK** solo quando ha un backup, nessun errore di lettura e non è in
ritardo. L'amministratore vede gli snapshot di tutte le macchine nell'interfaccia web di Kopia
su `https://<host>/`.

## Escludere file e cartelle

Un'esclusione è una regola che indica a Kopia di saltare alcuni file o cartelle. Durante uno
snapshot Kopia percorre la cartella, e quando un nome corrisponde a una regola lo salta, con
tutto il contenuto se è una cartella. Le regole usano la sintassi di gitignore, una regola per
riga:

- `*.iso` salta tutti i file `.iso`, ovunque;
- `Downloads/` salta tutte le cartelle chiamate `Downloads`, a qualsiasi livello;
- `/Downloads/` salta solo la cartella `Downloads` al primo livello della cartella salvata;
- `**/.local/share/containers` salta questo percorso a qualsiasi profondità.

Ci sono tre modi per escludere qualcosa.

1. **Tutte le macchine**: la pagina **Criteri** del modulo. **Mostra i modelli integrati**,
   sotto il campo **Modelli esclusi**, elenca le regole che il modulo applica sempre, tra cui
   `repository.config.kopia-password`, il file in cui un client Linux memorizza la password.
   L'elenco è di sola lettura, e gli aggiornamenti del modulo lo mantengono aggiornato. Una
   regola integrata non può essere disattivata. Aggiungere le proprie regole nel campo
   **Modelli esclusi**, che all'inizio è vuoto. Per esempio `**/*.iso` salta le immagini disco.
2. **Una cartella**: nella pagina della macchina, fare clic sulle esclusioni di una cartella, o
   su **Esclusioni** nel suo menu. Scegliere **Un percorso in questa cartella** e digitare il
   resto del percorso, per esempio `Videos` per `/home/anna/Videos`, per escludere quel singolo
   file o cartella. Oppure scegliere **Un nome o pattern, in qualsiasi punto di questa
   cartella**, per esempio `*.iso` o `node_modules`, per saltarlo a qualsiasi profondità in
   questa cartella. Le regole del primo modo si applicano comunque in aggiunta. Le altre
   cartelle della macchina non sono interessate.
3. **Sulla macchina**: un file `.kopiaignore` nella cartella salvata, o in una qualsiasi delle
   sue sottocartelle. Si applica alla sua cartella e a tutto il suo contenuto, in aggiunta alle
   regole della pagina Criteri. Per una macchina che fa il backup di `C:\Users\anna\Documents`,
   il file va in quella cartella, non nella cartella home superiore. È l'unico modo in cui
   l'utente di una macchina può escludere qualcosa, poiché la macchina non può modificare i
   propri criteri. La [guida utente](user-guide.md#escludere-file) lo spiega agli utenti.

Kopia non somma le regole dei criteri globale, della macchina e della cartella: il criterio più
specifico che ha un elenco usa solo quello. Per questo il modulo scrive l'elenco completo in
ogni cartella che ha regole proprie: regole integrate, regole di tutte le macchine, poi le sue.
Le riscrive ogni volta che si salva la pagina Criteri.

Non modificare l'elenco **Ignore Files** (file ignorati) dell'editor dei criteri di Kopia,
aperto con **Modifica in Kopia**: il modulo lo riscrive al salvataggio successivo. Una regola
aggiunta lì da una release precedente viene ripresa nella cartella al primo aggiornamento, e una
regola impostata sull'intera macchina va in ognuna delle sue cartelle. Una regola di questo tipo
compare con l'etichetta **Regola** e viene conservata esattamente com'era: si può solo
rimuovere. Il modulo non può distinguere una vecchia regola di tutte le macchine rimasta nel
criterio di una cartella da una impostata su quella cartella, quindi la conserva come regola
della cartella. Rimuoverla lì se non serve più.

Su Windows, le regole predefinite saltano anche i file che Windows e le applicazioni in
esecuzione tengono bloccati durante una sessione. Kopia non può leggerli senza una copia shadow,
che richiede i diritti di amministratore, quindi ogni snapshot terminerebbe con errori di
lettura su di essi:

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

Le prime due sono gli hive del registro dell'utente, `NTUSER.DAT` e `UsrClass.dat`, con i loro
log. Un ripristino riporta i file del profilo, non le sue impostazioni di registro. Kopia
confronta le regole distinguendo maiuscole e minuscole, quindi le parentesi quadre coprono
entrambi i casi. Le altre sono la cache del motore web di Windows, le impostazioni e il
registro privato di ogni app dello Store, i dati WebView2 di app dello Store come Teams e i
widget, il database locale della sincronizzazione di Posta, Calendario e Contatti di Windows,
che Windows ricostruisce dal server, e il profilo di KopiaUI. Funzionano per il backup di un
singolo profilo e di `C:\Users`.

Su Linux, le regole predefinite saltano i layer delle immagini dei container rootless, che
l'utente non può leggere, e la cache delle app Flatpak:

```
**/.local/share/containers/storage/overlay*/
**/.local/share/containers/storage/vfs*/
**/.local/share/docker/overlay2/
**/.local/share/docker/vfs/
**/.var/app/*/cache/
```

I file dei layer delle immagini appartengono agli ID utente dei container, quindi ogni snapshot
terminerebbe con errori di permessi. I volumi di Podman e Docker restano nel backup, poiché
contengono dati degli utenti. Un volume i cui file appartengono a un utente del container
produce comunque errori di permessi: escluderlo nella pagina Criteri se non ha bisogno di
backup. Queste sono le posizioni predefinite su tutte le distribuzioni. Un'archiviazione
spostata con `XDG_DATA_HOME`, il file `storage.conf` di Podman o il `data-root` di Docker
richiede una propria regola nella pagina Criteri.

**Ignore Well-Known Cache Directories** (ignora le cartelle di cache note) è attiva per
impostazione predefinita: Kopia salta qualsiasi cartella che contiene un file `CACHEDIR.TAG`.

Un'esclusione si applica solo agli snapshot successivi. I file già salvati restano negli
snapshot precedenti finché la conservazione non li scarta.

## Gestire le macchine

### Reinstallare una macchina o sostituire uno script divulgato

Fare clic su **Reimposta la password** sulla macchina, eseguire il nuovo script su di essa, poi
eliminare lo script. La vecchia password smette subito di funzionare. L'identità non cambia,
quindi la macchina ritrova i suoi vecchi snapshot.

Lo script riavvia KopiaUI se è in esecuzione, così prende la nuova password. Lo script per
server Linux non richiede altro: il suo timer legge la nuova configurazione allo snapshot
successivo.

### Rimuovere una macchina

**Rimuovi** elimina l'account. Per impostazione predefinita i suoi snapshot e le sue
cartelle restano nel repository. Una macchina aggiunta in seguito con lo stesso `user@host` li
ritrova e può ripristinarli. È così che si sostituisce una macchina guasta.
Selezionare **Elimina anche tutti i suoi snapshot** per cancellare invece gli snapshot e le
cartelle. La macchina non può farlo da sola, e la manutenzione libera lo spazio entro un giorno
o due.

### Ripristinare file

L'utente ripristina da KopiaUI o con il comando `kopia`, vedere la
[guida utente](user-guide.md#ripristinare-file). Una macchina vede solo i propri snapshot.
L'amministratore vede tutte le macchine nell'interfaccia web di Kopia su `https://<host>/`,
utente `admin`, e può ripristinare da lì.

## Avvisi

`kopia-check` viene eseguito ogni ora. Senza destinatari amministratori, solo i proprietari
ricevono le mail di ritardo, e nessuno riceve le mail sui fallimenti della verifica, sul server,
sul disco o sull'archiviazione S3. Le mail sul server, sul disco e sull'archiviazione S3
restano allora in attesa: partono al primo controllo dopo che è stato impostato un destinatario
amministratore, se il problema è ancora presente.

Ogni cartella viene controllata singolarmente. Il conteggio di una cartella parte dal suo ultimo
backup, o dal primo controllo che l'ha vista abilitata se è successivo. Quindi una nuova
cartella, o una riabilitata, ottiene l'intero intervallo prima di essere in ritardo. Una
cartella disabilitata non conta mai. La cartella più in ritardo determina lo stato della
macchina. Il conteggio di una macchina che non ha mai eseguito un backup parte dal giorno di
creazione del suo account. Un desktop senza cartelle non salva nulla, quindi riceve anch'esso
le mail di ritardo. Una macchina con tutte le cartelle disabilitate non è mai in ritardo.

| Mail | Oggetto (in inglese) | Inviata a | Quando |
| --- | --- | --- | --- |
| Ritardo, proprietario | `Backup late: <machine>` | email del proprietario della macchina | una cartella raggiunge la soglia del proprietario (predefinita 48 h) |
| Ritardo, admin | `Backup late: <machine>` | destinatari amministratori | una cartella raggiunge la soglia degli admin (predefinita 96 h) |
| Ritorno alla normalità | `Backup back to normal: <machine>` | il proprietario e gli admin, ciascuno solo se ha ricevuto una mail di ritardo | nessuna cartella è più in ritardo per il proprietario: un nuovo backup, oppure la cartella in ritardo è stata disabilitata o rimossa |
| Backup con errori | `Backup with errors: <machine>` | proprietario e destinatari amministratori | l'ultimo backup di una cartella non è riuscito a leggere alcuni file |
| Errori risolti | `No backup errors anymore: <machine>` | proprietario e destinatari amministratori | nessuna cartella abilitata ha più errori nel suo ultimo backup: un backup pulito, oppure la cartella è stata disabilitata o rimossa |
| Verifica fallita | `Backup verification failed on <host>` | destinatari amministratori | il controllo di integrità settimanale trova errori |
| Archiviazione S3 non raggiungibile | `S3 storage unreachable on <host>` | destinatari amministratori | in modalità S3, il controllo orario non riesce a leggere il bucket |
| Archiviazione S3 di nuovo disponibile | `S3 storage back on <host>` | destinatari amministratori | il bucket risponde di nuovo |
| Server non disponibile | `Kopia server down on <host>` | destinatari amministratori | il server Kopia non risponde |
| Server di nuovo disponibile | `Kopia server back on <host>` | destinatari amministratori | il server risponde di nuovo |
| Disco quasi pieno | `Backup disk almost full on <host>` | destinatari amministratori | il disco del repository è pieno all'85 % |
| Disco tornato normale | `Backup disk back to normal on <host>` | destinatari amministratori | quel disco è di nuovo sotto l'80 % |
| Disco della cache quasi pieno | `Cache disk almost full on <host>` | destinatari amministratori | in modalità S3, il disco della cache locale è pieno all'85 % |
| Disco della cache tornato normale | `Cache disk back to normal on <host>` | destinatari amministratori | quel disco è di nuovo sotto l'80 % |
| Prova | `Kopia test mail from <host>` | l'indirizzo digitato nella pagina Avvisi | l'amministratore fa clic su "Invia mail di prova" |

Una mail di ritardo elenca le cartelle in ritardo con il loro ultimo backup, prima quelle nuove,
poi le altre. La mail agli admin indica anche l'indirizzo del proprietario. Mostra al massimo
10 cartelle, poi il numero delle altre. Una mail parte quando una cartella diventa in ritardo,
mai una a ogni esecuzione. Se un'altra cartella diventa in ritardo mentre la macchina è ancora
in ritardo, il proprietario e gli admin ricevono ciascuno una nuova mail, non prima di 24 ore
dopo la loro ultima. Una macchina che torna dal livello admin al livello proprietario non riceve
mail. Se in seguito una cartella raggiunge di nuovo il livello admin, gli admin ricevono una
nuova mail. Dopo una mail sull'intera macchina, che non aveva mai eseguito un backup, le
cartelle ancora in ritardo al suo primo backup non ricevono nuove mail.

Un backup con data di oltre 1 ora nel futuro deriva da un orologio errato sulla
macchina. Non viene contato: conta il backup precedente, e la mail di ritardo lo segnala accanto
alla cartella. Questo dura finché quella data non arriva, quindi eliminare quello snapshot
nell'interfaccia web di Kopia. Correggere prima l'orologio della macchina. La cartella mostra
l'etichetta **Orologio in anticipo** nella pagina della macchina, con un avviso che dice la
stessa cosa.

Il primo controllo dopo l'aggiornamento alla versione 1.6.0 o successiva registra le cartelle in ritardo. Una
macchina che ha già ricevuto le sue mail di ritardo non ne riceve di nuove, anche per una
cartella che non ha mai avuto un backup: il conteggio parte dall'ultimo backup della macchina, o
dalla sua data di creazione, come prima. Una macchina con una cartella in ritardo che la
versione precedente non aveva rilevato, perché un'altra cartella era in orario, riceve le sue
mail di ritardo a quel controllo.

Il proprietario e gli admin sono indipendenti. Se lo smarthost rifiuta l'indirizzo del
proprietario, gli admin ricevono comunque la loro mail, e viceversa. Una mail rifiutata viene
ritentata a ogni controllo orario, solo per il proprietario o gli admin che non l'hanno
ricevuta. Un proprietario che è anche destinatario amministratore riceve una sola mail di
ritorno alla normalità. Una macchina senza indirizzo del proprietario riceve la mail di ritardo
del proprietario una volta impostato un indirizzo.

Una mail rifiutata solo per alcuni destinatari raggiunge comunque gli altri. Gli indirizzi
rifiutati sono nel log di `kopia-check`, e gli admin non ricevono di nuovo quella mail. Un
proprietario che è anche destinatario amministratore è l'eccezione: se l'indirizzo del
proprietario è stato rifiutato, il proprietario viene ritentato al controllo successivo. Molti
smarthost accettano una mail e la respingono solo in seguito. Il modulo non può vedere questo
rifiuto: controllare lo smarthost.

Un backup che salta dei file conta comunque come backup. Un file aperto in un altro programma,
una cartella senza accesso in lettura o un Mac senza Full Disk Access (accesso completo al
disco) producono errori di questo tipo. La macchina mostra allora un'etichetta rossa di errori
nella pagina Macchine, al posto dell'OK verde. Uno stato In ritardo o Molto in ritardo resta
accanto. Un clic sull'etichetta apre le cartelle della macchina, o direttamente gli errori
quando solo una cartella ne ha. "Mostra errori" nel menu di una cartella elenca ogni file e il
motivo, con una casella di ricerca. Conta solo l'ultimo backup di ogni cartella, e una cartella
disabilitata non conta. Un file che fallisce a ogni backup mantiene la macchina in errore finché
non viene escluso o corretto. Vedere
[Escludere file e cartelle](#escludere-file-e-cartelle).

Quando il server Kopia non risponde, il controllo prima lo attende, circa 2 minuti, così un
normale riavvio non genera mail. Se ancora non risponde, gli admin ricevono una mail. Il
controllo non esamina allora nient'altro: le macchine, le cartelle e il bucket S3 mantengono il
loro stato finché il server non risponde di nuovo. Anche un server in esecuzione che non
risponde è considerato non disponibile. Le mail sul server e sull'archiviazione S3 vengono
ritentate a ogni controllo finché una non parte. Se tutti i destinatari amministratori vengono
rimossi dopo una mail di questo tipo, il modulo dimentica che era stata inviata, e non parte
alcuna mail di ritorno alla normalità.

Il controllo del disco legge il volume `kopia-repository`, o il volume `kopia-cache` in modalità
S3. Su un disco aggiuntivo legge quel disco. Viene eseguito anche quando il server non è
disponibile. Usa la percentuale mostrata dalla pagina Stato, arrotondata a un decimale. La mail
di ritorno alla normalità attende che il disco sia sotto l'80 %, così un disco che oscilla
intorno all'85 % non invia una mail ogni ora. Un disco che il controllo non riesce a leggere non
invia nulla e mantiene il suo stato. Le mail sul disco vengono ritentate a ogni controllo finché
una non parte, come le mail sul server. Finché il disco resta pieno non parte alcun promemoria:
il controllo lo registra invece nel log ogni ora.

Le mail passano dallo smarthost del cluster, nella lingua scelta nella pagina Avvisi. Senza uno
smarthost non parte alcuna mail, e gli stati restano visibili nelle pagine Macchine e Stato.

### Fermare un server di proposito

Un server fermato a mano con `systemctl --user stop` genera comunque la mail di server non
disponibile, poiché i backup falliscono, e il successivo aggiornamento del modulo lo riavvia.
Per fermarlo a lungo senza mail, disabilitarlo:

```sh
runagent -m kopia1 systemctl --user disable --now kopia.service
```

Il controllo orario non invia allora nulla per questa istanza, mail di ritardo comprese. Un
aggiornamento del modulo la lascia ferma. Salvando le impostazioni dell'istanza, questa viene
abilitata e avviata di nuovo.

## Backup, ripristino, clonazione e spostamento

Il backup del modulo contiene la configurazione, i segreti e il volume `kopia-repository`,
quindi la cronologia di tutte le macchine. Scegliere nel backup del cluster una destinazione
esterna al sito, come S3, ed eseguirlo almeno una volta al giorno: un ripristino perde tutti
gli snapshot eseguiti dopo l'ultimo backup. I pack di Kopia non cambiano mai una volta scritti,
quindi ogni backup invia solo quelli nuovi. La destinazione richiede lo spazio del repository,
più i dati che Kopia ha fatto scadere e che il backup del cluster conserva ancora. La
manutenzione di Kopia elimina i vecchi pack, ma restic li conserva finché la conservazione del
backup del cluster non dimentica l'ultimo snapshot che li contiene. Una conservazione breve
mantiene la destinazione vicina alla dimensione del repository. Un backup del cluster dedicato
alla sola istanza consente di darle una conservazione e una destinazione proprie.

Le macchine continuano a eseguire il backup mentre è in corso il backup del cluster. La
manutenzione di Kopia è in pausa durante quel periodo e riprende dopo il backup, o dopo 24 ore
quando un backup fallisce.

**Salva il repository con il backup del cluster** nelle Impostazioni è attivo per impostazione
predefinita. Disattivarlo per escludere gli snapshot dal backup del cluster, come il pool di
BackupPC. Il backup del cluster contiene allora le impostazioni, i segreti, gli account delle
macchine e i criteri delle macchine e delle loro cartelle, pochi kilobyte. Non mette più in
pausa la manutenzione di Kopia. Il repository non ha allora alcuna copia fuori dal nodo: se il
suo disco si guasta, la cronologia di tutte le macchine è persa.

Il backup non protegge da un attaccante che è root sul nodo: restic ha bisogno di eliminare
dati nella destinazione per fare il prune, quindi lo stesso accesso può cancellarla.

In modalità S3 il backup del cluster non contiene mai il repository, qualunque sia
l'impostazione: il repository è il bucket. Contiene le impostazioni, i segreti con le chiavi S3,
gli account delle macchine e i criteri, pochi kilobyte. La manutenzione di Kopia non viene messa
in pausa. Inviare il backup del cluster a un fornitore diverso da quello del bucket, così un
solo disservizio o un solo account rubato non li coinvolge entrambi.

### Ripristino

Il ripristino sullo stesso nodo o su un altro restituisce lo stesso certificato, le stesse
password e lo stesso repository. Gli account delle macchine tornano dai loro hash memorizzati.
Puntare il nome host al nuovo nodo, e le macchine si ricollegano con la loro vecchia
configurazione e mantengono la loro cronologia.

Dopo il ripristino, il modulo percorre ogni snapshot. Uno snapshot terminato mentre il backup
copiava il repository può avere dati mancanti nella copia ripristinata. Il controllo lo segnala
nella pagina Stato e invia una mail agli admin.

Anche una macchina andata persa si registra di nuovo con lo stesso `user@host`: reimpostare la
sua password in Macchine, eseguire il nuovo script e ripristinare i suoi file da KopiaUI.

Un backup eseguito con **Salva il repository con il backup del cluster** disattivato ripristina
un repository vuoto. Il modulo ne crea uno nuovo con la stessa password, gli account delle
macchine con gli stessi hash e le cartelle di ogni macchina dai criteri salvati nel backup. Le
macchine si ricollegano senza un nuovo script, vedono le loro cartelle al prossimo
aggiornamento ed eseguono di nuovo il backup di tutto. La loro vecchia cronologia è persa.

Anche un backup eseguito prima che il repository fosse incluso nel backup del modulo ripristina
un repository vuoto, ma senza le cartelle: aggiungerle di nuovo in Macchine.

Un desktop non avvia subito questo backup completo. KopiaUI attende il successivo intervallo di
snapshot del criterio, 4 ore per impostazione predefinita. Per eseguire subito il backup,
l'utente fa clic sul pulsante di aggiornamento della scheda **Snapshots** (snapshot), poi su
**Snapshot Now** (snapshot ora) accanto a ogni cartella. Prevedere un forte carico sulla rete e
sul server mentre tutte le macchine inviano di nuovo tutti i loro dati.

In modalità S3 l'istanza ripristinata resta sempre ferma, su qualsiasi nodo, perché quella
originale potrebbe ancora usare il bucket. Rimuovere l'istanza originale se è ancora in
esecuzione, poi salvare le impostazioni di quella ripristinata: si collega al bucket e le
macchine tornano con la loro cronologia.

Il ripristino mantiene la porta client. Su un nodo in cui un'altra istanza la occupa, l'istanza
ripristinata resta ferma. Rimuovere l'altra istanza, salvare le impostazioni di quella
ripristinata per avviarla, poi eseguire a mano il controllo degli snapshot:

```sh
runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
```

### Clonazione e spostamento

Anche clonazione e spostamento copiano il volume `kopia-repository`, quindi la cronologia viene
mantenuta, qualunque sia l'impostazione del backup. Un clone è una copia completa: stesso host,
stessa porta client, stesso certificato, stessi account delle macchine. Su un altro nodo si
avvia subito. Sullo stesso nodo la sorgente occupa ancora la porta e la rotta, quindi il clone
resta fermo. Rimuovere la vecchia istanza, poi salvare le impostazioni del clone per avviarlo. È
il modo per spostare il repository su un disco aggiuntivo più grande. Le macchine continuano a
funzionare senza alcuna modifica.

Uno spostamento su un altro nodo mantiene tutto in modalità locale. Le macchine raggiungono il
server tramite il suo nome host, quindi puntare il record DNS, o l'inoltro di porta del router,
al nuovo nodo.

In modalità S3 il clone usa lo stesso bucket della sorgente. Due server non devono mai scrivere
nello stesso repository, quindi il clone resta fermo su qualsiasi nodo. Rimuovere la sorgente,
poi salvare le impostazioni del clone per avviarlo. Uno spostamento funziona allo stesso modo:
il core rimuove la sorgente alla fine, e la nuova istanza resta ferma. Puntare il DNS al nuovo
nodo, poi salvare le impostazioni della nuova istanza per avviarla.

Un ripristino, una clonazione e uno spostamento disattivano Let's Encrypt, perché il DNS
potrebbe puntare ancora al vecchio nodo. Riattivarlo nelle Impostazioni quando il nome host
punta a quello nuovo.

## Disinstallazione

```sh
remove-module --no-preserve kopia1
```

Questo comando elimina il volume del repository e tutti i backup che contiene.

## Risoluzione dei problemi

**Una macchina resta Mai vista.** Un desktop non ha ancora cartelle: aggiungerne una
nella pagina della macchina. Oppure KopiaUI non è in esecuzione sulla macchina: deve restare nell'area di
notifica, con **Launch At Startup** (avvio automatico all'accesso) selezionato (lo script lo
seleziona). Oppure la macchina non riesce a raggiungere la porta client: controllare il
firewall della sua rete, e l'inoltro di porta quando NS8 è dietro NAT. Anche una macchina in
sospensione o spenta non esegue alcuno snapshot.

**KopiaUI dice accesso negato su New Snapshot.** È previsto. La macchina non può creare
criteri. Aggiungere la cartella dalla pagina Macchine.

**Una macchina è Sconosciuto.** Il server Kopia non ha risposto a `list-clients`. Controllare
nella pagina Stato se c'è un servizio in errore.

**Gli snapshot terminano con errori di permessi.** Una cartella che l'utente non può leggere,
spesso un volume di container o una cartella di dati montata con bind su Linux, o una cartella
protetta su macOS. Escluderla nella pagina Criteri, oppure su macOS concedere a KopiaUI
l'accesso completo al disco (vedere la [guida utente](user-guide.md#macos)).

**Il controllo di integrità non è terminato.** Ha esaurito il tempo. Ridurre la quota di dati
nella pagina Criteri.

**Il disco è pieno.** Gli admin hanno ricevuto `Backup disk almost full on <host>` all'85 %.
Liberare spazio al di fuori del volume `kopia-repository`, oppure spostare il repository su un
disco aggiuntivo più grande (vedere [Clonazione e spostamento](#clonazione-e-spostamento)). Non eliminare
mai a mano gli altri file di quel volume: sono i backup. Un disco pieno può danneggiare un
repository su filesystem.

Anche una conservazione più bassa nella pagina Criteri aiuta, ma lo spazio torna libero solo
dopo alcuni giorni. Kopia lo libera nella sua manutenzione completa giornaliera, con intervalli
di sicurezza di un giorno tra i passaggi.

Solo se il disco è già pieno, eliminare `RESERVED-SPACE-delete-if-disk-full` nella radice del
volume `kopia-repository`. Questo file di 1 GB dà spazio per poco tempo: liberarne altro
subito, perché le macchine lo riempiono di nuovo. Esiste solo se il volume aveva più di 3 GB
liberi alla sua creazione.

In modalità S3 la mail è `Cache disk almost full on <host>`. Riguarda il disco del nodo che
contiene la cache. Liberare spazio su quel disco, oppure ridurre la dimensione della cache nelle
Impostazioni.

**Il server non è disponibile.** Gli admin hanno ricevuto `Kopia server down on <host>`.
Controllare la pagina Stato, poi il log del controllo orario e del server:

```sh
runagent -m kopia1 systemctl --user status kopia.service kopia-server.service
journalctl _UID=$(id -u kopia1) SYSLOG_IDENTIFIER=kopia-check
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server
```

Il controllo registra `the Kopia server does not answer, kopia-server.service is <state>` ogni
ora finché il problema persiste. `active` significa che il server è in esecuzione ma non
risponde.

**L'istanza è ferma dopo un ripristino o una clonazione.** Un'altra istanza sul nodo occupa la
porta client, o il repository è in un bucket S3 che l'origine potrebbe usare ancora. Un aggiornamento del modulo la lascia ferma. Vedere [Ripristino](#ripristino).

**Log.** Aprire la pagina Log di sistema di cluster-admin e filtrare per istanza. Lo stato dei
servizi:

```sh
runagent -m kopia1 systemctl --user status kopia-server kopia-check.timer kopia-verify.timer
```

Ogni riga dell'istanza porta l'uid del suo utente: l'agent, i timer e il server Kopia. Il
secondo comando mantiene solo il server:

```sh
journalctl _UID=$(id -u kopia1) -f
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server -f
```

Mostra l'avvio del server, ogni sessione aperta da una macchina (`starting session for user
"anna@laptop" from <address>`) e gli errori del server stesso. Non mostra ciò che accade su una
macchina: un errore di lettura, uno snapshot fallito o una password rifiutata restano sulla
macchina, nell'output di KopiaUI o di `kopia`. Un accesso rifiutato non lascia alcuna riga sul
server. Gli errori di lettura dell'ultimo snapshot di ogni cartella sono nella pagina
della macchina.

Quando un'azione del modulo fallisce, l'errore di Kopia si trova con il primo comando, nelle
righe di `agent@kopia1`, non nelle righe del server.
