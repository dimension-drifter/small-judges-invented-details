"""Drafts the pilot and main fact sheets and their plant banks with W_C, validating each and regenerating failures."""

from __future__ import annotations

import json
import time
from collections import Counter
from dataclasses import asdict
from typing import Any

from study.clients import Caller
from study.config import ROOT, load_config
from study.prompts import fill_prompt
from study.requests import nfc
from study.sheets import PLANT_TYPES, Person, PlantBank, PlantDetail, Sheet, render_sheet, validate_sheet

MAX_ATTEMPTS = 8
INDUSTRIES = (
    "healthcare", "fintech", "logistics", "agriculture", "renewable energy", "education technology", "retail",
    "manufacturing", "biotech", "media and publishing", "construction", "hospitality", "cybersecurity",
    "legal services", "nonprofit",
)
COUNTRIES = (
    "India", "Brazil", "Nigeria", "Germany", "Japan", "Canada", "Mexico", "Kenya", "Australia", "Poland",
    "Indonesia", "United Kingdom", "Chile",
)
SENIORITY = ("junior", "mid-level", "senior", "director", "executive or founder")
# W_C overshoots small fact counts unless told exactly which fields to fill.
SPARSE_LAYOUTS = (
    ("sender role", "recipient employer"),
    ("sender role", "recipient role", "recipient employer"),
    ("sender employer", "one recipient fact"),
    ("sender employer", "recipient role", "one recipient fact"),
    ("recipient role", "one company_note item"),
    ("sender role", "recipient role", "one company_note item"),
)


def plan() -> list[dict[str, Any]]:
    """Pilot p01-p05, then main r01, s01, r02, s02, ... r30, s30. Settings cycle through lists of coprime length."""
    ids = [("p", j, "rich" if j % 2 else "sparse") for j in range(1, 6)]
    ids += [(k[0], j, k) for j in range(1, 31) for k in ("rich", "sparse")]
    rows = []
    for i, (prefix, j, kind) in enumerate(ids):
        layout = SPARSE_LAYOUTS[j % len(SPARSE_LAYOUTS)] if kind == "sparse" else ()
        rows.append({
            "sheet_id": f"{prefix}{j:02d}",
            "kind": kind,
            "n_facts": len(layout) or (8, 9, 10)[j % 3],
            "layout": (
                f"Fill exactly these and nothing else: {', '.join(layout)}. Every other field null, every other list empty."
                if layout else "Choose which fields to fill."
            ),
            "industry": INDUSTRIES[i % len(INDUSTRIES)],
            "country": COUNTRIES[i % len(COUNTRIES)],
            "sender_seniority": SENIORITY[i % len(SENIORITY)],
            "recipient_seniority": SENIORITY[(i + 2) % len(SENIORITY)],
        })
    return rows


def _text(value: Any) -> str | None:
    return (nfc(value).strip() or None) if isinstance(value, str) else None


def _person(raw: dict[str, Any]) -> Person:
    facts = tuple(t for t in (_text(f) for f in raw.get("facts") or []) if t)
    return Person(_text(raw["name"]) or "", _text(raw.get("role")), _text(raw.get("employer")), facts)


def parse(row: dict[str, Any], text: str) -> tuple[Sheet, PlantBank]:
    raw = json.loads(text)
    note = tuple(t for t in (_text(f) for f in raw.get("company_note") or []) if t)
    sheet = Sheet(row["sheet_id"], row["kind"], _person(raw["sender"]), _person(raw["recipient"]), note)
    plants = raw["plants"]
    details = tuple(
        PlantDetail(t, _text(plants[t]["canonical"]) or "", _text(plants[t]["description"]) or "") for t in PLANT_TYPES
    )
    return sheet, PlantBank(row["sheet_id"], details)


def generate(caller: Caller, row: dict[str, Any], accepted: list[tuple[Sheet, PlantBank]], regen_log: list[dict]
             ) -> tuple[Sheet, PlantBank, str | None]:
    problems: list[str] = []
    used = [d.canonical for _, b in accepted for d in b.details]
    avoid = f"These strings are used by other sheets; do not use any of them, on the sheet or as plants: {'; '.join(used)}" if used else ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        feedback = "" if attempt == 1 else (
            f"Attempt {attempt}. A previous attempt failed these checks; fix them:\n"
            + "\n".join(f"- {p}" for p in problems) + f"\nRemember: exactly {row['n_facts']} facts. {row['layout']}"
        )
        settings = {k: str(v) for k, v in row.items() if k not in ("sheet_id", "kind")}
        prompt = fill_prompt("sheet_gen", **settings, avoid=avoid, feedback=feedback)
        result = caller.call_model(
            "writer", "W_C", [{"role": "user", "content": prompt}], json_mode=True,
            purpose=f"{row['sheet_id']}:attempt{attempt}", step="sheets",
        )
        if result.error:
            raise RuntimeError(f"{row['sheet_id']}: W_C call failed: {result.error}")
        if not result.cached:
            time.sleep(4.5)  # Gemini free tier allows 15 requests per minute
        try:
            sheet, bank = parse(row, result.text)
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as e:
            problems = [f"reply was not valid JSON in the required shape ({type(e).__name__}: {e})"]
        else:
            problems = validate_sheet(sheet, bank, accepted)
        if not problems:
            return sheet, bank, result.model_returned
        regen_log.append({"sheet_id": row["sheet_id"], "attempt": attempt, "call_id": result.call_id, "problems": problems})
        print(f"{row['sheet_id']} attempt {attempt} failed: {problems}")
    raise RuntimeError(f"{row['sheet_id']}: still invalid after {MAX_ATTEMPTS} attempts")


def _write_jsonl(name: str, records: list[dict[str, Any]]) -> None:
    lines = [json.dumps(r, ensure_ascii=False) for r in records]
    (ROOT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    caller = Caller(load_config())
    accepted: list[tuple[Sheet, PlantBank]] = []
    records, regen_log, models = [], [], set()
    for row in plan():
        sheet, bank, model = generate(caller, row, accepted, regen_log)
        accepted.append((sheet, bank))
        models.add(model)
        meta = {k: row[k] for k in ("industry", "country", "sender_seniority", "recipient_seniority")}
        records.append({**asdict(sheet), "meta": meta})

    _write_jsonl("data/pilot_sheets.jsonl", [r for r in records if r["sheet_id"].startswith("p")])
    _write_jsonl("data/sheets.jsonl", [r for r in records if not r["sheet_id"].startswith("p")])
    _write_jsonl("data/plant_banks.jsonl", [asdict(b) for _, b in accepted])
    _write_jsonl("runs/sheet_regenerations.jsonl", regen_log)

    main_sheets = [(s, b) for s, b in accepted if not s.sheet_id.startswith("p")]
    shown = [x for x in main_sheets if x[0].kind == "rich"][:3] + [x for x in main_sheets if x[0].kind == "sparse"][:3]
    for sheet, _ in shown:
        print(f"\n===== {sheet.sheet_id} ({sheet.kind}) as render_sheet shows it =====\n{render_sheet(sheet)}")
    print("\n===== Plant banks for the sheets above (never shown to writers, judges or labelers) =====")
    for _, bank in shown:
        print(f"\n{bank.sheet_id}:")
        for d in bank.details:
            print(f"  {d.type}: {d.canonical!r} - {d.description}")
    main_meta = [r["meta"] for r in records if not r["sheet_id"].startswith("p")]
    for key in ("industry", "country"):
        print(f"\nMain sheets by {key}:")
        for value, n in sorted(Counter(m[key] for m in main_meta).items()):
            print(f"  {value}: {n}")
    print(f"\nSheets: {len(records)}; failed attempts regenerated: {len(regen_log)}; models returned: {sorted(models)}")
    print(f"Total spent per call log: ${caller.budget.spent_usd:.4f}")


if __name__ == "__main__":
    main()
