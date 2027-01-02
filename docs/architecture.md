# Architecture

**English** · [Français](fr/architecture.md) · [Español](es/architecture.md) · [Italiano](it/architecture.md) · [Deutsch](de/architecture.md)

How ns8-kopia works inside, for developers. For the daily use of the module, see the
[admin guide](admin-guide.md).

This page gives the main ideas and the reasons behind them. The special cases are explained in
the code, next to the lines that handle them. Each section names the files to read.

## Overview

- Each machine runs Kopia and sends its backups to one Kopia server, on the NS8 node.
- The server stores them in one repository: a local volume, or an S3 bucket.
- The module state holds the settings, the machine accounts and the secrets. The module writes
  them into Kopia. The folders to back up are Kopia policies, kept in the repository.
- The machines start the backups. The module cannot start one, it can only notice that one is
  missing.
- Two timers watch over the backups: an hourly check that sends the alert mails, and a weekly
  integrity check.

## Network

```mermaid
flowchart LR
    subgraph Internet["Machines, anywhere"]
        D["Windows, macOS, Linux desktop<br/>KopiaUI"]
        L["Linux server<br/>kopia command + timer"]
    end
    A[Admin browser]
    subgraph NS8["NS8 node"]
        T["Traefik :443"]
        FW["firewall"]
        K["Kopia server<br/>client port"]
        V[("repository")]
    end
    D & L -- "port 51515<br/>pinned certificate" --> FW --> K
    A -- "https://host/<br/>admin web UI" --> T --> K
    K --- V
```

**Machines connect straight to Kopia**, on its own public port, 51515 by default. They do not go
through Traefik, because Kopia keeps one connection open for the whole backup and Traefik cuts it
after 60 seconds.

**The client port uses a module certificate**, self-signed and valid for 10 years. Each machine
checks its SHA256 fingerprint and nothing else. So a new host name, a Let's Encrypt renewal or
the end of the 10 years does not stop the backups.

**Traefik serves only the admin web UI**, on port 443. The same web UI also answers on the client
port, behind the same admin login.

The client port must be outside the range 20000 to 45000. NS8 gives the ports of that range to
other modules.

## Components

```mermaid
flowchart TB
    UI["Module UI"] -- actions --> STATE["Module state<br/>settings, accounts, secrets"]
    STATE --> APPLY["kopia-apply-config"]
    APPLY -- "accounts, access rules, global policy" --> K["Kopia server"]
    K --- REPO[("repository<br/>volume or S3 bucket")]
    CHECK["kopia-check<br/>hourly"] --> K
    CHECK -- "alert mails" --> SMTP["cluster smarthost"]
    VERIFY["kopia-verify<br/>weekly"] --> K
```

### Module state

| File in `state/` | Content |
| --- | --- |
| `secrets/kopia.env` | repository, admin and control passwords, S3 keys |
| `secrets/client-hashes.json` | the password hash of each machine |
| `certs/` | the module certificate and its key, the S3 certificate authority |
| `clients.json` | the machines, with the email of their owner |
| `alerts.json` | the alert mails already sent |
| `policies.json` | a copy of the machine and folder policies, made at each backup |

The module state is the source of truth. Kopia keeps its accounts in the repository, but a
restored repository can miss some. `bin/kopia-apply-config` puts them back: it creates the missing
accounts from their hashes, resets the access rules and writes the global policy. It runs after
`configure-module`, an update and a restore. It never deletes an account, only `remove-client`
does.

### Repository

The first `configure-module` creates the repository, in the `kopia-repository` volume or in the
S3 bucket. An existing repository is only connected, never wiped.

The Kopia server runs the maintenance itself, under the fixed identity `server@kopia`. So a new
host name does not stop it.

A full disk can damage a local repository. When more than 3 GB are free, the volume gets a 1 GB
file named `RESERVED-SPACE-delete-if-disk-full`. Deleting it gives Kopia the room to finish its
work.

Read `configure-module/40repository`.

### S3 mode

- **New settings are tried before they are saved.** `05validate_storage` connects to the bucket in
  a temporary container. Wrong keys or a wrong bucket are refused, and the running server keeps
  its connection.
- **A repository is never replaced by an empty one.** An empty bucket is accepted only for the
  first configuration.
- **The storage type is locked** once a repository exists. Moving it is a manual job, described in
  the [admin guide](admin-guide.md#move-the-repository-by-hand).
- **Two servers never share a bucket.** A clone or a restore stays stopped until the admin saves
  its settings, because the source may still use the bucket.

`state/.s3-connected` marks an instance connected to its bucket. It holds a hash of the connection
settings, so a change makes `40repository` connect again. Without this file, an update does not
start the instance.

### Systemd units

All units are user units of the module.

| Unit | Role |
| --- | --- |
| `kopia.service` | the rootless pod |
| `kopia-server.service` | the Kopia server, in that pod |
| `kopia-check.timer` | hourly check, see [Alerts](#alerts). It runs without the server too, to report that it is down |
| `kopia-verify.timer` | weekly check, see [Integrity check](#integrity-check) |
| `kopia-verify-snapshots.service` | check of every snapshot, started after a restore |

**A restart cuts the running backups**, so the module avoids it. `bin/kopia-restart-server` restarts
the server only when it is stopped, or when something it reads at start has changed. It compares
a hash of these files and settings with the one of the last start, in `state/.server-config`. If
you add a file that the server reads at start, add it to that hash.

**An update never starts an instance that must stay stopped**: one not configured yet, a clone or
a restore that waits for the admin, or a server disabled by hand. Only `configure-module` enables
`kopia.service`. Read `update-module.d/20restart`.

## Machines

```mermaid
sequenceDiagram
    actor Admin
    participant Mod as Module
    participant K as Kopia server
    actor User as Machine user
    Admin->>Mod: add a machine
    Mod->>K: create the account user@host
    Mod-->>Admin: enrollment command, shown once
    Admin->>User: send the command
    User->>K: run it: connect the machine
    Note over Admin,User: desktop: the admin adds the folders<br/>server: the script backs up the home directory
    loop on the schedule
        User->>K: back up
    end
    Mod->>K: check the backups every hour
    Mod-->>Admin: mail when a machine is late
```

### Passwords

Each machine has its own account `user@host` and its own random password. The module keeps only a
hash of it. The password appears once, in the enrollment command.

NS8 keeps the output of each task in Redis for about 8 hours. To keep the password out of it, the
UI sends a public key with `add-client` and `reset-client-password`, and the action encrypts its
output for that key. Only the open page can read it. Without that key, the output is plain text.
This is the case with `api-cli`, or when the page is not served over HTTPS.

A reset gives a new password to the same account. The machine finds its old backups again once it
runs the new command.

### Access control

| A machine can | A machine cannot |
| --- | --- |
| add backups to the repository | delete a backup directly |
| see and restore its own backups | see the backups of another machine |
| read its own policies and the global one | change a policy or its own account |

**The admin chooses the folders.** In KopiaUI, **New Snapshot** writes a policy, which a machine
cannot do. So the admin creates one policy per folder, and KopiaUI backs up every folder that has
one.

**Old backups still expire.** After each backup, the machine asks the server to apply the retention.
A machine that stops backing up keeps its last backups.

These rules have two limits:

- Anyone who has the enrollment command can read the backups of that machine. They can also send
  fake backups with chosen dates, which push the real ones out of the retention. The cluster
  backup is the protection against this.
- The rules protect the repository, not the machine. Its user can stop KopiaUI, or leave out files
  with a `.kopiaignore` file.

The rules are in `bin/kopia-apply-config`.

## Alerts

`bin/kopia-check` runs every hour. It finds the problems and sends one mail when a problem starts,
and one when it is over. The [admin guide](admin-guide.md#alerts) lists every mail, who gets it and
when.

### State of a machine

Each folder has its own state. The worst enabled folder gives the state of the machine.

| State | Meaning |
| --- | --- |
| `ok` | every enabled folder has a recent backup |
| `late` | a folder reached the owner threshold, 48 hours by default |
| `late_admin` | a folder reached the admin threshold, 96 hours by default |
| `never_seen` | no backup yet. The machine still gets late mails, counted from its creation |
| `disabled` | all the folders are disabled. Never late |
| `unknown` | Kopia did not give the list of backups or policies |

The age of a folder counts from its last backup, or from the first check that saw it enabled if
that is later. So a new folder gets the whole delay before it is late. That first date is the
`since` value of `alerts.json`.

A backup dated more than 1 hour in the future does not count: the clock of the machine is wrong.
The folder is marked `clock_ahead`.

Files that could not be read do not make a machine late. They are followed apart, with their own
mails.

Read `folder_states()` and `client_reports()` in `kopia_module.py`.

### Steps of the check

1. Stop if `kopia.service` is not enabled: the instance is stopped on purpose.
2. Wait about 2 minutes if the server does not answer, so a normal restart sends no mail.
3. Check the server, then the disk.
4. Stop if the server is down. Nothing is known about the machines, so their state does not
   change.
5. Resume a maintenance left paused by a failed cluster backup.
6. Check the S3 bucket, then the machines.

### No mail lost, no mail repeated

`alerts.json` records who was told about what. Three rules apply to it:

- **A mail is recorded only once the smarthost accepted it.** A refused mail is tried again at the
  next check.
- **The owner and the admins have separate records.** A wrong owner address never holds back the
  mail to the admins.
- **Only `kopia-check` writes the file.** The actions read it.

The file sits on a disk that can be full, which is when the disk mail matters most. If it cannot be
written, its content goes to a file in memory, so the same mail does not leave every hour.

The disk alert starts at 85 % and ends under 80 %. The gap avoids a mail every hour when the disk
stays around one value.

The mails go through the cluster smarthost. The notifications of Kopia itself are not used: they
fail with a smarthost that has a self-signed certificate.

The rules are in `kopia_alerts.py`, which has no other dependency, and are tested in
`tests/unit/test_alerts.py`.

## Integrity check

`bin/kopia-verify` runs every Sunday at 03:00. It checks that no data file is missing, then
downloads and checks a share of the data, set in `verify_percent`. It stops just before the next
weekly run if it is not finished, and records it.

After a restore, it runs once with `--snapshots` and reads the tree of every snapshot instead. A
backup that ended while the cluster backup was running can miss data in the restored copy, and only
this check finds it.

## Backup and restore

The cluster backup holds the files of the module state and the `kopia-repository` volume. The list
is in [state-include.conf](../imageroot/etc/state-include.conf). The admin can leave the repository
out. In S3 mode it is always out, since it is in the bucket.

Before the backup, `bin/module-dump-state` does three things:

1. It writes `state-exclude.conf` again, to keep the repository in or out. NS8 has no option for
   this.
2. It saves the machine and folder policies to `policies.json`. They live in the repository, and
   without them a desktop has nothing to back up.
3. It pauses the Kopia maintenance when the repository is in the backup. The maintenance deletes
   files, which would break the copy. The machines can go on with their backups: they only add
   files.

After the backup, `bin/module-cleanup-state` resumes the maintenance. If the backup failed,
`kopia-check` resumes it after 24 hours.

A restore brings back the state and the repository, then `kopia-apply-config` creates the machine
accounts again. If the repository was not in the backup, it also imports the saved policies. The
machines reconnect without any change.

A restore or a clone keeps the client port of its source. If another instance of the node uses that
port, the new one stays stopped. In S3 mode it always stays stopped, as explained in
[S3 mode](#s3-mode).

## Actions

Each action checks its input with the `validate-input.json` next to it, when it takes one. The
settings are in
[configure-module/validate-input.json](../imageroot/actions/configure-module/validate-input.json).

| Action | Purpose |
| --- | --- |
| **Module** | |
| `create-module` | create the passwords and the module certificate |
| `configure-module` | save the settings, create or connect the repository, start the server |
| `get-configuration` | give the settings, never a password |
| `get-health` | give the state of the server, the disk, the S3 bucket and the last integrity check |
| `send-test-mail` | send a test mail |
| `restore-module`, `clone-module` | start the restored or cloned instance, or leave it stopped |
| `destroy-module` | close the client port in the firewall |
| **Machines** | |
| `list-clients` | list the machines with their state, last backup, size and errors |
| `add-client` | create a machine and give its enrollment command |
| `reset-client-password` | give a new password and a new enrollment command |
| `get-client-enrollment` | give the URL, the fingerprint and the identity, without the password |
| `set-client-owner` | change the email of the owner |
| `count-snapshots` | count the snapshots left under a name, before it is used again |
| `remove-client` | remove the account, and its snapshots if asked |
| **Folders** | |
| `list-client-folders` | list the folders of a machine with their state, last backup and errors |
| `add-client-folder` | add a folder to back up |
| `disable-client-folder` | stop the backups of a folder and keep its snapshots |
| `enable-client-folder` | start them again |
| `set-client-excludes` | set what a folder leaves out of its backups |
| `remove-client-folder` | remove a folder and all its snapshots |
