# User guide

**English** · [Français](fr/user-guide.md) · [Español](es/user-guide.md) · [Italiano](it/user-guide.md) · [Deutsch](de/user-guide.md)

This guide is for the person who uses a machine backed up to the Kopia server. Your
administrator gives you an enrollment command and this page.

Your machine backs up to the server by itself, at a fixed interval, while Kopia runs. You
only see your own backups. Nobody else using the server can see them, except the
administrator.

## Run the enrollment command

Run the command once, logged in as yourself, in your own session. Do not run it as
administrator, root or SYSTEM: the backup would be set up for another account and you would
see nothing.

- **Windows**: open PowerShell (not as administrator), paste the command and press Enter. It
  installs KopiaUI when it is missing.
- **Linux and macOS**: open a terminal, paste the command and press Enter. If your shell is
  fish, type `sh` first, then paste. On Debian, Ubuntu and Fedora it installs KopiaUI
  when it is missing: sudo asks for your password. On macOS it installs KopiaUI with
  Homebrew when Homebrew is there. Otherwise install KopiaUI first, from
  <https://kopia.io/docs/installation/#macos-gui-installer>.
  On Linux, if you cannot use sudo, the command stops and says so. Ask the administrator of
  your computer to install the `kopia-ui` package, then run the command again as yourself.

The command holds a password. Never send it to anyone. Anyone who has it can read your
backups. The password stays in the history of your terminal. If someone
else may have read it, ask your administrator to reset it.

## Keep KopiaUI running

On a desktop, KopiaUI takes the backups. No KopiaUI, no backup.

KopiaUI lives in the tray, the small icons next to the clock. After the enrollment it starts
hidden: click its icon to open it. The script turns on **Launch At Startup** in the icon menu,
so KopiaUI starts again after each login. Leave it on. On Windows the icon may hide behind the
`^` arrow next to the clock.

Your administrator chooses the folders to back up. KopiaUI shows them at its next refresh,
within 4 hours. To see them at once, open KopiaUI: in the icon menu, click the first line,
**API Server**. On the **Snapshots** tab, click the refresh button, at the top right. If you
click **New Snapshot** yourself, you get access denied. This is expected: ask your
administrator to add the folder.

KopiaUI backs up each folder on its own schedule, shown under **Next Snapshot**. To back up a
folder right away, click **Snapshot Now** on its line.

A machine that sleeps or stays off takes no backup. A laptop backs up from anywhere it can
reach the server, at home too. Your administrator gets a mail when a folder of your machine has
not backed up for a few days, and you may get one first.

The mail lists the late folders, with the date of their last backup. Switch the machine on,
connect it to the network and leave KopiaUI running. If a listed folder no longer exists on
your machine, tell your administrator: it stays late until they remove it.
If the backup server itself stops, or its disk is almost full, your administrator gets a
mail about it: you have nothing to do.

If the mail says that a backup is dated in the future, the clock of your machine is wrong. Set
the right date and time, then tell your administrator.

### Linux with GNOME

GNOME has no tray, so KopiaUI runs with no way to open it. Ubuntu ships the AppIndicator
extension that brings the tray back. On Fedora, Debian and other GNOME systems, install and
enable it:

```sh
sudo dnf install gnome-shell-extension-appindicator   # Fedora, Rocky
sudo apt install gnome-shell-extension-appindicator   # Debian
# log out and back in, GNOME Shell only sees new extensions in a new session
gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com
```

### macOS

macOS blocks apps from reading protected folders in the home directory (Mail, Messages,
Safari, parts of `~/Library`, and Desktop or Documents when iCloud syncs them) until they get
**Full Disk Access**. Without it, backups skip these folders or end with errors. Every backup
tool except Time Machine needs this permission.

1. Open System Settings, Privacy & Security, Full Disk Access, and enable **KopiaUI**.
2. Restart KopiaUI.

The enrollment command already makes KopiaUI start at each login.

### Linux server

Log in as yourself over SSH or on the console before you paste the script, not with `su` or
`sudo -u`: the timer needs a systemd user session. The Linux server script backs up your
whole home directory with a systemd user timer, `kopia-snapshot.timer`. It enables lingering, so the timer keeps running after you log out.
If the script cannot enable it, ask root to run `loginctl enable-linger <user>`. Check the
timer with:

```sh
systemctl --user list-timers kopia-snapshot.timer
```

The timer backs up your home directory only. If your administrator adds another folder, it is
not backed up and becomes late. Ask your administrator how to back it up.

## Leave out files

Your administrator can leave out a folder for you, such as `C:\Users\anna\Videos`: just ask.
You can also do it yourself. Put a `.kopiaignore` file in a backed up folder, or in any
folder below it. It holds one rule per line, in the gitignore syntax:

```
*.iso
Downloads/
/Videos/
```

`*.iso` skips every `.iso` file, `Downloads/` skips every folder named `Downloads`, and
`/Videos/` skips only the `Videos` folder at the top. The file applies to its folder and
everything inside. When your administrator backs up `C:\Users\anna\Documents`, the file goes
in that `Documents` folder, not in `C:\Users\anna`.

It only applies to the next backups. Files already saved stay in the older backups for a
while.

## Restore files

In KopiaUI, open **Snapshots**, pick a folder, then a date. **Restore** copies files back.
**Mount** opens the backup as a folder, so you can copy files from it with your file manager.

Always restore into a new folder, never into one that exists. Kopia makes the top folder of a
restore read-only and dates it from 1970 (kopia/kopia#4324). The files inside keep their
permissions and dates. Restored into `~/Images`, your `~/Images` would become read-only too.

To get a normal folder, pick one of these:

- **Mount** the backup and copy what you need with your file manager. Copied folders are
  normal ones.
- Restore to a ZIP file: type a destination that ends in `.zip`, such as
  `~/restore-photos.zip`, then extract it with your file manager.
- Uncheck **Restore Permissions** in the restore options. The folder can be changed, and the
  files become readable by you only.
- Restore as usual, then make the folder writable again: `chmod u+w ~/restore-photos`.

From the command line:

```sh
kopia snapshot list
kopia snapshot restore <snapshot id> /path/to/restore
```

## New computer

When your computer is replaced or reinstalled, ask your administrator for a new command.

The new script restarts KopiaUI if it is running, so it picks up the new password. On
Windows, Debian, Ubuntu and Fedora it also installs KopiaUI when it is missing. Run it, and
your old backups show up again in KopiaUI.
