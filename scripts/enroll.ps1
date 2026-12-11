#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

# Enroll a Windows machine with the ns8-kopia module. The module shows the command to run, with
# the tag of its own release in the URL:
#
#   $env:KOPIA_PASSWORD='<password>'; & ([scriptblock]::Create((irm https://raw.githubusercontent.com/stephdl/ns8-kopia/<tag>/scripts/enroll.ps1))) -Url <url> -Fingerprint <sha256> -Username <user> -Hostname <machine>
#
# Run it in the session of the user who owns the files, not as administrator. It installs KopiaUI
# with winget, connects it, and starts it with the session. The password comes from the
# environment, so it does not show in the process list.

param(
    [Parameter(Mandatory)][string]$Url,
    [Parameter(Mandatory)][string]$Fingerprint,
    [Parameter(Mandatory)][string]$Username,
    [Parameter(Mandatory)][string]$Hostname
)

$ErrorActionPreference = "Stop"
$stopped = $false
try {
    if (-not $env:KOPIA_PASSWORD) { throw "set KOPIA_PASSWORD" }
    $ui = "$env:LOCALAPPDATA\Programs\KopiaUI\KopiaUI.exe"
    $kopia = "$env:LOCALAPPDATA\Programs\KopiaUI\resources\server\kopia.exe"
    if (-not (Test-Path $kopia)) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw "winget is missing: install KopiaUI, see https://kopia.io/docs/installation/"
        }
        winget install -e --id Kopia.KopiaUI --silent --accept-package-agreements --accept-source-agreements
        if (-not (Test-Path $kopia)) { throw "the install of KopiaUI with winget failed (exit code $LASTEXITCODE)" }
    }
    # KopiaUI reads the repository settings only when it starts. Its kopia server does not stop with it.
    $running = @(Get-Process KopiaUI -ErrorAction SilentlyContinue) +
        @(Get-Process kopia -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $kopia })
    $stopped = $running.Count -gt 0
    # A process may exit by itself in the meantime
    $running | Stop-Process -Force -ErrorAction SilentlyContinue
    $running | Wait-Process -Timeout 10 -ErrorAction SilentlyContinue
    & $kopia repository connect server `
        --url "$Url" `
        --server-cert-fingerprint "$Fingerprint" `
        --override-username "$Username" `
        --override-hostname "$Hostname"
    if ($LASTEXITCODE -ne 0) { throw "kopia repository connect failed" }
} catch {
    # A failed connect must not leave the machine without the KopiaUI it had
    if ($stopped) { Start-Process $ui }
    throw
} finally {
    # KopiaUI starts from this session: it must not inherit the password
    Remove-Item Env:KOPIA_PASSWORD -ErrorAction SilentlyContinue
}
# Same value as Launch At Startup in the KopiaUI tray menu, so the menu shows it checked
Set-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name KopiaUI -Value "`"$ui`""
# KopiaUI runs the scheduled snapshots from the tray
Start-Process $ui
Write-Host "Enrolled. Ask your administrator to add the folders to back up."
Write-Host "KopiaUI starts with your session and takes the snapshots: keep it in the tray."
