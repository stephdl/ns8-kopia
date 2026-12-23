import string

import pytest

import kopia_mail

LANGUAGES = ["en", "fr", "it", "de", "es", "pt", "pt_BR", "eu"]
KINDS = sorted(k for k, v in kopia_mail.TEMPLATES["en"].items() if isinstance(v, tuple))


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
