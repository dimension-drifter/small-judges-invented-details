"""Combined strict counts and the plotting rule for small denominators."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "followups" / "claude_2026_12"))

from comparison import Count, coverage, fraction, rate_percent, rows  # noqa: E402


def _by(parser: str) -> dict:
    return {row.key: row for row in rows(parser)}


def test_original_published_counts_match_the_result_files() -> None:
    strict = _by("strict")
    assert (strict["J1"].natural_scorable, strict["J1"].natural_returned) == (60, 60)
    assert fraction(strict["J1"].natural_spans) == "0/15"
    assert fraction(strict["J1"].planted_spans) == "26/26"
    assert coverage(strict["J1"].planted_scorable, strict["J1"].planted_returned) == "26/27"
    assert fraction(strict["J1"].clean_false_positives) == "4/27"
    assert fraction(strict["J2"].natural_spans) == "1/15"
    assert fraction(strict["J2"].planted_spans) == "24/27"
    assert fraction(strict["J2"].clean_false_positives) == "4/27"
    assert coverage(strict["J3"].natural_scorable, strict["J3"].natural_returned) == "55/60"
    assert fraction(strict["J3"].natural_spans) == "0/15"
    assert fraction(strict["J3"].planted_spans) == "25/27"
    assert fraction(strict["J3"].clean_false_positives) == "9/26"
    assert coverage(strict["J3"].clean_scorable, strict["J3"].clean_returned) == "26/27"


def test_claude_strict_coverage_is_not_replaced_by_a_later_parser() -> None:
    strict = _by("strict")
    extracted = _by("extracted")
    assert coverage(strict["s"].responses_scorable, strict["s"].responses_returned) == "2/97"
    assert fraction(strict["s"].natural_spans) == "0/0"
    assert fraction(strict["s"].planted_spans) == "1/1"
    assert fraction(strict["s"].clean_false_positives) == "0/1"
    assert coverage(extracted["s"].responses_scorable, extracted["s"].responses_returned) == "97/97"
    assert fraction(extracted["s"].natural_spans) == "1/15"
    assert {row.key for row in rows("normalized")} == {"h", "s", "o"}
    assert {row.key for row in rows("extracted")} == {"h", "s", "o"}


def test_one_item_and_empty_denominators_are_not_plotted() -> None:
    strict = _by("strict")
    assert rate_percent(strict["s"].natural_spans) is None
    assert rate_percent(strict["s"].planted_spans) is None
    assert rate_percent(strict["s"].clean_false_positives) is None
    assert rate_percent(strict["J1"].natural_spans) == 0
    assert strict["h"].natural_spans.denominator == 14
    assert coverage(strict["h"].responses_scorable, strict["h"].responses_returned) == "95/97"
    assert coverage(strict["o"].responses_scorable, strict["o"].responses_returned) == "79/97"


def test_small_denominator_labels_distinguish_spans_and_notes() -> None:
    from addendum.figures import _gap

    assert _gap(Count(0, 0), "natural_spans") == "0/0, no spans scored"
    assert _gap(Count(1, 1), "natural_spans") == "1/1, one span"
    assert _gap(Count(1, 1), "planted_spans") == "1/1, one note"


def test_main_documents_show_the_strict_counts() -> None:
    required = ("0/15", "26/26", "9/26", "1/14", "0/0", "1/1", "0/1", "2/97", "95/97", "79/97")
    for name in ("README.md", "WRITEUP.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        missing = [item for item in required if item not in text]
        assert not missing, (name, missing)
        assert "Sonnet" in text and "2/97" in text
