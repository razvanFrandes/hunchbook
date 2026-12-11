"""Topic pages: the current view of one subject, rewritten after each new research.

A page cites the research it is built from, so a reader can always go back to the dated
reports, and its "What changed" section says what newer research replaced.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple

from . import research, store
from .store import Refused
from .text import front_matter, split_list

FIELDS = ("title", "updated", "keywords", "sources")
SESSION_SOURCE = re.compile(r"session:\d{4}-\d{2}-\d{2}")  # knowledge from a working session, not a report


class Topic:
    def __init__(self, path: Path):
        self.path = path
        self.slug = path.stem
        self.meta, self.body = front_matter(path.read_text(encoding="utf-8", errors="replace"))

    def get(self, key: str) -> str:
        return self.meta.get(key, "")

    @property
    def sources(self) -> List[str]:
        return split_list(self.get("sources"))

    def label(self) -> str:
        return f"[topic {self.slug}] {self.get('title')} (updated {self.get('updated')})"


def root() -> Path:
    return store.home() / "topics"


def all_topics() -> List[Topic]:
    r = root()
    return [Topic(p) for p in sorted(r.glob("*.md"))] if r.is_dir() else []


SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def _checked(slug: str) -> str:
    """A slug becomes a file name, so it may not carry a path."""
    if not SLUG.fullmatch(slug):
        raise Refused("the slug is lowercase words joined by hyphens, ASCII only.")
    return slug


def page(slug: str) -> Path:
    _checked(slug)
    path = root() / f"{slug}.md"
    if not path.is_file():
        raise Refused(f"no topic page '{slug}'. Run `hunch topics`.")
    return path


def _source_problems(meta: dict, body: str, known: set) -> List[str]:
    out = []
    for source in split_list(meta.get("sources", "")):
        if source not in known and not SESSION_SOURCE.fullmatch(source):
            out.append(f"source '{source}' is not a stored research id (`hunch research`) nor session:YYYY-MM-DD")
    for ref in set(re.findall(r"\[(\d{4}-\d{2}-\d{2}-[a-z0-9-]+)\]", body)):
        if ref not in known:
            out.append(f"the page cites [{ref}], which is not a stored research id")
    return out


def problems(text: str) -> Tuple[List[str], int]:
    """Everything wrong with a page before it is saved, and its word count."""
    cfg = store.config()
    meta, body = front_matter(text)
    out = [f"missing field '{f}' in the header" for f in FIELDS if not meta.get(f)]
    if meta.get("updated") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta["updated"]):
        out.append("'updated' must be YYYY-MM-DD")
    if len(split_list(meta.get("keywords", ""))) < research.MIN_KEYWORDS:
        out.append(f"at least {research.MIN_KEYWORDS} keywords")
    out += [f"missing section '{h}'" for h in cfg["topicSections"] if h not in body]
    out += _source_problems(meta, body, {e.id for e in research.entries()})
    words = len(body.split())
    if words > int(cfg["topicMaxWords"]):
        out.append(f"{words} words; a topic page holds at most {cfg['topicMaxWords']}. "
                   "Split the subject or leave detail to the reports.")  # fmt: skip
    return out, words


def put(slug: str, src: Path) -> Tuple[bool, int]:
    """Save a page from a file. Returns (existed before, word count)."""
    if not src.is_file():
        raise Refused(f"no such file: {src}")
    _checked(slug)
    text = src.read_text(encoding="utf-8")
    issues, words = problems(text)
    if issues:
        raise Refused("page not saved:\n- " + "\n- ".join(issues))
    root().mkdir(parents=True, exist_ok=True)
    target = root() / f"{slug}.md"
    existed = target.exists()
    target.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
    store.log("topic-put", slug=slug, words=words)
    return existed, words


def remove(slug: str) -> None:
    page(slug).unlink()
    store.log("topic-rm", slug=slug)


def gaps() -> List[str]:
    """Research no page uses, pages older than their newest research, and sources that vanished."""
    found, pages = research.entries(), all_topics()
    cited = {s for t in pages for s in t.sources}
    dates = {e.id: e.get("date") for e in found}
    out = [f"no topic page uses [{e.id}] ({e.get('title')})" for e in found if e.id not in cited]
    for t in pages:
        newest = max([dates.get(s, "") for s in t.sources] or [""])
        if newest > t.get("updated"):
            out.append(f"topic [{t.slug}] was updated {t.get('updated')}, before its newest research ({newest})")
        out += [f"topic [{t.slug}] names [{s}], which is no longer stored"
                for s in t.sources if s not in dates and not s.startswith("session:")]  # fmt: skip
    return out
