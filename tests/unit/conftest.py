import json
import os
import runpy
import subprocess
import sys
import smtplib
from datetime import datetime, timedelta, timezone

import pytest

HERE = os.path.dirname(__file__)
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CHECK = os.path.join(ROOT, "imageroot", "bin", "kopia-check")

sys.path.insert(0, os.path.join(HERE, "stubs"))
sys.path.insert(0, os.path.join(ROOT, "imageroot", "pypkg"))


def stamp(hours_ago):
    """A Kopia end time: UTC, with nanoseconds."""
    when = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    return when.strftime("%Y-%m-%dT%H:%M:%S.%f") + "123Z"


class FakeKopia:
    """The kopia data of one server, plus the mails it sent."""

    def __init__(self):
        self.snapshots = []
        self.policies = []
        self.clients = []
        self.mails = []
        # Commands the fake knows. A new one must be added here on purpose
        self.known = {("snapshot", "list"): self.snapshot_list, ("policy", "list"): self.policy_list}

    def add_machine(self, user, host, owner="owner@example.org"):
        self.clients.append({"name": f"{user}@{host}", "owner_email": owner,
                             "created": stamp(24 * 30)})

    def add_snapshot(self, user, host, path, hours_ago):
        self.snapshots.append({"source": {"userName": user, "host": host, "path": path},
                               "endTime": stamp(hours_ago), "stats": {}, "rootEntry": {"summ": {}}})

    def add_policy(self, user, host, path):
        self.policies.append({"target": {"userName": user, "host": host, "path": path}, "policy": {}})

    def snapshot_list(self, args):
        return self.snapshots

    def policy_list(self, args):
        return self.policies

    def run(self, cmd, **kwargs):
        # kopia runs in the server container: podman exec ... kopia <flags> <command> ...
        if cmd[:2] == ["podman", "exec"] and "kopia" in cmd:
            args = [a for a in cmd[cmd.index("kopia") + 1:] if not a.startswith("--disable")]
            handler = self.known.get(tuple(args[:2]))
            if handler:
                return subprocess.CompletedProcess(cmd, 0, json.dumps(handler(args)), "")
        raise AssertionError(f"unexpected command: {cmd}")


class FakeSMTP:
    server = None

    def __init__(self, host, port, timeout=None, context=None):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        pass

    def login(self, user, password):
        pass

    def send_message(self, msg):
        FakeSMTP.server.mails.append(msg)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A module directory with fake kopia, fake SMTP and the default settings."""
    monkeypatch.chdir(tmp_path)
    for var in list(os.environ):
        if var in ("OWNER_ALERT_HOURS", "ADMIN_ALERT_HOURS", "ADMIN_RECIPIENTS", "ALERT_LANGUAGE"):
            monkeypatch.delenv(var)
    monkeypatch.setenv("TRAEFIK_HOST", "kopia.test.example.org")
    fake = FakeKopia()
    FakeSMTP.server = fake
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    return fake


@pytest.fixture
def run_check(world, tmp_path):
    """Run imageroot/bin/kopia-check as a new process would, and return its exit code."""
    def run():
        for name in [n for n in sys.modules if n.startswith("kopia_")]:
            del sys.modules[name]
        (tmp_path / "clients.json").write_text(json.dumps(world.clients))
        try:
            runpy.run_path(CHECK, run_name="__main__")
        except SystemExit as ex:
            return ex.code
        raise AssertionError("kopia-check did not exit")
    return run
