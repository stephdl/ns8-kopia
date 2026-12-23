import json
from datetime import datetime, timedelta, timezone

import pytest

import kopia_alerts as ka

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=timezone.utc)
OWNER = "owner@example.org"
A1, A2 = "a1@example.org", "a2@example.org"


def state(tmp_path, data=None):
    path = tmp_path / "alerts.json"
    if data is not None:
        path.write_text(data if isinstance(data, str) else json.dumps(data))
    return ka.State.load(str(path), NOW)


def told(st, *roles, name="m", folders=("/a",)):
    for role in roles:
        st.mark_told(name, role, folders, NOW)
    return st


def late(level, path="/a"):
    """The late folders of a machine whose one folder is at this level."""
    return {"owner": [path] if level in ("owner", "admin") else [], "admin": [path] if level == "admin" else []}


@pytest.mark.parametrize("old, expected", [("ok", []), ("owner", ["owner"]), ("admin", ["admin", "owner"])])
def test_old_value_converts(tmp_path, old, expected):
    st = state(tmp_path, {"machines": {"m": old}, "errors": {"m": True}, "storage_reachable": False, "x": 1})
    assert sorted(st.machines["m"]) == expected
    for record in st.machines["m"].values():
        assert record == {"at": "2026-12-23T10:00:00+00:00", "folders": []}
    st.save()
    saved = json.loads((tmp_path / "alerts.json").read_text())
    assert saved["errors"] == {"m": True}
    assert saved["storage_reachable"] is False
    assert saved["x"] == 1
    assert "folders" not in saved


@pytest.mark.parametrize("text", [None, "", "{broken", "[]"])
def test_missing_or_broken_file_is_empty(tmp_path, text):
    st = state(tmp_path, text)
    assert st.machines == {} and st.errors == {}


def test_save_replaces_atomically(tmp_path):
    st = told(state(tmp_path), "owner")
    st.save()
    assert not (tmp_path / "alerts.json.tmp").exists()
    assert state(tmp_path).record("m", "owner") == {"at": "2026-12-23T10:00:00+00:00", "folders": ["/a"]}


def test_forget_gone(tmp_path):
    st = told(state(tmp_path), "owner", name="gone")
    st.errors.update(gone=True, kept=True)
    told(st, "admin", name="kept")
    st.forget_gone(iter(["kept"]))
    assert list(st.machines) == ["kept"] and list(st.errors) == ["kept"]


def test_top_level_values(tmp_path):
    st = state(tmp_path)
    assert st.get("storage_reachable", True) is True
    st.set("storage_reachable", False)
    assert st.get("storage_reachable", True) is False


def test_drop_without_address(tmp_path):
    st = told(state(tmp_path), "owner", "admin")
    st.drop_without_address("m", OWNER, [])
    assert list(st.machines["m"]) == ["owner"]
    st.drop_without_address("m", "", [A1])
    assert st.machines["m"] == {}


def kinds(mails):
    return [(m.kind, m.recipients, sorted(m.roles)) for m in mails]


def test_late_mails_are_independent(tmp_path):
    st = state(tmp_path)
    assert kinds(ka.due_mails(st, "m", late("admin"), OWNER, [A1], NOW)) == [
        ("owner_late", [OWNER], ["owner"]), ("admin_late", [A1], ["admin"])]
    told(st, "admin")
    assert kinds(ka.due_mails(st, "m", late("admin"), OWNER, [A1], NOW)) == [("owner_late", [OWNER], ["owner"])]
    st.forget("m", "admin")
    told(st, "owner")
    assert kinds(ka.due_mails(st, "m", late("admin"), OWNER, [A1], NOW)) == [("admin_late", [A1], ["admin"])]


def test_no_mail_without_address(tmp_path):
    st = state(tmp_path)
    assert ka.due_mails(st, "m", late("admin"), "", [], NOW) == []


def test_admin_to_owner_level_no_mail(tmp_path):
    st = told(state(tmp_path), "owner", "admin")
    assert ka.due_mails(st, "m", late("owner"), OWNER, [A1], NOW) == []


def test_back_to_normal_per_role(tmp_path):
    st = state(tmp_path)
    assert ka.due_mails(st, "m", late("ok"), OWNER, [A1], NOW) == []
    told(st, "owner")
    assert kinds(ka.due_mails(st, "m", late("ok"), OWNER, [A1], NOW)) == [("back_ok", [OWNER], ["owner"])]
    told(st, "admin")
    assert kinds(ka.due_mails(st, "m", late("ok"), OWNER, [A1], NOW)) == [
        ("back_ok", [OWNER], ["owner"]), ("back_ok", [A1], ["admin"])]


def test_owner_also_admin_one_back_mail(tmp_path):
    st = told(state(tmp_path), "owner", "admin")
    mails = ka.due_mails(st, "m", late("ok"), OWNER, [OWNER, A2], NOW)
    assert kinds(mails) == [("back_ok", [OWNER, A2], ["admin", "owner"])]

    # The owner refused, an admin accepted: only the owner is left
    ka.apply(st, "m", mails[0], [A2], NOW)
    assert list(st.machines["m"]) == ["owner"]
    assert kinds(ka.due_mails(st, "m", late("ok"), OWNER, [OWNER, A2], NOW)) == [("back_ok", [OWNER], ["owner"])]


def test_apply_one_accepted_admin_is_enough(tmp_path):
    st = state(tmp_path)
    (mail,) = ka.due_mails(st, "m", late("admin"), "", [A1, A2], NOW)
    ka.apply(st, "m", mail, [A2], NOW)
    assert list(st.machines["m"]) == ["admin"]


def test_apply_nothing_accepted_changes_nothing(tmp_path):
    st = told(state(tmp_path), "owner", "admin")
    for mail in ka.due_mails(st, "m", late("ok"), OWNER, [OWNER, A2], NOW):
        ka.apply(st, "m", mail, [], NOW)
    assert sorted(st.machines["m"]) == ["admin", "owner"]


# Folders: since, told lists and the 24 h limit

def test_first_run_until_folders_key(tmp_path):
    st = state(tmp_path, {"machines": {"m": "owner"}})
    assert st.first_run and st.since("m") is None
    st.set_since("m", {"/a": "2026-12-20T10:00:00+00:00"})
    assert not st.first_run
    assert st.since("m") == {"/a": "2026-12-20T10:00:00+00:00"}
    assert st.since("other") == {}


@pytest.mark.parametrize("folders", [[], {"m": "broken"}, {"m": ["/a"]}])
def test_broken_since_is_empty(tmp_path, folders):
    st = state(tmp_path, {"folders": folders})
    assert not st.first_run and st.since("m") == {}


def test_forget_gone_cleans_folders(tmp_path):
    st = state(tmp_path)
    st.set_since("gone", {"/a": "x"})
    st.set_since("kept", {"/a": "x"})
    st.forget_gone(["kept"])
    assert list(st.data["folders"]) == ["kept"]


def test_late_folders_oldest_first():
    entries = [{"path": "/a", "age_hours": 50, "state": "late"}, {"path": "/b", "age_hours": 200, "state": "late_admin"},
               {"path": "/c", "age_hours": 1, "state": "ok"}, {"path": "/d", "age_hours": 100, "state": "late_admin"}]
    assert ka.late_folders(entries) == {"owner": ["/b", "/d", "/a"], "admin": ["/b", "/d"]}


def test_first_run_fills_empty_records(tmp_path):
    st = told(state(tmp_path), "owner", "admin", folders=[])
    ka.update_told(st, "m", {"owner": ["/b", "/a"], "admin": ["/b"]}, first_run=True)
    assert st.record("m", "owner") == {"at": "2026-12-23T10:00:00+00:00", "folders": ["/b", "/a"]}
    assert st.record("m", "admin")["folders"] == ["/b"]


def test_told_folder_leaves_when_no_longer_late(tmp_path):
    st = told(state(tmp_path), "owner", "admin", folders=["/a", "/b"])
    ka.update_told(st, "m", {"owner": ["/b"], "admin": []}, first_run=False)
    assert st.record("m", "owner")["folders"] == ["/b"]
    # After the first run, empty means nothing late for this role, not "fill me"
    assert st.record("m", "admin")["folders"] == []
    ka.update_told(st, "m", {"owner": ["/b"], "admin": ["/b"]}, first_run=False)
    assert st.record("m", "admin")["folders"] == []


@pytest.mark.parametrize("hours, expected", [(23.9, []), (24, ["owner_late", "admin_late"])])
def test_new_late_folder_waits_24_hours(tmp_path, hours, expected):
    st = told(state(tmp_path), "owner", "admin", folders=["/a"])
    mails = ka.due_mails(st, "m", {"owner": ["/a", "/b"], "admin": ["/a", "/b"]}, OWNER, [A1],
                         NOW + timedelta(hours=hours))
    assert [m.kind for m in mails] == expected
    for mail in mails:
        # The new folder first, then the ones already told
        assert mail.folders == ["/b", "/a"]


def test_no_record_mails_at_once(tmp_path):
    st = state(tmp_path)
    (mail,) = ka.due_mails(st, "m", {"owner": ["/b", "/a"], "admin": []}, OWNER, [A1], NOW)
    assert mail.folders == ["/b", "/a"]
    ka.apply(st, "m", mail, [OWNER], NOW)
    assert st.record("m", "owner")["folders"] == ["/b", "/a"]


def test_each_role_has_its_own_at(tmp_path):
    st = told(state(tmp_path), "owner", folders=["/a"])
    st.mark_told("m", "admin", ["/a"], NOW - timedelta(hours=30))
    mails = ka.due_mails(st, "m", {"owner": ["/a", "/b"], "admin": ["/a", "/b"]}, OWNER, [A1], NOW + timedelta(hours=1))
    assert [m.kind for m in mails] == ["admin_late"]


def test_unreadable_at_does_not_block(tmp_path):
    st = told(state(tmp_path), "owner", folders=["/a"])
    st.record("m", "owner")["at"] = "garbage"
    assert [m.kind for m in ka.due_mails(st, "m", late("owner", "/b"), OWNER, [], NOW)] == ["owner_late"]


def test_at_in_the_future_does_not_block(tmp_path):
    st = told(state(tmp_path), "owner", folders=["/b"])
    st.record("m", "owner")["at"] = (NOW + timedelta(days=3 * 365)).isoformat()
    mails = ka.due_mails(st, "m", {"owner": ["/b", "/c"], "admin": []}, OWNER, [], NOW)
    assert [(m.kind, m.folders) for m in mails] == [("owner_late", ["/c", "/b"])]


def test_whole_machine_told_covers_the_folders_late_at_the_first_backup(tmp_path):
    st = told(state(tmp_path), "owner", folders=[""])
    ka.update_told(st, "m", {"owner": ["/b"], "admin": []}, first_run=False)
    assert st.record("m", "owner")["folders"] == ["/b"]
    # A folder late later is news
    ka.update_told(st, "m", {"owner": ["/b", "/c"], "admin": []}, first_run=False)
    assert st.record("m", "owner")["folders"] == ["/b"]


# Pending rule of the admin mails about the server and the bucket

@pytest.mark.parametrize("normal", [True, False])
def test_admin_mail_due(tmp_path, normal):
    problem = not normal
    st = state(tmp_path, {})
    assert ka.admin_mail_due(st, "k", normal, normal, ["a"]) is False
    assert ka.admin_mail_due(st, "k", problem, normal, ["a"]) is True
    st.set("k", problem)
    assert ka.admin_mail_due(st, "k", problem, normal, ["a"]) is False
    assert ka.admin_mail_due(st, "k", normal, normal, ["a"]) is True


@pytest.mark.parametrize("normal", [True, False])
def test_admin_mail_due_without_admins_is_not_told(tmp_path, normal):
    problem = not normal
    st = state(tmp_path, {})
    assert ka.admin_mail_due(st, "k", problem, normal, []) is False
    assert "k" not in st.data
    st.set("k", problem)
    assert ka.admin_mail_due(st, "k", problem, normal, []) is False
    assert st.get("k") is normal


def test_save_key_writes_only_that_key(tmp_path):
    old = {"machines": {"m": "owner"}, "x": 1}
    st = state(tmp_path, old)
    st.set("server_up", False)
    st.save_key("server_up")
    with open(st.path) as f:
        assert json.load(f) == dict(old, server_up=False)


@pytest.mark.parametrize("percent, from_false, from_true", [
    (79.9, False, False), (80, False, True), (84.9, False, True), (85, True, True)])
def test_disk_full_keeps_the_stored_value_between_the_levels(percent, from_false, from_true):
    assert ka.disk_full(percent, False, 85, 80) is from_false
    assert ka.disk_full(percent, True, 85, 80) is from_true
