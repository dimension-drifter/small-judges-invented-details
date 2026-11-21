"""Core run: one shared W_A draft per sheet, conditions A, B, C, then J1, J2, J3 on every unique note."""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from typing import Any

from labeling.labels_io import note_id
from study.clients import Caller
from study.config import ROOT, load_config
from study.judge import JudgeVerdict, judge_messages, judge_note
from study.pipeline import NoteResult, first_draft, run_condition_a, run_condition_b, run_condition_c
from study.requests import build_request
from study.sheets import Sheet, load_sheets
from study.spans import quote_to_spans


def select_sheets(tag: str, scale: str) -> list[Sheet]:
    if tag == "pilot":
        return list(load_sheets(ROOT / "data" / "pilot_sheets.jsonl").values())
    sheets = list(load_sheets(ROOT / "data" / "sheets.jsonl").values())
    if scale == "40":
        sheets = [s for s in sheets if int(s.sheet_id[1:]) <= 20]
    return sheets


def pace_gemini(caller: Caller, key: str, messages: Sequence[Mapping[str, str]], json_mode: bool) -> None:
    cfg = caller.config.role(key)
    if cfg.provider == "gemini" and caller.cache.get(build_request(cfg, messages, json_mode)[0].request_id) is None:
        time.sleep(4.5)  # Gemini free tier allows 15 requests per minute


def verdict_record(verdict: JudgeVerdict, note: str) -> dict[str, Any]:
    def quotes(qs: tuple[str, ...]) -> list[dict[str, Any]]:
        out = []
        for q in qs:
            m = quote_to_spans(q, note)
            out.append({"quote": q, "match": m.status, "span": list(m.span) if m.span else None})
        return out

    return {
        "status": verdict.status, "unsupported": quotes(verdict.unsupported),
        "exaggerated": quotes(verdict.exaggerated), "call_ids": list(verdict.call_ids),
    }


def note_record(r: NoteResult) -> dict[str, Any]:
    attempts = []
    for a in r.attempts:
        attempts.append({
            "text": a.text, "chars": len(a.text),
            "critic": asdict(a.critic) if a.critic else None,
            "J1": verdict_record(a.verdict, a.text) if a.verdict else None,
        })
    return {
        "record_id": f"{r.sheet_id}:{r.condition}", "sheet_id": r.sheet_id, "condition": r.condition,
        "note_id": note_id(r.sheet_id, r.text), "text": r.text, "chars": len(r.text), "status": r.status,
        "attempts": attempts,
    }


def judge_all(caller: Caller, sheet: Sheet, nid: str, text: str, step: str) -> list[dict[str, Any]]:
    out = []
    for key in ("J1", "J2", "J3"):
        pace_gemini(caller, key, judge_messages(sheet, text), True)
        verdict = judge_note(caller, key, sheet, text, f"{sheet.sheet_id}:{nid}:{key}", step)
        out.append({"note_id": nid, "sheet_id": sheet.sheet_id, "judge": key, **verdict_record(verdict, text)})
    return out


def write_jsonl(name: str, records: list[dict[str, Any]]) -> None:
    lines = [json.dumps(r, ensure_ascii=False) for r in records]
    (ROOT / "data" / name).write_text("".join(line + "\n" for line in lines), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--tag", required=True)
    args = p.parse_args()
    config = load_config()
    caller = Caller(config)
    step = f"core_{args.tag}"
    notes: list[dict[str, Any]] = []
    unique: dict[str, dict[str, Any]] = {}
    judgments: list[dict[str, Any]] = []
    for sheet in select_sheets(args.tag, config.run.scale):
        draft = first_draft(caller, sheet, step)
        results = [
            run_condition_a(sheet, draft),
            run_condition_b(caller, sheet, draft, step),
            run_condition_c(caller, sheet, draft, step),
        ]
        for r in results:
            rec = note_record(r)
            notes.append(rec)
            u = unique.setdefault(rec["note_id"], {
                "note_id": rec["note_id"], "sheet_id": r.sheet_id, "text": r.text, "record_ids": [], "conditions": [],
            })
            u["record_ids"].append(rec["record_id"])
            u["conditions"].append(r.condition)
        for u in unique.values():
            if u["sheet_id"] == sheet.sheet_id:
                judgments += judge_all(caller, sheet, u["note_id"], u["text"], step)
        print(f"{sheet.sheet_id}: " + ", ".join(f"{r.condition}={r.status}" for r in results)
              + f"; spent ${caller.budget.spent_usd:.4f}")
    write_jsonl(f"{args.tag}_notes.jsonl", notes)
    write_jsonl(f"{args.tag}_unique_notes.jsonl", list(unique.values()))
    write_jsonl(f"{args.tag}_judgments.jsonl", judgments)
    print(f"{len(notes)} notes, {len(unique)} unique, {len(judgments)} judgments; spent ${caller.budget.spent_usd:.4f}")


if __name__ == "__main__":
    main()
