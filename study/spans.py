"""NFC tokenization with character offsets, and mapping judge quotes to token spans [start_token, end_token)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from study.requests import nfc

Span = tuple[int, int]


@dataclass(frozen=True)
class Token:
    text: str
    start: int
    end: int


@dataclass(frozen=True)
class QuoteSpan:
    status: Literal["found", "found_multiple", "not_found"]
    span: Span | None = None

    @property
    def ambiguous(self) -> bool:
        return self.status == "found_multiple"


def tokenize(text: str) -> list[Token]:
    return [Token(m.group(), m.start(), m.end()) for m in re.finditer(r"\w+|[^\w\s]", nfc(text))]


def quote_to_spans(quote: str, note: str) -> QuoteSpan:
    """Exact, then case-insensitive, then whitespace-normalized. The first occurrence is used; labels are never seen."""
    quote, note = nfc(quote), nfc(note)
    words = quote.split()
    if not words:
        return QuoteSpan("not_found")
    patterns = (
        re.compile(re.escape(quote)),
        re.compile(re.escape(quote), re.IGNORECASE),
        re.compile(r"\s+".join(map(re.escape, words)), re.IGNORECASE),
    )
    for pattern in patterns:
        matches = list(pattern.finditer(note))
        if matches:
            start, end = matches[0].span()
            inside = [i for i, t in enumerate(tokenize(note)) if t.end > start and t.start < end]
            return QuoteSpan("found" if len(matches) == 1 else "found_multiple", (inside[0], inside[-1] + 1))
    return QuoteSpan("not_found")
