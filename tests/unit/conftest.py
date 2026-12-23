import json
import os
import runpy
import subprocess
import sys
import smtplib
import urllib.error
import urllib.request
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
        # Address to (SMTP code, text) the smarthost refuses
        self.refused = {}
        # Recipients of every try, refused ones included
        self.attempts = []
        # The n-th try raises before delivery, as a killed process would stop
        self.crash_at = None
        self.alerts_at_crash = None
        # What the server root answers over HTTPS, None when nothing listens: 401 means running
        self.server_http = None
        # Whether the S3 bucket answers the blob list run through the server
        self.bucket_up = True
        # Commands the fake knows. A new one must be added here on purpose
        self.known = {("snapshot", "list"): self.snapshot_list, ("policy", "list"): self.policy_list}

    def add_machine(self, user, host, owner="owner@example.org"):
        self.clients.append({"name": f"{user}@{host}", "owner_email": owner,
                             "created": stamp(24 * 30)})

    def add_snapshot(self, user, host, path, hours_ago):
        self.snapshots.append({"source": {"userName": user, "host": host, "path": path},
                               "endTime": stamp(hours_ago), "stats": {}, "rootEntry": {"summ": {}}})

    def set_admins(self, monkeypatch, *addresses):
        monkeypatch.setenv("ADMIN_RECIPIENTS", json.dumps(list(addresses)))

    def write_alerts(self, data):
        with open("alerts.json", "w") as f:
            json.dump(data, f)

    def read_alerts(self):
        with open("alerts.json") as f:
            return json.load(f)

    def set_s3(self, monkeypatch):
        monkeypatch.setenv("REPOSITORY_BACKEND", "s3")
        monkeypatch.setenv("S3_BUCKET", "backups")
        monkeypatch.setenv("S3_ENDPOINT", "s3.test.example.org")
        self.server_http = 401

    def open_url(self, url, timeout=None):
        if self.server_http is None:
            raise urllib.error.URLError("connection refused")
        if self.server_http >= 400:
            raise urllib.error.HTTPError(url, self.server_http, "", {}, None)
        return type("Response", (), {"status": self.server_http})()

    def set_owner(self, name, owner):
        next(c for c in self.clients if c["name"] == name)["owner_email"] = owner

    def add_policy(self, user, host, path):
        self.policies.append({"target": {"userName": user, "host": host, "path": path}, "policy": {}})

    def snapshot_list(self, args):
        return self.snapshots

    def policy_list(self, args):
        return self.policies

    def run(self, cmd, **kwargs):
        # The bucket check is a shell snippet: podman exec ... sh -c "timeout N kopia ... blob list ..."
        if cmd[:2] == ["podman", "exec"] and cmd[-3:-1] == ["sh", "-c"] and " blob list " in cmd[-1]:
            return subprocess.CompletedProcess(cmd, 0 if self.bucket_up else 1, "", "")
        # kopia runs in the server container: podman exec ... kopia <flags> <command> ...
        if cmd[:2] == ["podman", "exec"] and "kopia" in cmd:
            args = [a for a in cmd[cmd.index("kopia") + 1:] if not a.startswith("--disable")]
            handler = self.known.get(tuple(args[:2]))
            if handler:
                return subprocess.CompletedProcess(cmd, 0, json.dumps(handler(args)), "")
        raise AssertionError(f"unexpected command: {cmd}")


class Crash(BaseException):
    """Not an Exception: kopia-check catches those around each mail."""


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
        # Acts like smtplib: all refused raises, some refused returns them
        world = FakeSMTP.server
        recipients = msg["To"].split(", ")
        world.attempts.append(recipients)
        if world.crash_at == len(world.attempts):
            # A save made while the exception unwinds must not count
            world.alerts_at_crash = world.read_alerts() if os.path.exists("alerts.json") else None
            raise Crash()
        refused = {r: world.refused[r] for r in recipients if r in world.refused}
        if len(refused) == len(recipients):
            raise smtplib.SMTPRecipientsRefused(refused)
        world.mails.append(msg)
        return refused


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A module directory with fake kopia, fake SMTP and the default settings."""
    monkeypatch.chdir(tmp_path)
    for var in list(os.environ):
        if var in ("OWNER_ALERT_HOURS", "ADMIN_ALERT_HOURS", "ADMIN_RECIPIENTS", "ALERT_LANGUAGE",
                   "REPOSITORY_BACKEND", "S3_BUCKET", "S3_ENDPOINT"):
            monkeypatch.delenv(var)
    monkeypatch.setenv("TRAEFIK_HOST", "kopia.test.example.org")
    fake = FakeKopia()
    FakeSMTP.server = fake
    monkeypatch.setattr(subprocess, "run", fake.run)
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    # Only the opener the server status check builds: it reads .status or the HTTP error code
    opener = type("Opener", (), {"open": lambda self, url, timeout=None: fake.open_url(url, timeout)})()
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: opener)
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
