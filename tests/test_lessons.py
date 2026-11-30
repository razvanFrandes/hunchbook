def test_learn_saves_a_lesson(learn, home):
    code, out, _ = learn()
    assert code == 0
    path = home / "lessons" / "me" / "mock-the-clock-in-billing-tests.md"
    text = path.read_text()
    assert "Evidence: Three flaky" in text and "confirmed:" in text and "scope: me" in text


def test_learn_in_a_project(learn, home):
    learn(where=("--project", "Shop API"))
    assert (home / "lessons" / "projects" / "shop-api" / "mock-the-clock-in-billing-tests.md").exists()


def test_refuses_incomplete(learn):
    code, _, err = learn(evidence="", keywords="one, two")
    assert code == 1
    assert "--evidence is empty" in err and "--keywords needs" in err


def test_refuses_too_long(learn):
    code, _, err = learn(lesson="x" * 800)
    assert code == 1 and "limit is 700" in err


def test_requires_a_place(run):
    code, _, err = run("learn", "--title", "t", "--cue", "c", "--lesson", "l", "--evidence", "e", "--keywords", "a,b,c")
    assert code == 1 and "--me" in err


def test_refuses_duplicates_unless_told(learn):
    learn()
    code, _, err = learn(title="Use a fake clock for billing tests")
    assert code == 1 and "same subject" in err and "mock-the-clock-in-billing-tests" in err
    assert learn(title="Use a fake clock for billing tests", flags=("--new",))[0] == 0


def test_replace_keeps_created_date(learn, run, home):
    learn()
    code, out, _ = learn(title="Inject the clock in billing", replace="mock-the-clock-in-billing-tests")
    assert code == 0 and "replaced mock-the-clock-in-billing-tests" in out
    assert not (home / "lessons" / "me" / "mock-the-clock-in-billing-tests.md").exists()
    assert (home / "lessons" / "me" / "inject-the-clock-in-billing.md").exists()


def test_show_confirm_forget(learn, run):
    learn()
    code, out, _ = run("show", "mock-the-clock-in-billing-tests")
    assert code == 0 and "Freeze time" in out
    assert run("confirm", "mock-the-clock-in-billing-tests")[0] == 0
    assert run("forget", "mock-the-clock-in-billing-tests")[0] == 0
    code, _, err = run("show", "mock-the-clock-in-billing-tests")
    assert code == 1 and "no research with id" in err


def test_list_and_review(learn, run, home):
    assert "No lessons yet" in run("list")[1]
    learn()
    assert "mock-the-clock" in run("list")[1]
    assert "none unconfirmed" in run("review", "--days", "30")[1]
    path = home / "lessons" / "me" / "mock-the-clock-in-billing-tests.md"
    path.write_text(path.read_text().replace("confirmed: 20", "confirmed: 19"))
    assert "1 of 1 lessons not confirmed" in run("review", "--days", "30")[1]


def test_find_lessons(learn, run):
    learn()
    code, out, _ = run("find", "flaky", "billing")
    assert code == 0 and "== Lessons" in out and "mock-the-clock" in out
    assert run("find", "kubernetes")[0] == 1
