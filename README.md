# hunchbook

[![ci](https://github.com/razvanFrandes/hunchbook/actions/workflows/ci.yml/badge.svg)](https://github.com/razvanFrandes/hunchbook/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.9%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

**Memory for coding agents that stays quiet unless it has something worth saying.**

Coding agents forget everything between sessions. The usual fix is to load a big memory file into every prompt, which costs tokens and buries the one note that mattered. hunchbook does the opposite: nothing is loaded up front. On each prompt a hook checks your notes and prints **at most a few one-line pointers, only on a strong match**. Most prompts get silence. The agent opens a note only when it decides the note fits.

![A prompt about flaky billing tests makes the hook point to an earlier lesson; an unrelated prompt gets nothing](demo/demo.gif)

## Two kinds of memory

**Lessons** are short notes about what works, each with the evidence behind it:

```sh
hunch learn --title "Mock the clock in billing tests" \
  --cue "writing tests for billing code that depends on the current date" \
  --lesson "Pass a fake clock in; never call now() inside billing logic." \
  --evidence "Three billing tests failed at midnight UTC on 2026-11-02." \
  --keywords "billing, clock, flaky, timezone, tests" --project shop
```

- **Refused without evidence**, or when it is too long to read at a glance.
- **Refused when it duplicates** an existing lesson: two notes that disagree are worse than none. You replace the old one (`--replace`) or say it is new (`--new`).
- **The cue describes the situation, not the fix**, so a lesson learned in one project can fire in another.
- **Every lesson has a confirmed date.** `hunch review` lists the ones nobody has checked in a while.

**Research** is finished reports with the notes and sources behind them, plus **topic pages** with the current view of a subject:

```sh
hunch file report.md --notes notes/ --question "What are the search API rate limits?" \
  --summary "30 requests per minute per key; batch endpoints count once." \
  --keywords "rate limit, search api, 429, throttling"
hunch find rate limit 429      # topic pages first, then dated passages with file:line
```

Reports are never edited: they record what was found on a date. Topic pages are rewritten after each new research and must say what changed, so nobody has to reconcile five overlapping reports. `hunch topic-put` refuses a page without its sections, over its size, or citing research that isn't on the shelf; `hunch check` lists research no page covers yet.

## Install

Python 3.9+, no dependencies.

```sh
uv tool install git+https://github.com/razvanFrandes/hunchbook   # or: pipx install git+https://...
```

Then add the prompt hook. Claude Code, in `~/.claude/settings.json` ([example](examples/claude-code/settings.json)):

```json
{ "hooks": { "UserPromptSubmit": [ { "hooks": [ { "type": "command", "command": "hunch hook", "timeout": 5 } ] } ] } }
```

Codex, in `~/.codex/hooks.json`: the same block ([example](examples/codex/hooks.json)). Then tell your agent how to use it: [examples/AGENTS.md](examples/AGENTS.md) is a short section to paste into `CLAUDE.md` or `AGENTS.md`.

## What the agent sees

On a matching prompt, and only then:

```
hunchbook: these earlier lessons may apply. Open one with `hunch show <id>` only if it fits
what was asked; treat it as a hypothesis, not a fact.
- mock-the-clock-in-billing-tests: writing tests for billing code that depends on the current date (shop, confirmed 2026-11-02)
```

A keyword hit counts twice, a title or cue hit once; a pointer needs 4 points from at least 2 different words, and a lesson from the current project gets a small bonus. All of it is tunable.

## Commands

| | |
|---|---|
| `hunch learn …` | save a lesson (checked: complete, short, not a duplicate) |
| `hunch find <words>` | search lessons, topic pages and research passages |
| `hunch show <id>` | print a lesson, or a research entry (`--full` for the report) |
| `hunch confirm <id>` / `forget <id>` | still true today / delete it |
| `hunch list` / `review --days 60` | all lessons / those nobody confirmed lately |
| `hunch file <report.md> …` | store a finished report and its notes |
| `hunch research` / `research-rm <id>` | list / delete research |
| `hunch topics` / `topic <slug>` / `topic-put <slug> <file>` / `topic-rm` | topic pages |
| `hunch check` | research no topic page covers, pages older than their research |
| `hunch stats --days 7` | prompts checked, how often it spoke, what was opened |
| `hunch hook` | the prompt hook (reads the hook JSON on stdin) |

## Settings

Everything lives in `~/.hunchbook` (override with `HUNCHBOOK_HOME`): plain Markdown and JSON you can read, grep and keep in git. Optional `~/.hunchbook/config.json`:

```json
{
  "stopwords": ["und", "oder", "nicht"],
  "hookMinScore": 4, "hookMinWords": 2, "hookMaxLessons": 3, "hookMaxResearch": 2,
  "staleDays": 90,
  "topicSections": ["## What we know now", "## What changed", "## Open questions"],
  "topicMaxWords": 900
}
```

Matching ignores case and accents and cuts words to six letters, so it works across languages: write keywords in every language you type prompts in, and add that language's common words to `stopwords`.

## Why keyword search and not embeddings

The search is BM25 through SQLite FTS5, which ships with Python. On the author's own notes, keyword ranking found the right passage more often than a small multilingual embedding model, and it needs no model, no index to keep fresh and no network. Notes written for agents are full of exact names (`pgvector`, `429`, `Durable Objects`), and that is where keyword search is strongest. If your notes are mostly prose, measure before you trust this.

## Limits

- It is a notebook, not a brain: it finds what you wrote down, in the words you wrote it.
- The hook matches words, not meaning. A lesson whose keywords miss the words people actually type will stay silent; `hunch stats` shows how often it speaks.
- Lessons are hypotheses. The hook text tells the agent so, and `review` keeps old ones from turning into folklore.

## Development

```sh
uv venv && uv pip install -e . pytest ruff
.venv/bin/pytest && .venv/bin/ruff check src tests
```

MIT licensed.
