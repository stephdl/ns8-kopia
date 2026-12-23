import hashlib
import os
import subprocess

import pytest

from conftest import ROOT

BIN = os.path.join(ROOT, "imageroot", "bin")
HOOK = os.path.join(ROOT, "imageroot", "update-module.d", "20restart")
RESTART = os.path.join(BIN, "kopia-restart-server")
# Each fake command appends its name and arguments to calls.log
FAKE = '#!/bin/sh\necho "$(basename "$0") $*" >> "$CALLS"\n'
SYSTEMCTL = FAKE + """case "$*" in
    *is-enabled*) exit "$ENABLED_EXIT" ;;
    *is-active*) exit "$ACTIVE_EXIT" ;;
    *daemon-reload*) exit "$RELOAD_EXIT" ;;
    *" cat "*) cat "$UNITS"; exit "$CAT_EXIT" ;;
    *" restart "*) exit "$RESTART_EXIT" ;;
esac
"""
# The real restart script runs, the other agent commands are only logged
RUNAGENT = FAKE + '[ "$1" = kopia-restart-server ] && exec bash "$BIN/$1"\nexit 0\n'

ENVIRONMENT = ("CACHE_SIZE_GB=5\nCLIENT_PORT=51515\nKOPIA_IMAGE=ghcr.io/stephdl/kopia-server:1\n"
               "TRAEFIK_HOST=kopia.example.org\n")
SECRETS = "KOPIA_PASSWORD=secret\n"
CERT = "-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n"
# What systemctl cat prints: a path line before each file, drop-ins included
UNITS = """# /home/kopia1/.config/systemd/user/kopia.service
[Unit]
Description=Podman kopia.service

[Service]
ExecStart=/usr/bin/podman pod start kopia
TimeoutStopSec=70

# /home/kopia1/.config/systemd/user/kopia-server.service
[Unit]
Requires=kopia.service
[Service]
ExecStart=/usr/bin/podman run --name kopia-server
"""


@pytest.fixture
def module(tmp_path):
    """A module directory with fake systemctl and runagent: run(script) gives the exit code and the calls."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, text in (("systemctl", SYSTEMCTL), ("runagent", RUNAGENT)):
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    state = tmp_path / "state"
    (state / "secrets").mkdir(parents=True)
    (state / "certs").mkdir()
    (state / "environment").write_text(ENVIRONMENT)
    (state / "secrets" / "kopia.env").write_text(SECRETS)
    (state / "certs" / "client.pem").write_text(CERT)
    units = tmp_path / "units"
    units.write_text(UNITS)
    calls = tmp_path / "calls.log"

    class Module:
        dir = state

        def __init__(self):
            self.units = UNITS
            self.enabled = self.active = True
            self.reload_fails = self.cat_fails = self.restart_fails = False
            self.stderr = ""

        def run(self, script):
            if calls.exists():
                calls.unlink()
            units.write_text(self.units)
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", CALLS=str(calls), BIN=BIN,
                       UNITS=str(units), ENABLED_EXIT=str(int(not self.enabled)),
                       ACTIVE_EXIT=str(int(not self.active)), CAT_EXIT=str(int(self.cat_fails)),
                       RELOAD_EXIT=str(int(self.reload_fails)),
                       RESTART_EXIT=str(int(self.restart_fails)))
            proc = subprocess.run(["bash", script], cwd=state, env=env, capture_output=True, text=True)
            self.stderr = proc.stderr
            return proc.returncode, calls.read_text().splitlines() if calls.exists() else []

        def saved(self):
            path = state / ".server-config"
            return path.read_text() if path.exists() else None

    return Module()


# Without the reload, systemd restarts with a unit edited by hand before it, not the one hashed
RELOAD = "systemctl --user daemon-reload"
CAT = "systemctl --user cat kopia.service kopia-server.service"
ACTIVE = "systemctl --user -q is-active kopia-server.service"
# Two requests: one for both units fails the pod while it starts (#87)
RESTARTS = ["systemctl --user restart kopia.service", "systemctl --user start kopia-server.service"]


def restarted(calls):
    return [c for c in calls if c.startswith(("systemctl --user restart", "systemctl --user start kopia-server"))]


@pytest.fixture
def started(module):
    """A module whose server already runs with the current settings."""
    code, calls = module.run(RESTART)
    assert (code, restarted(calls)) == (0, RESTARTS)
    return module


def test_same_units_keep_the_server(started):
    assert started.run(RESTART) == (0, [RELOAD, CAT, ACTIVE])


@pytest.mark.parametrize("change", [
    ("Description=Podman kopia.service\n", "Description=Podman kopia.service\n# a new comment\n"),
    ("TimeoutStopSec=70\n", "TimeoutStopSec=70\n  ; an indented comment\n"),
    ("[Service]\nExecStart=/usr/bin/podman run", "[Service]\n\n\nExecStart=/usr/bin/podman run"),
    ("/home/kopia1/.config", "/etc/systemd/user"),
])
def test_ignored_lines_keep_the_server(started, change):
    before = started.saved()
    started.units = UNITS.replace(*change)
    assert started.units != UNITS
    assert started.run(RESTART) == (0, [RELOAD, CAT, ACTIVE])
    assert started.saved() == before


@pytest.mark.parametrize("change", [
    ("TimeoutStopSec=70\n", "TimeoutStopSec=71\n"),
    ("Description=Podman kopia.service", "Description=Podman kopia"),
    ("TimeoutStopSec=70\n", "TimeoutStopSec=70\n# /home/kopia1/.config/systemd/user/kopia-server.service.d/x.conf\n"
                             "[Service]\nTimeoutStopSec=71\n"),
])
def test_changed_directive_restarts(started, change):
    started.units = UNITS.replace(*change)
    assert restarted(started.run(RESTART)[1]) == RESTARTS
    assert started.run(RESTART) == (0, [RELOAD, CAT, ACTIVE])


@pytest.mark.parametrize("name,text", [
    ("environment", ENVIRONMENT.replace("CACHE_SIZE_GB=5", "CACHE_SIZE_GB=6")),
    ("environment", ENVIRONMENT.replace(":1\n", ":2\n")),
    ("secrets/kopia.env", "KOPIA_PASSWORD=other\n"),
    ("certs/client.pem", CERT.replace("AAAA", "BBBB")),
])
def test_changed_setting_restarts(started, name, text):
    (started.dir / name).write_text(text)
    assert restarted(started.run(RESTART)[1]) == RESTARTS


def test_other_environment_keeps_the_server(started):
    (started.dir / "environment").write_text(ENVIRONMENT + "ADMIN_RECIPIENTS=[]\n")
    assert started.run(RESTART) == (0, [RELOAD, CAT, ACTIVE])


def test_stopped_server_starts(started):
    started.active = False
    assert started.run(RESTART) == (0, [RELOAD, CAT, ACTIVE] + RESTARTS)


def test_old_hash_restarts_once(module):
    # The fingerprint of 1.5.3: environment, secrets and certificate, without the units
    old = (ENVIRONMENT + SECRETS + CERT).encode()
    (module.dir / ".server-config").write_text(hashlib.sha256(old).hexdigest() + "\n")
    assert module.run(RESTART) == (0, [RELOAD, CAT] + RESTARTS)
    assert module.run(RESTART) == (0, [RELOAD, CAT, ACTIVE])


def test_unreadable_units_restart_nothing(started):
    before = started.saved()
    started.units = ""
    started.cat_fails = True
    started.active = False
    assert started.run(RESTART) == (1, [RELOAD, CAT])
    assert "no restart" in started.stderr
    assert started.saved() == before


def test_failed_reload_restarts_nothing(started):
    before = started.saved()
    started.reload_fails = True
    started.active = False
    assert started.run(RESTART) == (1, [RELOAD])
    assert "no restart" in started.stderr
    assert started.saved() == before


@pytest.mark.parametrize("name", ["secrets/kopia.env", "certs/client.pem", "environment"])
def test_unreadable_file_restarts_nothing(started, name):
    before = started.saved()
    (started.dir / name).unlink()
    started.active = False
    code, calls = started.run(RESTART)
    assert code == 1
    assert restarted(calls) == []
    assert started.saved() == before


def test_failed_restart_keeps_the_old_hash(started):
    before = started.saved()
    started.units = UNITS.replace("TimeoutStopSec=70", "TimeoutStopSec=71")
    started.restart_fails = True
    assert started.run(RESTART) == (1, [RELOAD, CAT, RESTARTS[0]])
    assert started.saved() == before
    started.restart_fails = False
    assert restarted(started.run(RESTART)[1]) == RESTARTS


ENABLED = "systemctl --user -q is-enabled kopia.service"
TIMERS = ["systemctl --user enable kopia-check.timer kopia-verify.timer",
          "systemctl --user start kopia-check.timer kopia-verify.timer"]


def update(module):
    code, calls = module.run(HOOK)
    assert code == 0, module.stderr
    return calls


@pytest.mark.parametrize("environment", [ENVIRONMENT, ""])
def test_update_not_enabled_starts_nothing(module, environment):
    # A disabled instance, a waiting clone or restore, or one never configured
    (module.dir / "environment").write_text(environment)
    module.enabled = module.active = False
    assert update(module) == [ENABLED]


def test_update_keeps_a_running_server(started):
    assert update(started) == [ENABLED, TIMERS[0], "runagent kopia-restart-server", RELOAD, CAT, ACTIVE, TIMERS[1],
                               "runagent kopia-apply-config"]


def test_update_starts_a_stopped_server(started):
    started.active = False
    assert restarted(update(started)) == RESTARTS


def test_update_s3_waits_for_its_connection(started):
    (started.dir / "environment").write_text(ENVIRONMENT + "REPOSITORY_BACKEND=s3\n")
    started.active = False
    assert update(started) == [ENABLED]
    (started.dir / ".s3-connected").write_text("")
    calls = update(started)
    assert restarted(calls) == RESTARTS
    assert calls[-1] == "runagent kopia-apply-config"


def test_update_fails_on_unreadable_units(started):
    started.cat_fails = True
    code, calls = started.run(HOOK)
    assert code == 1
    assert "runagent kopia-apply-config" not in calls
