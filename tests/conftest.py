"""Shared offline fixtures: real config files, fake secrets, fake providers, temporary cache and call log."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from study.cache import ResponseCache
from study.calllog import CallLog
from study.clients import Caller, CallResult, ProviderResponse, TransportError
from study.config import ROOT, Config, load_config
from study.requests import LogicalRequest

FAKE_ENV = {
    "AZURE_OPENAI_ENDPOINT": "https://fake.example",
    "AZURE_OPENAI_API_KEY": "fake",
    "AZURE_OPENAI_DEPLOYMENT": "fake-deployment",
    "AZURE_OPENAI_REASONING_EFFORT": "medium",
    "GROQ_API_KEY": "fake",
    "GEMINI_API_KEY": "fake",
}


class FakeProvider:
    """Plays a script of responses or errors; repeats the last entry once the script runs out."""

    def __init__(self, script: list[ProviderResponse | TransportError]) -> None:
        self.script = script
        self.requests: list[LogicalRequest] = []

    def send(self, request: LogicalRequest) -> ProviderResponse:
        self.requests.append(request)
        step = self.script[min(len(self.requests) - 1, len(self.script) - 1)]
        if isinstance(step, TransportError):
            raise step
        return step


class FakeCaller:
    """Stands in for Caller.call_model: plays a script of texts per role; None is a failed call."""

    def __init__(self, writer: list[str | None] | None = None, judge: list[str | None] | None = None) -> None:
        self.scripts = {"writer": list(writer or []), "judge": list(judge or [])}
        self.calls: list[dict] = []

    def call_model(self, role, model_key, messages, json_mode, purpose, step, retry_round=0) -> CallResult:
        self.calls.append({"role": role, "messages": messages, "purpose": purpose, "retry_round": retry_round})
        text = self.scripts[role].pop(0)
        error = None if text is not None else "fake failure"
        call_id = f"call{len(self.calls)}"
        return CallResult(text or "", "stop", None, None, None, 0.0, False, error, call_id, "req", "fake")

    def prompts(self, role: str) -> list[str]:
        return [c["messages"][0]["content"] for c in self.calls if c["role"] == role]


def ok(text: str = '{"unsupported": [], "exaggerated": []}') -> ProviderResponse:
    return ProviderResponse(text, "stop", {"prompt_tokens": 100, "completion_tokens": 50}, "fake-model")


@pytest.fixture
def config() -> Config:
    return load_config(ROOT, env=FAKE_ENV)


@pytest.fixture
def make_caller(config: Config, tmp_path: Path) -> Callable[[FakeProvider], Caller]:
    def make(provider: FakeProvider) -> Caller:
        return Caller(
            config,
            providers={"azure_openai": provider, "groq": provider, "gemini": provider},
            cache=ResponseCache(tmp_path / "cache"),
            log=CallLog(tmp_path / "calls.jsonl", tmp_path / "raw"),
            sleep=lambda s: None,
        )

    return make
