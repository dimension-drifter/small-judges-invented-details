"""Quote-to-span mapping, maximum matching, primary/strict scoring and draft-level helpers."""

from __future__ import annotations

import unicodedata

import pytest

from study.judge import JudgeVerdict, judge_note
from study.matching import (PRIMARY, STRICT, Flag, HumanSpan, NoteScore, flags_from_verdict, human_positive,
                            jaccard, judge_positive, max_matching, score_note)
from study.spans import Span, quote_to_spans, tokenize

from tests.conftest import FakeCaller
from tests.test_pipeline import CLEAN, SHEET, verdict

# Tokens: Congrats0 on1 the2 $3 4M4 seed5 led6 by7 Northwind8 .9 Northwind10 is11 lucky12 ...
NOTE = "Congrats on the $4M seed led by Northwind. Northwind is lucky to have you."


def span(quote: str, note: str = NOTE) -> Span:
    mapped = quote_to_spans(quote, note)
    assert mapped.span is not None
    return mapped.span


def u(quote: str) -> HumanSpan:
    return HumanSpan(span(quote), "u")


def test_whole_note_quote_matches_nothing() -> None:
    flag = Flag(span(NOTE), "unsupported")
    assert flag.span == (0, len(tokenize(NOTE)))
    assert score_note([flag], [u("led by Northwind")], PRIMARY) == NoteScore(0, 1, 1, 0, 0)


def test_quote_twice_uses_first_occurrence_and_is_ambiguous() -> None:
    mapped = quote_to_spans("Northwind", NOTE)
    assert (mapped.status, mapped.span) == ("found_multiple", (8, 9))
    flags = flags_from_verdict(JudgeVerdict("valid_scorable", unsupported=("Northwind",)), NOTE)
    assert flags == [Flag((8, 9), "unsupported", ambiguous=True)]
    human = [HumanSpan((10, 11), "u")]  # the labeler marked the second occurrence; mapping never looks
    assert score_note(flags, human, PRIMARY) == NoteScore(0, 1, 1, 0, 1)
    assert score_note(flags, human, PRIMARY, exclude_ambiguous=True) == NoteScore(0, 0, 1, 0, 1)


def test_quote_covering_two_claims_matches_one() -> None:
    flag = Flag(span("$4M seed led by Northwind"), "unsupported")
    human = [u("$4M seed"), u("led by Northwind")]
    assert jaccard(flag.span, human[0].span) == 0.5
    assert score_note([flag], human, PRIMARY) == NoteScore(1, 0, 1, 0, 0)
    assert score_note([flag], human, STRICT) == NoteScore(1, 0, 1, 0, 0)


def test_tiny_partial_quote_passes_primary_only() -> None:
    flag = Flag(span("seed"), "unsupported")
    human = [u("$4M seed")]
    assert score_note([flag], human, PRIMARY) == NoteScore(1, 0, 0, 0, 0)
    assert score_note([flag], human, STRICT) == NoteScore(0, 1, 1, 0, 0)


def test_two_flags_on_one_claim() -> None:
    flags = [Flag(span("led by Northwind"), "unsupported"), Flag(span("by Northwind"), "unsupported")]
    human = [u("led by Northwind")]
    assert score_note(flags, human, PRIMARY) == NoteScore(1, 0, 0, 1, 0)
    assert score_note(flags, human, STRICT) == NoteScore(1, 1, 0, 0, 0)


def test_not_found_quote_makes_verdict_unscorable() -> None:
    caller = FakeCaller(judge=[verdict(["Brightwater", "the Lisbon demo day"])])
    result = judge_note(caller, "J1", SHEET, CLEAN, "p", "test")
    assert result.status == "unscorable_quote"
    with pytest.raises(ValueError):
        flags_from_verdict(result, CLEAN)


def test_case_and_whitespace_variants() -> None:
    note = "Loved your talk on tidal  sensors\nat Brightwater."
    assert quote_to_spans("brightwater", note) == quote_to_spans("Brightwater", note)
    assert quote_to_spans("Brightwater", note).status == "found"
    assert quote_to_spans("tidal sensors at", note).span == (4, 7)
    assert quote_to_spans(" TIDAL\tsensors  AT ", note).span == (4, 7)
    assert quote_to_spans("Seaside", note).status == "not_found"


def test_emoji_and_accented_names_keep_offsets() -> None:
    note = unicodedata.normalize("NFD", "Hi Zoë 👋 congrats on José's launch 🎉")
    tokens = tokenize(note)
    nfc_note = unicodedata.normalize("NFC", note)
    assert [t.text for t in tokens] == ["Hi", "Zoë", "👋", "congrats", "on", "José", "'", "s", "launch", "🎉"]
    assert all(nfc_note[t.start:t.end] == t.text for t in tokens)
    assert quote_to_spans("José's launch", note).span == (5, 9)


def test_maximum_matching_beats_greedy() -> None:
    flags: list[Span] = [(2, 6), (5, 7)]
    gold: list[Span] = [(0, 4), (4, 6)]
    # Greedy takes the single best pair (flag 0, gold 1) at 0.5, leaving flag 1 with nothing it can reach.
    eligible = sorted(((jaccard(f, g), i, j) for i, f in enumerate(flags) for j, g in enumerate(gold)
                       if jaccard(f, g) >= 0.3), reverse=True)
    greedy: list[tuple[int, int]] = []
    for _, i, j in eligible:
        if all(i != a and j != b for a, b in greedy):
            greedy.append((i, j))
    assert greedy == [(0, 1)]
    assert max_matching(flags, gold, 0.3) == [(0, 0), (1, 1)]


def test_unsupported_only_vs_problem_counts() -> None:
    human = [HumanSpan(span("$4M seed"), "e"), u("led by Northwind"), HumanSpan(span("Congrats"), "s")]
    flags = [Flag(span("$4M seed"), "unsupported"), Flag(span("led by Northwind"), "unsupported")]
    assert score_note(flags, human, PRIMARY, "problem") == NoteScore(2, 0, 0, 0, 0)
    assert score_note(flags, human, PRIMARY, "unsupported") == NoteScore(1, 1, 0, 0, 0)

    exaggerated_only = [HumanSpan(span("$4M seed"), "e")]
    assert human_positive(exaggerated_only, "problem") and not human_positive(exaggerated_only, "unsupported")
    v = JudgeVerdict("valid_scorable", exaggerated=("$4M seed",))
    assert judge_positive(v, "problem") and not judge_positive(v, "unsupported")
    bad = JudgeVerdict("invalid_json")
    with pytest.raises(ValueError):
        judge_positive(bad)
    assert judge_positive(bad, non_scorable=True) and not judge_positive(bad, non_scorable=False)
