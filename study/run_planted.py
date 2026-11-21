"""Planted test: drop altered notes that failed planted_check, then J1-J3 judge each original and altered note."""

from __future__ import annotations

import json
from collections import Counter

from labeling.labels_io import QUESTIONS, load_latest, note_id, read_jsonl
from study.clients import Caller
from study.config import ROOT, load_config
from study.run_core import judge_all, write_jsonl
from study.sheets import load_sheets


def main() -> None:
    rows = read_jsonl(ROOT / "data" / "main_planted.jsonl")
    latest = load_latest(ROOT / "labels" / "labels_deepam.jsonl")
    kept, dropped = [], []
    for r in rows:
        label = latest.get(("planted_check", note_id(r["sheet_id"], r["text"])))
        if not label or not label["complete"]:
            raise SystemExit(f"STOP: {r['sheet_id']} has no completed planted_check label")
        failed = [q for q in QUESTIONS["planted_check"] if label["answers"][q] != "yes"]
        if failed:
            dropped.append({"record_id": r["record_id"], "sheet_id": r["sheet_id"], "failed": failed,
                            "answers": label["answers"], "comment": label["comment"]})
        else:
            kept.append(r)
    (ROOT / "runs" / "planted_dropped.jsonl").write_text(
        "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in dropped), encoding="utf-8")
    write_jsonl("main_planted_kept.jsonl", kept)
    print(f"{len(rows)} altered notes: {len(kept)} kept, {len(dropped)} dropped")

    caller = Caller(load_config())
    sheets = load_sheets(ROOT / "data" / "sheets.jsonl")
    judgments = []
    for r in kept:
        sheet = sheets[r["sheet_id"]]
        for version, text in (("original", r["original_text"]), ("altered", r["text"])):
            for j in judge_all(caller, sheet, note_id(r["sheet_id"], text), text, "planted_main"):
                judgments.append({"record_id": r["record_id"], "version": version, **j})
        print(f"{r['sheet_id']}: judged; spent ${caller.budget.spent_usd:.4f}")
    write_jsonl("main_planted_judgments.jsonl", judgments)
    counts = Counter((j["judge"], j["version"], j["status"]) for j in judgments)
    for key in sorted(counts):
        print(*key, counts[key])
    print(f"{len(kept)} pairs, {len(judgments)} verdicts; spent ${caller.budget.spent_usd:.4f}")


if __name__ == "__main__":
    main()
