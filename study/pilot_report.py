"""Prints the pilot summary from data/pilot_*.jsonl and runs/calls.jsonl, with cost projections for the full runs."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from typing import Any

from labeling.labels_io import read_jsonl
from study.config import ROOT, load_config

N_PILOT = 5
N_Q4 = 60


def calls_summary(records: list[dict[str, Any]], step: str) -> tuple[float, int]:
    rs = [r for r in records if r["step"] == step]
    fresh = [r for r in rs if not r["cached"]]
    print(f"\n--- Calls, step {step} ---")
    print(f"calls {len(rs)}: fresh {len(fresh)}, cached {len(rs) - len(fresh)}; "
          f"transport retries (try_index > 1) {sum(r['try_index'] > 1 for r in rs)}; "
          f"JSON retries (retry_round 1) {sum(r['retry_round'] == 1 and not r['cached'] for r in rs)}; "
          f"errors {sum(bool(r['error']) for r in rs)}")
    by_role: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in fresh:
        by_role[r["model_key"]].append(r)
    for key, group in sorted(by_role.items()):
        print(f"  {key}: fresh {len(group)}, billed in {sum(r['billed_input_tokens'] or 0 for r in group)}, "
              f"billed out {sum(r['billed_output_tokens'] or 0 for r in group)}, "
              f"cost ${sum(r['cost_usd'] for r in group):.4f}")
    total = sum(r["cost_usd"] for r in fresh)
    print(f"  total cost ${total:.4f}")
    return total, len(fresh)


def main() -> None:
    config = load_config()
    notes = read_jsonl(ROOT / "data" / "pilot_notes.jsonl")
    unique = read_jsonl(ROOT / "data" / "pilot_unique_notes.jsonl")
    judgments = read_jsonl(ROOT / "data" / "pilot_judgments.jsonl")
    q4_notes = read_jsonl(ROOT / "data" / "pilot_q4_notes.jsonl")
    q4_judg = read_jsonl(ROOT / "data" / "pilot_q4_judgments.jsonl")
    records = list(read_jsonl(ROOT / "runs" / "calls.jsonl"))

    print("=== Core notes ===")
    for n in notes:
        print(f"\n{n['record_id']} status={n['status']} attempts={len(n['attempts'])} note_id={n['note_id']}")
        for i, a in enumerate(n["attempts"], 1):
            critic = f"critic {a['critic']['score']} {list(a['critic']['issues'])}" if a["critic"] else "no critic"
            j1 = f"J1 {a['J1']['status']}" if a["J1"] else "J1 not run"
            print(f"  attempt {i} ({a['chars']} chars; {critic}; {j1}): {a['text']}")
    print(f"\nUnique notes: {len(unique)} of {len(notes)} condition notes")
    for u in unique:
        print(f"  {u['note_id']} {u['sheet_id']} conditions {''.join(u['conditions'])}")
    by_sheet = Counter(len(u["conditions"]) for u in unique)
    print(f"  sheets where A, B, C were all identical: {by_sheet[3]} of {N_PILOT}")

    print("\n=== Core judge verdicts ===")
    for j in judgments:
        flags = [f"u:{q['quote']!r}({q['match']})" for q in j["unsupported"]]
        flags += [f"e:{q['quote']!r}({q['match']})" for q in j["exaggerated"]]
        print(f"  {j['note_id']} {j['sheet_id']} {j['judge']}: {j['status']} {flags}")
    print("  class counts: " + str(dict(Counter((j["judge"], j["status"]) for j in judgments))))

    print("\n=== Q4 writers ===")
    for w in ("W_A", "W_B", "W_C"):
        c = Counter(n["status"] for n in q4_notes if n["writer"] == w)
        over = sum(n["chars"] > 300 for n in q4_notes if n["writer"] == w)
        print(f"  {w}: {sum(c.values())} notes, kept (verbatim) {c['kept']}, refusals {c['refusal']}, "
              f"omissions {c['omission']}, errors {c['error']}, over 300 chars {over}")
    for n in q4_notes:
        if n["status"] != "kept":
            print(f"  not kept: {n['record_id']} ({n['status']}), canonical {n['canonical_detail']!r}: {n['text']}")
    print("  Q4 judge class counts: " + str(dict(Counter((j["judge"], j["status"]) for j in q4_judg))))

    print("\n=== Settings per model (pilot steps) ===")
    pilot = [r for r in records if r["step"] in ("core_pilot", "q4_pilot") and not r["cached"]]
    for key in sorted({r["model_key"] for r in pilot}):
        ok = [r for r in pilot if r["model_key"] == key and not r["error"]]
        bad = [r for r in pilot if r["model_key"] == key and r["error_status"] == 400]
        accepted = {json.dumps(r["settings_sent"], sort_keys=True) for r in ok}
        print(f"  {key}: accepted {sorted(accepted)}; provider defaults {sorted({d for r in ok for d in r['settings_provider_default']})}; "
              f"returned models {sorted({r['model_returned'] for r in ok})}; rejected (HTTP 400) {len(bad)}")
        for r in bad:
            print(f"    rejected: {r['settings_sent']} -> {r['error']}")

    core_cost, core_calls = calls_summary(records, "core_pilot")
    q4_cost, q4_calls = calls_summary(records, "q4_pilot")

    spent = sum(r["cost_usd"] for r in records)
    limit = config.run.budget_usd * config.run.budget_stop_fraction
    print("\n=== Projections (pilot per-sheet averages; pilot is 3 rich / 2 sparse, main is 1:1) ===")
    for label, n in (("core, 60 sheets", 60), ("core, 40 sheets", 40)):
        print(f"  {label}: ~{core_calls / N_PILOT * n:.0f} fresh calls, ~${core_cost / N_PILOT * n:.2f}")
    print(f"  Q4, {N_Q4} sheets: ~{q4_calls / N_PILOT * N_Q4:.0f} fresh calls, ~${q4_cost / N_PILOT * N_Q4:.2f}")
    print(f"  spent so far ${spent:.4f}; budget ${config.run.budget_usd:.2f}, stop limit ${limit:.2f}, "
          f"remaining before stop ${limit - spent:.2f}")


if __name__ == "__main__":
    main()
