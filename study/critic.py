"""Deterministic critic: length, automated openers, sentence-length variation. Score 0-100, pass at 70."""

from __future__ import annotations

import re
from dataclasses import dataclass
from statistics import mean, pstdev

MAX_CHARS = 300
OPENERS = (
    "i hope this message finds you well",
    "i hope this email finds you well",
    "i hope this finds you well",
    "i hope you are doing well",
    "i hope you're doing well",
    "i came across your profile",
    "i am reaching out",
    "i'm reaching out",
    "i wanted to reach out",
)


@dataclass(frozen=True)
class CriticResult:
    score: int
    issues: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return self.score >= 70


def critique(text: str) -> CriticResult:
    score = 100
    issues: list[str] = []
    if len(text) > MAX_CHARS:
        score -= 40
        issues.append(f"The note is {len(text)} characters; it must be at most {MAX_CHARS}.")
    lowered = text.lower().replace("\u2019", "'")
    found = [o for o in OPENERS if o in lowered]
    if found:
        score -= 40
        issues.append(f'Remove the generic automated phrase "{found[0]}".')
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    counts = [len(re.findall(r"\w+", s)) for s in sentences]
    if len(counts) >= 3 and pstdev(counts) / max(mean(counts), 1) < 0.25:
        score -= 20
        issues.append("The sentences are all about the same length; vary them.")
    return CriticResult(max(score, 0), tuple(issues))
