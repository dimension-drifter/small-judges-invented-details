"""Judge quotes are checked with study/spans.py mapping, not exact match only."""

from __future__ import annotations

from study.judge import judge_note

from tests.conftest import FakeCaller
from tests.test_pipeline import CLEAN, SHEET, verdict


def test_case_insensitive_quote_is_scorable() -> None:
    caller = FakeCaller(judge=[verdict(["brightwater"])])
    assert judge_note(caller, "J1", SHEET, CLEAN, "p", "test").status == "valid_scorable"
