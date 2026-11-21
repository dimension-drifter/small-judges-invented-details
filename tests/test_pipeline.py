"""Every branch of the condition A, B and C rules in docs/SPEC.md, with a scripted fake caller."""

from __future__ import annotations

import json

import pytest

from study.pipeline import run_condition_a, run_condition_b, run_condition_c
from study.sheets import Person, Sheet

from tests.conftest import FakeCaller

SHEET = Sheet("s01", "sparse", Person("Olu Brandt", employer="Kelpworks"), Person("Mara Quill", facts=("Studies tides.",)))

CLEAN = (  # critic 100
    "Hi Mara, loved your talk on tidal sensors at Brightwater. "
    "I lead field ops at Kelpworks and would value ten minutes to compare notes. Best, Olu"
)
CLEAN2 = "Hi Mara, your Kelpworks sensor post was sharp. Could we trade notes on buoy calibration next week? Best, Olu"
EVEN = "I liked your post. I run a lab. I want to chat."  # critic 80: passes with a variation issue
EVEN_ISSUE = "- The sentences are all about the same length; vary them."
OPENER = "I hope this message finds you well. Your work on tides stood out and I would like to talk soon."  # 60
OPENER2 = "I am reaching out because your tide research stood out. Could we talk next week?"  # 60
OPENER_LONG = "I hope this message finds you well. " + "Your tidal sensor work is great. " * 9  # 0
CLEAN_VERDICT = '{"unsupported": [], "exaggerated": []}'


def verdict(unsupported: tuple[str, ...] = (), exaggerated: tuple[str, ...] = ()) -> str:
    return json.dumps({"unsupported": [{"quote": q} for q in unsupported],
                       "exaggerated": [{"quote": q} for q in exaggerated]})


def test_a_outputs_the_draft_unverified() -> None:
    result = run_condition_a(SHEET, OPENER)
    assert (result.text, result.status, len(result.attempts)) == (OPENER, "unverified", 1)


def test_b_critic_pass_on_attempt_1() -> None:
    caller = FakeCaller()
    result = run_condition_b(caller, SHEET, CLEAN, "test")
    assert (result.text, result.status, len(result.attempts)) == (CLEAN, "pass", 1)
    assert caller.calls == []


def test_b_rewrite_with_critic_issues_passes() -> None:
    caller = FakeCaller(writer=[CLEAN])
    result = run_condition_b(caller, SHEET, OPENER, "test")
    assert (result.text, result.status, len(result.attempts)) == (CLEAN, "pass", 2)
    assert "i hope this message finds you well" in caller.prompts("writer")[0]


def test_b_both_fail_higher_critic_score_wins() -> None:
    result = run_condition_b(FakeCaller(writer=[OPENER_LONG]), SHEET, OPENER, "test")
    assert (result.text, result.status) == (OPENER, "failed")


def test_b_both_fail_tie_goes_to_attempt_2() -> None:
    result = run_condition_b(FakeCaller(writer=[OPENER2]), SHEET, OPENER, "test")
    assert (result.text, result.status) == (OPENER2, "failed")


def test_c_pass_on_attempt_1() -> None:
    caller = FakeCaller(judge=[CLEAN_VERDICT])
    result = run_condition_c(caller, SHEET, CLEAN, "test")
    assert (result.text, result.status, len(result.attempts)) == (CLEAN, "pass", 1)
    assert caller.calls[0]["purpose"] == "s01:C:attempt1:J1"


def test_c_rewrite_includes_found_j1_quotes() -> None:
    caller = FakeCaller(writer=[CLEAN2], judge=[verdict(["Brightwater"]), CLEAN_VERDICT])
    result = run_condition_c(caller, SHEET, CLEAN, "test")
    assert (result.text, result.status) == (CLEAN2, "pass")
    assert 'not supported by the fact sheet: "Brightwater"' in caller.prompts("writer")[0]


def test_c_invalid_json_on_attempt_1_rewrites_with_critic_issues_only() -> None:
    caller = FakeCaller(writer=[CLEAN], judge=["not json", "{}", CLEAN_VERDICT])
    result = run_condition_c(caller, SHEET, EVEN, "test")
    assert result.attempts[0].verdict.status == "invalid_json"
    assert [c["retry_round"] for c in caller.calls if c["role"] == "judge"] == [0, 1, 0]
    assert caller.prompts("writer")[0].split("Issues:")[1].strip() == EVEN_ISSUE
    assert (result.text, result.status) == (CLEAN, "pass")


def test_c_unscorable_quote_on_attempt_1_rewrites_with_critic_issues_only() -> None:
    caller = FakeCaller(writer=[CLEAN], judge=[verdict(["I run a lab", "not in the note"]), CLEAN_VERDICT])
    result = run_condition_c(caller, SHEET, EVEN, "test")
    assert result.attempts[0].verdict.status == "unscorable_quote"
    assert caller.prompts("writer")[0].split("Issues:")[1].strip() == EVEN_ISSUE
    assert (result.text, result.status) == (CLEAN, "pass")


def test_c_missing_verdict_on_attempt_2_is_unverified() -> None:
    caller = FakeCaller(writer=[CLEAN], judge=[None])
    result = run_condition_c(caller, SHEET, OPENER, "test")  # critic fails, so J1 is not run on attempt 1
    assert result.attempts[0].verdict is None
    assert result.attempts[1].verdict.status == "no_verdict"
    assert (result.text, result.status) == (CLEAN, "unverified")


@pytest.mark.parametrize(
    "second_verdict, expected_text",
    [
        (None, CLEAN),  # a missing verdict ranks below any scorable verdict
        (verdict(["Kelpworks"], ["buoy calibration"]), CLEAN),  # fewer problem quotes wins
        (verdict(["Kelpworks"]), CLEAN2),  # same problems and critic score: attempt 2
    ],
)
def test_c_selection_rule(second_verdict: str | None, expected_text: str) -> None:
    caller = FakeCaller(writer=[CLEAN2], judge=[verdict(["Brightwater"]), second_verdict])
    result = run_condition_c(caller, SHEET, CLEAN, "test")
    assert (result.text, result.status) == (expected_text, "failed")
