import string

import pytest

import kopia_mail

LANGUAGES = ["en", "fr", "it", "de", "es", "pt", "pt_BR", "eu"]
KINDS = sorted(k for k, v in kopia_mail.TEMPLATES["en"].items() if isinstance(v, tuple))
WORDS = sorted(k for k, v in kopia_mail.TEMPLATES["en"].items() if isinstance(v, str))


def fields(text):
    return sorted(name for _, name, _, _ in string.Formatter().parse(text) if name)


def test_the_eight_languages_are_there():
    assert sorted(kopia_mail.TEMPLATES) == sorted(LANGUAGES)


@pytest.mark.parametrize("lang", LANGUAGES)
def test_same_kinds_as_english(lang):
    assert sorted(kopia_mail.TEMPLATES[lang]) == sorted(kopia_mail.TEMPLATES["en"])


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("kind", KINDS)
def test_same_placeholders_as_english(lang, kind):
    english = kopia_mail.TEMPLATES["en"][kind]
    subject, body = kopia_mail.TEMPLATES[lang][kind]
    assert fields(subject) == fields(english[0])
    assert fields(body) == fields(english[1])


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("kind", KINDS)
def test_render(lang, kind):
    english = kopia_mail.TEMPLATES["en"][kind]
    values = {name: f"<{name}>" for name in fields(english[0]) + fields(english[1])}
    subject, body = kopia_mail.render(kind, lang, **values)
    assert subject and body
    assert "{" not in subject + body


@pytest.mark.parametrize("lang", LANGUAGES)
def test_never_word(lang):
    assert kopia_mail.word("never", lang)


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("key", WORDS)
def test_plain_strings_same_placeholders(lang, key):
    text = kopia_mail.TEMPLATES[lang][key]
    assert isinstance(text, str) and text
    assert fields(text) == fields(kopia_mail.TEMPLATES["en"][key])


def folders(count, **extra):
    return [dict(path=f"/f{i}", last="2026-12-01 10:00 UTC", clock_ahead=False, **extra) for i in range(count)]


def lines(text):
    return [line for line in text.splitlines() if line.startswith("- ")]


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("count, shown, more", [(1, 1, False), (10, 10, False), (12, 10, True)])
def test_folder_list_cut_at_ten(lang, count, shown, more):
    text = kopia_mail.folder_list(folders(count), lang)
    assert lines(text) == [f"- /f{i}" for i in range(shown)]
    other = kopia_mail.word("more_folders", lang).format(count=2)
    assert (other in text) is more
    assert text.splitlines()[-1] == (other if more else kopia_mail.word("folder_line", lang).format(
        path=f"/f{count - 1}", last="2026-12-01 10:00 UTC").splitlines()[-1])


def test_folder_list_keeps_the_order_given():
    given = folders(3)[::-1]
    assert lines(kopia_mail.folder_list(given, "en")) == ["- /f2", "- /f1", "- /f0"]


def test_folder_list_whole_machine_and_clock():
    text = kopia_mail.folder_list([dict(path="", last="never", clock_ahead=True)], "fr")
    assert text.splitlines() == ["- Toute la machine", "  Dernière sauvegarde : never",
                                 kopia_mail.word("clock_ahead", "fr")]


@pytest.mark.parametrize("name, shown", [
    ("/a\nBcc: x@example.org", "/a?Bcc: x@example.org"),
    ("/a\r\x00\x1b[31m", "/a???[31m"),
    ("/a\u202ebad", "/a?bad"),
    ("/a\udc80", "/a?"),
    ("/{x}/{0}", "/{x}/{0}"),
    ("/" + "x" * 300, "/" + "x" * 199),
])
def test_unsafe_names(name, shown):
    text = kopia_mail.folder_list([dict(path=name, last="never", clock_ahead=False)], "en")
    assert lines(text) == [f"- {shown}"]
    # The whole body stays one name per line, and renders as a value
    subject, body = kopia_mail.render("owner_late", "en", machine="m", host="h", folders=text)
    assert f"- {shown}" in body.splitlines()
    body.encode("utf-8")


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize("kind", ["owner_late", "admin_late"])
def test_late_mails_give_no_age(lang, kind):
    # The age of a folder enabled again or never backed up is not the age of a backup
    subject, body = kopia_mail.TEMPLATES[lang][kind]
    assert "hours" not in fields(subject) + fields(body)
