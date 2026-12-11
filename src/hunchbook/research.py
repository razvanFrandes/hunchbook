"""Research: finished reports with the notes and sources behind them, plus passage search.

A report is the record of what was found on a date and is never edited. Topic pages
(topics.py) hold the current view and say which research replaced what.
"""

from __future__ import annotations

import datetime
import json
import re
import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List, NamedTuple, Set, Tuple

from . import store
from .store import Refused
from .text import slugify, tokens

MIN_KEYWORDS = 4
MAX_SUMMARY = 300
MIN_PASSAGE_WORDS = 8


class Entry:
    def __init__(self, folder: Path):
        self.folder = folder
        self.id = folder.name
        try:
            self.meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.meta = {}

    def get(self, key: str) -> str:
        return str(self.meta.get(key, ""))

    @property
    def age_days(self) -> int:
        try:
            return (datetime.date.today() - datetime.date.fromisoformat(self.get("date"))).days
        except ValueError:
            return 0

    @property
    def stamp(self) -> str:
        limit = int(store.config()["staleDays"])
        old = f", {self.age_days} days old: re-check anything that moves fast" if self.age_days > limit else ""
        return f"{self.get('date')}{old}"

    def label(self) -> str:
        return f"[{self.id}] {self.get('title')} ({self.stamp})"

    def files(self) -> List[Path]:
        report = self.folder / "report.md"
        return ([report] if report.is_file() else []) + sorted(self.folder.glob("notes/*.md"))


def root() -> Path:
    return store.home() / "research"


def entries() -> List[Entry]:
    r = root()
    if not r.is_dir():
        return []
    return [Entry(p) for p in sorted(r.iterdir()) if (p / "meta.json").is_file()]


def by_id(entry_id: str) -> Entry:
    for entry in entries():
        if entry.id == entry_id:
            return entry
    raise Refused(f"no research with id '{entry_id}'. Run `hunch research`.")


# passages and ranking ------------------------------------------------------------


class Passage(NamedTuple):
    label: str
    path: Path
    line: int
    heading: str
    text: str


def blocks(path: Path) -> Iterator[Tuple[int, str, str]]:
    """(line, heading, paragraph) for every paragraph long enough to be a claim."""
    heading, line_no = "", 1
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8", errors="replace")):
        start = line_no
        line_no += block.count("\n") + 2
        block = block.strip()
        if not block:
            continue
        if block.startswith("#"):
            heading = block.splitlines()[0].lstrip("# ").strip()
        if len(block.split()) >= MIN_PASSAGE_WORDS and not (block.startswith("#") and "\n" not in block):
            yield start, heading, block


def passages(label: str, paths: List[Path]) -> List[Passage]:
    return [Passage(label, p, line, h, b) for p in paths for line, h, b in blocks(p)]


def _fts_rank(rows: List[Passage], q: Set[str], n: int) -> List[Passage] | None:
    try:
        db = sqlite3.connect(":memory:")
        db.execute("create virtual table t using fts5(body, tokenize='unicode61 remove_diacritics 2')")
    except sqlite3.OperationalError:
        return None  # this Python's SQLite has no FTS5
    db.executemany(
        "insert into t(rowid, body) values (?, ?)", [(i, r.heading + "\n" + r.text) for i, r in enumerate(rows)]
    )
    match = " OR ".join(f'"{t}"*' for t in sorted(q))
    found = db.execute("select rowid from t where t match ? order by bm25(t) limit ?", (match, n))
    return [rows[r[0]] for r in found]


def rank(rows: List[Passage], q: Set[str], n: int) -> List[Passage]:
    """Best n passages: BM25 through SQLite FTS5, or plain word overlap where FTS5 is missing."""
    if not rows or not q:
        return []
    ranked = _fts_rank(rows, q, n)
    if ranked is not None:
        return ranked
    stop = store.stopwords()
    scored = [(len(q & tokens(r.heading + " " + r.text, stop)), i) for i, r in enumerate(rows)]
    return [rows[i] for s, i in sorted(scored, key=lambda x: (-x[0], x[1])) if s][:n]


def search(q: Set[str], n: int, only: str | None = None) -> List[Passage]:
    rows: List[Passage] = []
    for entry in entries():
        if only and entry.id != only:
            continue
        rows += passages(entry.label(), entry.files())
    return rank(rows, q, n)


# storing ----------------------------------------------------------------------


@dataclass
class Filing:
    """A finished report on its way onto the shelf."""

    report: Path
    question: str
    summary: str
    keywords: List[str]
    notes: Path | None = None
    title: str | None = None
    date: str | None = None

    def problems(self) -> List[str]:
        checks = [
            (not self.report.is_file(), f"no such report file: {self.report}"),
            (len(self.keywords) < MIN_KEYWORDS,
             f"give at least {MIN_KEYWORDS} keywords, comma separated, in every language you search in."),
            (len(self.summary) > MAX_SUMMARY,
             f"the summary is at most {MAX_SUMMARY} characters: one or two sentences."),
            (self.notes is not None and not self.notes.is_dir(), f"no such notes folder: {self.notes}"),
            (self.date is not None and not _is_date(self.date), "--date must be a real day written YYYY-MM-DD."),
        ]  # fmt: skip
        return [message for failed, message in checks if failed]

    @property
    def id(self) -> str:
        title = self.title or self.report.stem
        return f"{self.date or store.today()}-{slugify(title, limit=50, fallback='research')}"


def _is_date(value: str) -> bool:
    """The date starts the folder name, so anything but YYYY-MM-DD is refused."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _copy_notes(src: Path | None, dest: Path) -> int:
    paths = sorted(src.glob("*.md")) if src else []
    for path in paths:
        shutil.copy2(path, dest / path.name)
    return len(paths)


def add(f: Filing) -> Tuple[str, int]:
    """Store a finished report and its notes. Returns (id, number of note files copied)."""
    issues = f.problems()
    if issues:
        raise Refused("not filed.\n- " + "\n- ".join(issues))
    folder = root() / f.id
    if folder.exists():
        raise Refused(f"'{f.id}' already exists. Remove it first with `hunch research-rm {f.id}`.")
    (folder / "notes").mkdir(parents=True)
    shutil.copy2(f.report, folder / "report.md")
    copied = _copy_notes(f.notes, folder / "notes")
    meta = {"title": f.title or f.report.stem, "question": f.question, "date": f.date or store.today(),
            "keywords": ", ".join(f.keywords), "summary": f.summary}  # fmt: skip
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    store.log("file", id=f.id, notes=copied)
    return f.id, copied


def remove(entry_id: str) -> None:
    entry = by_id(entry_id)
    shutil.rmtree(entry.folder)
    store.log("research-rm", id=entry.id)
