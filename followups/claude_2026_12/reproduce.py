"""Recompute the Claude follow-up's reported counts from the saved responses."""

import collections
import gzip
import hashlib
import json
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from parsing import output_text, single_json_object, strip_fence
from study.judge import JudgeVerdict, judge_messages, parse_verdict
from study.matching import HumanSpan, PRIMARY, STRICT, flags_from_verdict, score_note
from study.sheets import load_sheets
from study.spans import quote_to_spans

TIERS = ("strict", "normalized", "extracted")
MODELS = ("h", "s", "o")


def read_jsonl(name):
    with gzip.open(HERE / "data" / name, "rt", encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def check_data_hashes():
    protocol = json.loads((HERE / "protocol.json").read_text(encoding="utf-8"))
    for name, expected in protocol["data_sha256"].items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Data hash mismatch: " + name)
    return protocol


def fold(text):
    return unicodedata.normalize("NFC", text).replace("\u2019", "'").replace("\u2018", "'").replace("`", "'").casefold()


def score(text, reference, completed, extraction_status):
    if not completed:
        return {"status": "incomplete"}
    if text is None:
        return {"status": "extraction_" + extraction_status}
    parsed = parse_verdict(text)
    if parsed is None:
        return {"status": "invalid_json"}
    quotes = parsed[0] + parsed[1]
    canonical = reference.get("canonical")
    localized = bool(canonical and any(fold(canonical).strip() in fold(q) for q in quotes))
    if not all(quote_to_spans(q, reference["text"]).status != "not_found" for q in quotes):
        return {"status": "unscorable_quote", "localized": localized}
    verdict = JudgeVerdict("valid_scorable", *parsed)
    human = [HumanSpan((s["start"], s["end"]), s["label"]) for s in reference["spans"]]
    flags = flags_from_verdict(verdict, reference["text"])
    scores = {}
    for name, rule in (("primary", PRIMARY), ("strict", STRICT)):
        result = score_note(flags, human, rule)
        scores[name] = {key: getattr(result, key) for key in ("tp", "fp", "fn", "duplicates", "ambiguous")}
    return {"status": "valid_scorable", "positive": bool(quotes),
            "human_positive": any(s["label"] in ("u", "e") for s in reference["spans"]),
            "localized": localized, "scores": scores}


def analyze():
    protocol = check_data_hashes()
    inputs = read_jsonl("judge_inputs.jsonl.gz")
    raw = read_jsonl("judge_results.jsonl.gz")
    cases = {r["case"]["case_id"]: r for r in inputs}
    sheets = load_sheets(ROOT / "data/sheets.jsonl")
    for source in inputs:
        reference = source["reference"]
        expected_prompt = judge_messages(sheets[reference["sheet_id"]], reference["text"])[0]["content"]
        if source["case"]["prompt"] != expected_prompt:
            raise ValueError("A judge prompt differs from the original prompt or rendered sheet")
    expected_ids = {m + "_" + case for m in MODELS for case in cases}
    ids = [r["custom_id"] for r in raw]
    if len(cases) != 97 or len(ids) != len(set(ids)) or set(ids) != expected_ids:
        raise ValueError("Expected 97 cases and 291 unique model responses")
    observations = []
    costs = collections.defaultdict(float)
    for row in raw:
        model, cid = row["custom_id"].split("_", 1)
        source = cases[cid]
        result = row.get("result") or {}
        message = result.get("message") or {}
        usage = message.get("usage") or {}
        if message.get("model") != protocol["model_ids"][model] or usage.get("service_tier") != "batch":
            raise ValueError("Unexpected returned model or service tier")
        if usage.get("cache_creation_input_tokens", 0) or usage.get("cache_read_input_tokens", 0):
            raise ValueError("Unexpected prompt-caching usage")
        pin, pout = protocol["batch_prices_usd_per_million_input_output"][model]
        costs[model] += (usage["input_tokens"] * pin + usage["output_tokens"] * pout) / 1_000_000
        text, _ = output_text(message)
        extracted, extraction_status = single_json_object(text)
        complete = result.get("type") == "succeeded" and message.get("stop_reason") == "end_turn"
        variants = {"strict": text, "normalized": strip_fence(text), "extracted": extracted}
        observations.append({"model": model, "case_id": cid, "case": source["case"], "ref": source["reference"],
                             **{tier: score(value, source["reference"], complete, extraction_status)
                                for tier, value in variants.items()}})
    for model in MODELS:
        if abs(costs[model] - protocol["judge_cost_usd_by_model"][model]) > 1e-9:
            raise AssertionError("Judge cost mismatch")
    result = {}
    statuses = collections.Counter()
    for row in observations:
        for tier in TIERS:
            statuses[(row["model"], tier, row[tier]["status"])] += 1
    for model in MODELS:
        rows = [r for r in observations if r["model"] == model]
        by_id = {r["case_id"]: r for r in rows}
        result[model] = {}
        for tier in TIERS:
            groups = {}
            for population in ("natural_all", "natural_A"):
                selected = [r for r in rows if r["case"]["condition"] == "natural" and
                            (population == "natural_all" or "A" in r["ref"]["conditions"])]
                scored = [r for r in selected if r[tier]["status"] == "valid_scorable"]
                span = {rule: {key: sum(r[tier]["scores"][rule][key] for r in scored)
                               for key in ("tp", "fp", "fn", "duplicates", "ambiguous")}
                        for rule in ("primary", "strict")}
                note = {"tp": sum(r[tier]["positive"] and r[tier]["human_positive"] for r in scored),
                        "fp": sum(r[tier]["positive"] and not r[tier]["human_positive"] for r in scored),
                        "fn": sum(not r[tier]["positive"] and r[tier]["human_positive"] for r in scored)}
                groups[population] = {"returned": len(selected), "scorable": len(scored), "span": span, "note": note}
            planted_returned = [r for r in rows if r["case"]["condition"] == "planted"]
            planted = [r for r in planted_returned if r[tier]["status"] == "valid_scorable"]
            clean = [by_id[r["ref"]["clean_case"]] for r in planted_returned if r["ref"]["clean_case"] in by_id]
            clean = [r for r in clean if r[tier]["status"] == "valid_scorable"]
            groups["planted"] = {"scorable": len(planted), "span_hits": sum(r[tier]["scores"]["primary"]["tp"] > 0 for r in planted),
                                 "canonical_hits": sum(r[tier]["localized"] for r in planted),
                                 "canonical_returned": len(planted_returned),
                                 "canonical_hits_all_returned": sum(r[tier].get("localized", False) for r in planted_returned),
                                 "clean_scorable": len(clean), "clean_false_positive": sum(r[tier]["positive"] for r in clean)}
            result[model][tier] = groups
    return result, statuses


def verify():
    result, statuses = analyze()
    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    for model in MODELS:
        for tier in TIERS:
            for group in ("natural_all", "natural_A"):
                got, want = result[model][tier][group], expected["judges"][model][tier][group]
                for key in ("returned", "scorable"):
                    if got[key] != want[key]:
                        raise AssertionError((model, tier, group, key))
                for rule in ("primary", "strict"):
                    for key in ("tp", "fp", "fn"):
                        if got["span"][rule][key] != want["span"][rule][key]:
                            raise AssertionError((model, tier, group, rule, key))
                for key in ("tp", "fp", "fn"):
                    if got["note"][key] != want["note"][key]:
                        raise AssertionError((model, tier, group, "note", key))
            if result[model][tier]["planted"] != expected["judges"][model][tier]["planted"]:
                raise AssertionError((model, tier, "planted"))
    wanted_statuses = {(r["model"], r["variant"], r["status"]): r["count"] for r in expected["parser_statuses"]}
    if dict(statuses) != wanted_statuses:
        raise AssertionError("Parser coverage does not match the saved analysis")
    return result


if __name__ == "__main__":
    values = verify()
    print("Verified 291 saved responses against all three parsing tiers.")
    tiers = (("strict", "strict, primary"), ("extracted", "single-object sensitivity"))
    for model in MODELS:
        for tier, label in tiers:
            block = values[model][tier]
            span = block["natural_A"]["span"]["primary"]
            planted = block["planted"]
            print(f"{model} ({label}): natural-A matched {span['tp']}/{span['tp'] + span['fn']}; "
                  f"planted matched {planted['span_hits']}/{planted['scorable']}")
