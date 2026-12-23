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
        return next(k for k in ("back_ok", "snapshot_errors", "storage_unreachable") if subject.startswith(prefix(k)))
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
