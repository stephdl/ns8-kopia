import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from conftest import Crash


FOLDER = "/home/u/docs"


def owners(world):
    return [m["To"] for m in world.mails]


def subjects(world):
    return [m["Subject"] for m in world.mails]


def prefix(kind):
    import kopia_mail
    return kopia_mail.TEMPLATES["en"][kind][0].split("{")[0]


def test_late_mail_once_then_back_to_normal(world, run_check):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER)
    world.add_snapshot("u", "h", FOLDER, hours_ago=50)

    assert run_check() == 0
    assert owners(world) == ["owner@example.org"]
    assert subjects(world)[0].startswith(prefix("owner_late"))
    assert "u@h" in subjects(world)[0]

    # Same state, no new mail
    assert run_check() == 0
    assert len(world.mails) == 1

    world.add_snapshot("u", "h", FOLDER, hours_ago=0)
    assert run_check() == 0
    assert len(world.mails) == 2
    assert owners(world)[1] == "owner@example.org"
    assert subjects(world)[1].startswith(prefix("back_ok"))

    assert run_check() == 0
    assert len(world.mails) == 2


# Independent owner and admin mails

A1, A2 = "a1@example.org", "a2@example.org"
OWNER = "owner@example.org"
REFUSED = (550, b"5.1.1 user unknown")
# Hours since the last backup: under the owner threshold, past it, past the admin one
NORMAL, LATE, VERY_LATE = 0, 50, 100


def machine(world, hours_ago, owner=OWNER, user="u"):
    world.add_machine(user, "h", owner=owner)
    world.add_policy(user, "h", FOLDER)
    world.add_snapshot(user, "h", FOLDER, hours_ago)


def backup(world, hours_ago, user="u"):
    world.add_snapshot(user, "h", FOLDER, hours_ago)


def sent(world):
    """Kind and recipients of each delivered mail."""
    def kind(msg):
        subject = msg["Subject"]
        if subject.startswith(prefix("owner_late")):
            # Both late mails share the subject: only the admin one names the owner
            return "admin_late" if "\nOwner: " in msg.get_content() else "owner_late"
        return next(k for k in ("back_ok", "snapshot_errors", "storage_unreachable", "storage_back",
                                "server_down", "server_back", "disk_full", "disk_back", "cache_full",
                                "cache_back") if subject.startswith(prefix(k)))
    return [(kind(m), m["To"]) for m in world.mails]


def roles(world, name="u@h"):
    return sorted(world.read_alerts()["machines"].get(name, {}))


def test_refused_owner_does_not_hold_back_the_admins(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1, A2)
    world.refused[OWNER] = REFUSED
    machine(world, VERY_LATE)

    assert run_check() == 0
    assert sent(world) == [("admin_late", f"{A1}, {A2}")]
    assert roles(world) == ["admin"]

    # Only the owner is tried again
    assert run_check() == 0
    assert world.attempts == [[OWNER], [A1, A2], [OWNER]]
    assert len(world.mails) == 1

    del world.refused[OWNER]
    assert run_check() == 0
    assert sent(world)[1:] == [("owner_late", OWNER)]
    assert run_check() == 0
    assert len(world.attempts) == 4


def test_refused_admins_get_retried_alone(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1, A2)
    world.refused.update({A1: REFUSED, A2: REFUSED})
    machine(world, VERY_LATE)

    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER)]
    assert run_check() == 0
    assert world.attempts == [[OWNER], [A1, A2], [A1, A2]]
    assert len(world.mails) == 1


@pytest.mark.parametrize("old, hours_ago, expected", [
    ("ok", NORMAL, []),
    ("owner", LATE, ["owner"]),
    ("admin", VERY_LATE, ["admin", "owner"]),
])
def test_old_alerts_convert_without_mail(world, run_check, monkeypatch, old, hours_ago, expected):
    world.set_admins(monkeypatch, A1)
    machine(world, hours_ago)
    world.write_alerts({"machines": {"u@h": old}, "errors": {"u@h": False}, "storage_reachable": False})

    assert run_check() == 0
    assert run_check() == 0
    assert world.attempts == []
    alerts = world.read_alerts()
    assert sorted(alerts["machines"]["u@h"]) == expected
    for record in alerts["machines"]["u@h"].values():
        # The first run records the folders late now as told
        assert record["folders"] == [FOLDER] and record["at"]
    assert alerts["errors"] == {"u@h": False}
    assert alerts["storage_reachable"] is False
    assert list(alerts["folders"]) == ["u@h"]


def test_crash_between_the_late_mails_of_one_machine(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, VERY_LATE)
    world.crash_at = 2

    with pytest.raises(Crash):
        run_check()
    assert sorted(world.alerts_at_crash["machines"]["u@h"]) == ["owner"]

    world.crash_at = None
    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER), ("admin_late", A1)]


def test_crash_between_two_machines(world, run_check):
    machine(world, LATE, user="u")
    machine(world, LATE, owner="other@example.org", user="v")
    world.crash_at = 2

    with pytest.raises(Crash):
        run_check()
    assert sorted(world.alerts_at_crash["machines"]) == ["u@h"]

    world.crash_at = None
    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER), ("owner_late", "other@example.org")]


def test_crash_between_the_back_mails(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, VERY_LATE)
    assert run_check() == 0
    backup(world, NORMAL)
    world.crash_at = 4

    with pytest.raises(Crash):
        run_check()
    assert sorted(world.alerts_at_crash["machines"]["u@h"]) == ["admin"]

    world.crash_at = None
    assert run_check() == 0
    assert sent(world)[2:] == [("back_ok", OWNER), ("back_ok", A1)]
    assert roles(world) == []


@pytest.mark.parametrize("failing", ["owner", "admins"])
def test_back_mail_retried_only_for_the_role_that_failed(world, run_check, monkeypatch, failing):
    world.set_admins(monkeypatch, A1)
    machine(world, VERY_LATE)
    assert run_check() == 0
    bad = [OWNER] if failing == "owner" else [A1]
    good = A1 if failing == "owner" else OWNER
    world.refused.update({a: REFUSED for a in bad})
    backup(world, NORMAL)

    assert run_check() == 0
    assert sent(world)[2:] == [("back_ok", good)]
    assert run_check() == 0
    assert world.attempts[-1] == bad
    assert len(world.attempts) == 5

    world.refused.clear()
    assert run_check() == 0
    assert sent(world)[3:] == [("back_ok", ", ".join(bad))]
    assert run_check() == 0
    assert len(world.attempts) == 6


def test_owner_also_admin_gets_one_back_mail(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, OWNER, A2)
    machine(world, VERY_LATE)
    assert run_check() == 0
    assert roles(world) == ["admin", "owner"]
    backup(world, NORMAL)

    assert run_check() == 0
    assert sent(world)[2:] == [("back_ok", f"{OWNER}, {A2}")]
    assert roles(world) == []
    assert run_check() == 0
    assert len(world.attempts) == 3


@pytest.mark.parametrize("trouble", ["crash", "refused"])
def test_owner_also_admin_one_back_mail_after_trouble(world, run_check, monkeypatch, trouble):
    world.set_admins(monkeypatch, OWNER, A2)
    machine(world, VERY_LATE)
    assert run_check() == 0
    backup(world, NORMAL)
    if trouble == "crash":
        world.crash_at = 3
        with pytest.raises(Crash):
            run_check()
        world.crash_at = None
    else:
        world.refused.update({OWNER: REFUSED, A2: REFUSED})
        assert run_check() == 0
        world.refused.clear()
    assert roles(world) == ["admin", "owner"]

    assert run_check() == 0
    assert sent(world)[2:] == [("back_ok", f"{OWNER}, {A2}")]
    assert run_check() == 0
    assert world.attempts[2:] == [[OWNER, A2], [OWNER, A2]]


def test_owner_never_told_gets_no_back_mail(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    world.refused[OWNER] = REFUSED
    machine(world, VERY_LATE)
    assert run_check() == 0
    world.refused.clear()
    backup(world, NORMAL)

    assert run_check() == 0
    assert sent(world) == [("admin_late", A1), ("back_ok", A1)]


def test_partly_refused_admin_mail_is_logged_not_retried(world, run_check, monkeypatch, capsys):
    world.set_admins(monkeypatch, A1, A2)
    world.refused[A2] = REFUSED
    machine(world, VERY_LATE)

    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER), ("admin_late", f"{A1}, {A2}")]
    err = capsys.readouterr().err
    assert f"{A2} (550 5.1.1 user unknown)" in err
    assert f"mail admin_late sent to {A1}\n" in err

    assert run_check() == 0
    assert len(world.attempts) == 2


def test_partly_refused_error_mail_is_logged_not_retried(world, run_check, monkeypatch, capsys):
    world.set_admins(monkeypatch, A1)
    world.refused[OWNER] = REFUSED
    machine(world, NORMAL)
    world.snapshots[-1]["stats"]["errorCount"] = 2

    assert run_check() == 0
    assert sent(world) == [("snapshot_errors", f"{OWNER}, {A1}")]
    assert f"{OWNER} (550 5.1.1 user unknown)" in capsys.readouterr().err
    assert run_check() == 0
    assert len(world.attempts) == 1


def test_send_mail_returns_and_logs_the_refused(world, capsys):
    import kopia_module as km
    world.refused[A2] = REFUSED
    assert km.send_mail(None, [A1, A2], "s", "b", sender="k@example.org") == [A2]
    assert f"mail refused for {A2} (550 5.1.1 user unknown)" in capsys.readouterr().err
    assert km.send_mail(None, [A1], "s", "b", sender="k@example.org") == []
    assert capsys.readouterr().err == ""


def test_owner_address_set_later_gets_the_late_mail(world, run_check):
    machine(world, LATE, owner="")
    assert run_check() == 0
    assert world.attempts == []

    world.set_owner("u@h", OWNER)
    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER)]


def test_old_value_for_an_owner_without_address_is_dropped(world, run_check):
    machine(world, LATE, owner="")
    world.write_alerts({"machines": {"u@h": "owner"}})
    assert run_check() == 0
    assert roles(world) == []

    world.set_owner("u@h", OWNER)
    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER)]


def test_emptied_addresses_drop_the_records_without_mail(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, VERY_LATE)
    assert run_check() == 0
    world.set_owner("u@h", "")
    world.set_admins(monkeypatch)

    assert run_check() == 0
    assert roles(world) == []
    backup(world, NORMAL)
    assert run_check() == 0
    assert len(world.attempts) == 2


def test_back_mail_goes_to_the_new_owner_address(world, run_check):
    machine(world, LATE)
    assert run_check() == 0
    world.set_owner("u@h", "new@example.org")
    backup(world, NORMAL)

    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER), ("back_ok", "new@example.org")]


def test_admin_level_back_to_owner_level_sends_nothing(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, VERY_LATE)
    assert run_check() == 0
    backup(world, LATE)

    assert run_check() == 0
    assert len(world.attempts) == 2
    assert roles(world) == ["admin", "owner"]

    backup(world, NORMAL)
    assert run_check() == 0
    assert sent(world)[2:] == [("back_ok", OWNER), ("back_ok", A1)]


def test_crash_after_a_read_error_mail(world, run_check):
    machine(world, NORMAL, user="u")
    machine(world, NORMAL, owner="other@example.org", user="v")
    for snap in world.snapshots:
        snap["stats"]["errorCount"] = 2
    world.crash_at = 2

    with pytest.raises(Crash):
        run_check()
    assert world.alerts_at_crash["errors"] == {"u@h": True}

    world.crash_at = None
    assert run_check() == 0
    assert sent(world) == [("snapshot_errors", OWNER), ("snapshot_errors", "other@example.org")]


def test_crash_after_a_storage_mail(world, run_check, monkeypatch):
    world.set_s3(monkeypatch)
    world.set_admins(monkeypatch, A1)
    world.bucket_up = False
    machine(world, LATE)
    world.crash_at = 2

    with pytest.raises(Crash):
        run_check()
    assert world.alerts_at_crash["storage_reachable"] is False

    world.crash_at = None
    assert run_check() == 0
    assert sent(world) == [("storage_unreachable", A1), ("owner_late", OWNER)]


# Server down and back

def server_down(world):
    world.server_http = None
    world.unit_state = "inactive"


def server_up(world):
    world.server_http = 401
    world.unit_state = "active"


def alerts(world):
    return world.read_alerts() if os.path.exists("alerts.json") else {}


def test_server_down_mails_the_admins_after_the_wait(world, run_check, monkeypatch, capsys):
    world.set_admins(monkeypatch, A1)
    server_down(world)

    assert run_check() == 0
    assert sent(world) == [("server_down", A1)]
    assert world.read_alerts()["server_up"] is False
    # One status before the wait, then 60 tries 2 seconds apart
    assert world.sleeps == [2] * 60
    assert "kopia-server.service is inactive" in capsys.readouterr().err


@pytest.mark.parametrize("admins, refused", [((), False), ((A1,), True)])
def test_server_down_not_told_stays_pending(world, run_check, monkeypatch, admins, refused):
    world.set_admins(monkeypatch, *admins)
    if refused:
        world.refused[A1] = REFUSED
    server_down(world)

    assert run_check() == 0
    assert world.attempts == ([[A1]] if refused else [])
    assert alerts(world).get("server_up", True) is True


def test_server_down_one_mail_then_one_back_mail(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1, A2)
    machine(world, NORMAL)
    server_down(world)
    assert run_check() == 0
    assert run_check() == 0
    assert sent(world) == [("server_down", f"{A1}, {A2}")]

    server_up(world)
    assert run_check() == 0
    assert run_check() == 0
    assert sent(world)[1:] == [("server_back", f"{A1}, {A2}")]
    assert world.read_alerts()["server_up"] is True


def test_refused_back_mail_is_retried_and_late_mails_go_out(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    server_down(world)
    assert run_check() == 0

    server_up(world)
    world.refused[A1] = REFUSED
    assert run_check() == 0
    assert sent(world) == [("server_down", A1), ("owner_late", OWNER)]
    assert world.read_alerts()["server_up"] is False

    world.refused = {}
    assert run_check() == 0
    assert sent(world)[2:] == [("server_back", A1)]


@pytest.mark.parametrize("http", [401, None])
def test_disabled_instance_checks_nothing(world, run_check, monkeypatch, capsys, http):
    # A waiting clone answers 401 for its source, a waiting restore has nothing on the port
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    world.enabled = False
    world.server_http = http
    world.unit_state = "active" if http else "inactive"
    world.write_alerts({"server_up": False, "machines": {}})

    assert run_check() == 0
    assert world.attempts == []
    assert all(cmd[0] == "systemctl" for cmd in world.commands)
    assert world.sleeps == []
    assert world.read_alerts() == {"server_up": False, "machines": {}}
    assert ("save the settings" in capsys.readouterr().err) == bool(http)


def test_server_back_during_the_wait_sends_nothing(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, NORMAL)
    world.server_next = [None, None]

    assert run_check() == 0
    assert world.attempts == []
    assert world.sleeps == [2]
    # The machine check ran
    assert list(world.read_alerts()["folders"]) == ["u@h"]
    assert world.read_alerts().get("server_up", True) is True


def test_server_down_changes_nothing_else(world, run_check, monkeypatch):
    world.set_s3(monkeypatch)
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    world.bucket_up = False
    # Older format: one level per machine, no folders and no errors yet
    old = {"machines": {"u@h": "owner"}, "storage_reachable": True}
    world.write_alerts(old)
    server_down(world)

    assert run_check() == 0
    assert world.read_alerts() == dict(old, server_up=False)
    # The disk is read from its volume: no kopia command runs
    assert all(cmd[0] == "systemctl" or cmd[:3] == ["podman", "volume", "inspect"] for cmd in world.commands)

    # Still the first run of the new format: the late machine counts as told
    server_up(world)
    world.bucket_up = True
    assert run_check() == 0
    assert sent(world) == [("server_down", A1), ("server_back", A1)]
    assert list(world.read_alerts()["folders"]) == ["u@h"]


@pytest.mark.parametrize("problem", ["server", "bucket"])
def test_no_admin_keeps_the_mail_pending(world, run_check, monkeypatch, problem):
    key, kind = ("server_up", "server_down") if problem == "server" else ("storage_reachable", "storage_unreachable")
    if problem == "server":
        server_down(world)
    else:
        world.set_s3(monkeypatch)
        world.bucket_up = False
    assert run_check() == 0
    assert run_check() == 0
    assert world.attempts == []
    assert alerts(world).get(key, True) is True

    world.set_admins(monkeypatch, A1)
    assert run_check() == 0
    assert run_check() == 0
    assert sent(world) == [(kind, A1)]
    assert world.read_alerts()[key] is False

    # Admins removed: nobody is told anymore, so nobody gets the back mail
    world.set_admins(monkeypatch)
    assert run_check() == 0
    assert world.read_alerts()[key] is True
    server_up(world)
    world.bucket_up = True
    world.set_admins(monkeypatch, A1)
    assert run_check() == 0
    assert len(world.mails) == 1


def test_old_unreachable_without_admin_is_not_told(world, run_check, monkeypatch):
    world.set_s3(monkeypatch)
    world.bucket_up = False
    world.write_alerts({"storage_reachable": False})

    assert run_check() == 0
    assert world.attempts == []
    assert world.read_alerts()["storage_reachable"] is True

    world.set_admins(monkeypatch, A1)
    assert run_check() == 0
    assert sent(world) == [("storage_unreachable", A1)]


def test_old_unreachable_with_admin_counts_as_told(world, run_check, monkeypatch):
    world.set_s3(monkeypatch)
    world.set_admins(monkeypatch, A1)
    world.bucket_up = False
    world.write_alerts({"storage_reachable": False})

    assert run_check() == 0
    assert world.attempts == []

    world.bucket_up = True
    assert run_check() == 0
    assert sent(world) == [("storage_back", A1)]
    assert world.read_alerts()["storage_reachable"] is True


def test_server_stopped_during_the_bucket_read(world, run_check, monkeypatch):
    world.set_s3(monkeypatch)
    world.set_admins(monkeypatch, A1)
    machine(world, NORMAL)
    world.stop_server_during = "blob"

    assert run_check() == 0
    assert world.attempts == []
    assert world.read_alerts().get("storage_reachable", True) is True


def test_server_stopped_during_the_policy_read(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    assert run_check() == 0
    before = world.read_alerts()

    world.stop_server_during = "policy"
    assert run_check() == 1
    assert world.read_alerts() == before
    assert sent(world) == [("owner_late", OWNER)]


def test_status_500_is_down(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    world.server_http = 500

    assert run_check() == 0
    assert sent(world) == [("server_down", A1)]
    assert len(world.sleeps) == 60


def test_stale_maintenance_pause_waits_for_the_server(world, run_check, monkeypatch):
    import kopia_module as km
    with open(km.MAINTENANCE_PAUSED, "w") as f:
        f.write("2000-01-01T00:00:00+00:00")
    server_down(world)
    assert run_check() == 0
    assert world.maintenance == []
    assert os.path.exists(km.MAINTENANCE_PAUSED)

    server_up(world)
    assert run_check() == 0
    assert world.maintenance == [["--enable-quick=true", "--enable-full=true"]]
    assert not os.path.exists(km.MAINTENANCE_PAUSED)


def test_crash_after_the_server_mail(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    server_down(world)
    assert run_check() == 0

    server_up(world)
    world.crash_at = 3
    with pytest.raises(Crash):
        run_check()
    assert world.alerts_at_crash["server_up"] is True

    world.crash_at = None
    assert run_check() == 0
    assert sent(world) == [("server_down", A1), ("server_back", A1), ("owner_late", OWNER)]


# Disk almost full

def disk_alert(world, percent=90):
    """A run that leaves the admins told that the disk is full."""
    world.disk_percent = percent
    world.write_alerts({"disk_full": True})


@pytest.mark.parametrize("percent, mails", [(84.9, []), (84.94, []), (84.96, [("disk_full", A1)]),
                                            (85, [("disk_full", A1)])])
def test_disk_full_sends_one_mail_from_85(world, run_check, monkeypatch, capsys, percent, mails):
    """Criterion 1: the rounded percent of the Status page is compared."""
    world.set_admins(monkeypatch, A1)
    world.disk_percent = percent
    assert run_check() == 0
    assert run_check() == 0
    assert sent(world) == mails
    assert alerts(world).get("disk_full", False) is bool(mails)
    # Logged at each run while it lasts, not only with the mail
    assert capsys.readouterr().err.count("the disk is 85% full") == (2 if mails else 0)


@pytest.mark.parametrize("percent, mails", [(80, []), (79.96, []), (79.9, [("disk_back", A1)]),
                                            (79.94, [("disk_back", A1)])])
def test_disk_back_under_80_only(world, run_check, monkeypatch, percent, mails):
    """Criterion 2."""
    world.set_admins(monkeypatch, A1)
    disk_alert(world, percent)
    assert run_check() == 0
    assert run_check() == 0
    assert sent(world) == mails
    assert world.read_alerts()["disk_full"] is not mails


def test_disk_mails_give_the_percent_as_the_page(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    world.disk_percent = 85
    assert run_check() == 0
    world.disk_percent = 79.9
    assert run_check() == 0
    full, back = (m.get_content() for m in world.mails)
    assert "is 85% full" in full and "85.0" not in full
    assert "RESERVED-SPACE-delete-if-disk-full" in full and "Policies page" in full
    assert "is 79.9% full" in back


@pytest.mark.parametrize("s3", [False, True])
def test_disk_read_is_the_one_of_the_mode(world, run_check, monkeypatch, s3):
    """Criterion 3: in S3 mode only the cache disk is read, and the mails say so."""
    world.set_admins(monkeypatch, A1)
    if s3:
        world.set_s3(monkeypatch)
    world.disk_percent = 85
    assert run_check() == 0
    world.disk_percent = 50
    assert run_check() == 0
    volume = "kopia-cache" if s3 else "kopia-repository"
    assert world.volumes_read == [volume, volume]
    assert world.statvfs_paths == [f"/volumes/{volume}/_data"] * 2
    kinds = ["cache_full", "cache_back"] if s3 else ["disk_full", "disk_back"]
    assert sent(world) == [(k, A1) for k in kinds]
    if s3:
        assert "Settings page" in world.mails[0].get_content()


def test_bound_volume_reads_its_device(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    world.bind_volume("kopia-repository", "/mnt/backup")
    assert run_check() == 0
    assert world.statvfs_paths == ["/mnt/backup"]


@pytest.mark.parametrize("stored", [True, False])
@pytest.mark.parametrize("fault", ["inspect", "statvfs", "total"])
def test_unreadable_disk_keeps_the_state(world, run_check, monkeypatch, stored, fault):
    """Criterion 4: nothing is known, the other checks go on."""
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    world.write_alerts({"disk_full": stored})
    if fault == "inspect":
        world.volumes["kopia-repository"] = None
    elif fault == "statvfs":
        world.statvfs_error = True
    else:
        world.disk_percent = None
    assert run_check() == 0
    assert sent(world) == [("owner_late", OWNER)]
    assert world.read_alerts()["disk_full"] is stored

    # Without admins too: the key is not reset as for a known disk
    world.set_admins(monkeypatch)
    assert run_check() == 0
    assert world.read_alerts()["disk_full"] is stored


def test_disk_mail_while_the_server_is_down(world, run_check, monkeypatch):
    """Criterion 5."""
    world.set_admins(monkeypatch, A1)
    world.disk_percent = 85
    server_down(world)
    assert run_check() == 0
    assert sent(world) == [("server_down", A1), ("disk_full", A1)]
    assert world.read_alerts() == {"server_up": False, "disk_full": True}


@pytest.mark.parametrize("s3", [False, True])
def test_get_health_gives_the_threshold(world, run_action, monkeypatch, s3):
    """Criterion 6."""
    if s3:
        world.set_s3(monkeypatch)
    disk = run_action("get-health/20read")["disk"]
    assert disk["warning_percent"] == 85 and disk["percent"] == 50
    assert world.volumes_read == ["kopia-cache" if s3 else "kopia-repository"]

    world.disk_percent = None
    assert run_action("get-health/20read")["disk"] is None


@pytest.mark.parametrize("later", [85, 82])
def test_disk_without_admin_waits(world, run_check, monkeypatch, later):
    world.disk_percent = 85
    assert run_check() == 0
    assert run_check() == 0
    assert world.attempts == []
    assert alerts(world).get("disk_full", False) is False

    world.disk_percent = later
    world.set_admins(monkeypatch, A1)
    assert run_check() == 0
    assert run_check() == 0
    assert sent(world) == ([("disk_full", A1)] if later == 85 else [])
    assert alerts(world).get("disk_full", False) is (later == 85)


def test_admins_removed_forget_the_disk_mail(world, run_check, monkeypatch):
    disk_alert(world, 82)
    assert run_check() == 0
    assert world.read_alerts()["disk_full"] is False
    world.set_admins(monkeypatch, A1)
    assert run_check() == 0
    assert world.attempts == []


def test_refused_disk_mails_are_retried(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    world.refused[A1] = REFUSED
    world.disk_percent = 85
    assert run_check() == 0
    assert alerts(world).get("disk_full", False) is False
    world.refused = {}
    assert run_check() == 0
    assert world.read_alerts()["disk_full"] is True

    world.refused[A1] = REFUSED
    world.disk_percent = 79.9
    assert run_check() == 0
    assert world.read_alerts()["disk_full"] is True
    world.refused = {}
    assert run_check() == 0
    assert run_check() == 0
    assert sent(world) == [("disk_full", A1), ("disk_back", A1)]
    assert len(world.attempts) == 4
    assert world.read_alerts()["disk_full"] is False


def test_disabled_instance_reads_no_disk(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    world.enabled = False
    world.disk_percent = 90
    assert run_check() == 0
    assert world.attempts == []
    assert world.volumes_read == [] and world.statvfs_paths == []


def test_normal_disk_adds_no_key(world, run_check, monkeypatch):
    world.set_admins(monkeypatch, A1)
    machine(world, NORMAL)
    assert run_check() == 0
    assert "disk_full" not in world.read_alerts()
    server_down(world)
    assert run_check() == 0
    assert "disk_full" not in world.read_alerts()


# alerts.json on a full disk

def fallback(runtime):
    return runtime / "kopia-alerts.json"


def test_full_disk_keeps_the_state_in_memory(world, run_check, monkeypatch, runtime, capsys):
    """Each event mails once, and every check still runs, server down included."""
    world.set_s3(monkeypatch)
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    world.bucket_up = False
    world.disk_percent = 85
    world.fill("alerts.json")

    assert run_check() == 0
    assert run_check() == 0
    server_down(world)
    assert run_check() == 0
    assert sent(world) == [("cache_full", A1), ("storage_unreachable", A1), ("owner_late", OWNER),
                           ("server_down", A1)]
    assert not os.path.exists("alerts.json") and not os.path.exists("alerts.json.tmp")
    saved = json.loads(fallback(runtime).read_text())
    assert saved["disk_full"] is True and saved["server_up"] is False and saved["storage_reachable"] is False
    err = capsys.readouterr().err
    assert "cannot write alerts.json" in err and "Traceback" not in err


def test_writable_disk_again_drops_the_fallback(world, run_check, monkeypatch, runtime):
    world.set_admins(monkeypatch, A1)
    world.disk_percent = 85
    world.fill("alerts.json")
    assert run_check() == 0
    assert fallback(runtime).exists()

    world.full.clear()
    assert run_check() == 0
    assert sent(world) == [("disk_full", A1)]
    assert world.read_alerts()["disk_full"] is True
    assert not fallback(runtime).exists()


def test_nowhere_to_save_goes_on(world, run_check, monkeypatch, runtime, capsys):
    """The mails may repeat, but no check stops."""
    world.set_admins(monkeypatch, A1)
    machine(world, LATE)
    world.disk_percent = 85
    world.fill("alerts.json", fallback(runtime))

    assert run_check() == 0
    server_down(world)
    assert run_check() == 0
    assert sent(world) == [("disk_full", A1), ("owner_late", OWNER), ("server_down", A1), ("disk_full", A1)]
    assert os.listdir(runtime) == [] and not os.path.exists("alerts.json.tmp")
    err = capsys.readouterr().err
    assert "a mail may be sent again" in err and "Traceback" not in err


@pytest.mark.parametrize("broken", ["{", "[]"])
def test_broken_fallback_is_ignored(world, run_check, monkeypatch, runtime, broken):
    world.set_admins(monkeypatch, A1)
    disk_alert(world)
    fallback(runtime).write_text(broken)
    assert run_check() == 0
    assert world.attempts == []
    assert world.read_alerts()["disk_full"] is True
    assert not fallback(runtime).exists()


def test_actions_read_the_fallback(world, run_action, runtime):
    world.add_machine("u", "h")
    world.add_policy("u", "h", FOLDER)
    old = (datetime.now(timezone.utc) - timedelta(hours=VERY_LATE)).isoformat(timespec="seconds")
    world.write_alerts({"folders": {"u@h": {FOLDER: datetime.now(timezone.utc).isoformat(timespec="seconds")}}})
    newer = json.dumps({"folders": {"u@h": {FOLDER: old}}})
    fallback(runtime).write_text(newer)
    before = world.read_alerts()

    (folder,) = run_action("list-client-folders/20list", {"name": "u@h"})["folders"]
    assert folder["state"] == "late_admin"
    # Still read only
    assert world.read_alerts() == before and fallback(runtime).read_text() == newer
