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
