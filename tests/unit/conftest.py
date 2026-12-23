import io
import json
import os
import runpy
import subprocess
import sys
import smtplib
import time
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
        self.server_http = 401
        # Answers given before server_http, one per request: a server that comes back during the wait
        self.server_next = []
        # "blob" or "policy": the server stops while that command runs, which then fails
        self.stop_server_during = None
        # What systemctl --user answers for kopia.service and kopia-server.service
        self.enabled = True
        self.unit_state = "active"
        # Seconds of each time.sleep call, which returns at once
        self.sleeps = []
        # Every command run, systemctl included
        self.commands = []
        # Arguments of each maintenance set
        self.maintenance = []
        # Whether the S3 bucket answers the blob list run through the server
        self.bucket_up = True
        # None, "fail" or "timeout": how policy list answers
        self.policy_error = None
        # Used share of every disk, so the disk of the CI runner never matters. None gives a total of 0
        self.disk_percent = 50
        # Volume name to podman volume inspect data, None when inspect fails. Others get a default path
        self.volumes = {}
        # True: os.statvfs raises, as on a missing additional disk
        self.statvfs_error = False
        # Absolute paths whose os.replace fails as on a full disk
        self.full = set()
        # Each volume inspected and each path given to os.statvfs
        self.volumes_read = []
        self.statvfs_paths = []
        # Commands the fake knows. A new one must be added here on purpose
        self.known = {("snapshot", "list"): self.snapshot_list, ("policy", "list"): self.policy_list,
                      ("maintenance", "set"): self.maintenance_set}

    def add_machine(self, user, host, owner="owner@example.org"):
        self.clients.append({"name": f"{user}@{host}", "owner_email": owner,
                             "created": stamp(24 * 30)})

    def add_snapshot(self, user, host, path, hours_ago, end=None, incomplete=False, size=None, errors=0):
        """A negative hours_ago, or end, gives a date in the future."""
        snap = {"source": {"userName": user, "host": host, "path": path},
                "endTime": end or stamp(hours_ago), "stats": {"errorCount": errors}, "rootEntry": {"summ": {}}}
        if size is not None:
            snap["stats"]["totalSize"] = size
        if incomplete:
            snap["incomplete"] = "checkpoint"
        self.snapshots.append(snap)
        return snap

    def set_admins(self, monkeypatch, *addresses):
        monkeypatch.setenv("ADMIN_RECIPIENTS", json.dumps(list(addresses)))

    def write_alerts(self, data):
        with open("alerts.json", "w") as f:
            json.dump(data, f)

    def read_alerts(self):
        with open("alerts.json") as f:
            return json.load(f)

    def shift(self, hours, at=True, since=True, name=None, path=None, role=None):
        """Move the at and since values of alerts.json back, as if hours had passed."""
        data = self.read_alerts()

        def back(iso):
            return (datetime.fromisoformat(iso) - timedelta(hours=hours)).isoformat()
        for machine, records in data.get("machines", {}).items():
            for record_role, record in records.items():
                if at and name in (None, machine) and role in (None, record_role):
                    record["at"] = back(record["at"])
        for machine, folders in data.get("folders", {}).items():
            for folder in folders:
                if since and name in (None, machine) and path in (None, folder):
                    folders[folder] = back(folders[folder])
        self.write_alerts(data)

    def set_s3(self, monkeypatch):
        monkeypatch.setenv("REPOSITORY_BACKEND", "s3")
        monkeypatch.setenv("S3_BUCKET", "backups")
        monkeypatch.setenv("S3_ENDPOINT", "s3.test.example.org")

    def open_url(self, url, timeout=None):
        answer = self.server_next.pop(0) if self.server_next else self.server_http
        if answer is None:
            raise urllib.error.URLError("connection refused")
        if answer >= 400:
            raise urllib.error.HTTPError(url, answer, "", {}, None)
        return type("Response", (), {"status": answer})()

    def stop_server(self):
        self.server_http = None
        self.unit_state = "inactive"

    def set_owner(self, name, owner):
        next(c for c in self.clients if c["name"] == name)["owner_email"] = owner

    def add_policy(self, user, host, path, manual=False):
        # policy list flattens the policy next to its target
        pol = {"id": f"{user}@{host}:{path}", "target": {"userName": user, "host": host, "path": path}}
        if manual:
            pol["scheduling"] = {"manual": True}
        self.policies.append(pol)
        return pol

    def remove_folder(self, user, host, path):
        self.policies = [p for p in self.policies if p["target"] != {"userName": user, "host": host, "path": path}]
        self.snapshots = [s for s in self.snapshots if s["source"] != {"userName": user, "host": host, "path": path}]

    def snapshot_list(self, args):
        if "--incomplete" in args:
            return self.snapshots
        return [s for s in self.snapshots if not s.get("incomplete")]

    def policy_list(self, args):
        if self.stop_server_during == "policy":
            self.stop_server()
            return None
        if self.policy_error == "timeout":
            raise subprocess.TimeoutExpired(["kopia", "policy", "list"], 600)
        if self.policy_error == "fail":
            return None
        return self.policies

    def maintenance_set(self, args):
        self.maintenance.append(args[2:])
        return {}

    def fill(self, *paths):
        self.full.update(os.path.abspath(p) for p in paths)

    def replace(self, src, dst):
        if os.path.abspath(dst) in self.full:
            raise OSError(28, "No space left on device", dst)
        REAL_REPLACE(src, dst)

    def bind_volume(self, name, device):
        self.volumes[name] = {"Mountpoint": f"/volumes/{name}/_data",
                              "Options": {"type": "none", "o": "bind", "device": device}}

    def volume_inspect(self, cmd):
        name = cmd[3]
        self.volumes_read.append(name)
        info = self.volumes.get(name, {"Mountpoint": f"/volumes/{name}/_data", "Options": {}})
        if info is None:
            return subprocess.CompletedProcess(cmd, 125, "", f"no such volume {name}")
        return subprocess.CompletedProcess(cmd, 0, json.dumps([info]), "")

    def statvfs(self, path):
        self.statvfs_paths.append(path)
        if self.statvfs_error:
            raise OSError(5, "Input/output error", path)
        # 10 million blocks, so a percentage with two decimals is exact
        blocks = 0 if self.disk_percent is None else 10_000_000
        used = round((self.disk_percent or 0) * 100_000)
        return os.statvfs_result((4096, 4096, blocks, blocks - used, blocks - used, 0, 0, 0, 0, 255))

    def systemctl(self, cmd):
        unit = cmd[-1]
        if "is-enabled" in cmd and unit == "kopia.service":
            word = "enabled" if self.enabled else "disabled"
        elif "is-active" in cmd and unit == "kopia-server.service":
            word = self.unit_state
        else:
            raise AssertionError(f"unexpected command: {cmd}")
        code = 0 if word in ("enabled", "active") else 1
        return subprocess.CompletedProcess(cmd, code, "" if "-q" in cmd else word + "\n", "")

    def run(self, cmd, **kwargs):
        self.commands.append(cmd)
        if cmd[:2] == ["systemctl", "--user"]:
            return self.systemctl(cmd)
        if cmd[:3] == ["podman", "volume", "inspect"]:
            return self.volume_inspect(cmd)
        # The bucket check is a shell snippet: podman exec ... sh -c "timeout N kopia ... blob list ..."
        if cmd[:2] == ["podman", "exec"] and cmd[-3:-1] == ["sh", "-c"] and " blob list " in cmd[-1]:
            if self.stop_server_during == "blob":
                self.stop_server()
                return subprocess.CompletedProcess(cmd, 1, "", "connection refused")
            return subprocess.CompletedProcess(cmd, 0 if self.bucket_up else 1, "", "")
        # kopia runs in the server container: podman exec ... kopia <flags> <command> ...
        if cmd[:2] == ["podman", "exec"] and "kopia" in cmd:
            args = [a for a in cmd[cmd.index("kopia") + 1:] if not a.startswith("--disable")]
            handler = self.known.get(tuple(args[:2]))
            if handler:
                result = handler(args)
                if result is None:
                    return subprocess.CompletedProcess(cmd, 1, "", "connection refused")
                return subprocess.CompletedProcess(cmd, 0, json.dumps(result), "")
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


REAL_REPLACE = os.replace


@pytest.fixture(autouse=True)
def runtime(tmp_path_factory, monkeypatch):
    """The user runtime directory, never the real one of the workstation."""
    path = tmp_path_factory.mktemp("run")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(path))
    return path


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
    monkeypatch.setattr(time, "sleep", fake.sleeps.append)
    monkeypatch.setattr(os, "statvfs", fake.statvfs)
    monkeypatch.setattr(os, "replace", fake.replace)
    # Only the opener the server status check builds: it reads .status or the HTTP error code
    opener = type("Opener", (), {"open": lambda self, url, timeout=None: fake.open_url(url, timeout)})()
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: opener)
    return fake


def fresh_run(world, tmp_path, script):
    for name in [n for n in sys.modules if n.startswith("kopia_")]:
        del sys.modules[name]
    (tmp_path / "clients.json").write_text(json.dumps(world.clients))
    runpy.run_path(script, run_name="__main__")


@pytest.fixture
def run_check(world, tmp_path):
    """Run imageroot/bin/kopia-check as a new process would, and return its exit code."""
    def run():
        try:
            fresh_run(world, tmp_path, CHECK)
        except SystemExit as ex:
            return ex.code
        raise AssertionError("kopia-check did not exit")
    return run


@pytest.fixture
def run_action(world, tmp_path, monkeypatch, capsys):
    """Run one step of an action with its JSON input, and return its JSON output."""
    def run(action, data=None):
        script = os.path.join(ROOT, "imageroot", "actions", action)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(data or {})))
        capsys.readouterr()
        fresh_run(world, tmp_path, script)
        return json.loads(capsys.readouterr().out)
    return run
