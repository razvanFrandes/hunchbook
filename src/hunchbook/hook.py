"""The prompt hook (Claude Code UserPromptSubmit, Codex user_prompt_submit).

It reads the hook JSON on stdin and prints a few one-line pointers, only on a strong match.
Printed text is added to the agent's context; silence adds nothing. It must never fail or
block the prompt, so every error is swallowed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List, Set, Tuple

from . import lessons, research, store, topics
from .text import slugify, tokens


def project_of(cwd: str) -> str:
    return slugify(Path(cwd).name, fallback="") if cwd else ""


def lesson_pointers(q: Set[str], here: str, cfg: dict) -> Tuple[List[str], int, List[str]]:
    ranked = []
    for lesson in lessons.all_lessons():
        points, hits = lessons.score(q, lesson)
        if points:
            bonus = 1 if here and lesson.get("project") == here else 0
            ranked.append((points + bonus, hits, lesson))
    ranked.sort(key=lambda r: (-r[0], r[2].id))
    best = ranked[0][0] if ranked else 0
    strong = [r for r in ranked if r[0] >= cfg["hookMinScore"] and r[1] >= cfg["hookMinWords"]]
    shown = [x for _, _, x in strong[: cfg["hookMaxLessons"]]]
    lines = [f"- {x.id}: {x.get('cue')} ({x.where}, confirmed {x.get('confirmed')})" for x in shown]
    return lines, best, [x.id for x in shown]


def research_pointers(q: Set[str], cfg: dict) -> Tuple[List[str], List[str]]:
    stop = store.stopwords()
    ranked = []
    for entry in research.entries():
        keywords = tokens(entry.get("keywords"), stop)
        hit = q & (keywords | tokens(entry.get("title") + " " + entry.get("question"), stop))
        points = 2 * len(hit & keywords) + len(hit - keywords)
        if points >= cfg["hookMinScore"] and len(hit) >= cfg["hookMinWords"]:
            ranked.append((-points, entry.id, entry))
    strong = [r[2] for r in sorted(ranked)[: cfg["hookMaxResearch"]]]
    ids = {e.id for e in strong}
    pages = [t.slug for t in topics.all_topics() if ids & set(t.sources)][:4]
    return [f"- {e.id}: {e.get('summary')} ({e.stamp})" for e in strong], pages


def respond(payload: dict) -> str:
    """The text to add to the agent's context for this prompt; empty when nothing fits."""
    cfg = store.config()
    q = tokens(str(payload.get("prompt") or ""), store.stopwords())
    here = project_of(str(payload.get("cwd") or ""))
    if not q:
        store.log("hook", best=0, ids=[], project=here)
        return ""
    lesson_lines, best, ids = lesson_pointers(q, here, cfg)
    research_lines, pages = research_pointers(q, cfg)
    store.log("hook", best=best, ids=ids, research=len(research_lines), project=here)
    out = []
    if lesson_lines:
        out.append("hunchbook: these earlier lessons may apply. Open one with `hunch show <id>` only if it fits "
                   "what was asked; treat it as a hypothesis, not a fact.")  # fmt: skip
        out += lesson_lines
    if research_lines:
        out.append("hunchbook: earlier research may already cover this. Run `hunch find <words>` first and "
                   "research only what is missing or out of date.")  # fmt: skip
        out += research_lines
        if pages:
            out.append("Topic pages with the current view (`hunch topic <slug>`): " + ", ".join(pages))
    return "\n".join(out)


def main(stdin=sys.stdin) -> int:
    try:
        text = respond(json.loads(stdin.read() or "{}"))
        if text:
            print(text)
    except Exception:  # noqa: BLE001 - a broken notebook must never break the user's prompt
        pass
    return 0
