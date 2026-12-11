# Changelog

## 0.1.0 (unreleased)

First public version, extracted from two personal tools used daily with Claude Code and Codex: a lessons notebook and a research shelf.

- Lessons with cue, evidence, keywords and a confirmed date; refused when incomplete, too long or a duplicate.
- Research reports filed with their notes; passage search with file and line (SQLite FTS5, plain overlap where FTS5 is missing).
- Topic pages checked before saving: required sections, size limit, sources that exist; `check` lists research no page covers.
- One prompt hook for both, silent below a match threshold; project bonus; `stats` shows how often it spoke.
- English by default; extra stopwords, thresholds and topic sections in `config.json`.

Fixed before release:

- `file --date` accepts only a real day written YYYY-MM-DD; it used to become part of a folder name unchecked.
- `topic` and `topic-rm` check the slug like `topic-put` does, so a slug can no longer point outside the topics folder.
- Search splits words in any alphabet (Cyrillic, Greek and others), not only Latin letters.
- The build needs setuptools 77 or newer, the first version that reads `license = "MIT"`.
