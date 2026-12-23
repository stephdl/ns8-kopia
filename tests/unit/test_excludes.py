import pytest

import kopia_module as km


@pytest.mark.parametrize("kind, value, rule", [
    ("path", "/home/u/docs", "/home/u/docs"),
    ("path", "home/u/docs/", "/home/u/docs"),
    ("path", "C:\\Users\\Me\\Docs", "/C:/Users/Me/Docs"),
    ("path", "/data/a[1]", "/data/a\\[1\\]"),
    ("path", "/data/a*b?c", "/data/a\\*b\\?c"),
    ("path", "/data/#note", "/data/\\#note"),
    ("path", "/data/!keep", "/data/\\!keep"),
    ("path", "/data/name ", "/data/name\\ "),
    ("pattern", "*.tmp", "*.tmp"),
    ("pattern", "  node_modules  ", "node_modules"),
])
def test_exclude_rule(kind, value, rule):
    assert km.exclude_rule(kind, value) == rule


@pytest.mark.parametrize("kind, value, error", [
    ("pattern", "", "path_empty"),
    ("pattern", "   ", "path_empty"),
    ("pattern", "a/b", "pattern_has_separator"),
    ("pattern", "a\\b", "pattern_has_separator"),
    ("pattern", "#x", "pattern_starts_special"),
    ("pattern", "!x", "pattern_starts_special"),
    ("path", "", "path_empty"),
    ("path", "/", "path_empty"),
    ("path", "/a/../b", "path_goes_up"),
    ("path", "/a/./b", "path_dot"),
])
def test_exclude_rule_errors(kind, value, error):
    with pytest.raises(km.ExcludeError) as info:
        km.exclude_rule(kind, value)
    assert str(info.value) == error


def test_path_excluded_exact_path():
    assert km.path_excluded("/home/u/docs", {"/home/u/docs"})


def test_path_excluded_parent_folder():
    assert km.path_excluded("/home/u/docs/a.txt", {"/home/u"})


def test_path_excluded_sibling_with_same_prefix():
    assert not km.path_excluded("/home/u/docs", {"/home/u/doc"})


def test_path_excluded_name_rule():
    assert km.path_excluded("/home/u/app/node_modules/x/y", set(), {"node_modules"})
    assert not km.path_excluded("/home/u/app/src/y", set(), {"node_modules"})


def test_path_excluded_invalid_path():
    assert not km.path_excluded("", {"/home"})


def rules(*paths, kind="path"):
    return [{"type": kind, "rule": p} for p in paths]


def errors(*paths):
    return [{"path": p, "error": "permission denied"} for p in paths]


def test_errors_excluded_no_error():
    assert not km.errors_excluded(0, 0, [], rules("/a"))


def test_errors_excluded_all_excluded():
    assert km.errors_excluded(2, 0, errors("/a/x", "/b"), rules("/a", "/b"))


def test_errors_excluded_one_not_excluded():
    assert not km.errors_excluded(2, 0, errors("/a/x", "/c"), rules("/a", "/b"))


def test_errors_excluded_cut_list():
    assert not km.errors_excluded(3, 0, errors("/a", "/b"), rules("/a", "/b"))


def test_errors_excluded_ignored_errors_are_in_the_list():
    assert km.errors_excluded(1, 1, errors("/a", "/b"), rules("/a", "/b"))
    assert not km.errors_excluded(1, 1, errors("/a"), rules("/a"))


def test_errors_excluded_plain_name_rule():
    assert km.errors_excluded(1, 0, errors("/a/node_modules/x"), rules("node_modules", kind="pattern"))
    assert not km.errors_excluded(1, 0, errors("/a/x.tmp"), rules("*.tmp", kind="pattern"))


def test_client_ignore_targets_folder_with_rules_gets_the_full_list():
    settings = km.read_settings({"EXCLUDES": '["*.iso"]'})
    client = {"name": "u@h", "folder_excludes": {
        "/home/u/docs": [{"type": "path", "rule": "/home/u/docs/tmp"}],
        "/home/u/pics": [],
    }}
    targets = km.client_ignore_targets(client, settings)
    assert targets == {
        "u@h": [],
        "u@h:/home/u/docs": km.effective_excludes(settings) + ["/home/u/docs/tmp"],
    }
    assert "*.iso" in targets["u@h:/home/u/docs"]


def test_client_ignore_targets_no_rules():
    assert km.client_ignore_targets({"name": "u@h"}, km.read_settings({})) == {"u@h": []}
