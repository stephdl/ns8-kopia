import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from conftest import Crash

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=timezone.utc)
SETTINGS = {"owner_alert_hours": 48, "admin_alert_hours": 96}
OWNER = "owner@example.org"
A1 = "a1@example.org"
REFUSED = (550, b"5.1.1 user unknown")


def iso(hours_ago):
    return (NOW - timedelta(hours=hours_ago)).isoformat()


def snap(path, hours_ago=None, end=None, incomplete=False):
    s = {"source": {"userName": "u", "host": "h", "path": path},
         "endTime": end or (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%S.%f") + "123Z"}
    if incomplete:
        s["incomplete"] = "checkpoint"
    return s


def pol(path, manual=False):
    p = {"target": {"userName": "u", "host": "h", "path": path}}
    if manual:
        p["scheduling"] = {"manual": True}
    return p


def states(snapshots=(), policies=(), since=None):
    import kopia_module as km
    return km.folder_states(list(snapshots), list(policies), since, SETTINGS, NOW)


# Criterion 2: one test per row of the since table of the plan

def test_since_known():
    (f,) = states(policies=[pol("/a")], since={"/a": iso(50)}).values()
    assert f["since"] == iso(50) and f["state"] == "late" and f["age_hours"] == 50


@pytest.mark.parametrize("since", [{}, {"/other": iso(500)}])
def test_since_not_in_file_is_now(since):
    (f,) = states([snap("/a", 500)], [pol("/a")], since=since).values()
    # The last backup is older, but the folder was only just seen
    assert f["since"] == NOW.isoformat() and f["state"] == "ok" and f["age_hours"] == 0


def test_first_run_counts_from_the_last_backup():
    result = states([snap("/a", 100)], [pol("/a"), pol("/b")], since=None)
    assert result["/a"]["since"] == result["/a"]["last_backup"] and result["/a"]["state"] == "late_admin"
    assert result["/b"]["since"] == NOW.isoformat() and result["/b"]["state"] == "ok"


@pytest.mark.parametrize("raw", ["garbage", None, 12, "2026-12-20T10:00:00", iso(-5)])
def test_unreadable_or_future_since_is_now(raw):
    (f,) = states(policies=[pol("/a")], since={"/a": raw}).values()
    assert f["since"] == NOW.isoformat() and f["state"] == "ok"


def test_disabled_folder_has_no_since():
    (f,) = states([snap("/a", 500)], [pol("/a", manual=True)], since={"/a": iso(500)}).values()
    assert f["state"] == "disabled" and f["since"] is None and f["age_hours"] is None
    assert f["last_backup"] is not None


# Criterion 2: other cases

def test_only_incomplete_snapshots():
    (f,) = states([snap("/a", 1, incomplete=True)], since={}).values()
    assert f["snapshot"] is None and f["last_backup"] is None and f["state"] == "ok"


def test_path_case_kept_apart():
    result = states([snap("C:\\Users\\X", 1)], [pol("c:\\users\\x", manual=True)], since={"C:\\Users\\X": iso(1)})
    assert result["C:\\Users\\X"]["state"] == "ok" and not result["C:\\Users\\X"]["disabled"]
    assert result["c:\\users\\x"]["state"] == "disabled"


def test_age_never_negative():
    (f,) = states([snap("/a", -0.5)], [pol("/a")], since={"/a": iso(10)}).values()
    assert f["age_hours"] == 0 and not f["clock_ahead"]


# Criterion 3: dates in the future

@pytest.mark.parametrize("hours_ahead, usable", [(59 / 60, True), (61 / 60, False)])
def test_future_limit_one_hour(hours_ahead, usable):
    (f,) = states([snap("/a", 100), snap("/a", -hours_ahead)], [pol("/a")], since={"/a": iso(200)}).values()
    assert f["clock_ahead"] is not usable
    assert (f["age_hours"] == 0) is usable
    assert f["state"] == ("ok" if usable else "late_admin")


def test_future_incomplete_snapshot_is_not_a_clock_problem():
    (f,) = states([snap("/a", -500, incomplete=True)], [pol("/a")], since={"/a": iso(1)}).values()
    assert not f["clock_ahead"]


# Through kopia-check and the actions

FOLDER_A, FOLDER_B = "/a", "/b"


def sent(world):
    return [(m["Subject"], m["To"]) for m in world.mails]


def bodies(world):
    return [m.get_content() for m in world.mails]


def listed(body):
    return [line[2:] for line in body.splitlines() if line.startswith("- ")]


def test_worst_folder_gives_the_state_and_the_mails(world, run_check, run_action, monkeypatch):
    """Criterion 1."""
    world.set_admins(monkeypatch, A1)
    world.add_machine("u", "h")
    for path, hours in ((FOLDER_A, 1), (FOLDER_B, 2000)):
        world.add_policy("u", "h", path)
        world.add_snapshot("u", "h", path, hours)

    assert run_check() == 0
    assert [to for _, to in sent(world)] == [OWNER, A1]
    for body in bodies(world):
        assert listed(body) == [FOLDER_B]
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "late_admin" and client["folder_count"] == 2
    assert run_check() == 0
    assert len(world.mails) == 2


def test_policy_without_snapshot_counts_from_since(world, run_check):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    world.add_snapshot("u", "h", FOLDER_A, 1)
    assert run_check() == 0
    world.add_policy("u", "h", FOLDER_B)
    assert run_check() == 0
    assert world.read_alerts()["folders"]["u@h"][FOLDER_B]
    assert world.mails == []

    world.shift(50, at=False, path=FOLDER_B)
    assert run_check() == 0
    assert listed(bodies(world)[0]) == [FOLDER_B]


def test_disabled_then_enabled_gets_a_full_delay(world, run_check):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    world.add_snapshot("u", "h", FOLDER_A, 1)
    pol_b = world.add_policy("u", "h", FOLDER_B, manual=True)
    world.add_snapshot("u", "h", FOLDER_B, 500)
    assert run_check() == 0
    assert FOLDER_B not in world.read_alerts()["folders"]["u@h"]
    assert world.mails == []

    del pol_b["scheduling"]
    assert run_check() == 0
    assert world.mails == []
    assert datetime.fromisoformat(world.read_alerts()["folders"]["u@h"][FOLDER_B]) > \
        datetime.now(timezone.utc) - timedelta(minutes=5)


def late_machine(world, monkeypatch, admins=True):
    if admins:
        world.set_admins(monkeypatch, A1)
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    world.add_snapshot("u", "h", FOLDER_A, 1)
    world.add_policy("u", "h", FOLDER_B)
    world.add_snapshot("u", "h", FOLDER_B, 200)


@pytest.mark.parametrize("backup", [True, False])
def test_all_folders_disabled_is_never_late(world, run_check, run_action, monkeypatch, backup):
    world.set_admins(monkeypatch, A1)
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A, manual=True)
    if backup:
        world.add_snapshot("u", "h", FOLDER_A, 2000)

    assert run_check() == 0
    assert world.attempts == []
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "disabled"


def test_one_folder_enabled_again_is_not_disabled(world, run_action):
    world.add_machine("u", "h")
    pol = world.add_policy("u", "h", FOLDER_A, manual=True)
    world.add_snapshot("u", "h", FOLDER_A, 2)
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "disabled"

    del pol["scheduling"]
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "ok"


def test_machine_without_folder_is_never_seen_not_disabled(world, run_action):
    world.add_machine("u", "h")
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "never_seen" and client["folder_count"] == 0


def test_disabling_the_late_folder_sends_back_mails(world, run_check, monkeypatch):
    late_machine(world, monkeypatch)
    assert run_check() == 0
    assert len(world.mails) == 2
    world.policies[-1]["scheduling"] = {"manual": True}

    assert run_check() == 0
    assert [s.split(":")[0] for s, _ in sent(world)[2:]] == ["Backup back to normal"] * 2
    assert "has no late folder" in bodies(world)[2]
    assert world.read_alerts()["machines"]["u@h"] == {}


def test_disabling_the_last_late_folder_is_disabled_and_sends_back_mails(world, run_check, run_action, monkeypatch):
    late_machine(world, monkeypatch)
    assert run_check() == 0
    assert len(world.mails) == 2
    for pol in world.policies[-2:]:
        pol["scheduling"] = {"manual": True}

    assert run_check() == 0
    assert [s.split(":")[0] for s, _ in sent(world)[2:]] == ["Backup back to normal"] * 2
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "disabled"


def test_removed_folder_back_to_normal(world, run_check, monkeypatch):
    late_machine(world, monkeypatch, admins=False)
    assert run_check() == 0
    world.remove_folder("u", "h", FOLDER_B)

    assert run_check() == 0
    assert sent(world)[1][0].startswith("Backup back to normal")
    assert FOLDER_B not in world.read_alerts()["folders"]["u@h"]


def test_last_folder_removed(world, run_check, run_action, monkeypatch):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_B)
    world.add_snapshot("u", "h", FOLDER_B, 200)
    assert run_check() == 0
    world.remove_folder("u", "h", FOLDER_B)

    # No folder left: never backed up, counted from the account creation, 30 days ago
    assert run_check() == 0
    assert [s for s, _ in sent(world)] == ["Backup late: u@h"]
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "never_seen" and client["folder_count"] == 0


def test_folder_deleted_on_the_machine_stays_late(world, run_check, monkeypatch):
    late_machine(world, monkeypatch, admins=False)
    assert run_check() == 0
    assert listed(bodies(world)[0]) == [FOLDER_B]
    assert run_check() == 0
    assert world.read_alerts()["machines"]["u@h"]["owner"]["folders"] == [FOLDER_B]


def test_machine_without_backup_counts_from_creation(world, run_check):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    assert run_check() == 0
    assert "The whole machine" in bodies(world)[0]
    assert world.read_alerts()["machines"]["u@h"]["owner"]["folders"] == [""]


def test_machine_without_backup_nor_creation_keeps_its_records(world, run_check):
    world.add_machine("u", "h")
    del world.clients[0]["created"]
    world.write_alerts({"machines": {"u@h": {"owner": {"at": "2026-01-01T00:00:00+00:00", "folders": [""]}}},
                        "folders": {}})
    assert run_check() == 0
    assert world.attempts == []
    assert world.read_alerts()["machines"]["u@h"]["owner"]["folders"] == [""]


def test_manual_machine_policy_does_not_disable_the_folders(world, run_check):
    late_machine(world, None, admins=False)
    world.add_policy("u", "h", "", manual=True)
    assert run_check() == 0
    assert listed(bodies(world)[0]) == [FOLDER_B]


@pytest.mark.parametrize("error", ["fail", "timeout"])
@pytest.mark.parametrize("first", [True, False])
def test_policy_read_failure(world, run_check, run_action, monkeypatch, capsys, error, first):
    late_machine(world, monkeypatch)
    alerts = {"machines": {}} if first else {"machines": {}, "folders": {}}
    world.write_alerts(alerts)
    world.policy_error = error

    assert run_check() == 1
    assert world.attempts == []
    assert "cannot read snapshots or policies" in capsys.readouterr().err
    assert world.read_alerts() == dict(alerts, errors={})
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "unknown"

    if first:
        # Still the first run: the snapshot date counts, so the folder is late at once
        world.policy_error = None
        assert run_check() == 0
        assert listed(bodies(world)[0]) == [FOLDER_B]


def test_future_snapshot_does_not_count(world, run_check, run_action, monkeypatch):
    """Criterion 3."""
    world.set_admins(monkeypatch, A1)
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    world.add_snapshot("u", "h", FOLDER_A, 100, size=111, errors=2)
    world.add_snapshot("u", "h", FOLDER_A, 0, end="2099-01-01T00:00:00Z", size=999, errors=0)

    assert run_check() == 0
    late = [m.get_content() for m in world.mails if m["Subject"].startswith("Backup late")]
    assert len(late) == 2
    for body in late:
        assert listed(body) == [FOLDER_A]
        assert "dated in the future" in body
    (folder,) = run_action("list-client-folders/20list", {"name": "u@h"})["folders"]
    assert folder["clock_ahead"] is True and folder["state"] == "late_admin"
    assert folder["size"] == 111 and folder["error_count"] == 2
    assert folder["last_backup"].startswith((datetime.now(timezone.utc) - timedelta(hours=100)).strftime("%Y-%m-%d"))


def test_only_future_snapshot_is_never_seen(world, run_check, run_action):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    world.add_snapshot("u", "h", FOLDER_A, 0, end="2099-01-01T00:00:00Z")
    (client,) = run_action("list-clients/20list")["clients"]
    assert client["state"] == "never_seen" and client["last_backup"] is None
    assert run_check() == 0
    assert "dated in the future" in bodies(world)[0]


# Criterion 4: a second folder on a machine already late

def second_folder(world, run_check, monkeypatch):
    """/b late for both roles and told, then /c becomes late at the admin level."""
    late_machine(world, monkeypatch)
    assert run_check() == 0
    world.add_policy("u", "h", "/c")
    assert run_check() == 0
    world.shift(100, at=False, path="/c")
    assert len(world.mails) == 2


@pytest.mark.parametrize("hours, mails", [(23, 2), (24, 4)])
def test_second_late_folder_waits_24_hours(world, run_check, monkeypatch, hours, mails):
    second_folder(world, run_check, monkeypatch)
    world.shift(hours, since=False)
    assert run_check() == 0
    assert len(world.mails) == mails
    for body in bodies(world)[2:]:
        assert listed(body) == ["/c", FOLDER_B]
    assert run_check() == 0
    assert len(world.mails) == mails


def test_second_late_folder_refused_retried_for_that_role(world, run_check, monkeypatch):
    second_folder(world, run_check, monkeypatch)
    world.shift(24, since=False)
    world.refused[A1] = REFUSED
    assert run_check() == 0
    assert [to for _, to in sent(world)[2:]] == [OWNER]
    assert run_check() == 0
    assert world.attempts[-2:] == [[A1], [A1]]
    world.refused.clear()
    assert run_check() == 0
    assert [to for _, to in sent(world)[3:]] == [A1]
    assert listed(bodies(world)[3]) == ["/c", FOLDER_B]


def test_each_role_has_its_own_24_hours(world, run_check, monkeypatch):
    second_folder(world, run_check, monkeypatch)
    world.shift(24, since=False, role="admin")
    assert run_check() == 0
    assert [to for _, to in sent(world)[2:]] == [A1]


def set_backup(world, path, hours_ago):
    world.snapshots = [s for s in world.snapshots if s["source"]["path"] != path]
    world.add_snapshot("u", "h", path, hours_ago)


def test_admin_owner_admin_again(world, run_check, monkeypatch):
    late_machine(world, monkeypatch)
    assert run_check() == 0
    # Only the backups count from here
    world.shift(1000, at=False)
    # /b backs up while /a is at the owner level: no mail, the admins forget /b
    set_backup(world, FOLDER_B, 0)
    set_backup(world, FOLDER_A, 60)
    assert run_check() == 0
    assert len(world.mails) == 2
    assert world.read_alerts()["machines"]["u@h"]["admin"]["folders"] == []
    # /a reaches the admin level: a new event, once 24 h passed
    set_backup(world, FOLDER_A, 100)
    assert run_check() == 0
    assert len(world.mails) == 2
    world.shift(24, since=False)
    assert run_check() == 0
    assert [to for _, to in sent(world)[2:]] == [OWNER, A1]
    assert [listed(body) for body in bodies(world)[2:]] == [[FOLDER_A], [FOLDER_A]]


# Criterion 5: first run after the update

OLD_87 = {"owner": {"at": "2026-12-01T00:00:00+00:00", "folders": []},
          "admin": {"at": "2026-12-01T00:00:00+00:00", "folders": []}}


@pytest.mark.parametrize("origin", ["1.5.3", "87"])
def test_first_run(world, run_check, monkeypatch, origin):
    world.set_admins(monkeypatch, A1)
    # Warned on the old version: one folder 100 h ago
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    world.add_snapshot("u", "h", FOLDER_A, 100)
    # Wrongly ok on the old version: one folder fresh, one 2000 h ago
    world.add_machine("v", "h", owner="other@example.org")
    world.add_policy("v", "h", FOLDER_A)
    world.add_snapshot("v", "h", FOLDER_A, 1)
    world.add_policy("v", "h", FOLDER_B)
    world.add_snapshot("v", "h", FOLDER_B, 2000)
    old = {"u@h": "admin", "v@h": "ok"} if origin == "1.5.3" else {"u@h": OLD_87, "v@h": {}}
    world.write_alerts({"machines": old})

    assert run_check() == 0
    assert sent(world) == [("Backup late: v@h", "other@example.org"), ("Backup late: v@h", A1)]
    alerts = world.read_alerts()
    for role in ("owner", "admin"):
        assert alerts["machines"]["u@h"][role]["folders"] == [FOLDER_A]
        if origin == "87":
            assert alerts["machines"]["u@h"][role]["at"] == OLD_87[role]["at"]
        assert alerts["machines"]["v@h"][role]["folders"] == [FOLDER_B]
    assert set(alerts["folders"]) == {"u@h", "v@h"}
    assert run_check() == 0
    assert len(world.mails) == 2


def test_first_run_crash_after_the_first_mail(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    world.add_machine("v", "h", owner="other@example.org")
    world.add_policy("v", "h", FOLDER_B)
    world.add_snapshot("v", "h", FOLDER_B, 100)
    # Warned before the update, at the owner level
    world.add_machine("w", "h", owner="third@example.org")
    world.add_policy("w", "h", FOLDER_A)
    world.add_snapshot("w", "h", FOLDER_A, 60)
    world.write_alerts({"machines": {"w@h": "owner"}})
    world.crash_at = 2

    with pytest.raises(Crash):
        run_check()
    # The save after the first mail already holds every machine converted
    assert world.alerts_at_crash["machines"]["w@h"]["owner"]["folders"] == [FOLDER_A]
    world.crash_at = None
    assert run_check() == 0
    assert sent(world) == [("Backup late: v@h", "other@example.org"), ("Backup late: v@h", A1)]
    assert world.read_alerts()["machines"]["w@h"]["owner"]["folders"] == [FOLDER_A]


@pytest.mark.parametrize("origin", ["1.5.3", "87"])
def test_first_run_folder_without_backup_on_a_warned_machine(world, run_check, run_action, monkeypatch, origin):
    world.set_admins(monkeypatch, A1)
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A, manual=True)
    world.add_snapshot("u", "h", FOLDER_A, 500)
    world.add_policy("u", "h", FOLDER_B)
    # Not warned: its folder without backup counts from now
    world.add_machine("v", "h", owner="other@example.org")
    world.add_policy("v", "h", FOLDER_B)
    world.add_snapshot("v", "h", FOLDER_A, 500)
    world.add_policy("v", "h", FOLDER_A, manual=True)
    world.write_alerts({"machines": {"u@h": "admin" if origin == "1.5.3" else OLD_87}})

    # The actions agree with kopia-check before its first run
    folders = {f["path"]: f["state"] for f in run_action("list-client-folders/20list", {"name": "u@h"})["folders"]}
    assert folders == {FOLDER_A: "disabled", FOLDER_B: "late_admin"}
    assert {f["path"]: f["state"] for f in run_action("list-client-folders/20list", {"name": "v@h"})["folders"]} \
        == {FOLDER_A: "disabled", FOLDER_B: "ok"}

    assert run_check() == 0
    assert world.attempts == []
    records = world.read_alerts()["machines"]["u@h"]
    assert records["owner"]["folders"] == [FOLDER_B] and records["admin"]["folders"] == [FOLDER_B]
    assert run_check() == 0
    assert world.attempts == []


def test_whole_machine_mail_covers_the_folders_still_late(world, run_check):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER_A)
    world.add_policy("u", "h", FOLDER_B)
    assert run_check() == 0
    assert listed(bodies(world)[0]) == ["The whole machine"]
    # Both folders were added days ago, and the last mail is old
    world.shift(100)
    # /a completes, /b is still uploading
    world.add_snapshot("u", "h", FOLDER_A, 0)
    world.add_snapshot("u", "h", FOLDER_B, 0, incomplete=True)

    assert run_check() == 0
    assert len(world.mails) == 1
    assert world.read_alerts()["machines"]["u@h"]["owner"]["folders"] == [FOLDER_B]


# Criterion 6: list-client-folders

def test_list_client_folders_fields(world, run_check, run_action, monkeypatch):
    late_machine(world, monkeypatch, admins=False)
    assert run_check() == 0
    world.add_policy("u", "h", "/c")
    before = world.read_alerts()

    folders = {f["path"]: f for f in run_action("list-client-folders/20list", {"name": "u@h"})["folders"]}
    assert {p: (f["state"], f["clock_ahead"]) for p, f in folders.items()} == {
        FOLDER_A: ("ok", False), FOLDER_B: ("late_admin", False), "/c": ("ok", False)}
    assert folders["/c"]["last_backup"] is None
    # Read only: kopia-check stays the one writer
    assert world.read_alerts() == before


def test_list_client_folders_without_file(world, run_action, monkeypatch):
    late_machine(world, monkeypatch, admins=False)
    folders = {f["path"]: f for f in run_action("list-client-folders/20list", {"name": "u@h"})["folders"]}
    # Same as the first run of kopia-check: the last backup counts
    assert folders[FOLDER_B]["state"] == "late_admin" and folders[FOLDER_A]["state"] == "ok"
    assert not os.path.exists("alerts.json")


def test_unsafe_folder_name_stays_in_the_body(world, run_check):
    name = "/x\nBcc: evil@example.org {x}"
    world.add_machine("u", "h")
    world.add_policy("u", "h", name)
    world.add_snapshot("u", "h", name, 100)
    assert run_check() == 0
    (mail,) = world.mails
    assert mail["Bcc"] is None and mail["To"] == OWNER
    assert listed(mail.get_content()) == ["/x?Bcc: evil@example.org {x}"]
    assert json.dumps(name)[1:-1] in json.dumps(world.read_alerts())
