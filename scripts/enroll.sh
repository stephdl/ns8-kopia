#!/bin/sh

#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

# Enroll a Linux or macOS machine with the ns8-kopia module. The module shows the command to run,
# with the tag of its own release in the URL:
#
#   curl -fsSL https://raw.githubusercontent.com/stephdl/ns8-kopia/<tag>/scripts/enroll.sh \
#       | KOPIA_PASSWORD='<password>' sh -s -- --url <url> --fingerprint <sha256> \
#         --username <user> --hostname <machine> [--server --interval <hours>]
#
# Run it as the user who owns the files, not as root. Only the install of Kopia uses sudo.
# The password comes from the environment, so it does not show in the process list.
# Desktop mode installs KopiaUI on Debian, Ubuntu and Fedora, and on macOS with Homebrew when it is
# there. Then it connects KopiaUI and starts it with the session. Server mode (--server) installs the kopia command and backs up the home directory with
# a systemd user timer.

# Everything is in main, called on the last line: a download cut short runs nothing
main() {
    set -eu
    url="" fingerprint="" username="" hostname="" server=0 interval=0
    while [ $# -gt 0 ]; do
        case "$1" in
            --url) url="${2:?--url needs a value}"; shift 2 ;;
            --fingerprint) fingerprint="${2:?--fingerprint needs a value}"; shift 2 ;;
            --username) username="${2:?--username needs a value}"; shift 2 ;;
            --hostname) hostname="${2:?--hostname needs a value}"; shift 2 ;;
            --server) server=1; shift ;;
            --interval) interval="${2:?--interval needs a value}"; shift 2 ;;
            *) die "unknown option: $1" ;;
        esac
    done
    [ -n "$url" ] && [ -n "$fingerprint" ] && [ -n "$username" ] && [ -n "$hostname" ] \
        || die "--url, --fingerprint, --username and --hostname are required"
    [ -n "${KOPIA_PASSWORD:-}" ] || die "set KOPIA_PASSWORD"
    case "$interval" in *[!0-9]*) die "--interval must be a number of hours" ;; esac

    if [ "$server" -eq 1 ]; then
        # The server mode schedules its snapshots with a systemd timer
        [ "$(uname)" != Darwin ] || die "--server needs systemd: on macOS, enroll the desktop with KopiaUI"
        find_kopia || install_kopia kopia
        find_kopia || die "kopia is not installed, see https://kopia.io/docs/installation/"
        connect
        schedule
    else
        # A kopia command in the PATH is not enough: only KopiaUI takes the snapshots of a desktop
        ui_path >/dev/null || install_kopia kopia-ui
        find_kopia || die "KopiaUI is not installed: install it, or Homebrew on macOS, see https://kopia.io/docs/installation/"
        stop_ui
        # A failed connect must not leave the machine without the KopiaUI it had
        trap '[ $? -eq 0 ] || restart_ui' EXIT
        connect
        trap - EXIT
        echo "Enrolled. Ask your administrator to add the folders to back up."
        start_ui
    fi
}

say() { printf '%s\n' "$*" >&2; }
die() { say "enroll: $*"; exit 1; }

find_kopia() {
    # KopiaUI ships its own kopia outside the PATH
    for kopia in "$(command -v kopia || true)" /opt/KopiaUI/resources/server/kopia \
            /Applications/KopiaUI.app/Contents/Resources/server/kopia; do
        [ -x "$kopia" ] && return 0
    done
    return 1
}

# The script is the stdin of sh: no command may read it, or it eats the lines that follow
install_kopia() {
    package="$1"
    sudo=sudo
    [ "$(id -u)" -ne 0 ] || sudo=
    if [ -n "$sudo" ] && { command -v apt-get || command -v dnf; } >/dev/null; then
        # Ask for the rights first, or the user only sees the bare error of sudo
        sudo true </dev/null || die "you cannot install $package: sudo is missing or refused." \
            "Ask the administrator of this machine to install the $package package," \
            "see https://kopia.io/docs/installation/, then run this command again as yourself, without sudo."
    fi
    if command -v apt-get >/dev/null; then
        $sudo apt-get update </dev/null
        $sudo apt-get install -y ca-certificates curl </dev/null
        $sudo install -d -m 0755 /etc/apt/keyrings
        curl -fsSL https://kopia.io/signing-key | $sudo tee /etc/apt/keyrings/kopia.asc >/dev/null
        echo "deb [signed-by=/etc/apt/keyrings/kopia.asc] https://packages.kopia.io/apt/ stable main" \
            | $sudo tee /etc/apt/sources.list.d/kopia.list >/dev/null
        $sudo apt-get update </dev/null
        $sudo apt-get install -y "$package" </dev/null
    elif command -v dnf >/dev/null; then
        $sudo rpm --import https://kopia.io/signing-key </dev/null
        # shellcheck disable=SC2016 # $basearch is for dnf
        printf '%s\n' '[kopia]' 'name=Kopia' 'baseurl=https://packages.kopia.io/rpm/stable/$basearch/' \
            'enabled=1' 'gpgcheck=1' 'gpgkey=https://kopia.io/signing-key' \
            | $sudo tee /etc/yum.repos.d/kopia.repo >/dev/null
        $sudo dnf install -y "$package" </dev/null
    elif [ "$(uname)" = Darwin ]; then
        # Homebrew refuses to run as root, and it is not in the PATH of every shell
        brew="$(command -v brew || true)"
        for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
            [ -n "$brew" ] || { [ -x "$b" ] && brew="$b"; }
        done
        [ -n "$brew" ] || return 0
        if [ "$package" = kopia-ui ]; then
            "$brew" install --cask kopiaui </dev/null
        else
            "$brew" install kopia </dev/null
        fi
    fi
}

ui_path() {
    for app in /opt/KopiaUI/kopia-ui /Applications/KopiaUI.app; do
        [ -e "$app" ] && { echo "$app"; return 0; }
    done
    return 1
}

# KopiaUI reads the repository settings only when it starts. Its kopia server does not stop with it.
stop_ui() {
    stopped=0
    ui_path >/dev/null && command -v pkill >/dev/null || return 0
    pgrep -x kopia-ui >/dev/null || pgrep -x KopiaUI >/dev/null || return 0
    # Without a display this script cannot start KopiaUI again, so it leaves it to the user
    if [ "$(uname)" != Darwin ] && [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        say "KopiaUI is running: quit it from its icon and start it again after this script."
        return 0
    fi
    stopped=1
    pkill -x kopia-ui || pkill -x KopiaUI || true
    pkill -f 'esources/server/kopia server' || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        pgrep -x kopia-ui >/dev/null || pgrep -x KopiaUI >/dev/null || return 0
        sleep 1
    done
    # A KopiaUI still quitting would show a second icon next to the one started after
    pkill -KILL -x kopia-ui || pkill -KILL -x KopiaUI || true
    pkill -KILL -f 'esources/server/kopia server' || true
    sleep 1
}

connect() {
    "$kopia" repository connect server \
        --url="$url" \
        --server-cert-fingerprint="$fingerprint" \
        --override-username="$username" \
        --override-hostname="$hostname" </dev/null
    # KopiaUI and the timer start from here: they must not inherit the password
    unset KOPIA_PASSWORD
}

restart_ui() {
    [ "${stopped:-0}" -eq 1 ] || return 0
    ui="$(ui_path)" || return 0
    if [ "$ui" = /opt/KopiaUI/kopia-ui ]; then
        setsid "$ui" >/dev/null 2>&1 </dev/null &
    else
        open -a KopiaUI
    fi
    say "KopiaUI started again with its old settings."
}

# The autostart entries are the ones of Launch At Startup in the KopiaUI menu, so the menu shows it checked
start_ui() {
    ui="$(ui_path)" || {
        say "KopiaUI is not installed: it takes the scheduled snapshots. Install it, or enroll with --server."
        return 0
    }
    if [ "$ui" = /opt/KopiaUI/kopia-ui ]; then
        mkdir -p "$HOME/.config/autostart"
        printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Version=1.0' 'Name=kopia-ui' 'Comment=KopiaUI' \
            "Exec=$ui" 'StartupNotify=false' 'Terminal=false' > "$HOME/.config/autostart/kopia-ui.desktop"
        if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
            setsid "$ui" >/dev/null 2>&1 </dev/null &
        else
            echo "Start KopiaUI from the menu of your desktop."
        fi
    else
        mkdir -p "$HOME/Library/LaunchAgents"
        printf '%s\n' '<?xml version="1.0" encoding="UTF-8"?>' \
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">' \
            '<plist version="1.0"><dict>' '<key>Label</key><string>KopiaUI</string>' \
            '<key>ProgramArguments</key><array><string>/Applications/KopiaUI.app/Contents/MacOS/KopiaUI</string></array>' \
            '<key>RunAtLoad</key><true/>' '</dict></plist>' > "$HOME/Library/LaunchAgents/KopiaUI.plist"
        open -a KopiaUI
    fi
    echo "KopiaUI starts with your session and takes the snapshots: keep it running."
}

schedule() {
    if [ "$interval" -eq 0 ]; then
        echo "Manual snapshots only: no timer installed. Run: kopia snapshot create ~"
        return 0
    fi
    if ! command -v systemctl >/dev/null || ! systemctl --user show-environment >/dev/null 2>&1; then
        die "no systemd user session: log in as this user over SSH and run the command again"
    fi
    # Without this, a failure below would only show the raw error of the command
    trap '[ $? -eq 0 ] || say "Enrolled, but the snapshot timer is not installed: see the error above."' EXIT
    mkdir -p "$HOME/.config/systemd/user"
    cat > "$HOME/.config/systemd/user/kopia-snapshot.service" <<UNIT
[Unit]
Description=Kopia snapshot of the home directory

[Service]
Type=oneshot
# The home directory is named on purpose: --all finds nothing in a new repository after a server restore
ExecStart=$kopia snapshot create "$HOME"
UNIT
    cat > "$HOME/.config/systemd/user/kopia-snapshot.timer" <<UNIT
[Unit]
Description=Kopia snapshot every $interval hours

[Timer]
OnCalendar=0/$interval:00
RandomizedDelaySec=15min
Persistent=true

[Install]
WantedBy=timers.target
UNIT
    systemctl --user daemon-reload
    systemctl --user enable --now kopia-snapshot.timer
    trap - EXIT
    # Without lingering, the timer stops when the user logs out
    if ! loginctl show-user "$(id -un)" -p Linger 2>/dev/null | grep -q yes && ! loginctl enable-linger 2>/dev/null; then
        die "run as root: loginctl enable-linger $(id -un). Otherwise snapshots stop at logout."
    fi
    echo "Snapshots of $HOME scheduled every $interval hours by kopia-snapshot.timer"
}

main "$@"
