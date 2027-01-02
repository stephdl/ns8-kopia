# Development

**English** · [Français](fr/development.md) · [Español](es/development.md) · [Italiano](it/development.md) · [Deutsch](de/development.md)

How to test and check ns8-kopia, for developers. How the module works inside is in
[architecture](architecture.md).

## Testing

The Robot Framework tests in [tests/](../tests/) run in CI on a fresh NS8 node, one file per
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

The unit tests in [tests/unit/](../tests/unit/) run the real `kopia-check` with fake Kopia data and mail. Robot does not read them.
`test_restart.py` runs `kopia-restart-server` and `update-module.d/20restart` with fake `systemctl` and `runagent`.

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese and Basque, in
`ui/public/i18n/<lang>/translation.json`. The README and the pages of `docs/` are translated
into French, Spanish, Italian and German, in `README.<lang>.md` and `docs/<lang>/`.
