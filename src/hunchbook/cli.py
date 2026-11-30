"""The `hunch` command."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from . import __version__, hook, lessons, research, store, topics
from .store import Refused
from .text import split_list, tokens

DESCRIPTION = """\
Memory for coding agents that stays quiet unless it has something worth saying.

Lessons are short notes with the evidence behind them. Research is finished
reports with their sources and date; topic pages hold the current view of a
subject. Nothing is loaded into the agent's context up front: the prompt hook
prints at most a few one-line pointers, and only on a strong match.
"""
HYPOTHESIS = "Treat it as a hypothesis and check it against what is in front of you."


def _print_passages(title: str, rows: list, chars: int) -> None:
    if not rows:
        return
    print(title + "\n")
    for p in rows:
        text = " ".join(p.text.split())
        text = text if len(text) <= chars else text[:chars].rsplit(" ", 1)[0] + " ..."
        under = f"  under: {p.heading}" if p.heading else ""
        print(f"{p.label}\n  {p.path}:{p.line}{under}\n  {text}\n")


def _print_lessons(found: list) -> None:
    if not found:
        return
    print("== Lessons\n")
    for x in found:
        print(f"{x.summary()}\n    when: {x.get('cue')}")
    print()


def cmd_find(a) -> int:
    words = " ".join(a.words)
    q = tokens(words, store.stopwords())
    if not q:
        raise Refused("give a few content words to search for.")
    found = lessons.search(words, a.limit)
    topic_rows = [p for t in topics.all_topics() for p in research.passages(t.label(), [t.path])]
    pages = research.rank(topic_rows, q, a.topics)
    hits = research.search(q, a.n)
    store.log("find", words=words, lessons=len(found), topics=len(pages), hits=len(hits))
    if not (found or pages or hits):
        print("Nothing matches. Try other words, or the words the notes were written in.")
        return 1
    _print_lessons(found)
    _print_passages("== Topic pages: the current view. `hunch topic <slug>` prints a whole page.", pages, a.chars)
    _print_passages("== Research: what was found on a date, with the sources.", hits, a.chars)
    print(f"Open a lesson with `hunch show <id>`. {HYPOTHESIS}")
    return 0


def cmd_show(a) -> int:
    try:
        x = lessons.by_id(a.id)
    except Refused:
        return _show_research(a)
    store.log("show", ids=[x.id])
    print(x.path.read_text(encoding="utf-8").rstrip())
    print(f"\n(If this held up, run `hunch confirm {x.id}`. If it is wrong now, `hunch forget {x.id}` "
          f"or replace it with `hunch learn --replace {x.id} ...`.)")  # fmt: skip
    return 0


def _show_research(a) -> int:
    e = research.by_id(a.id)
    print(f"{e.label()}\nQuestion: {e.get('question')}\nSummary: {e.get('summary')}\nKeywords: {e.get('keywords')}")
    for path in e.files():
        print(f"  {path}")
    if a.full:
        print("\n" + (e.folder / "report.md").read_text(encoding="utf-8", errors="replace"))
    return 0


def cmd_list(a) -> int:
    found = lessons.all_lessons()
    print("\n".join(x.summary() for x in found) if found else "No lessons yet.")
    return 0


def cmd_learn(a) -> int:
    draft = lessons.Draft(
        title=a.title.strip(), cue=a.cue.strip(), lesson=a.lesson.strip(), evidence=a.evidence.strip(),
        keywords=split_list(a.keywords), project=a.project, me=a.me, confidence=a.confidence,
    )  # fmt: skip
    path, replaced = lessons.add(draft, replace=a.replace, new=a.new)
    print(f"Saved {path}" + (f" (replaced {replaced})" if replaced else ""))
    return 0


def cmd_confirm(a) -> int:
    lessons.confirm(a.id)
    print(f"Confirmed {a.id} on {store.today()}.")
    return 0


def cmd_forget(a) -> int:
    lessons.forget(a.id)
    print(f"Forgot {a.id}.")
    return 0


def cmd_review(a) -> int:
    old, total = lessons.stale(a.days), len(lessons.all_lessons())
    if not old:
        print(f"{total} lessons, none unconfirmed for more than {a.days} days.")
        return 0
    print(f"{len(old)} of {total} lessons not confirmed in {a.days} days:\n")
    for x in old:
        print(f"{x.summary()}\n    when: {x.get('cue')}")
    print("\nKeep one with `hunch confirm <id>`, drop one with `hunch forget <id>`.")
    return 0


def cmd_file(a) -> int:
    filing = research.Filing(
        report=Path(a.report).expanduser(), question=a.question, summary=a.summary, keywords=split_list(a.keywords),
        notes=Path(a.notes).expanduser() if a.notes else None, title=a.title, date=a.date,
    )  # fmt: skip
    entry_id, copied = research.add(filing)
    print(f"Filed [{entry_id}] with {copied} note files.")
    print("Now bring the topic pages up to date: `hunch topics`, `hunch topic <slug>`, "
          "`hunch topic-put <slug> <file.md>`. `hunch check` shows what no page covers yet.")  # fmt: skip
    return 0


def cmd_research(a) -> int:
    found = research.entries()
    print("\n".join(f"{e.label()}\n    {e.get('summary')}" for e in found) if found else "No research filed yet.")
    return 0


def cmd_research_rm(a) -> int:
    research.remove(a.id)
    print(f"Removed [{a.id}].")
    return 0


def cmd_topics(a) -> int:
    found = topics.all_topics()
    for t in found:
        print(f"[{t.slug}] {t.get('title')} (updated {t.get('updated')}; from {len(t.sources)} sources)")
    if not found:
        print("No topic pages yet.")
    return 0


def cmd_topic(a) -> int:
    print(topics.page(a.slug).read_text(encoding="utf-8", errors="replace").rstrip())
    return 0


def cmd_topic_put(a) -> int:
    existed, words = topics.put(a.slug, Path(a.file).expanduser())
    print(f"Topic page [{a.slug}] {'updated' if existed else 'created'} ({words} words).")
    return 0


def cmd_topic_rm(a) -> int:
    topics.remove(a.slug)
    print(f"Topic page [{a.slug}] removed.")
    return 0


def cmd_check(a) -> int:
    gaps = topics.gaps()
    if gaps:
        print("\n".join(f"- {g}" for g in gaps))
        return 1
    print(f"{len(topics.all_topics())} topic pages cover all {len(research.entries())} research.")
    return 0


def cmd_stats(a) -> int:
    rows = store.read_log(a.days)
    count = lambda ev: sum(1 for r in rows if r.get("event") == ev)  # noqa: E731
    hooks = [r for r in rows if r.get("event") == "hook"]
    spoke = sum(1 for r in hooks if r.get("ids") or r.get("research"))
    print(f"Last {a.days} days: {len(lessons.all_lessons())} lessons, {len(research.entries())} research, "
          f"{len(topics.all_topics())} topic pages")  # fmt: skip
    print(f"  prompts checked:       {len(hooks)}")
    print(f"  pointers shown on:     {spoke}" + (f" ({100 * spoke // len(hooks)}%)" if hooks else ""))
    print(f"  searches:              {count('find')}")
    print(f"  lessons opened:        {count('show')}")
    print(f"  learned / forgotten:   {count('learn')} / {count('forget')}")
    print(f"  research filed:        {count('file')}")
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="hunch", description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--version", action="version", version=f"hunchbook {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="COMMAND")

    s = sub.add_parser("find", help="search lessons, topic pages and research")
    s.add_argument("words", nargs="+")
    s.add_argument("--limit", type=int, default=5, help="lessons shown (default 5)")
    s.add_argument("-n", type=int, default=5, help="research passages shown (default 5)")
    s.add_argument("--topics", type=int, default=2, help="topic passages shown (default 2)")
    s.add_argument("--chars", type=int, default=400, help="characters per passage (default 400)")
    s.set_defaults(func=cmd_find)

    s = sub.add_parser("show", help="print one lesson, or one research entry")
    s.add_argument("id")
    s.add_argument("--full", action="store_true", help="for research: also print the report")
    s.set_defaults(func=cmd_show)

    sub.add_parser("list", help="one line per lesson").set_defaults(func=cmd_list)

    s = sub.add_parser("learn", help="save a lesson; refused if incomplete, too long or a duplicate")
    s.add_argument("--title", required=True, help=f"short name, up to {lessons.MAX_TITLE} characters")
    s.add_argument("--cue", required=True, help="the shape of situation it applies to, so it can fire elsewhere")
    s.add_argument("--lesson", required=True, help="what to do, stated so it can be applied and checked")
    s.add_argument("--evidence", required=True, help="what was observed that supports it")
    s.add_argument("--keywords", required=True, help="3-10 comma-separated words a prompt would contain")
    s.add_argument("--project", help="the project it was learned in")
    s.add_argument("--me", action="store_true", help="about the user, true in every project")
    s.add_argument("--confidence", choices=("high", "medium", "low"), default="medium")
    s.add_argument("--replace", metavar="ID", help="overwrite this existing lesson")
    s.add_argument("--new", action="store_true", help="save even though similar lessons exist")
    s.set_defaults(func=cmd_learn)

    for name, fn, text in (("confirm", cmd_confirm, "mark a lesson as still true today"),
                           ("forget", cmd_forget, "delete a lesson")):  # fmt: skip
        s = sub.add_parser(name, help=text)
        s.add_argument("id")
        s.set_defaults(func=fn)

    s = sub.add_parser("review", help="lessons not confirmed for a while")
    s.add_argument("--days", type=int, default=60)
    s.set_defaults(func=cmd_review)

    s = sub.add_parser("file", help="store a finished research report and its notes")
    s.add_argument("report", help="the finished report (.md)")
    s.add_argument("--question", required=True, help="the question it answers, in full")
    s.add_argument("--summary", required=True, help="one or two sentences: what it found")
    s.add_argument("--keywords", required=True, help="at least 4, comma separated, in every language you search in")
    s.add_argument("--notes", help="folder of working notes (.md) with the sources")
    s.add_argument("--title", help="defaults to the report's file name")
    s.add_argument("--date", help="YYYY-MM-DD it was done; defaults to today")
    s.set_defaults(func=cmd_file)

    sub.add_parser("research", help="list filed research").set_defaults(func=cmd_research)
    s = sub.add_parser("research-rm", help="delete one research entry")
    s.add_argument("id")
    s.set_defaults(func=cmd_research_rm)

    sub.add_parser("topics", help="list topic pages").set_defaults(func=cmd_topics)
    s = sub.add_parser("topic", help="print one topic page")
    s.add_argument("slug")
    s.set_defaults(func=cmd_topic)
    s = sub.add_parser("topic-put", help="save a new or rewritten topic page; checked first")
    s.add_argument("slug")
    s.add_argument("file")
    s.set_defaults(func=cmd_topic_put)
    s = sub.add_parser("topic-rm", help="delete a topic page")
    s.add_argument("slug")
    s.set_defaults(func=cmd_topic_rm)
    sub.add_parser("check", help="research no topic page covers yet").set_defaults(func=cmd_check)

    s = sub.add_parser("stats", help="how the notebook was used")
    s.add_argument("--days", type=int, default=7)
    s.set_defaults(func=cmd_stats)
    sub.add_parser("hook", help="prompt hook: reads the hook JSON on stdin").set_defaults(func=lambda a: hook.main())
    return p


def main(argv: List[str] | None = None) -> int:
    p = parser()
    a = p.parse_args(argv)
    if not getattr(a, "func", None):
        p.print_help()
        return 0
    try:
        return a.func(a)
    except Refused as e:
        sys.stderr.write(f"hunch: {e}\n")
        return 1
