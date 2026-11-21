"""Billed tokens per provider rule, cost, pre-call estimates, the budget stop and the null-budget refusal."""

from __future__ import annotations

import dataclasses

import pytest

from study.config import Config, ConfigError, Price
from study.cost import Budget, BudgetExceeded, billed_tokens, cost_usd

from tests.conftest import FakeProvider, ok

OPENAI_STYLE_USAGE = {
    "prompt_tokens": 120,
    "completion_tokens": 900,
    "total_tokens": 1020,
    "completion_tokens_details": {"reasoning_tokens": 850},
}


@pytest.mark.parametrize("provider", ["azure_openai", "groq"])
def test_reasoning_tokens_not_double_counted(provider: str) -> None:
    assert billed_tokens(provider, OPENAI_STYLE_USAGE) == (120, 900)


def test_gemini_thinking_tokens_counted() -> None:
    usage = {"prompt_token_count": 200, "candidates_token_count": 10, "thoughts_token_count": 90}
    assert billed_tokens("gemini", usage) == (200, 100)


def test_gemini_without_thinking_field() -> None:
    assert billed_tokens("gemini", {"prompt_token_count": 5, "candidates_token_count": 2}) == (5, 2)


def test_no_usage_means_no_billed_tokens() -> None:
    assert billed_tokens("groq", None) is None


def test_cost_formula() -> None:
    assert cost_usd(Price(0.10, 0.50), 1_000_000, 2_000_000) == pytest.approx(1.10)


def test_estimate_defaults_then_history() -> None:
    price = Price(1.0, 1.0)
    messages = [{"role": "user", "content": "x" * 400}]
    budget = Budget(None, 0.85)
    assert budget.estimate("azure_openai", "d", price, messages) == pytest.approx((100 + 3000) / 1e6)
    assert budget.estimate("groq", "m", price, messages) == pytest.approx((100 + 2000) / 1e6)
    for out in (10, 20):
        budget.record("groq", "m", 0.0, out, cached=False)
    budget.record("groq", "m", 0.0, 999_999, cached=True)  # cached calls are not fresh
    assert budget.expected_output_tokens("groq", "m") == 2000
    budget.record("groq", "m", 0.0, 30, cached=False)
    assert budget.expected_output_tokens("groq", "m") == 20
    for _ in range(10):
        budget.record("groq", "m", 0.0, 50, cached=False)
    assert budget.expected_output_tokens("groq", "m") == 50  # only the last 10 count


def test_budget_stop_at_fraction() -> None:
    budget = Budget(10.0, 0.85)
    budget.record("groq", "m", 8.0, 1, cached=False)
    budget.check(0.5)
    with pytest.raises(BudgetExceeded):
        budget.check(0.51)


def test_caller_stops_before_fresh_call_over_budget(make_caller, config: Config) -> None:
    caller = make_caller(FakeProvider([ok()]))
    caller.budget.spent_usd = config.run.budget_usd * config.run.budget_stop_fraction
    with pytest.raises(BudgetExceeded):
        caller.call_model("judge", "J1", [{"role": "user", "content": "hi"}], True, "p", "test")


def test_null_budget_refuses_non_smoke(make_caller, config: Config) -> None:
    no_budget = dataclasses.replace(config, run=dataclasses.replace(config.run, budget_usd=None))
    with pytest.raises(ConfigError):
        no_budget.require_budget("pilot")
    no_budget.require_budget("smoke")
    caller = make_caller(FakeProvider([ok()]))
    caller.config = no_budget
    with pytest.raises(ConfigError):
        caller.call_model("judge", "J1", [{"role": "user", "content": "hi"}], True, "p", "pilot")
    assert caller.call_model("judge", "J1", [{"role": "user", "content": "hi"}], True, "p", "smoke").error is None
