"""Cache stores successful responses only, keyed by request_id; request_id covers every logical field."""

from __future__ import annotations

from pathlib import Path

import pytest

from study.cache import CachedResponse, ResponseCache
from study.config import Config
from study.requests import build_request

from tests.conftest import FakeProvider, ok

MESSAGES = [{"role": "user", "content": "Reply with the single word OK."}]


def test_cache_roundtrip_and_miss(tmp_path: Path) -> None:
    cache = ResponseCache(tmp_path)
    assert cache.get("abc") is None
    entry = CachedResponse("abc", "OK", "stop", {"prompt_tokens": 1}, "m", {}, "call1")
    cache.put(entry)
    assert cache.get("abc") == entry


def test_cache_refuses_empty_text(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        ResponseCache(tmp_path).put(CachedResponse("abc", "  ", "stop", {}, None, {}, "call1"))


def test_request_id_changes_with_each_field(config: Config) -> None:
    j1 = config.role("J1")
    base, _ = build_request(j1, MESSAGES, json_mode=True)
    assert base.request_id == build_request(j1, MESSAGES, json_mode=True)[0].request_id
    variants = [
        build_request(j1, MESSAGES, json_mode=True, retry_round=1)[0],
        build_request(j1, MESSAGES, json_mode=False)[0],
        build_request(config.role("J2"), MESSAGES, json_mode=True)[0],
        build_request(j1, [{"role": "user", "content": "Reply with OK."}], json_mode=True)[0],
    ]
    assert len({base.request_id, *(v.request_id for v in variants)}) == 5


def test_request_id_uses_nfc(config: Config) -> None:
    composed = [{"role": "user", "content": "caf\u00e9"}]
    decomposed = [{"role": "user", "content": "cafe\u0301"}]
    j1 = config.role("J1")
    assert build_request(j1, composed, True)[0].request_id == build_request(j1, decomposed, True)[0].request_id


def test_settings_sent_follow_config(config: Config) -> None:
    w_a, _ = build_request(config.role("W_A"), MESSAGES, json_mode=False)
    assert dict(w_a.settings) == {"max_completion_tokens": 16384, "reasoning_effort": "medium"}
    j3, defaults = build_request(config.role("J3"), MESSAGES, json_mode=True)
    assert dict(j3.settings) == {"temperature": 0, "response_mime_type": "application/json"}
    assert defaults == ["thinking"]


def test_cache_hit_skips_provider(make_caller, config: Config) -> None:
    provider = FakeProvider([ok()])
    caller = make_caller(provider)
    first = caller.call_model("judge", "J1", MESSAGES, True, "p", "test")
    second = caller.call_model("judge", "J1", MESSAGES, True, "p", "test")
    assert len(provider.requests) == 1
    assert not first.cached and second.cached
    assert second.text == first.text and second.cost_usd == 0.0
    assert first.cost_usd > 0
