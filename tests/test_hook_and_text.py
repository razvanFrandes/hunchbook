import io
import json

from hunchbook import hook
from hunchbook.text import front_matter, slugify, tokens


def test_tokens_normalise_and_stem():
    assert tokens("Café TESTING tests the") == {"cafe", "testin", "tests"}
    assert "the" not in tokens("the")


def test_slugify():
    assert slugify("Ünïcode Title!") == "unicode-title"
    assert slugify("!!!", fallback="x") == "x"


def test_front_matter():
    meta, body = front_matter("---\na: 1\nb: two\n---\nbody")
    assert meta == {"a": "1", "b": "two"} and body == "body"
    assert front_matter("no header") == ({}, "no header")


def test_hook_silent_without_a_strong_match(learn, prompt):
    learn()
    assert prompt("add a dark mode toggle to settings") == ""
    assert prompt("billing") == ""  # one word is not enough


def test_hook_points_to_a_matching_lesson(learn, prompt):
    learn()
    out = prompt("the billing tests are flaky again around midnight")
    assert "hunchbook: these earlier lessons may apply" in out
    assert "- mock-the-clock-in-billing-tests:" in out


def test_hook_prefers_lessons_from_this_project(learn, prompt):
    learn(where=("--project", "other"), title="Billing clock elsewhere")
    learn(where=("--project", "shop"), title="Billing clock in shop", flags=("--new",))
    out = prompt("flaky billing tests", cwd="/work/shop")
    assert out.index("billing-clock-in-shop") < out.index("billing-clock-elsewhere")


def test_hook_never_fails(capsys):
    assert hook.main(io.StringIO("not json")) == 0
    assert hook.main(io.StringIO(json.dumps({"prompt": 42}))) == 0
    assert capsys.readouterr().out == ""


def test_hook_points_to_research_and_topics(tmp_path, run, prompt):
    report = tmp_path / "r.md"
    report.write_text("# Limits\n\nThe search API allows thirty requests per minute per key before HTTP 429.\n")
    run("file", report, "--question", "What are the search API rate limits?", "--summary", "30 rpm per key.",
        "--keywords", "rate limit, search api, 429, throttling", "--date", "2026-11-01")  # fmt: skip
    page = tmp_path / "p.md"
    page.write_text("---\ntitle: Limits\nupdated: 2026-11-02\nkeywords: rate, limit, search, api\n"
                    "sources: 2026-11-01-r\n---\n\n## What we know now\n\nx\n\n## What changed\n\nx\n\n"
                    "## Open questions\n\nx\n")  # fmt: skip
    assert run("topic-put", "limits", page)[0] == 0
    out = prompt("we keep hitting the search api rate limit")
    assert "earlier research may already cover this" in out
    assert "2026-11-01-r: 30 rpm per key." in out
    assert "Topic pages with the current view (`hunch topic <slug>`): limits" in out


def test_extra_stopwords_from_config(home, learn, prompt):
    learn()
    (home / "config.json").write_text(json.dumps({"stopwords": ["billing"]}))
    # with "billing" ignored, only "flaky" and "tests" remain: the keyword "flaky" alone is 2 points
    assert prompt("billing flaky") == ""


def test_stats_counts_hook_use(learn, prompt, run):
    learn()
    prompt("flaky billing tests at midnight")
    prompt("unrelated css change")
    out = run("stats")[1]
    assert "prompts checked:       2" in out and "pointers shown on:     1 (50%)" in out


def test_tokens_in_other_alphabets():
    assert tokens("тестирование биллинга") == {"тестир", "биллин"}
    assert tokens("node.js and c++ on utf-8") == {"node.j", "c++", "utf-8"}
