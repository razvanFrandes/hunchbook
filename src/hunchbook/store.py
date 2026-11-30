"""Where everything lives, the settings, and the usage log.

Layout under the home folder (HUNCHBOOK_HOME, default ~/.hunchbook):
  lessons/me/<id>.md                  true for the user in every project
  lessons/projects/<project>/<id>.md  learned in one project, may transfer
  research/<id>/meta.json, report.md, notes/*.md
  topics/<slug>.md                    the current view of one subject
  config.json                         optional settings
  log.jsonl                           one line per event, read by `hunch stats`
"""

from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
from typing import Any, Dict, Set

from .text import STOPWORDS_EN

DEFAULTS: Dict[str, Any] = {
    # extra words to ignore when matching, e.g. the stopwords of other languages you write in
    "stopwords": [],
    # the prompt hook stays silent below these
    "hookMinScore": 4,
    "hookMinWords": 2,
    "hookMaxLessons": 3,
    "hookMaxResearch": 2,
    # research older than this is flagged as possibly stale
    "staleDays": 90,
    # topic pages must have these sections and stay under this size
    "topicSections": ["## What we know now", "## What changed", "## Open questions"],
    "topicMaxWords": 900,
}


class Refused(Exception):
    """A command declined to do something; the message says why and what to do."""


def home() -> Path:
    return Path(os.environ.get("HUNCHBOOK_HOME") or Path.home() / ".hunchbook")


def config() -> Dict[str, Any]:
    try:
        user = json.loads((home() / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        user = {}
    return {**DEFAULTS, **(user if isinstance(user, dict) else {})}


def stopwords() -> Set[str]:
    return STOPWORDS_EN | {str(w).lower() for w in config()["stopwords"]}


def today() -> str:
    return datetime.date.today().isoformat()


def log(event: str, **data: Any) -> None:
    """Best effort: a log that cannot be written never breaks a command."""
    try:
        home().mkdir(parents=True, exist_ok=True)
        row = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "event": event, **data}
        with (home() / "log.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def read_log(days: int) -> list:
    since = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat()
    rows = []
    try:
        lines = (home() / "log.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("ts", "") >= since:
            rows.append(row)
    return rows
