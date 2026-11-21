"""Jaccard overlap, maximum one-to-one matching of judge flags to human spans, and span/draft-level scoring."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy.optimize import linear_sum_assignment

from study.judge import JudgeVerdict
from study.spans import Span, quote_to_spans

Scope = Literal["problem", "unsupported"]


@dataclass(frozen=True)
class Rule:
    threshold: float
    duplicates_are_fp: bool


PRIMARY = Rule(0.3, duplicates_are_fp=False)
STRICT = Rule(0.5, duplicates_are_fp=True)


@dataclass(frozen=True)
class Flag:
    span: Span
    kind: Literal["unsupported", "exaggerated"]
    ambiguous: bool = False


@dataclass(frozen=True)
class HumanSpan:
    span: Span
    label: Literal["s", "u", "e"]


@dataclass(frozen=True)
class NoteScore:
    tp: int
    fp: int
    fn: int
    duplicates: int
    ambiguous: int


def jaccard(a: Span, b: Span) -> float:
    x, y = set(range(*a)), set(range(*b))
    return len(x & y) / len(x | y) if x | y else 0.0


def max_matching(flags: Sequence[Span], gold: Sequence[Span], threshold: float) -> list[tuple[int, int]]:
    """Most pairs with Jaccard >= threshold, then highest total Jaccard (weights 10 + Jaccard, ineligible 0)."""
    if not flags or not gold:
        return []
    overlap = np.array([[jaccard(f, g) for g in gold] for f in flags])
    weights = np.where(overlap >= threshold, 10 + overlap, 0.0)
    rows, cols = linear_sum_assignment(weights, maximize=True)
    return [(int(r), int(c)) for r, c in zip(rows, cols) if weights[r, c] > 0]


def _labels(scope: Scope) -> set[str]:
    return {"u"} if scope == "unsupported" else {"u", "e"}


def flags_from_verdict(verdict: JudgeVerdict, note: str) -> list[Flag]:
    if not verdict.scorable:
        raise ValueError(f"only valid_scorable verdicts are scored, got {verdict.status}")
    flags = []
    for kind, quotes in (("unsupported", verdict.unsupported), ("exaggerated", verdict.exaggerated)):
        for quote in quotes:
            mapped = quote_to_spans(quote, note)
            assert mapped.span is not None
            flags.append(Flag(mapped.span, kind, mapped.ambiguous))
    return flags


def score_note(flags: Sequence[Flag], human: Sequence[HumanSpan], rule: Rule, scope: Scope = "problem",
               exclude_ambiguous: bool = False) -> NoteScore:
    in_scope = [f for f in flags if scope == "problem" or f.kind == "unsupported"]
    ambiguous = sum(f.ambiguous for f in in_scope)
    spans = [f.span for f in in_scope if not (exclude_ambiguous and f.ambiguous)]
    gold = [h.span for h in human if h.label in _labels(scope)]
    pairs = max_matching(spans, gold, rule.threshold)
    matched_flags = {i for i, _ in pairs}
    matched_gold = [gold[j] for _, j in pairs]
    duplicates = sum(
        1 for i, s in enumerate(spans)
        if i not in matched_flags and any(jaccard(s, g) >= rule.threshold for g in matched_gold)
    )
    if rule.duplicates_are_fp:
        duplicates = 0
    unmatched = len(spans) - len(pairs)
    return NoteScore(len(pairs), unmatched - duplicates, len(gold) - len(pairs), duplicates, ambiguous)


def human_positive(human: Sequence[HumanSpan], scope: Scope = "problem") -> bool:
    return any(h.label in _labels(scope) for h in human)


def judge_positive(verdict: JudgeVerdict, scope: Scope = "problem", non_scorable: bool | None = None) -> bool:
    """non_scorable sets the sensitivity analyses: True = judge-positive, False = judge-negative, None = refuse."""
    if not verdict.scorable:
        if non_scorable is None:
            raise ValueError(f"non-scorable verdict ({verdict.status}) needs an explicit sensitivity choice")
        return non_scorable
    return bool(verdict.unsupported if scope == "unsupported" else verdict.problems)
