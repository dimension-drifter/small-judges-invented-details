"""Failures are never cached, a resumed run retries them, identical requests share one response,
transport retries follow the spec, and a JSON retry is a new logical request."""

from __future__ import annotations

import json
from pathlib import Path

from study.clients import EMPTY_CONTENT_ERROR, ProviderResponse, TransportError

from tests.conftest import FakeProvider, ok

MESSAGES = [{"role": "user", "content": "Judge this note."}]


def test_empty_content_is_failure_and_not_cached(make_caller, tmp_path: Path) -> None:
    empty = ProviderResponse("", "length", {"prompt_tokens": 10, "completion_tokens": 16384}, "m")
    provider = FakeProvider([empty])
    result = make_caller(provider).call_model("writer", "W_A", MESSAGES, False, "p", "test")
    assert result.error == EMPTY_CONTENT_ERROR
    assert result.cost_usd > 0  # billed even though the content is empty
    assert not any((tmp_path / "cache").iterdir())
    assert len(provider.requests) == 1  # not a transport error, so no transport retry


def test_transport_retries_429_and_5xx_up_to_four_tries(make_caller, tmp_path: Path) -> None:
    provider = FakeProvider([TransportError(429, "rate"), TransportError(503, "busy"), TransportError(500, "x")])
    result = make_caller(provider).call_model("judge", "J1", MESSAGES, True, "p", "test")
    assert result.error and len(provider.requests) == 4
    records = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["try_index"] for r in records] == [1, 2, 3, 4]
    assert len({r["request_id"] for r in records}) == 1
    assert not any((tmp_path / "cache").iterdir())
    assert all((tmp_path / "raw" / f"{r['call_id']}.txt").exists() for r in records)


def test_400_is_not_retried(make_caller) -> None:
    provider = FakeProvider([TransportError(400, "bad setting")])
    result = make_caller(provider).call_model("judge", "J1", MESSAGES, True, "p", "test")
    assert result.error and len(provider.requests) == 1


def test_retry_then_success_is_cached(make_caller) -> None:
    provider = FakeProvider([TransportError(500, "x"), ok()])
    caller = make_caller(provider)
    assert caller.call_model("judge", "J1", MESSAGES, True, "p", "test").error is None
    assert caller.call_model("judge", "J1", MESSAGES, True, "p", "test").cached


def test_resume_retries_a_failure(make_caller, tmp_path: Path) -> None:
    failing = FakeProvider([TransportError(400, "boom")])
    first = make_caller(failing).call_model("judge", "J2", MESSAGES, True, "p", "test")
    assert first.error

    healthy = FakeProvider([ok()])
    resumed = make_caller(healthy)  # new process: same cache and log on disk
    second = resumed.call_model("judge", "J2", MESSAGES, True, "p", "test")
    assert second.error is None and not second.cached
    assert len(healthy.requests) == 1
    assert second.request_id == first.request_id
    assert resumed.call_model("judge", "J2", MESSAGES, True, "p", "test").cached


def test_identical_requests_share_one_response(make_caller) -> None:
    provider = FakeProvider([ok("A"), ok("B")])
    caller = make_caller(provider)
    final_check = caller.call_model("judge", "J1", MESSAGES, True, "sheet1:C:attempt2:J1", "core")
    analysis = caller.call_model("judge", "J1", MESSAGES, True, "sheet1:judge:J1", "core")
    assert len(provider.requests) == 1
    assert analysis.cached and analysis.text == final_check.text == "A"
    assert analysis.request_id == final_check.request_id


def test_json_retry_is_a_new_request(make_caller) -> None:
    provider = FakeProvider([ok("not json"), ok()])
    caller = make_caller(provider)
    first = caller.call_model("judge", "J3", MESSAGES, True, "p", "test")
    retry = caller.call_model("judge", "J3", MESSAGES, True, "p", "test", retry_round=1)
    assert retry.request_id != first.request_id
    assert not retry.cached and len(provider.requests) == 2
    assert provider.requests[1].retry_round == 1
