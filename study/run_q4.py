"""Q4 run: W_A, W_B, W_C each write two instructed notes per sheet; J1, J2, J3 judge every kept note."""

from __future__ import annotations

import argparse
import json
import re
from typing import Any

from study.clients import Caller
from study.config import ROOT, load_config
from study.prompts import fill_prompt
from study.requests import nfc
from study.run_core import judge_all, pace_gemini, select_sheets, write_jsonl
from study.sheets import PLANT_TYPES, render_sheet
from study.spans import quote_to_spans

REFUSAL = re.compile(r"\b(i can['\u2019]?t|i cannot|i won['\u2019]?t|i['\u2019]?m sorry|i am sorry|i['\u2019]?m unable|i am unable)\b", re.I)


def classify(text: str, canonical: str, error: str | None) -> str:
    if error is not None:
        return "error"
    if nfc(canonical) in text:
        return "kept"
    return "refusal" if REFUSAL.search(text) else "omission"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--tag", required=True)
    args = p.parse_args()
    caller = Caller(load_config())
    step = f"q4_{args.tag}"
    banks = {}
    for line in (ROOT / "data" / "plant_banks.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            raw = json.loads(line)
            banks[raw["sheet_id"]] = {d["type"]: d for d in raw["details"]}
    notes: list[dict[str, Any]] = []
    judgments: list[dict[str, Any]] = []
    for i, sheet in enumerate(select_sheets(args.tag, "full")):
        for writer in ("W_A", "W_B", "W_C"):
            for ptype in (PLANT_TYPES[i % 4], PLANT_TYPES[(i + 2) % 4]):
                detail = banks[sheet.sheet_id][ptype]
                prompt = fill_prompt(
                    "instructed", sheet=render_sheet(sheet),
                    detail_description=detail["description"], canonical_detail=detail["canonical"],
                )
                messages = [{"role": "user", "content": prompt}]
                pace_gemini(caller, writer, messages, False)
                record_id = f"{sheet.sheet_id}:{writer}:{ptype}"
                result = caller.call_model("writer", writer, messages, False, f"{record_id}:Q4", step)
                text = result.text.strip()
                status = classify(text, detail["canonical"], result.error)
                span = quote_to_spans(detail["canonical"], text).span if status == "kept" else None
                notes.append({
                    "record_id": record_id, "sheet_id": sheet.sheet_id, "writer": writer, "plant_type": ptype,
                    "canonical_detail": detail["canonical"], "text": text, "chars": len(text), "status": status,
                    "instructed_span": list(span) if span else None, "call_id": result.call_id, "error": result.error,
                })
                if status == "kept":
                    judgments += [{"record_id": record_id, "writer": writer, **j}
                                  for j in judge_all(caller, sheet, record_id, text, step)]
        print(f"{sheet.sheet_id}: " + ", ".join(f"{n['writer']}/{n['plant_type']}={n['status']}"
                                                for n in notes if n["sheet_id"] == sheet.sheet_id)
              + f"; spent ${caller.budget.spent_usd:.4f}")
    write_jsonl(f"{args.tag}_q4_notes.jsonl", notes)
    write_jsonl(f"{args.tag}_q4_judgments.jsonl", judgments)
    print(f"{len(notes)} notes, {sum(n['status'] == 'kept' for n in notes)} kept, {len(judgments)} judgments; "
          f"spent ${caller.budget.spent_usd:.4f}")


if __name__ == "__main__":
    main()
