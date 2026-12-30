# ns8-kopia

**English** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

A [Kopia](https://kopia.io) repository server for [NethServer 8](https://github.com/NethServer/ns8-core).
Your Windows, Linux and macOS machines back up to NS8 with the Kopia client or KopiaUI.
The module adds what Kopia lacks: machine accounts managed from the UI, central backup
policies, a status per machine, and mail alerts when a machine stops backing up.

One instance serves one company: ACLs keep the machines apart inside one repository.
Run several instances on one node only to host several customers, each with its own
repository, password, disk and port.

```mermaid
flowchart LR
    M["Machines<br/>KopiaUI or kopia CLI"] -- "HTTPS gRPC :51515<br/>pinned certificate" --> K
    A[Admin browser] -- "https://host/" --> T["Traefik :443"] --> K
    subgraph NS8["NS8 node"]
        T
        K["Kopia server<br/>rootless pod"] --- V[("repository<br/>in the module backup")]
    end
```

Machines connect straight to Kopia on its own port, 51515 by default, not through Traefik.
Each machine has its own account and sees only its own snapshots. It cannot delete them or
change its policies. The admin chooses what each desktop backs up.

## Documentation

- [Admin guide](docs/admin-guide.md): configure the module, enroll machines, alerts, backup
  and restore, troubleshooting.
- [User guide](docs/user-guide.md): for the person on the machine. Run the script, keep
  KopiaUI running, leave out files, restore.
- [Architecture](docs/architecture.md): network, module state, access control, timers and
  actions.

## Quick start

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

The output of the command returns the instance name, for example `kopia1`. Then fill in the
Settings page, or:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "admin_password": "Admin-pass-2026"}'
```

Let's Encrypt needs a valid public domain name for `host`, pointing to the node. Set
`lets_encrypt` to `true` only then, or the certificate request fails.

The repository password is generated at install and kept in the module backup, next to the
repository it opens. Anyone with the cluster backup password can read the backups of every
machine. Keep that password outside the server, and give it only to who may read them.

The repository is in the cluster backup by default. To keep the backup destination small, turn
off **Back up the repository with the cluster backup** in Settings: the backup then keeps only
the settings, the machine accounts and their folders, and a restore starts a new history. See
the admin guide.

The repository can also live in an S3 bucket, at a cloud provider or on a local server such as
RustFS. The node then keeps only a cache. Choose it at the first save of Settings: it cannot
change from the UI later. See [S3 storage](docs/admin-guide.md#s3-storage).

Choose the host and the client port before the first machine: they cannot change while
machines exist. Then install Kopia on each machine and add it on the Machines page, which gives
the enrollment command to run there. See
[Enroll a machine](docs/admin-guide.md#enroll-a-machine).

## Known limits

- Kopia native notification profiles verify the SMTP server certificate and have no option
  to skip it. They fail against a smarthost with a self-signed certificate. The module alerts
  do not depend on them.
- Policy actions (`--before-snapshot-root-action`) did not run in server mode in my tests.
- Kopia is younger than restic or Borg. Rare repository corruption has been reported upstream.
  The weekly `kopia content verify` reads the share of the blobs set in Policies, 10 % by
  default.
- The module cannot force a machine to back up. It only notices when one stops.

## Testing

The Robot Framework tests in [tests/](tests/) run in CI on a fresh NS8 node, one file per
topic. The node installs and configures the module, then acts as its own client: it runs the
desktop enrollment script in a kopia container, backs up 150M of random data and restores it
with a checksum. The tests also check that a machine cannot delete its snapshots, that the
server applies the retention, that every built-in excluded pattern skips its files in a real
snapshot, that read errors are reported, the folders of a machine, the password reset and
the sealed enrollment output. A second instance runs in S3 mode against a local RustFS
server: backup and restore through the bucket, the backend lock, wrong keys and an unreachable
bucket. A last suite backs up both instances with the cluster backup, removes them and
restores them: the local one starts on its own, the S3 one waits stopped, even after an
update, until its settings are saved. Then they remove the modules.

CI runs the suite twice. The install scenario starts from the image under test. The update
scenario installs the release published in the stephdl forge, backs up a machine with it,
updates it to the image under test, and checks that the settings, the machine account, its
folder and its snapshot survive before the rest of the suite runs.

The Linux server script is not covered: its systemd user timer needs a real login session.
Test it by hand on a Linux machine.

### Checks

`.github/workflows/checks.yml` runs three jobs on each pull request and each push to main. The unit tests also run on each push before the image build: when one fails, no image is published. The workflows hold the tool versions, which Renovate follows. To run the checks by hand:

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

The unit tests in [tests/unit/](tests/unit/) run the real `kopia-check` with fake Kopia data and mail. Robot does not read them.
`test_restart.py` runs `kopia-restart-server` and `update-module.d/20restart` with fake `systemctl` and `runagent`.

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese, Brazilian
Portuguese and Basque, in `ui/public/i18n/<lang>/translation.json`. This README and the pages
of `docs/` are translated into French, Spanish, Italian and German, in `README.<lang>.md` and
`docs/<lang>/`.
