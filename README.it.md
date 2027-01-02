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
- [Sviluppo](docs/it/development.md): test, lint e traduzioni.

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
