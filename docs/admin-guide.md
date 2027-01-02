# Admin guide

**English** · [Français](fr/admin-guide.md) · [Español](es/admin-guide.md) · [Italiano](it/admin-guide.md) · [Deutsch](de/admin-guide.md)

This guide is for the NS8 administrator who runs the module and enrolls the machines. The
person who uses a machine has its own [user guide](user-guide.md). How the module works
inside is in [architecture](architecture.md).

The examples use the instance `kopia1`.

## Install

```sh
add-module ghcr.io/stephdl/kopia:latest 1
```

The output of the command returns the instance name, for example `kopia1`.

One instance serves one company: ACLs keep the machines apart inside one repository. Run
several instances on one node only to host several customers, each with its own repository,
password, disk and port.

## Pages of the module

**Status** shows the services, the repository disk with a usage bar, the last integrity
check and the machine states. Click a state count to open the machines in that state. A
warning appears when the disk is 85 % full, and when the last integrity check failed or did
not finish. The disk and unfinished check warnings link to the Policies page. At 85 % the
admin recipients also get a mail (see [Alerts](#alerts)).

**Machines** lists the machines with their last backup and their state. Search by name or
owner, and filter by state. From there you add a machine, reset its password, see its
connection details, or remove it. **Edit owner** in the
menu of the machine page changes the email that gets the first mail when it stops backing up. Click a machine to open
its page, where you pick its folders and what each of them leaves out.

**Settings** holds the host, Let's Encrypt for the admin web UI, the client port, the admin
password, and whether the cluster backup copies the repository.

**Policies** holds the global policy of every machine (schedule, retention, compression,
excludes) and the share of data read by the weekly integrity check. Each retention field
shows how far back it goes, and a summary gives the age of the oldest snapshot kept. These
spans assume a snapshot at every interval.

**Alerts** holds the owner and admin thresholds, the recipients, the sender and the language.
A warning appears when no admin recipient is set. The test mail sits in its own tile under
the form and uses the saved sender and language: save your changes before you send it.

Before the host is set, Policies and Alerts only show a link to Settings.

Each page saves only its own fields. A save or a module update restarts the server only when
the host, the port, the image, the cache size, a password, the certificate or a systemd unit of
the server changed, since a restart cuts the running backups. An update also starts a stopped
server. The first update from version 1.5.3 or older restarts it once. To keep a server stopped,
see [Stop a server on purpose](#stop-a-server-on-purpose).

## First configuration

Fill in **Settings**, or from the command line send at least `host` and `admin_password`:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "lets_encrypt": false, "client_port": 51515, "admin_password": "Admin-pass-2026", "admin_recipients": ["it@example.org"]}'
```

Later calls send only the fields to change. Let's Encrypt needs a valid public domain name for
`host`, pointing to the node. Set `lets_encrypt` to `true` only then, or the certificate request
fails.

The repository is created at the first configuration. Its password is generated at install and
kept in the module backup, so a restore brings it back with the repository. Nobody needs to
type it. The secret to keep outside the server is the password of the cluster backup: without
it no module backup can be restored. The module backup holds the repository and its password
together, so anyone with the cluster backup password can read the backups of every machine.

You need the repository password only to open the repository without NS8, for example from a
copy of the volume. Read it on the node:

```sh
runagent -m kopia1 grep KOPIA_PASSWORD secrets/kopia.env
```

It never changes. If it leaks, install a new instance and enroll the machines again.

Choose the host and the client port before the first machine. Both are in the URL of every
enrolled machine, so the module refuses to change them while machines exist.

The web UI user is always `admin`. The Kopia web UI answers at `https://<host>/`.

### Network

Machines connect to the client port, 51515 by default, not to 443. The module opens it in
the NS8 firewall. If the server is behind NAT, forward that port on the router. The machines
only connect outbound, so open nothing on them. A laptop on a network that allows only 80 and
443 cannot back up there. It catches up later, and the late backup alert covers the gap.

### Fields

| Field | Page | Default | Allowed values |
| --- | --- | --- | --- |
| `host` | Settings | | a fully qualified name |
| `lets_encrypt` | Settings | `false` | for the admin web UI only |
| `client_port` | Settings | 51515, or the next free one | 1024 to 65535, free on the node, outside 20000 to 45000 |
| `admin_password` | Settings | | 12 to 64 characters, with an uppercase letter, a lowercase letter, a digit and a symbol. Accented letters are refused. A space is allowed but is not a symbol |
| `snapshot_interval` | Policies | 4 | hours between snapshots: 0, 1, 2, 4, 6, 8, 12 or 24. 0 means manual only |
| `keep_latest`, `keep_hourly`, `keep_daily`, `keep_weekly`, `keep_monthly` | Policies | 10, 48, 14, 8, 12 | 0 to 1000 |
| `keep_annual` | Policies | 2 | 0 to 100 |
| `compression` | Policies | `zstd` | `none`, `zstd`, `zstd-fastest`, `zstd-better-compression`, `s2-default`, `pgzip` |
| `excludes` | Policies | none | one gitignore rule per line, added to the built-in patterns: caches, temp folders, trash, `node_modules`, Windows swap files, Windows files locked during a session. The built-in patterns always apply and module updates keep them current |
| `verify_percent` | Policies | 10 | 0 to 100 |
| `backup_repository` | Settings | `true` | `false` keeps the repository out of the cluster backup. Ignored in S3 mode |
| `repository_backend` | Settings | `filesystem` | `filesystem` or `s3`, set at the first configuration and then fixed |
| `s3_endpoint` | Settings | | host name of the S3 service with an optional port. `http://` turns TLS off |
| `s3_region` | Settings | empty | letters, digits and hyphens |
| `s3_bucket` | Settings | | an existing bucket |
| `s3_prefix` | Settings | empty | folder in the bucket. The module adds the final `/` when it is missing |
| `s3_access_key`, `s3_secret_key` | Settings | | write only, omit to keep the stored ones |
| `s3_tls_verify` | Settings | `true` | `false` skips the certificate check |
| `s3_ca_pem` | Settings | empty | PEM of the certificate authority of a local S3 service |
| `cache_size_gb` | Settings | 10 | 1 to 1000 |
| `owner_alert_hours` | Alerts | 48 | 1 to 8760 |
| `admin_alert_hours` | Alerts | 96 | 1 to 8760, greater than `owner_alert_hours` |
| `admin_recipients` | Alerts | none | mail addresses |
| `alert_sender` | Alerts | `noreply@<host>` | a mail address |
| `alert_language` | Alerts | `en` | en, fr, it, de, es, pt, pt_BR, eu |

The full schema is in
[configure-module/validate-input.json](../imageroot/actions/configure-module/validate-input.json).

### Integrity check

The weekly integrity check runs on Sunday at 03:00. It always checks the index and that every
pack exists, then downloads and checks the share of data set on the Policies page. At 10 %
the whole repository is read again within a few months. At 0 % no data is read and silent
corruption goes unnoticed. A check stops after 6 days and 23 hours: the Status page then
shows it as not finished, with no error mail, and you should lower the share.

## S3 storage

By default the repository lives in the `kopia-repository` volume, on the disk of the node. In
S3 mode it lives in a bucket and the node keeps only the `kopia-cache` volume. The machines see
no difference: they talk to the same server, on the same port, with the same certificate.

Choose it when the disk of the node is small or expensive to grow, for example on a VPS, or
when a local S3 server already holds the storage, such as RustFS, Garage, Ceph or a NAS.

The storage is chosen at the first save of Settings and cannot change from the UI after that.
The S3 URL is greyed out too, only the keys stay editable. A new bucket or prefix holds no
repository, and saving it would leave the machines with an empty server while their snapshots
stay behind in the old place. The module refuses an empty place once a repository exists. The
data has to move first, with the server stopped for the last pass.
To move an existing repository, follow [Move the repository by hand](#move-the-repository-by-hand).
The same steps move it from one bucket to another: run `sync-to s3` towards the new bucket.

From the command line:

```sh
api-cli run module/kopia1/configure-module --data '{"host": "kopia.example.org", "admin_password": "Admin-pass-2026", "repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
```

Create the bucket first at the provider. The module does not create it. Pick one in the same
region as the node: every blob of every backup goes through that link. A prefix lets several
servers share one bucket. The keys are stored in the module secrets and kept in the cluster
backup. They need read, write, list and delete rights on the bucket.

In Settings, choose **S3 bucket** and fill in one URL with the host, the bucket and the
folder, for example `s3.example.org/kopia-backups/kopia1`, like the S3 form of the cluster
backup. Then the two keys and the cache size. The region and the certificate options are under
**Advanced**.

Write the endpoint of the provider, then the bucket. Some consoles also show a host that starts
with the bucket name, like `kopia-backups.s3.rbx.io.cloud.ovh.net`: do not use it, the module
cannot tell the bucket from the host there.

- OVHcloud: take the **Endpoint** of the bucket, `s3.rbx.io.cloud.ovh.net` for Roubaix, and
  write `s3.rbx.io.cloud.ovh.net/kopia-backups`.
- Contabo: the **Bucket URL** column already has the right form, like
  `https://eu2.contabostorage.com/kopia-backups` for Europe. Copy it as it is.

For a local server with a self-signed certificate, paste its certificate authority under
**Advanced**.
Turning off the certificate check also works, but anyone on the path can then read the keys.
An endpoint that starts with `http://` turns TLS off: use it only on a trusted network.

Things to know before choosing it:

- Every machine backup is limited by the upload of the node. The cache speeds up reads, not
  writes. Several first backups at the same time share the same link.
- If the bucket does not answer, backups fail. The Status page shows it and the admins get a
  mail, then another one when it is back.
- A full restore runs at the download speed of the bucket. A file or a folder comes back fast.
- Maintenance and the integrity check read blobs. Some providers bill that traffic.
- The bucket holds the only copy of the backups. Prefer a provider with several zones, or turn
  on versioning on the bucket. Object Lock is not handled by the module yet.
- The repository password opens the bucket. Keep a copy outside the server.
- Contabo Object Storage was limited to about 80 Mbit/s at the time of writing. A first backup
  of 1 TB then takes about 30 hours. Check the current limit with the provider.

A bigger cache, set in Settings, means fewer downloads from the bucket. It sits on the disk of
the node. The Status page shows the use of that disk instead of the repository disk, and the
disk mails of the [Alerts](#alerts) are about that disk too.

### Move the repository by hand

This moves a local repository to a bucket, or back. It is the same repository, with the same
ID and password, so the history stays and the machines need no new script. It runs in two
passes to keep the server stopped only a few minutes. Replace `kopia1`, the bucket and the
endpoint with yours, and put the keys in the environment of the commands. Add to every Kopia
command the flags your service needs: `--disable-tls` for an `http://` endpoint,
`--region=...`, or `--disable-tls-verification` for a self-signed certificate.

1. With the server running, copy the repository. This is the long part, backups go on.

   ```sh
   runagent -m kopia1 podman exec -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       kopia-server kopia repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8
   ```

2. Stop the server and the timers.

   ```sh
   runagent -m kopia1 systemctl --user stop kopia-check.timer kopia-verify.timer kopia-server.service
   ```

3. Copy what changed since step 1. This is short. Run it in a one-off container, since the
   server is stopped:

   ```sh
   runagent -m kopia1 sh -c 'podman run --rm --env-file secrets/kopia.env \
       -e AWS_ACCESS_KEY_ID=<ACCESS_KEY> -e AWS_SECRET_ACCESS_KEY=<SECRET_KEY> \
       -v kopia-repository:/repo -v kopia-config:/app/config -v kopia-cache:/app/cache \
       --entrypoint kopia $KOPIA_IMAGE repository sync-to s3 --bucket=kopia-backups --prefix=kopia1/ \
       --endpoint=s3.example.org --parallel=8 --delete'
   ```

4. Connect the server to the bucket, with the same one-off container and
   `repository connect s3 --bucket=kopia-backups --prefix=kopia1/ --endpoint=s3.example.org
   --override-username=server --override-hostname=kopia` as the command. Then start the server:

   ```sh
   runagent -m kopia1 systemctl --user start kopia-server.service
   ```

5. Save the S3 settings, with the keys. The module checks that the running server already
   uses the bucket and accepts the change, then starts the timers again.

   ```sh
   api-cli run module/kopia1/configure-module --data '{"repository_backend": "s3", "s3_endpoint": "s3.example.org", "s3_bucket": "kopia-backups", "s3_prefix": "kopia1/", "s3_access_key": "<ACCESS_KEY>", "s3_secret_key": "<SECRET_KEY>"}'
   ```

6. Check the snapshots, then empty the old volume only once you trust the bucket.

   ```sh
   runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
   ```

The way back follows the same steps with `sync-to filesystem --path=/repo/data` and
`connect filesystem --path=/repo/data`, without the keys, then a save with
`"repository_backend": "filesystem"`. Check first that the local disk has room for the whole
repository. An instance created in S3 mode has no `data` folder in its volume yet, so create it
before step 1:

```sh
runagent -m kopia1 podman exec kopia-server mkdir -p /repo/data
```

## Enroll a machine

### 1. Install the Kopia client

Follow the Kopia installation guide: <https://kopia.io/docs/installation/>. Use the same
version as the server when you can (0.23.1 today).

| System | Install | What the module script needs |
| --- | --- | --- |
| Windows | KopiaUI ([guide](https://kopia.io/docs/installation/#windows-gui-installation)) or `winget install -e --id Kopia.KopiaUI` | nothing: the script installs KopiaUI with winget when it is missing. Without winget, install KopiaUI first |
| Linux desktop | KopiaUI from the [APT or RPM repositories](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | nothing on Debian, Ubuntu and Fedora: the script adds the Kopia repository and installs KopiaUI with sudo. Elsewhere, KopiaUI. With the `kopia` command only, use the Linux server script |
| Linux server | `kopia` from the [APT or RPM repositories](https://kopia.io/docs/installation/#linux-installation-using-apt-debian-ubuntu) | a systemd user session, and lingering (`loginctl enable-linger <user>` as root if the script cannot enable it). On Debian, Ubuntu and Fedora the script installs `kopia` with sudo, elsewhere it needs `kopia` in the PATH |
| macOS | KopiaUI ([guide](https://kopia.io/docs/installation/#macos-gui-installer)) or `brew install kopiaui` | nothing when Homebrew is installed: the script installs KopiaUI with it. Otherwise KopiaUI in `/Applications`. The Linux server script does not run on macOS |

KopiaUI and the CLI share the same config file, so KopiaUI shows a machine enrolled by the
script.

The machine downloads the script from GitHub, at the tag of the module release:
`scripts/enroll.sh` or `scripts/enroll.ps1` in <https://github.com/stephdl/ns8-kopia>. It must
reach `raw.githubusercontent.com`, and the Kopia download servers when it installs Kopia.

### 2. Create the machine account

On the **Machines** page, click **Add a machine**, and fill in:

- **User name** and **host name**: the Kopia identity of the machine, `user@host`. Lowercase
  letters, digits, dot, dash and underscore. Use one account per machine, for example
  `accounting@pc-accounting-01`.
- **Owner email** (optional): this person gets the first mail when the machine stops backing up.

Click **Add**. When the name still has snapshots from a removed machine, a warning gives their
count and dates, and the button becomes **Add and keep snapshots**. Click it to give them to
the new machine on purpose, or pick another name.

The page then shows the enrollment command, with three tabs: Windows (PowerShell), Linux and
macOS desktop (shell), and Linux server (shell, for a machine without KopiaUI). **Copy it
now**: it holds the password of the machine and is shown only once. Later, **Connection
details** shows the URL, the certificate fingerprint and the identity, without the password.
To get a script again, reset the password.

Never put the script in a GPO or in Intune in clear text. Anyone who reads it can read and
restore the backups of that machine.

### 3. Run the script on the machine

Send the script with the [user guide](user-guide.md), or run it yourself. It must run as the
user who owns the files, in that user's session. Not as administrator, root or SYSTEM: the
config and the password would land in another profile, and KopiaUI in the user session would
see nothing.

- Windows: open PowerShell as the user, paste the command and press Enter.
- Linux and macOS desktop, Linux server: open a terminal as the user, paste the command and
  press Enter. Under fish, type `sh` first, then paste. When the script installs Kopia on
  Linux, sudo asks for the password of the user. On macOS it uses Homebrew, without sudo.
  If the user has no sudo rights, install the package yourself first: `kopia-ui` on a desktop,
  `kopia` on a server. The script then needs no sudo. Still run it as the user.
- Linux server: log in as the user over SSH or on the console. `su - <user>` and
  `sudo -u <user>` open no systemd user session, so the script stops with "No systemd user
  session" before it adds the timer.

A failed step stops the rest of the script but leaves the terminal open, so the error stays
on screen.

A pasted command stays in the shell history of the user, password included: PowerShell,
`~/.bash_history` or `~/.zsh_history`. Treat that history like the script. If it may have
leaked, reset the password of the machine.

The script connects to `https://<host>:<client port>`, pins the module certificate
fingerprint, and stores the password in the OS keyring (or in the Kopia config folder on
Linux without a keyring).

The module certificate is self-signed for 10 years. Machines pin its fingerprint and
ignore its dates, so its expiry does not stop the backups.

On a desktop it takes no snapshot, and only a running KopiaUI takes them. The script stops
KopiaUI before it connects, because KopiaUI reads its settings only when it starts. Then it
enables **Launch At Startup** and starts KopiaUI again. On Linux without a graphical session,
the user starts KopiaUI from the desktop menu. Go to step 4.

On a Linux server it backs up the whole home directory. It adds a `kopia-snapshot.timer`
systemd user timer at the policy interval (none in manual mode), and enables lingering so it
keeps running after logout. The interval is written in the timer: after you change it on the
Policies page, reset the password of the server and run the new script.

The timer backs up the home directory only. A folder you add to such a machine on the
Machines page is never backed up, so it becomes late. To back it up, schedule your own
`kopia snapshot create <folder>` on the server.

Volume Shadow Copy on Windows needs administrator rights. The default script runs as the user
and backs up the user files. For a whole machine backup, enroll it in an elevated session as
a dedicated account instead.

### 4. Add the folders of a desktop

A desktop cannot pick its own folders: **New Snapshot** in KopiaUI fails with access denied,
because it writes a policy and a machine only reads its policies. You add them.

On the **Machines** page, click the machine, or the folder count in the **Folders** column. Its
page lists the folders it backs up and the date of their last snapshot. To add one, type its
absolute path as the machine sees it, such as `/home/anna/Documents` or
`C:\Users\anna\Documents`, and click **Add folder**. The
folder gets a policy of its own that inherits the global one. Windows paths keep their
backslashes. To change a setting for that folder only, click **Edit in Kopia** and log in
as `admin`.

KopiaUI on the machine sees the new folder at its next refresh, within 4 hours, or at once
with the refresh button of its **Snapshots** tab. It then snapshots each folder at the policy
interval while it runs. The server cannot start a snapshot on a machine: for one right away,
the user clicks **Snapshot Now** next to the folder in KopiaUI.

A new folder is not late at once. It counts from the first hourly check that sees it, so the
machine has the whole owner delay to back it up.

Each folder shows what the server knows about it, with these tags:

- **OK**: the folder has a backup and is not late. A folder with read errors does not show it.
- **Late** and **Very late**: the last backup is older than the owner or the admin delay.
- **Never backed up**: the folder has no backup yet, and it is not late yet. Once it is late it
  shows **Late** or **Very late**. The **Last backup** column still says "Never backed up".
- **Disabled**: the folder is off. See **Disable** below.
- **Clock ahead**: the folder has a backup dated in the future. See [Alerts](#alerts).
- A red tag with the number of errors: the last backup skipped some files.

Read errors and lateness show together on the same folder. The page also shows a warning above
the table when a folder has a clock ahead.

Each folder has a menu with these entries:

- **Show errors**: only when the last snapshot of the folder could not read some files. It
  lists their paths and the reason, the errors ignored by a policy included. See
  [Alerts](#alerts) for what to do with them. In that list, **Exclude** leaves one path out of the
  next backups, and **Exclude all** leaves out every path listed.
- **Edit in Kopia**: change a setting for that folder only.
- **Disable**: the machine stops backing up the folder and it shows **Disabled**. Its
  snapshots stay restorable and expire with the retention. A disabled folder is never late.
  A machine whose folders are all disabled shows **Disabled** on the Machines and Status pages.
  On a disabled folder the entry becomes **Enable**, which backs it up again. The folder then
  gets the whole owner delay again before it is late.
- **Remove**: its snapshots and its policy are deleted, and the machine forgets the folder.
  Maintenance frees the space within a day or two. This cannot be undone. KopiaUI keeps its
  old folder list until its next refresh: a snapshot taken before that brings the folder
  back. To be sure, disable the folder first, let the machine refresh, then remove it.

Deleting the policy alone in the Kopia web UI does not stop the backups: KopiaUI keeps
snapshotting every folder that already has a snapshot. The machine applies a removal at its
next refresh, like an added folder.

The module opens the policy editor by its URL because the Policies form of the Kopia web UI
rejects `user@host:/path` targets in Kopia 0.23.1 (kopia/kopia#5815).

A folder deleted on the machine stays here, and becomes late: the server cannot tell it from a
folder that stopped backing up. Disable or remove it here too.

Back up the folders that matter, such as a shared accounting folder, from a server, not from
a user machine. The user of a desktop can stop KopiaUI or exclude folders.

### 5. Check

The machine shows **Never seen** on the Machines page until its first snapshot, then **OK**.
A folder shows **OK** only when it has a backup, no read errors and is not late.
The admin sees the snapshots of every machine in the Kopia web UI at `https://<host>/`.

## Exclude files and folders

An exclude is a rule that tells Kopia to skip some files or folders. During a snapshot Kopia
walks the folder, and when a name matches a rule it skips it, with everything inside when it is
a folder. Rules use the gitignore syntax, one rule per line:

- `*.iso` skips every `.iso` file, anywhere;
- `Downloads/` skips every folder named `Downloads`, at any level;
- `/Downloads/` skips only the `Downloads` folder at the top of the backed up folder;
- `**/.local/share/containers` skips this path at any depth.

There are three ways to exclude something.

1. **Every machine**: the **Policies** page of the module. **Show the built-in patterns**, under
   the **Excluded patterns** field, lists the rules the module always applies, among them `repository.config.kopia-password`, the
   file where a Linux client stores its password. It is read-only, and module updates keep it
   current. A built-in rule cannot be turned off. Add your own rules in the **Excluded
   patterns** field, which starts empty. For example `**/*.iso` skips disk images.
2. **One folder**: on the page of the machine, click the exclusions of a folder, or
   **Exclusions** in its menu. Pick **A path in this folder** and type the rest of the path,
   such as `Videos` for `/home/anna/Videos`, to leave out that one file or folder. Or pick
   **A name or pattern**, such as `*.iso` or `node_modules`, to skip it at any depth in this
   folder. The rules of the first way still apply on top. The other folders of the machine
   are not concerned.
3. **On the machine**: a `.kopiaignore` file in the backed up folder, or in any folder below
   it. It applies to its folder and everything inside, on top of the rules of the Policies
   page. For a machine that backs up `C:\Users\anna\Documents`, the file goes in that folder,
   not in the home folder above it. This is the only way the user of a machine can exclude
   something, since the machine cannot change its policies. The [user guide](user-guide.md#leave-out-files)
   explains it to them.

Kopia does not add up the rules of the global, machine and folder policies: the most specific
policy that has a list uses it alone. So the module writes the whole list into each folder
that has rules of its own: built-in rules, rules of every machine, then its own. It
writes them again each time you save the Policies page.

Do not edit the **Ignore Files** list of the Kopia policy editor, opened with **Edit in Kopia**:
the module rewrites it at the next save. A rule added there by an older release is taken into
the folder at the first update, and a rule set on the whole machine goes to each of its folders.
Such a rule shows with a **Rule** tag and is kept exactly as it was: it can only be removed. The
module cannot tell an old rule of every machine left in a folder policy from one set on that
folder, so it keeps it as a rule of the folder. Remove it there if you no longer want it.

On Windows, the default rules also skip files that Windows and running apps keep locked
during a session. Kopia cannot read them without a shadow copy, which needs admin rights, so
each snapshot would end with read errors on them:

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

The first two are the registry hives of the user, `NTUSER.DAT` and `UsrClass.dat`, with their
logs. A restore brings back the files of the profile, not its registry settings. Kopia matches
rules with case, so the brackets cover both cases. The others are the cache of the Windows web
engine, the settings and private registry of every Store app, the WebView2 data of Store apps
such as Teams and the widgets, the local database of the Windows Mail, Calendar and People
sync, which Windows rebuilds from the server, and the KopiaUI profile. They work for a backup of one profile
and of `C:\Users`.

On Linux, the default rules skip the image layers of rootless containers, which the user
cannot read, and the cache of Flatpak apps:

```
**/.local/share/containers/storage/overlay*/
**/.local/share/containers/storage/vfs*/
**/.local/share/docker/overlay2/
**/.local/share/docker/vfs/
**/.var/app/*/cache/
```

The files of the image layers belong to the user IDs of the containers, so each snapshot would
end with permission errors. The volumes of Podman and Docker stay in the backup, since they
hold user data. A volume whose files belong to a container user still gives permission errors:
exclude it on the Policies page if it does not need a backup. These are the default locations
on every distribution. A storage moved with `XDG_DATA_HOME`, the Podman `storage.conf` or the
Docker `data-root` needs its own rule on the Policies page.

**Ignore Well-Known Cache Directories** is on by default: Kopia skips any folder holding a
`CACHEDIR.TAG` file.

An exclude only applies to the next snapshots. Files already saved stay in the older snapshots
until the retention drops them.

## Manage machines

### Reinstall a machine or replace a leaked script

Click **Reset password** on the machine, run the new script on it, then delete the script. The
old password stops working at once. The identity does not change, so the machine finds its
old snapshots.

The script restarts a running KopiaUI, so it takes the new password. The Linux server script
needs nothing more: its timer reads the new config at the next snapshot.

### Remove a machine

**Remove** deletes the account. By default its snapshots and folders stay in the
repository. A machine added later with the same `user@host` finds them again and can restore them.
This is how you replace a dead machine. Check **Also delete all its snapshots** to wipe the snapshots
and the folders instead. The machine cannot do it itself, and maintenance frees the space
within a day or two.

### Restore files

The user restores from KopiaUI or the `kopia` command, see the
[user guide](user-guide.md#restore-files). A machine only sees its own snapshots. The admin
sees every machine in the Kopia web UI at `https://<host>/`, user `admin`, and can restore
from there.

## Alerts

`kopia-check` runs every hour. Without admin recipients, only the owners get the late
mails, and nobody gets the verification failures, the server, disk or S3 storage mails.
The server, disk and S3 storage mails then wait: they go out at the first check after an admin
recipient is set, if the problem is still there.

Each folder is checked on its own. A folder counts from its last backup, or from the first
check that saw it enabled if that is later. So a new folder, or one enabled again, gets the
whole delay before it is late. A disabled folder never counts. The most late folder gives the
state of the machine. A machine that never backed up counts from the day its account was
created. A desktop without folders backs up nothing, so it gets the late mails too. A machine
whose folders are all disabled is never late.

| Mail | Subject (English) | Sent to | When |
| --- | --- | --- | --- |
| Owner late | `Backup late: <machine>` | owner email of the machine | a folder reaches the owner threshold (default 48 h) |
| Admin late | `Backup late: <machine>` | admin recipients | a folder reaches the admin threshold (default 96 h) |
| Back to normal | `Backup back to normal: <machine>` | the owner and the admins, each only if it got a late mail | no folder is late for the owner anymore: a new backup, or the late folder was disabled or removed |
| Backup with errors | `Backup with errors: <machine>` | owner and admin recipients | the newest backup of a folder could not read some files |
| Errors cleared | `No backup errors anymore: <machine>` | owner and admin recipients | no enabled folder has errors in its newest backup anymore: a clean backup, or the folder was disabled or removed |
| Verification failed | `Backup verification failed on <host>` | admin recipients | the weekly integrity check finds errors |
| S3 storage unreachable | `S3 storage unreachable on <host>` | admin recipients | in S3 mode, the hourly check cannot read the bucket |
| S3 storage back | `S3 storage back on <host>` | admin recipients | the bucket answers again |
| Server down | `Kopia server down on <host>` | admin recipients | the Kopia server does not answer |
| Server back | `Kopia server back on <host>` | admin recipients | the server answers again |
| Disk almost full | `Backup disk almost full on <host>` | admin recipients | the disk of the repository is 85 % full |
| Disk back | `Backup disk back to normal on <host>` | admin recipients | that disk is under 80 % again |
| Cache disk almost full | `Cache disk almost full on <host>` | admin recipients | in S3 mode, the disk of the local cache is 85 % full |
| Cache disk back | `Cache disk back to normal on <host>` | admin recipients | that disk is under 80 % again |
| Test | `Kopia test mail from <host>` | the address typed on the Alerts page | the admin clicks "Send test mail" |

A late mail lists the late folders with their last backup, the new ones first, then the
others. The admin mail also gives the owner address. It shows 10 folders at most, then the number of the others. One mail goes out when a
folder becomes late, never one per run. If another folder becomes late while the machine is
still late, the owner and the admins each get a new mail, no sooner than 24 hours after their
last one. A machine that comes back from the admin level to the owner level gets no mail. If a
folder reaches the admin level again later, the admins get a new mail. After a mail about the
whole machine, which never backed up, the folders still late at its first backup get no new
mail.

A backup dated more than 1 hour in the future comes from a wrong clock on the machine. It does
not count: the backup before it does, and the late mail says so next to the folder. This
lasts until that date comes, so delete that snapshot in the Kopia web UI. Fix the clock of the
machine first. The folder shows a **Clock ahead** tag on the machine page, with a warning that
says the same.

The first check after the update to version 1.6.0 or later records the folders that are late. A machine
that already got its late mails gets no new one, also for a folder that never backed up: it
counts from the last backup of the machine, or its creation date, as before. A machine with a
late folder that the older version missed, because another folder was on time, gets its late
mails at that check.

The owner and the admins are independent. If the smarthost refuses the owner address, the
admins still get their mail, and the other way round. A refused mail is tried again at each
hourly check, only for the owner or the admins it missed. An owner who is also an admin
recipient gets one back to normal mail. A machine without an owner address gets the owner
late mail once an address is set.

A mail refused for some recipients only still reaches the others. The refused addresses are
in the log of `kopia-check`, and the admins do not get that mail again. An owner who is also
an admin recipient is the exception: if the owner address was refused, the owner is tried
again at the next check. Many smarthosts accept a mail first and bounce it later. The module
cannot see that bounce: check the smarthost.

A backup that skips files still counts as a backup. A file open in another program, a folder
without read access, or a Mac without Full Disk Access gives such errors. The machine then shows
a red errors tag on the Machines page, in place of the green OK. A Late or Very late state
stays next to it. A click on the tag opens the folders
of the machine, or the errors directly when only one folder has some. "Show errors" in the menu
of a folder lists each file and the reason, with a search box. Only the newest backup of each folder counts, and a
disabled folder does not count. A file that fails at every backup keeps the machine in errors
until it is excluded or fixed. See [Exclude files and folders](#exclude-files-and-folders).

When the Kopia server does not answer, the check first waits for it, about 2 minutes, so a
normal restart gives no mail. If it still does not answer, the admins get one mail. The check then
looks at nothing else: the machines, the folders and the S3 bucket keep their state until the
server answers again. A server that runs but does not answer counts as down too. The server
and S3 storage mails are tried again at each check until one leaves. If all admin recipients
are removed after such a mail, the module forgets it was sent, and no back mail goes out.

The disk check reads the `kopia-repository` volume, or the `kopia-cache` volume in S3 mode.
On an additional disk it reads that disk. It runs even while the server is down. It uses the
percentage the Status page shows, rounded to one decimal. The back mail waits until the disk
is under 80 %, so a disk that moves around 85 % does not send a mail each hour. A disk the
check cannot read sends nothing and keeps its state. The disk mails are tried again at each
check until one leaves, as the server mails are. No reminder goes out while the disk stays
full: the check logs it each hour instead.

Mails go through the cluster smarthost, in the language chosen on the Alerts page. Without a
smarthost no mail leaves, and the states stay visible on the Machines and Status pages.

### Stop a server on purpose

A server stopped by hand with `systemctl --user stop` still gets its down mail, since backups
fail, and the next module update starts it again. To stop it for a long time without mails,
disable it:

```sh
runagent -m kopia1 systemctl --user disable --now kopia.service
```

The hourly check then sends nothing for this instance, late mails included. A module update
leaves it stopped. Saving the settings of the instance enables and starts it again.

## Backup, restore, clone and move

The module backup holds the configuration, the secrets and the `kopia-repository` volume, so
the history of every machine. Pick an off-site destination in the cluster backup, such as S3,
and run it at least once a day: a restore loses every snapshot taken since the last backup.
The Kopia packs never change once written, so each backup only sends the new ones. The
destination needs the size of the repository, plus the data Kopia expired while the cluster
backup still keeps it. Kopia maintenance deletes old packs, but restic keeps them until the
retention of the cluster backup forgets the last snapshot that holds them. A short retention
keeps the destination close to the repository size. A dedicated cluster backup with only
this instance lets you give it its own retention and destination.

The machines keep backing up while the cluster backup runs. Kopia maintenance is paused
during that time and resumes after the backup, or after 24 hours when a backup fails.

**Back up the repository with the cluster backup** in Settings is on by default. Turn it off
to keep the snapshots out of the cluster backup, like the pool of BackupPC. The cluster backup
then holds the settings, the secrets, the machine accounts and the policies of the machines
and their folders, a few kilobytes. It no longer pauses Kopia maintenance. The repository
then has no copy off the node: if its disk dies, the history of every machine is lost.

The backup does not protect against an attacker who is root on the node: restic needs to
delete in the destination to prune, so the same access can wipe it.

In S3 mode the cluster backup never holds the repository, whatever the setting: the bucket is
the repository. It holds the settings, the secrets with the S3 keys, the machine accounts and
the policies, a few kilobytes. Kopia maintenance is not paused. Send the cluster backup to
another provider than the bucket, so one outage or one stolen account does not take both.

### Restore

Restore on the same or another node gives the same certificate, the same passwords and the
same repository. The machine accounts come back from their stored hashes. Point the host name
to the new node, and the machines reconnect with their old config and keep their history.

After the restore, the module walks every snapshot. A snapshot that ended while the backup
copied the repository can miss data in the restored copy. The check reports it on the Status
page and mails the admins.

A machine that was lost too gets enrolled again with the same `user@host`: reset its password
in Machines, run the new script, and restore its files from KopiaUI.

A backup taken with **Back up the repository with the cluster backup** off restores an empty
repository. The module creates a new one with the same password, the machine accounts with
the same hashes, and the folders of each machine from the policies saved in the backup. The
machines reconnect without a new script, see their folders at the next refresh, and back up
everything again. Their old history is lost.

A backup taken before the repository was in the module backup also restores an empty
repository, but without the folders: add them again in Machines.

A desktop does not start this full backup right away. KopiaUI waits for the next snapshot
interval of the policy, 4 hours by default. To back up at once, the user clicks the refresh
button of the **Snapshots** tab, then **Snapshot Now** next to each folder. Expect a heavy load
on the network and the server while every machine sends all its data again.

In S3 mode the restored instance always stays stopped, on any node, because the original one
may still use the bucket. Remove the original instance if it still runs, then save the
settings of the restored one: it connects to the bucket and the machines come back with
their history.

The restore keeps the client port. On a node where another instance holds it, the restored
instance stays stopped. Remove the other instance, save the settings of the restored one to
start it, then run the snapshot check by hand:

```sh
runagent -m kopia1 systemctl --user start kopia-verify-snapshots.service
```

### Clone and move

Clone and move copy the `kopia-repository` volume too, so the history is kept, whatever the
backup setting. A clone is a full copy: same host, same client port, same certificate, same
machine accounts. On another node it starts at once. On the same node the source still holds
the port and the route, so the clone stays stopped. Remove the old instance, then save the settings of the clone to
start it. This is the way to move the repository to a bigger additional disk. The machines
keep working without any change.

A move to another node keeps everything in local mode. The machines reach the server by its
host name, so point the DNS record, or the port forward of the router, to the new node.

In S3 mode the clone uses the same bucket as the source. Two servers must never write to the
same repository, so the clone stays stopped on any node. Remove the source, then save the
settings of the clone to start it. A move works the same way: the core removes the source at
the end, and the new instance stays stopped. Point the DNS to the new node, then save the
settings of the new instance to start it.

A restore, a clone and a move turn Let's Encrypt off, because the DNS may still point to the
old node. Turn it on again in Settings when the host name points to the new one.

## Uninstall

```sh
remove-module --no-preserve kopia1
```

This deletes the repository volume and every backup in it.

## Troubleshooting

**A machine stays Never seen.** A desktop has no folder yet: add one on the page of the
machine. Or
KopiaUI is not running on it: it must stay in the tray, with **Launch At Startup** checked (the script checks it). Or the machine
cannot reach the client port: check the firewall of its network, and the port forward when
NS8 is behind NAT. A machine that sleeps or stays off takes no snapshot either.

**KopiaUI says access denied on New Snapshot.** This is expected. The machine cannot create
policies. Add the folder from the Machines page.

**A machine is Unknown.** The Kopia server did not answer `list-clients`. Check the Status
page for a failed service.

**Snapshots end with permission errors.** A folder the user cannot read, often a container
volume or a bind mounted data folder on Linux, or a protected folder on macOS. Exclude it on
the Policies page, or on macOS give KopiaUI Full Disk Access (see the
[user guide](user-guide.md#macos)).

**The integrity check did not finish.** It ran out of time. Lower the share of data on the
Policies page.

**The disk is full.** The admins got `Backup disk almost full on <host>` at 85 %. Free some
space outside the `kopia-repository` volume, or move the repository to a bigger additional
disk (see [Clone and move](#clone-and-move)). Never delete the other files of that volume by
hand: they are the backups. A full disk can damage a filesystem repository.

A lower retention on the Policies page also helps, but the space comes back only after a few
days. Kopia frees it in its daily full maintenance, with safety delays of one day between the
steps.

Only if the disk is already full, delete `RESERVED-SPACE-delete-if-disk-full` at the top of
the `kopia-repository` volume. This 1 GB file gives room for a short time: free more space at
once, the machines fill it again. It exists only if the volume had more than 3 GB free when
it was created.

In S3 mode the mail is `Cache disk almost full on <host>`. It is about the disk of the node
that holds the cache. Free some space on that disk, or lower the cache size in Settings.

**The server is down.** The admins got `Kopia server down on <host>`. Check the Status page,
then the log of the hourly check and of the server:

```sh
runagent -m kopia1 systemctl --user status kopia.service kopia-server.service
journalctl _UID=$(id -u kopia1) SYSLOG_IDENTIFIER=kopia-check
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server
```

The check logs `the Kopia server does not answer, kopia-server.service is <state>` each hour
while it lasts. `active` means the server runs but does not answer.

**The instance is stopped after a restore or a clone.** Another instance on the node holds the
client port, or the repository is in an S3 bucket that the source may still use. A module update
leaves it stopped. See [Restore](#restore).

**Logs.** Open the System logs page of cluster-admin and filter on the instance. The state of
the services:

```sh
runagent -m kopia1 systemctl --user status kopia-server kopia-check.timer kopia-verify.timer
```

Every line of the instance carries the uid of its user: the agent, the timers and the Kopia
server. The second command keeps only the server:

```sh
journalctl _UID=$(id -u kopia1) -f
journalctl _UID=$(id -u kopia1) CONTAINER_NAME=kopia-server -f
```

It shows the start of the server, each session a machine opens (`starting session for user
"anna@laptop" from <address>`) and errors of the server itself. It does not show what happens
on a machine: a read error, a failed snapshot or a refused password stay on the machine, in
KopiaUI or `kopia` output. A refused login leaves no line on the server at all. The read
errors of the last snapshot of each folder are on the page of the machine.

When an action of the module fails, the error of Kopia is in the first command, on the lines
of `agent@kopia1`, not on the lines of the server.
