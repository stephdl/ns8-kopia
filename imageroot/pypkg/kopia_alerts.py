#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""State of the alert mails, kept in alerts.json, and the rules that decide which mail is due.
No agent, SMTP or Kopia code here, so the rules can be tested alone."""

import json
import os
from collections import namedtuple

OWNER = "owner"
ADMIN = "admin"
OK = "ok"

# roles maps each role the mail covers to the addresses that stand for it
Mail = namedtuple("Mail", "kind recipients roles")


def stamp(now):
    return now.isoformat(timespec="seconds")


class State:
    """alerts.json: per machine, one record for each role that was told. Unknown keys are kept."""

    def __init__(self, data, path, now):
        self.data = data
        self.path = path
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

    @classmethod
    def load(cls, path, now):
        """A missing or broken file gives an empty state."""
        try:
            with open(path) as f:
                data = json.load(f)
        except (FileNotFoundError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        return cls(data, path, now)

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.data, f, indent=2)
        os.replace(tmp, self.path)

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

    def record(self, machine, role):
        return self.machines.get(machine, {}).get(role)

    def mark_told(self, machine, role, folders, now):
        # folders [] means "not recorded": the folder states come later
        self.machines.setdefault(machine, {})[role] = {"at": stamp(now), "folders": list(folders)}

    def forget(self, machine, role):
        self.machines.get(machine, {}).pop(role, None)

    def forget_gone(self, names):
        names = set(names)
        for section in (self.machines, self.errors):
            for name in set(section) - names:
                section.pop(name)

    def drop_without_address(self, machine, owner, admins):
        """A role nobody can be reached for is "not told", so it gets its mail once an address is set."""
        if not owner:
            self.forget(machine, OWNER)
        if not admins:
            self.forget(machine, ADMIN)


def due_mails(state, machine, level, owner, admins):
    """The mails due for one machine at one lateness level: ok, owner or admin."""
    owner_told = state.record(machine, OWNER) is not None
    admin_told = state.record(machine, ADMIN) is not None
    mails = []
    if level in (OWNER, ADMIN):
        # Each role on its own: a refused owner never holds back the admins
        if owner and not owner_told:
            mails.append(Mail("owner_late", [owner], {OWNER: [owner]}))
        if level == ADMIN and admins and not admin_told:
            mails.append(Mail("admin_late", list(admins), {ADMIN: list(admins)}))
        # From admin back to owner level: still late, no mail, and the admins keep their record
        return mails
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
            state.mark_told(machine, role, [], now)
