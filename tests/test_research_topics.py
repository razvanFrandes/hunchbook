import json

import pytest

REPORT = """# Rate limits of the search API

## Findings

The public search API allows 30 requests per minute per key, and bursts above that return HTTP 429 with a
Retry-After header that callers must honour.

Batch endpoints count as one request regardless of how many items they carry, so batching is the cheapest fix.
"""

NOTE = """# Notes

Source: the vendor's rate limit documentation page, read on the day, which states 30 requests per minute per key.
"""


@pytest.fixture
def filed(tmp_path, run):
    report = tmp_path / "rate-limits.md"
    report.write_text(REPORT)
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "sources.md").write_text(NOTE)
    code, out, err = run("file", report, "--question", "What are the search API rate limits?",
                         "--summary", "30 requests per minute per key; batch endpoints count once.",
                         "--keywords", "rate limit, search api, 429, throttling", "--notes", notes,
                         "--date", "2026-11-01")  # fmt: skip
    assert code == 0, err
    return "2026-11-01-rate-limits"


def page(sources="2026-11-01-rate-limits", extra=""):
    return f"""---
title: Search API limits
updated: 2026-11-02
keywords: rate limit, search api, 429, batching
sources: {sources}
---

## What we know now

Thirty requests per minute per key; batch endpoints count once [2026-11-01-rate-limits].{extra}

## What changed

Nothing yet.

## Open questions

Whether the limit is per key or per account.
"""


def test_file_and_show(filed, run, home):
    assert (home / "research" / filed / "notes" / "sources.md").exists()
    meta = json.loads((home / "research" / filed / "meta.json").read_text())
    assert meta["question"].startswith("What are")
    code, out, _ = run("show", filed)
    assert code == 0 and "Question: What are the search API rate limits?" in out
    assert "Batch endpoints" in run("show", filed, "--full")[1]
    assert filed in run("research")[1]


def test_file_refuses_bad_input(tmp_path, run):
    report = tmp_path / "r.md"
    report.write_text("x")
    assert run("file", report, "--question", "q", "--summary", "s", "--keywords", "a, b")[0] == 1
    assert run("file", tmp_path / "missing.md", "--question", "q", "--summary", "s", "--keywords", "a,b,c,d")[0] == 1
    assert run("file", report, "--question", "q", "--summary", "s" * 301, "--keywords", "a,b,c,d")[0] == 1


def test_file_refuses_existing_id(filed, tmp_path, run):
    report = tmp_path / "rate-limits.md"
    code, _, err = run(
        "file", report, "--question", "q", "--summary", "s", "--keywords", "a,b,c,d", "--date", "2026-11-01"
    )
    assert code == 1 and "already exists" in err


def test_find_returns_passages_with_file_and_line(filed, run):
    code, out, _ = run("find", "throttling", "429", "retry")
    assert code == 0 and "== Research" in out and "report.md:5" in out and "under: Findings" in out


def test_topic_put_validates(filed, tmp_path, run):
    bad = tmp_path / "bad.md"
    bad.write_text(page(sources="2026-01-01-unknown").replace("## Open questions", "## Later"))
    code, _, err = run("topic-put", "search-api", bad)
    assert code == 1 and "not a stored research id" in err and "missing section '## Open questions'" in err
    good = tmp_path / "good.md"
    good.write_text(page())
    code, out, _ = run("topic-put", "search-api", good)
    assert code == 0 and "created" in out
    assert "updated" in run("topic-put", "search-api", good)[1]
    assert "Search API limits" in run("topics")[1]
    assert "## What we know now" in run("topic", "search-api")[1]


def test_topic_size_limit(filed, tmp_path, run):
    big = tmp_path / "big.md"
    big.write_text(page(extra=" word" * 1000))
    code, _, err = run("topic-put", "search-api", big)
    assert code == 1 and "at most 900" in err


def test_session_source_and_bad_slug(filed, tmp_path, run):
    p = tmp_path / "p.md"
    p.write_text(page(sources="2026-11-01-rate-limits, session:2026-11-03"))
    assert run("topic-put", "Search API", p)[0] == 1
    assert run("topic-put", "search-api", p)[0] == 0


def test_check_reports_gaps(filed, tmp_path, run):
    code, out, _ = run("check")
    assert code == 1 and "no topic page uses [2026-11-01-rate-limits]" in out
    p = tmp_path / "p.md"
    p.write_text(page())
    run("topic-put", "search-api", p)
    code, out, _ = run("check")
    assert code == 0 and "cover all 1 research" in out


def test_find_shows_topics_first(filed, tmp_path, run):
    p = tmp_path / "p.md"
    p.write_text(page())
    run("topic-put", "search-api", p)
    out = run("find", "batch", "endpoints")[1]
    assert out.index("== Topic pages") < out.index("== Research")


def test_research_rm(filed, run):
    assert run("research-rm", filed)[0] == 0
    assert "No research" in run("research")[1]


def test_custom_sections_from_config(filed, home, tmp_path, run):
    (home / "config.json").write_text(json.dumps({"topicSections": ["## Now"]}))
    p = tmp_path / "p.md"
    p.write_text(page().replace("## What we know now", "## Now"))
    assert run("topic-put", "search-api", p)[0] == 0


def test_date_cannot_carry_a_path(tmp_path, home, run):
    report = tmp_path / "r.md"
    report.write_text("x")
    base = ["file", report, "--question", "q", "--summary", "s", "--keywords", "a,b,c,d", "--date"]
    for bad in ("../../escaped", "2026-13-40", "2026-1-2", "/tmp/x"):
        code, _, err = run(*base, bad)
        assert code == 1 and "YYYY-MM-DD" in err
    assert not list(tmp_path.rglob("report.md"))
    assert run(*base, "2026-11-01")[0] == 0


def test_topic_slug_cannot_leave_the_topics_folder(filed, home, tmp_path, run):
    (home / "topics").mkdir(parents=True, exist_ok=True)
    outside = home / "victim.md"
    outside.write_text("keep me")
    for command in ("topic", "topic-rm"):
        code, out, _ = run(command, "../victim")
        assert code == 1 and "keep me" not in out
    assert outside.read_text() == "keep me"
