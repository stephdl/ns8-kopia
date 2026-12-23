#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""State of the alert mails, kept in alerts.json, and the rules that decide which mail is due.
No agent, SMTP or Kopia code here, so the rules can be tested alone."""

import json
import os
import sys
from collections import namedtuple
from datetime import datetime, timedelta

OWNER = "owner"
ADMIN = "admin"
PATH = "alerts.json"
# The journald priority of a warning, as agent.SD_WARNING, without loading the agent here
WARNING = "<4>"
# A folder that becomes late on a machine already late waits this long after the last mail to that role
REMIND_HOURS = 24

# roles maps each role the mail covers to the addresses that stand for it, folders lists the late ones
Mail = namedtuple("Mail", "kind recipients roles folders", defaults=[()])


def stamp(now):
    return now.isoformat(timespec="seconds")


class State:
    """alerts.json: per machine, one record for each role that was told. Unknown keys are kept."""

    def __init__(self, data, path, now):
        self.data = data
        self.path = path
        # As read, so a run that checks only the server changes one key and converts nothing
        self.read = json.loads(json.dumps(data))
        machines = data.setdefault("machines", {})
        # Read errors are kept apart: a machine can be on time and still skip files
        data.setdefault("errors", {})
        for name, value in machines.items():
            if isinstance(value, str):
                machines[name] = self._convert(value, now)

    @staticmethod
    def _convert(value, now):
        # Older versions kept one level per machine, and told the admins only after the owner
        roles = {OWNER: [OWNER], ADMIN: [OWNER, ADMIN]}.get(value, [])
        return {role: {"at": stamp(now), "folders": []} for role in roles}

    @staticmethod
    def _read(path, missing):
        try:
            with open(path) as f:
                data = json.load(f)
        except (missing, ValueError):
            return None
        return data if isinstance(data, dict) else None

    @classmethod
    def load(cls, path, now):
        """A missing or broken file gives an empty state. The fallback exists only when it is newer."""
        # Any error on the fallback falls back to the file on disk
        data = cls._read(fallback_path(), OSError)
        if data is None:
            data = cls._read(path, FileNotFoundError) or {}
        return cls(data, path, now)

    def _write(self, data):
        """Never raises OSError: a full disk must not stop the checks after this save."""
        self.read = json.loads(json.dumps(data))
        try:
            _write_json(self.path, data)
        except OSError as ex:
            print(WARNING + f"cannot write {self.path}: {ex}", file=sys.stderr)
        else:
            try:
                os.remove(fallback_path())
            except FileNotFoundError:
                pass
            except OSError as ex:
                print(WARNING + f"cannot remove {fallback_path()}: {ex}", file=sys.stderr)
            return
        try:
            _write_json(fallback_path(), data)
        except OSError as ex:
            print(WARNING + f"cannot write {fallback_path()} either, a mail may be sent again: {ex}",
                  file=sys.stderr)

    def save(self):
        self._write(self.data)

    def save_key(self, key):
        """Write one top-level value into the file as it was read, and nothing else."""
        data = dict(self.read)
        data[key] = self.data[key]
        self._write(data)

    @property
    def machines(self):
        return self.data["machines"]

    @property
    def errors(self):
        return self.data["errors"]

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value

    @property
    def first_run(self):
        """No folders key: the file comes from a version that did not record the folder states."""
        return "folders" not in self.data

    def since(self, machine):
        """{path: iso} of the time each enabled folder was first seen, None on the first run."""
        if self.first_run:
            return None
        folders = self.data["folders"]
        value = folders.get(machine) if isinstance(folders, dict) else None
        return value if isinstance(value, dict) else {}

    def set_since(self, machine, values):
        folders = self.data.get("folders")
        if not isinstance(folders, dict):
            folders = self.data["folders"] = {}
        folders[machine] = dict(values)

    def record(self, machine, role):
        return self.machines.get(machine, {}).get(role)

    def mark_told(self, machine, role, folders, now):
        self.machines.setdefault(machine, {})[role] = {"at": stamp(now), "folders": list(folders)}

    def forget(self, machine, role):
        self.machines.get(machine, {}).pop(role, None)

    def forget_gone(self, names):
        names = set(names)
        folders = self.data.get("folders")
        for section in (self.machines, self.errors) + ((folders,) if isinstance(folders, dict) else ()):
            for name in set(section) - names:
                section.pop(name)

    def drop_without_address(self, machine, owner, admins):
        """A role nobody can be reached for is "not told", so it gets its mail once an address is set."""
        if not owner:
            self.forget(machine, OWNER)
        if not admins:
            self.forget(machine, ADMIN)


def fallback_path():
    """In memory, so a full disk cannot stop it. Each instance has its own user."""
    runtime = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return os.path.join(runtime, "kopia-alerts.json")


def _write_json(path, data):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except OSError:
        # A partial file takes space on a full disk
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def admin_mail_due(state, key, value, normal, admins):
    """Whether the admins must hear that key now has value. A missing key is normal.
    Without admins the key goes back to normal, "not told", so the mail goes out once one is set."""
    stored = state.get(key, normal)
    if not admins:
        if stored != normal:
            state.set(key, normal)
        return False
    return value != stored


def disk_full(percent, stored, warning, normal):
    """Whether the disk counts as full now. Between the two levels it keeps the stored value."""
    if percent >= warning:
        return True
    if percent < normal:
        return False
    return stored


def late_folders(entries):
    """{role: [path]} of the folders late for each role, the oldest first."""
    entries = sorted(entries, key=lambda e: (-e["age_hours"], e["path"]))
    return {OWNER: [e["path"] for e in entries if e["state"] in ("late", "late_admin")],
            ADMIN: [e["path"] for e in entries if e["state"] == "late_admin"]}


def told(record):
    folders = record.get("folders") if isinstance(record, dict) else None
    return folders if isinstance(folders, list) else []


def update_told(state, machine, late, first_run):
    """Keep in each record only the folders still late for that role, so a folder late again is news.
    On the first run, an empty record means the old version told this role about what is late now."""
    for role, record in state.machines.get(machine, {}).items():
        paths = late.get(role, [])
        folders = told(record)
        if first_run and not folders:
            record["folders"] = list(paths)
            continue
        if "" in folders and "" not in paths:
            # The mail about the whole machine covered the folders still late at its first backup
            folders = folders + [p for p in paths if p not in folders]
        record["folders"] = [p for p in folders if p in paths]


def _old_enough(record, now):
    try:
        at = datetime.fromisoformat(record["at"])
        # A date ahead of the clock cannot be trusted: it would hold back every later mail until then
        return at > now or now - at >= timedelta(hours=REMIND_HOURS)
    except (KeyError, TypeError, ValueError):
        return True


def due_mails(state, machine, late, owner, admins, now):
    """The mails due for one machine, from the folders late for each role: {role: [path]}."""
    mails = []
    if late.get(OWNER):
        # Each role on its own: a refused owner never holds back the admins
        for role, kind, recipients in ((OWNER, "owner_late", [owner] if owner else []),
                                       (ADMIN, "admin_late", list(admins))):
            paths = late.get(role, [])
            if not paths or not recipients:
                continue
            record = state.record(machine, role)
            known = told(record) if record is not None else []
            new = [p for p in paths if p not in known]
            if record is not None and (not new or not _old_enough(record, now)):
                continue
            mails.append(Mail(kind, recipients, {role: recipients}, new + [p for p in paths if p in known]))
        # From admin back to owner level: still late, no mail, and the admins keep their record
        return mails
    owner_told = state.record(machine, OWNER) is not None
    admin_told = state.record(machine, ADMIN) is not None
    # The owner among the admins gets one back mail, which clears both roles in one save
    merged = owner_told and admin_told and owner in admins
    if owner_told and owner and not merged:
        mails.append(Mail("back_ok", [owner], {OWNER: [owner]}))
    if admin_told and admins:
        roles = {ADMIN: list(admins)}
        if merged:
            roles[OWNER] = [owner]
        mails.append(Mail("back_ok", list(admins), roles))
    return mails


def apply(state, machine, mail, accepted, now):
    """Record a mail the server accepted for some addresses. A role counts as told
    when one of its addresses accepted: the refused ones are logged, not retried."""
    for role, addresses in mail.roles.items():
        if not set(addresses) & set(accepted):
            continue
        if mail.kind == "back_ok":
            state.forget(machine, role)
        else:
            state.mark_told(machine, role, mail.folders, now)
