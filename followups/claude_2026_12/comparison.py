"""Six-judge counts from the released CSVs and the saved Claude responses.

Original judges come from results/*.csv. Claude counts are recomputed from the
saved responses. Plots omit fractions with a denominator below two.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = ROOT / "results"

# Plotting threshold only; a denominator of two does not imply statistical reliability.
MIN_DENOMINATOR = 2


@dataclass(frozen=True)
class Count:
    numerator: int
    denominator: int

    @property
    def displayable(self) -> bool:
        return self.denominator >= MIN_DENOMINATOR


@dataclass(frozen=True)
class JudgeRow:
    key: str
    name: str
    group: str
    parser: str
    natural_scorable: int
    natural_returned: int
    natural_spans: Count
    planted_scorable: int
    planted_returned: int
    planted_spans: Count
    clean_scorable: int
    clean_returned: int
    clean_false_positives: Count
    responses_scorable: int | None
    responses_returned: int | None


def fraction(count: Count) -> str:
    return f"{count.numerator}/{count.denominator}"


def rate_percent(count: Count) -> float | None:
    if not count.displayable:
        return None
    return 100 * count.numerator / count.denominator


def _csv(name: str) -> list[dict[str, str]]:
    with open(RESULTS / name, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _original_rows() -> list[JudgeRow]:
    names = {
        "J1": "J1  gpt-oss-20b",
        "J2": "J2  gpt-oss-120b",
        "J3": "J3  gemini-3.5-flash-lite",
    }
    classes = {(r["judge"], r["condition"]): r for r in _csv("q2_verdict_classes.csv")}
    spans = {
        r["judge"]: r
        for r in _csv("q2_span.csv")
        if r["condition"] == "A" and r["scope"] == "problem" and r["rule"] == "primary"
        and r["exclude_ambiguous"] == "False"
    }
    planted = {
        r["judge"]: r
        for r in _csv("planted_recall.csv")
        if r["scope"] == "problem" and r["rule"] == "primary"
    }
    clean = {
        r["judge"]: r
        for r in _csv("planted_fp.csv")
        if r["scope"] == "problem"
    }
    altered = {(r["judge"], r["version"]): r for r in _csv("planted_verdict_classes.csv")}
    rows = []
    for key, name in names.items():
        natural = classes[(key, "A")]
        span = spans[key]
        plant = planted[key]
        false_positive = clean[key]
        altered_class = altered[(key, "altered")]
        original_class = altered[(key, "original")]
        rows.append(JudgeRow(
            key=key,
            name=name,
            group="original",
            parser="strict",
            natural_scorable=int(natural["valid_scorable"]),
            natural_returned=int(natural["total"]),
            natural_spans=Count(int(span["tp"]), int(span["tp_fn"])),
            planted_scorable=int(plant["n_notes"]),
            planted_returned=int(plant["n_pairs"]),
            planted_spans=Count(int(plant["recall_num"]), int(plant["recall_den"])),
            clean_scorable=int(false_positive["n_notes"]),
            clean_returned=int(false_positive["n_pairs"]),
            clean_false_positives=Count(int(false_positive["fp_rate_num"]), int(false_positive["fp_rate_den"])),
            responses_scorable=None,
            responses_returned=None,
        ))
        if int(altered_class["total"]) != int(plant["n_pairs"]):
            raise ValueError(f"{key} planted totals disagree")
        if int(original_class["valid_scorable"]) != int(false_positive["n_notes"]):
            raise ValueError(f"{key} clean scorable counts disagree")
        if int(span["n_notes"]) != int(natural["valid_scorable"]):
            raise ValueError(f"{key} natural scorable counts disagree")
    return rows


_claude_cache = None


def _claude_analysis():
    global _claude_cache
    if _claude_cache is None:
        from reproduce import analyze
        _claude_cache = analyze()
    return _claude_cache


def _claude_rows(parser: str) -> list[JudgeRow]:
    result, statuses = _claude_analysis()
    names = {"h": "Haiku 5.5", "s": "Sonnet 5.5", "o": "Opus 5.5"}
    rows = []
    for key, name in names.items():
        block = result[key][parser]
        natural = block["natural_A"]
        span = natural["span"]["primary"]
        planted = block["planted"]
        returned = sum(count for (model, tier, _), count in statuses.items() if model == key and tier == parser)
        rows.append(JudgeRow(
            key=key,
            name=name,
            group="claude",
            parser=parser,
            natural_scorable=natural["scorable"],
            natural_returned=natural["returned"],
            natural_spans=Count(span["tp"], span["tp"] + span["fn"]),
            planted_scorable=planted["scorable"],
            planted_returned=planted["canonical_returned"],
            planted_spans=Count(planted["span_hits"], planted["scorable"]),
            clean_scorable=planted["clean_scorable"],
            clean_returned=planted["canonical_returned"],
            clean_false_positives=Count(planted["clean_false_positive"], planted["clean_scorable"]),
            responses_scorable=statuses.get((key, parser, "valid_scorable"), 0),
            responses_returned=returned,
        ))
    return rows


def rows(parser: str = "strict") -> list[JudgeRow]:
    """Strict rows are the six judges. Other parsers are the Claude sensitivities only."""
    if parser == "strict":
        return _original_rows() + _claude_rows(parser)
    if parser not in ("normalized", "extracted"):
        raise ValueError(parser)
    return _claude_rows(parser)


def coverage(scorable: int, returned: int) -> str:
    return f"{scorable}/{returned}"
