import json
from datetime import datetime, timezone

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


def told(st, *roles, name="m"):
    for role in roles:
        st.mark_told(name, role, [], NOW)
    return st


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
    assert state(tmp_path).record("m", "owner") == {"at": "2026-12-23T10:00:00+00:00", "folders": []}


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
    assert kinds(ka.due_mails(st, "m", "admin", OWNER, [A1])) == [
        ("owner_late", [OWNER], ["owner"]), ("admin_late", [A1], ["admin"])]
    told(st, "admin")
    assert kinds(ka.due_mails(st, "m", "admin", OWNER, [A1])) == [("owner_late", [OWNER], ["owner"])]
    st.forget("m", "admin")
    told(st, "owner")
    assert kinds(ka.due_mails(st, "m", "admin", OWNER, [A1])) == [("admin_late", [A1], ["admin"])]


def test_no_mail_without_address(tmp_path):
    st = state(tmp_path)
    assert ka.due_mails(st, "m", "admin", "", []) == []


def test_admin_to_owner_level_no_mail(tmp_path):
    st = told(state(tmp_path), "owner", "admin")
    assert ka.due_mails(st, "m", "owner", OWNER, [A1]) == []


def test_back_to_normal_per_role(tmp_path):
    st = state(tmp_path)
    assert ka.due_mails(st, "m", "ok", OWNER, [A1]) == []
    told(st, "owner")
    assert kinds(ka.due_mails(st, "m", "ok", OWNER, [A1])) == [("back_ok", [OWNER], ["owner"])]
    told(st, "admin")
    assert kinds(ka.due_mails(st, "m", "ok", OWNER, [A1])) == [
        ("back_ok", [OWNER], ["owner"]), ("back_ok", [A1], ["admin"])]


def test_owner_also_admin_one_back_mail(tmp_path):
    st = told(state(tmp_path), "owner", "admin")
    mails = ka.due_mails(st, "m", "ok", OWNER, [OWNER, A2])
    assert kinds(mails) == [("back_ok", [OWNER, A2], ["admin", "owner"])]

    # The owner refused, an admin accepted: only the owner is left
    ka.apply(st, "m", mails[0], [A2], NOW)
    assert list(st.machines["m"]) == ["owner"]
    assert kinds(ka.due_mails(st, "m", "ok", OWNER, [OWNER, A2])) == [("back_ok", [OWNER], ["owner"])]


def test_apply_one_accepted_admin_is_enough(tmp_path):
    st = state(tmp_path)
    (mail,) = ka.due_mails(st, "m", "admin", "", [A1, A2])
    ka.apply(st, "m", mail, [A2], NOW)
    assert list(st.machines["m"]) == ["admin"]


def test_apply_nothing_accepted_changes_nothing(tmp_path):
    st = told(state(tmp_path), "owner", "admin")
    for mail in ka.due_mails(st, "m", "ok", OWNER, [OWNER, A2]):
        ka.apply(st, "m", mail, [], NOW)
    assert sorted(st.machines["m"]) == ["admin", "owner"]
