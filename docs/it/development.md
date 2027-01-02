# Sviluppo

[English](../development.md) · [Français](../fr/development.md) · [Español](../es/development.md) · **Italiano** · [Deutsch](../de/development.md)

Come testare e controllare ns8-kopia, per gli sviluppatori. Il funzionamento interno del modulo è
descritto in [architettura](architecture.md).

## Test

I test Robot Framework in [tests/](../../tests/) vengono eseguiti in CI su un nodo NS8 nuovo, un file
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

I test unitari in [tests/unit/](../../tests/unit/) eseguono il vero `kopia-check` con dati Kopia e
mail fittizi. Robot non li legge.
`test_restart.py` esegue `kopia-restart-server` e `update-module.d/20restart` con `systemctl`
e `runagent` fittizi.

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese e basco,
in `ui/public/i18n/<lang>/translation.json`. Il README e le pagine di `docs/` sono tradotti
in francese, spagnolo, italiano e tedesco, in `README.<lang>.md` e `docs/<lang>/`.
