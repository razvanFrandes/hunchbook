"""Lessons: small, checked notes about what works, each with the evidence behind it."""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Set, Tuple

from . import store
from .store import Refused
from .text import front_matter, slugify, tokens

MAX_TITLE, MAX_CUE, MAX_LESSON, MAX_EVIDENCE = 80, 200, 700, 300
MIN_KEYWORDS, MAX_KEYWORDS = 3, 10
DUPLICATE_OVERLAP = 0.5  # share of words two lessons may share before the second is refused
FIELDS = ("title", "cue", "keywords", "scope", "project", "created", "confirmed", "confidence")


class Lesson:
    def __init__(self, path: Path):
        self.path = path
        self.id = path.stem
        self.meta, self.body = front_matter(path.read_text(encoding="utf-8", errors="replace"))

    def get(self, key: str) -> str:
        return self.meta.get(key, "")

    @property
    def where(self) -> str:
        return self.get("project") or "me"

    def summary(self) -> str:
        return f"[{self.id}] {self.get('title')} ({self.where}, confirmed {self.get('confirmed')})"

    def words(self, with_body: bool = False) -> Tuple[Set[str], Set[str]]:
        """(keyword words, title and cue words), optionally with the body."""
        stop = store.stopwords()
        text = " ".join((self.get("title"), self.get("cue"), self.body if with_body else ""))
        return tokens(self.get("keywords"), stop), tokens(text, stop)


def root() -> Path:
    return store.home() / "lessons"


def all_lessons() -> List[Lesson]:
    r = root()
    if not r.is_dir():
        return []
    return [Lesson(p) for p in sorted(r.glob("me/*.md")) + sorted(r.glob("projects/*/*.md"))]


def by_id(lesson_id: str) -> Lesson:
    for lesson in all_lessons():
        if lesson.id == lesson_id:
            return lesson
    raise Refused(f"no lesson with id '{lesson_id}'. Run `hunch list`.")


def score(query: Set[str], lesson: Lesson, with_body: bool = False) -> Tuple[int, int]:
    """(points, words matched). A keyword hit counts twice; a title or cue hit once."""
    keywords, text = lesson.words(with_body)
    hit = query & (keywords | text)
    return 2 * len(hit & keywords) + len(hit - keywords), len(hit)


def search(query_text: str, limit: int = 5) -> List[Lesson]:
    q = tokens(query_text, store.stopwords())
    ranked = []
    for lesson in all_lessons():
        points, hits = score(q, lesson, with_body=True)
        if hits:
            ranked.append((-points, lesson.id, lesson))
    return [r[2] for r in sorted(ranked)[:limit]]


@dataclass
class Draft:
    title: str
    cue: str
    lesson: str
    evidence: str
    keywords: List[str]
    project: str | None = None
    me: bool = False
    confidence: str = "medium"


def problems(d: Draft) -> List[str]:
    out = []
    for name, value, limit in (("title", d.title, MAX_TITLE), ("cue", d.cue, MAX_CUE),
                               ("lesson", d.lesson, MAX_LESSON), ("evidence", d.evidence, MAX_EVIDENCE)):  # fmt: skip
        if not value:
            out.append(f"--{name} is empty.")
        elif len(value) > limit:
            out.append(f"--{name} is {len(value)} characters; the limit is {limit}. Cut it down.")
    if not MIN_KEYWORDS <= len(d.keywords) <= MAX_KEYWORDS:
        out.append(f"--keywords needs {MIN_KEYWORDS} to {MAX_KEYWORDS} comma-separated words: technical names, "
                   "plus the words a person would type, in every language they use.")  # fmt: skip
    if d.project and d.me:
        out.append("Use --project or --me, not both.")
    if not d.project and not d.me:
        out.append("Say where it belongs: --me (true for the user everywhere) or --project <name>.")
    return out


def similar(d: Draft, skip: str | None = None) -> List[Lesson]:
    stop = store.stopwords()
    mine = tokens(" ".join((d.title, d.cue, " ".join(d.keywords))), stop)
    found = []
    for lesson in all_lessons():
        if lesson.id == skip:
            continue
        theirs = tokens(" ".join((lesson.get("title"), lesson.get("cue"), lesson.get("keywords"))), stop)
        if mine and theirs and len(mine & theirs) / min(len(mine), len(theirs)) >= DUPLICATE_OVERLAP:
            found.append(lesson)
    return found


def render(meta: Dict[str, str], lesson: str, evidence: str) -> str:
    lines = ["---"] + [f"{k}: {meta[k]}" for k in FIELDS if meta.get(k)] + ["---", ""]
    return "\n".join(lines + [lesson.strip(), "", f"Evidence: {evidence.strip()}", ""])


def _refuse_duplicates(d: Draft, replaced: Lesson | None) -> None:
    dupes = similar(d, skip=replaced.id if replaced else None)
    if not dupes:
        return
    listing = "\n".join(f"  {x.summary()}\n      when: {x.get('cue')}" for x in dupes)
    raise Refused(
        f"not saved. These lessons look like the same subject:\n{listing}\n\n"
        "Two lessons that disagree are worse than none. Read them (`hunch show <id>`), then rerun with "
        "--replace <id> to overwrite the outdated one, or with --new if this really is a different subject."
    )


def _target(d: Draft) -> Tuple[Path, str]:
    """(file path, project slug) where this lesson belongs."""
    project = "" if d.me else slugify(d.project or "", fallback="project")
    folder = root() / "me" if d.me else root() / "projects" / project
    return folder / f"{slugify(d.title, fallback='lesson')}.md", project


def _meta(d: Draft, project: str, created: str) -> Dict[str, str]:
    return {
        "title": d.title, "cue": d.cue, "keywords": ", ".join(d.keywords), "scope": "me" if d.me else "project",
        "project": project, "created": created, "confirmed": store.today(), "confidence": d.confidence,
    }  # fmt: skip


def add(d: Draft, replace: str | None = None, new: bool = False) -> Tuple[Path, str | None]:
    """Save a lesson. Refuses incomplete, oversized or duplicate lessons. Returns (path, replaced id)."""
    issues = problems(d)
    if issues:
        raise Refused("not saved.\n- " + "\n- ".join(issues))
    old = by_id(replace) if replace else None
    if not new:
        _refuse_duplicates(d, old)
    path, project = _target(d)
    same_file = old is not None and old.path == path
    if path.exists() and not same_file:
        raise Refused(f"not saved. '{path.stem}' already exists; rerun with --replace {path.stem} or retitle it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    if old is not None and not same_file:
        old.path.unlink()
    created = old.get("created") if old else store.today()
    path.write_text(render(_meta(d, project, created), d.lesson, d.evidence), encoding="utf-8")
    store.log("learn", ids=[path.stem], replaced=old.id if old else None)
    return path, old.id if old else None


def confirm(lesson_id: str) -> None:
    lesson = by_id(lesson_id)
    text = lesson.path.read_text(encoding="utf-8")
    text, count = re.subn(r"(?m)^confirmed:.*$", f"confirmed: {store.today()}", text, count=1)
    if not count:
        raise Refused(f"{lesson.path} has no 'confirmed' line.")
    lesson.path.write_text(text, encoding="utf-8")
    store.log("confirm", ids=[lesson.id])


def forget(lesson_id: str) -> None:
    lesson = by_id(lesson_id)
    lesson.path.unlink()
    store.log("forget", ids=[lesson.id])


def stale(days: int) -> List[Lesson]:
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    return sorted(
        (x for x in all_lessons() if (x.get("confirmed") or "0000") < cutoff), key=lambda x: x.get("confirmed")
    )
