# ns8-kopia

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Deutsch](README.de.md)

Un server di repository [Kopia](https://kopia.io) per [NethServer 8](https://github.com/NethServer/ns8-core).
Le macchine Windows, Linux e macOS eseguono il backup su NS8 con il client Kopia o con KopiaUI.
Il modulo aggiunge ciò che manca a Kopia: account delle macchine gestiti dall'interfaccia,
criteri di backup centralizzati, uno stato per ogni macchina e avvisi via mail quando una
macchina smette di eseguire il backup.

Un'istanza serve una sola azienda: le ACL tengono separate le macchine all'interno di un unico
repository. Eseguire più istanze su un nodo solo per ospitare più clienti, ognuno con il
proprio repository, password, disco e porta.

```mermaid
flowchart LR
    M["Machines<br/>KopiaUI or kopia CLI"] -- "HTTPS gRPC :51515<br/>pinned certificate" --> K
    A[Admin browser] -- "https://host/" --> T["Traefik :443"] --> K
    subgraph NS8["NS8 node"]
        T
        K["Kopia server<br/>rootless pod"] --- V[("repository<br/>in the module backup")]
    end
```

Le macchine si collegano direttamente a Kopia sulla sua porta, 51515 per impostazione
predefinita, non tramite Traefik. Ogni macchina ha il proprio account e vede solo i propri
snapshot. Non può eliminarli né modificare i propri criteri. L'amministratore sceglie di cosa
fa il backup ogni desktop.

## Documentazione

- [Guida per l'amministratore](docs/it/admin-guide.md): configurare il modulo, registrare le
  macchine, avvisi, backup e ripristino, risoluzione dei problemi.
- [Guida utente](docs/it/user-guide.md): per la persona che usa la macchina. Eseguire lo script,
  lasciare KopiaUI in esecuzione, escludere file, ripristinare.
- [Architettura](docs/it/architecture.md): rete, stato del modulo, controllo degli accessi, timer
  e azioni.

## Avvio rapido

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `kopia1`. Compilare poi la
pagina Impostazioni, oppure:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "admin_password": "Admin-pass-2026"}'
```

Let's Encrypt richiede per `host` un nome di dominio pubblico valido, che punti al nodo.
Impostare `lets_encrypt` a `true` solo in questo caso, altrimenti la richiesta del certificato
fallisce.

La password del repository viene generata all'installazione e conservata nel backup del modulo,
accanto al repository che apre. Chiunque abbia la password del backup del cluster può leggere i
backup di tutte le macchine. Conservare quella password fuori dal server, e darla solo a chi è
autorizzato a leggerli.

Per impostazione predefinita il repository è incluso nel backup del cluster. Per tenere piccola
la destinazione di backup, disattivare **Salva il repository con il backup del cluster** nelle
Impostazioni: il backup conserva allora solo le impostazioni, gli account delle macchine e le
loro cartelle, e un ripristino inizia una nuova cronologia. Vedere la guida per
l'amministratore.

Il repository può anche trovarsi in un bucket S3, presso un fornitore cloud o su un server
locale come RustFS. Il nodo conserva allora solo una cache. Sceglierlo al primo salvataggio
delle Impostazioni: in seguito non può essere cambiato dall'interfaccia. Vedere
[Archiviazione S3](docs/it/admin-guide.md#archiviazione-s3).

Scegliere l'host e la porta client prima della prima macchina: non possono cambiare finché
esistono delle macchine. Installare poi Kopia su ogni macchina e aggiungerla nella pagina
Macchine, che fornisce il comando di registrazione da eseguire sulla macchina. Vedere
[Registrare una macchina](docs/it/admin-guide.md#registrare-una-macchina).

## Limiti noti

- I profili di notifica nativi di Kopia verificano il certificato del server SMTP e non hanno
  un'opzione per saltare la verifica. Falliscono con uno smarthost che ha un certificato
  autofirmato. Gli avvisi del modulo non dipendono da questi profili.
- Nei miei test le azioni dei criteri (`--before-snapshot-root-action`) non sono state eseguite
  in modalità server.
- Kopia è più recente di restic o Borg. A monte sono stati segnalati rari casi di corruzione
  del repository. Il `kopia content verify` settimanale legge la quota di blob impostata in
  Criteri, per impostazione predefinita il 10 %.
- Il modulo non può costringere una macchina a eseguire il backup. Si accorge solo quando una
  smette.

## Test

I test Robot Framework in [tests/](tests/) vengono eseguiti in CI su un nodo NS8 nuovo, un file
per argomento. Il nodo installa e configura il modulo, poi fa da client di sé stesso: esegue lo
script di registrazione desktop in un container kopia, fa il backup di 150M di dati casuali e
li ripristina con un checksum. I test verificano anche che una macchina non possa eliminare i
propri snapshot, che il server applichi la conservazione, che ogni modello di esclusione
integrato salti i suoi file in uno snapshot reale, che gli errori di lettura vengano segnalati,
le cartelle di una macchina, la reimpostazione della password e l'output di registrazione
cifrato. Una seconda istanza viene eseguita in modalità S3 con un server RustFS locale: backup
e ripristino tramite il bucket, il blocco del backend, chiavi errate e un bucket non
raggiungibile. Un'ultima suite esegue il backup di entrambe le istanze con il backup del
cluster, le rimuove e le ripristina: quella locale si avvia da sola, quella S3 resta ferma in
attesa, anche dopo un aggiornamento, finché non vengono salvate le sue impostazioni. Poi i
moduli vengono rimossi.

La CI esegue la suite due volte. Lo scenario di installazione parte dall'immagine sotto test.
Lo scenario di aggiornamento installa la release pubblicata nella forge stephdl, esegue il
backup di una macchina con quella release, la aggiorna all'immagine sotto test e verifica che
le impostazioni, l'account della macchina, la sua cartella e il suo snapshot sopravvivano,
prima di eseguire il resto della suite.

Lo script per server Linux non è coperto: il suo timer utente di systemd richiede una vera
sessione di accesso. Provarlo a mano su una macchina Linux.

### Controlli

`.github/workflows/checks.yml` esegue tre job a ogni pull request e a ogni push su main. I test
unitari vengono eseguiti anche a ogni push prima della build dell'immagine: se uno fallisce,
nessuna immagine viene pubblicata. I workflow contengono le versioni degli strumenti, che
Renovate tiene aggiornate. Per eseguire i controlli a mano:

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

I test unitari in [tests/unit/](tests/unit/) eseguono il vero `kopia-check` con dati Kopia e
mail fittizi. Robot non li legge.
`test_restart.py` esegue `kopia-restart-server` e `update-module.d/20restart` con `systemctl`
e `runagent` fittizi.

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese,
portoghese brasiliano e basco, in `ui/public/i18n/<lang>/translation.json`. Questo README e le
pagine di `docs/` sono tradotti in francese, spagnolo, italiano e tedesco, in
`README.<lang>.md` e `docs/<lang>/`.
