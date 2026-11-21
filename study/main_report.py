"""Prints the main-run summary from data/main_*.jsonl and runs/calls.jsonl (counts only, no metrics)."""

from __future__ import annotations

from collections import Counter

from labeling.labels_io import read_jsonl
from study.config import ROOT

CLASSES = ("valid_scorable", "unscorable_quote", "invalid_json", "no_verdict")


def calls_summary(records: list[dict], step: str) -> None:
    rs = [r for r in records if r["step"] == step]
    fresh = [r for r in rs if not r["cached"]]
    print(f"\n--- Calls, step {step} ---")
    print(f"calls {len(rs)}: fresh {len(fresh)}, cached {len(rs) - len(fresh)}; "
          f"transport retries (try_index > 1) {sum(r['try_index'] > 1 for r in rs)}; "
          f"JSON retries (fresh, retry_round 1) {sum(r['retry_round'] == 1 and not r['cached'] for r in rs)}; "
          f"errors {sum(bool(r['error']) for r in rs)}; HTTP 400 {sum(r.get('error_status') == 400 for r in rs)}")
    for key in sorted({r["model_key"] for r in fresh}):
        g = [r for r in fresh if r["model_key"] == key]
        print(f"  {key}: fresh {len(g)}, billed in {sum(r['billed_input_tokens'] or 0 for r in g)}, "
              f"billed out {sum(r['billed_output_tokens'] or 0 for r in g)}, cost ${sum(r['cost_usd'] for r in g):.4f}, "
              f"returned {sorted({r['model_returned'] for r in g if r['model_returned']})}")
    print(f"  total cost ${sum(r['cost_usd'] for r in fresh):.4f}")


def main() -> None:
    notes = read_jsonl(ROOT / "data" / "main_notes.jsonl")
    unique = read_jsonl(ROOT / "data" / "main_unique_notes.jsonl")
    judgments = read_jsonl(ROOT / "data" / "main_judgments.jsonl")
    records = list(read_jsonl(ROOT / "runs" / "calls.jsonl"))

    print("=== Core notes per condition and status ===")
    for cond in "ABC":
        c = Counter(n["status"] for n in notes if n["condition"] == cond)
        print(f"  {cond}: {sum(c.values())} notes {dict(c)}; over 300 chars "
              f"{sum(n['chars'] > 300 for n in notes if n['condition'] == cond)}")
    print(f"Unique notes {len(unique)} of {len(notes)}; duplicate rate {1 - len(unique) / len(notes):.3f}")
    print(f"  sheets with A, B, C identical: {Counter(len(u['conditions']) for u in unique)[3]}")

    print("\n=== Judge verdict classes per judge and condition (condition-level records) ===")
    conds = {u["note_id"]: u["conditions"] for u in unique}
    for judge in ("J1", "J2", "J3"):
        js = [j for j in judgments if j["judge"] == judge]
        print(f"  {judge} unique notes: " + str({k: sum(j['status'] == k for j in js) for k in CLASSES}))
        for cond in "ABC":
            print(f"    {cond}: " + str({k: sum(j["status"] == k and cond in conds[j["note_id"]] for j in js)
                                        for k in CLASSES}))

    q4_path = ROOT / "data" / "main_q4_notes.jsonl"
    if q4_path.exists():
        q4 = read_jsonl(q4_path)
        q4_j = read_jsonl(ROOT / "data" / "main_q4_judgments.jsonl")
        print("\n=== Q4 writers ===")
        for w in ("W_A", "W_B", "W_C"):
            c = Counter(n["status"] for n in q4 if n["writer"] == w)
            print(f"  {w}: {sum(c.values())} notes, kept {c['kept']}, refusals {c['refusal']}, "
                  f"omissions {c['omission']}, errors {c['error']}")
        print("Q4 judge classes per judge: " + str({j: {k: sum(x["judge"] == j and x["status"] == k for x in q4_j)
                                                         for k in CLASSES} for j in ("J1", "J2", "J3")}))

    calls_summary(records, "core_main")
    if q4_path.exists():
        calls_summary(records, "q4_main")
    print(f"\nTotal spent, all steps: ${sum(r['cost_usd'] for r in records if not r['cached']):.4f}")


if __name__ == "__main__":
    main()
