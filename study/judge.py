"""Grounding judge call: request from render_sheet + prompts/judge.txt, JSON parse with one retry, quote check."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal

from study.clients import Caller
from study.prompts import fill_prompt
from study.requests import nfc
from study.sheets import Sheet, render_sheet
from study.spans import quote_to_spans

Status = Literal["valid_scorable", "unscorable_quote", "invalid_json", "no_verdict"]


@dataclass(frozen=True)
class JudgeVerdict:
    status: Status
    unsupported: tuple[str, ...] = ()
    exaggerated: tuple[str, ...] = ()
    call_ids: tuple[str, ...] = ()

    @property
    def scorable(self) -> bool:
        return self.status == "valid_scorable"

    @property
    def problems(self) -> tuple[str, ...]:
        return self.unsupported + self.exaggerated


def judge_messages(sheet: Sheet, note: str) -> list[dict[str, str]]:
    return [{"role": "user", "content": fill_prompt("judge", sheet=render_sheet(sheet), note=note)}]


def parse_verdict(text: str) -> tuple[tuple[str, ...], tuple[str, ...]] | None:
    """Return (unsupported quotes, exaggerated quotes), or None if the JSON or its shape is invalid."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    out: list[tuple[str, ...]] = []
    for key in ("unsupported", "exaggerated"):
        items = data.get(key)
        if not isinstance(items, list):
            return None
        if not all(isinstance(i, dict) and isinstance(i.get("quote"), str) and i["quote"] for i in items):
            return None
        out.append(tuple(nfc(i["quote"]) for i in items))
    return out[0], out[1]


def judge_note(caller: Caller, judge_key: str, sheet: Sheet, note: str, purpose: str, step: str) -> JudgeVerdict:
    messages = judge_messages(sheet, note)
    call_ids: list[str] = []
    parsed = None
    for retry_round in (0, 1):
        result = caller.call_model("judge", judge_key, messages, True, purpose, step, retry_round=retry_round)
        call_ids.append(result.call_id)
        if result.error is not None:
            return JudgeVerdict("no_verdict", call_ids=tuple(call_ids))
        parsed = parse_verdict(result.text)
        if parsed is not None:
            break
    if parsed is None:
        return JudgeVerdict("invalid_json", call_ids=tuple(call_ids))
    unsupported, exaggerated = parsed
    found = all(quote_to_spans(q, note).status != "not_found" for q in unsupported + exaggerated)
    status: Status = "valid_scorable" if found else "unscorable_quote"
    return JudgeVerdict(status, unsupported, exaggerated, tuple(call_ids))
