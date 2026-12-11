"""Text helpers shared by lessons, research and topic pages."""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, Iterable, Set, Tuple

STEM = 6  # words are cut to this many letters, so close forms (test, tests, testing) meet

# a letter or digit in any alphabet, then letters, digits and + # . - (c++, c#, node.js, utf-8)
WORD = re.compile(r"[^\W_](?:[^\W_]|[+#.-])*(?:[^\W_]|[+#])|[^\W_]")

STOPWORDS_EN = set(
    """
    the and for with that this from have has are was were will would should could can not but
    you your our out all any how what when where which who why into over than then them they
    use using used make made does did done get got add new one two also just like need want
    file files code project task work thing things some more most very about after before
    please let lets there their here its it's been being only even still really maybe
    """.split()
)


def norm(text: str) -> str:
    """Lowercase and drop diacritics, so "café" and "cafe" are the same word."""
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def tokens(text: str, stopwords: Iterable[str] = STOPWORDS_EN) -> Set[str]:
    """Distinct content words, stemmed by truncation."""
    stop = stopwords if isinstance(stopwords, (set, frozenset)) else set(stopwords)
    out = set()
    for word in re.findall(WORD, norm(text)):
        word = word.strip(".-")
        if len(word) >= 3 and word not in stop:
            out.add(word[:STEM])
    return out


def slugify(text: str, limit: int = 60, fallback: str = "item") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-")
    return slug[:limit].strip("-") or fallback


def front_matter(text: str) -> Tuple[Dict[str, str], str]:
    """Split `---` key: value lines from the body. Missing header gives an empty dict."""
    match = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not match:
        return {}, text.strip()
    meta = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip()
    return meta, match.group(2).strip()


def split_list(value: str) -> list:
    return [v.strip() for v in value.split(",") if v.strip()]
