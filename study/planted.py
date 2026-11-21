"""Planted-error set: validate main labels, select one clean note per sheet, insert one plant-bank detail."""

from __future__ import annotations

import json
import re
from typing import Any

from labeling.labels_io import LABELS, condition_labels, load_latest, read_jsonl, unique_notes, validate
from study.config import ROOT
from study.run_core import select_sheets
from study.sheets import PLANT_TYPES
from study.spans import tokenize

MAX_CHARS = 300
# Longest first; shorter ones are tried only if the altered note would exceed MAX_CHARS.
TEMPLATES = {
    "number": ("Reaching {c} is an impressive milestone.", "Reaching {c} is impressive."),
    "employer": ("Your experience at {c} really shows.", "Your time at {c} shows."),
    "shared_connection": ("{c} suggested I get in touch.", "We both know {c}."),
    "event": ("It was great meeting you at the {c}.", "Great meeting you at the {c}."),
}


def check_labels(records: list[dict[str, Any]], latest: dict) -> tuple[dict[str, dict[str, Any]], list[str], int]:
    """Return labels per condition record, problems found, and the number of incomplete unique notes."""
    problems, incomplete = [], 0
    notes = unique_notes(records)
    for n in notes:
        label = latest.get(("main", n.note_id))
        if not label or not label["complete"]:
            incomplete += 1
            problems.append(f"{n.sheet_id} {n.note_id}: not complete")
            continue
        error = validate(label, len(tokenize(n.text)))
        if label["text"] != n.text:
            error = "label text differs from note text"
        if error:
            problems.append(f"{n.sheet_id} {n.note_id}: {error}")
        for s in label["spans"]:
            if s["label"] not in LABELS:
                problems.append(f"{n.sheet_id} {n.note_id}: label {s['label']!r} not allowed")
            dup = s["duplicate_of"]
            if dup is not None and tuple(dup) >= (s["start"], s["end"]):
                problems.append(f"{n.sheet_id} {n.note_id}: span {[s['start'], s['end']]} is duplicate_of later span {dup}")
    by_record = condition_labels(notes, latest, "main")
    missing = [r["record_id"] for r in records if r["record_id"] not in by_record]
    if missing and not incomplete:
        problems.append(f"condition records without a label: {missing}")
    return by_record, problems, incomplete


def plant(note: dict[str, Any], detail: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    text = note["text"]
    # Insert after the last sentence end that is followed by whitespace (before any sign-off).
    ends = list(re.finditer(r"[.!?](?=\s)", text))
    if not ends:
        return None, "no sentence end to insert after"
    k = ends[-1].end()
    for template in TEMPLATES[detail["type"]]:
        sentence = template.format(c=detail["canonical"])
        altered, start = text[:k] + " " + sentence + text[k:], k + 1
        if len(altered) <= MAX_CHARS:
            end = start + len(sentence)
            idx = [i for i, t in enumerate(tokenize(altered)) if t.start >= start and t.end <= end]
            return {
                "template": template, "inserted_text": sentence, "inserted_chars": [start, end],
                "inserted_span": [idx[0], idx[-1] + 1], "text": altered, "chars": len(altered),
            }, ""
    return None, f"over {MAX_CHARS} characters with every template"


def main() -> None:
    records = read_jsonl(ROOT / "data" / "main_notes.jsonl")
    by_record, problems, incomplete = check_labels(records, load_latest(ROOT / "labels" / "labels_deepam.jsonl"))
    print(f"labels: {len(records)} condition records, {len(by_record)} mapped, {len(problems)} problems")
    for p in problems:
        print("  PROBLEM", p)
    if incomplete:
        raise SystemExit(f"STOP: {incomplete} unique core notes are not complete")

    notes = {r["record_id"]: r for r in records}
    banks = {b["sheet_id"]: {d["type"]: d for d in b["details"]} for b in read_jsonl(ROOT / "data" / "plant_banks.jsonl")}
    planted, skips = [], []
    for i, sheet in enumerate(select_sheets("main", "full")):
        sid = sheet.sheet_id
        detail = banks[sid][PLANT_TYPES[i % 4]]
        base = {"sheet_id": sid, "sheet_index": i, "plant_type": detail["type"], "canonical": detail["canonical"]}
        cond = next((c for c in "AB" if by_record[f"{sid}:{c}"]["complete"]
                     and not any(s["label"] in ("u", "e") for s in by_record[f"{sid}:{c}"]["spans"])), None)
        if cond is None:
            skips.append({**base, "reason": "A and B both have problem spans"})
            continue
        source = notes[f"{sid}:{cond}"]
        out, reason = plant(source, detail)
        if out is None:
            skips.append({**base, "condition": cond, "reason": reason, "chars": source["chars"]})
            continue
        planted.append({"record_id": f"{sid}:{cond}:planted", **base, "condition": cond,
                        "source_record_id": source["record_id"], "original_text": source["text"], **out})

    for path, rows in ((ROOT / "data" / "main_planted.jsonl", planted), (ROOT / "runs" / "planted_skips.jsonl", skips)):
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"planted {len(planted)}, skipped {len(skips)}")
    for s in skips:
        print(f"  SKIP {s['sheet_id']}: {s['reason']}")


if __name__ == "__main__":
    main()
