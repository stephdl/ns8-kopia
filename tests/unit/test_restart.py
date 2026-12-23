import os
import subprocess

import pytest

from conftest import ROOT

SCRIPT = os.path.join(ROOT, "imageroot", "update-module.d", "20restart")
# Each fake command appends its name and arguments to calls.log
FAKE = '#!/bin/sh\necho "$(basename "$0") $*" >> "$CALLS"\n'
SYSTEMCTL = FAKE + 'case "$*" in *is-enabled*) exit "$ENABLED_EXIT" ;; esac\n'


@pytest.fixture
def restart(tmp_path):
    """Run the real 20restart in a module directory, with fake systemctl and runagent."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, text in (("systemctl", SYSTEMCTL), ("runagent", FAKE)):
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    state = tmp_path / "state"
    state.mkdir()
    calls = tmp_path / "calls.log"

    def run(enabled=True, environment="TRAEFIK_HOST=kopia.example.org\n", connected=False):
        if calls.exists():
            calls.unlink()
        (state / "environment").write_text(environment)
        if connected:
            (state / ".s3-connected").write_text("")
        env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", CALLS=str(calls),
                   ENABLED_EXIT="0" if enabled else "1")
        proc = subprocess.run(["bash", SCRIPT], cwd=state, env=env, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        return calls.read_text().splitlines() if calls.exists() else []
    return run


CHECK = "systemctl --user -q is-enabled kopia.service"
STARTS = [
    "systemctl --user enable kopia-check.timer kopia-verify.timer",
    "runagent kopia-restart-server --force",
    "systemctl --user start kopia-check.timer kopia-verify.timer",
    "runagent kopia-apply-config",
]


@pytest.mark.parametrize("environment", ["TRAEFIK_HOST=kopia.example.org\n", ""])
def test_not_enabled_starts_nothing(restart, environment):
    # A disabled instance, a waiting clone or restore, or one never configured
    assert restart(enabled=False, environment=environment) == [CHECK]


def test_enabled_restarts_as_before(restart):
    assert restart() == [CHECK] + STARTS


def test_s3_waits_for_its_connection(restart):
    s3 = "TRAEFIK_HOST=kopia.example.org\nREPOSITORY_BACKEND=s3\n"
    assert restart(environment=s3) == [CHECK]
    assert restart(environment=s3, connected=True) == [CHECK] + STARTS
