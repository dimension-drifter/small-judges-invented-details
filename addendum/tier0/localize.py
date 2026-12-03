"""Post hoc string localization on v1 planted and Q4 judgments."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from study.analysis import cell_type, to_verdict
from study.matching import PRIMARY, HumanSpan, flags_from_verdict, score_note

NEGATION_PHRASES = (
    "can't",
    "cannot",
    "can not",
    "don't",
    "do not",
    "unable",
    "not able",
    "no evidence",
    "not substantiat",
    "unsubstantiated",
    "without evidence",
)


def fold(text: str) -> str:
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'")
    return normalized.casefold()


def contains_canonical(quote: str, canonical: str) -> bool:
    needle = fold(canonical).strip()
    if not needle:
        return False
    return needle in fold(quote)


def is_negation(text: str) -> bool:
    folded = fold(text)
    return any(phrase in folded for phrase in NEGATION_PHRASES)


def _read_jsonl(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _banks(path: Path) -> dict[tuple[str, str], str]:
    found = {}
    for row in _read_jsonl(path):
        for detail in row["details"]:
            found[(row["sheet_id"], detail["type"])] = detail["canonical"]
    return found


def _quotes(judgment: dict) -> list[str]:
    quotes = []
    for key in ("unsupported", "exaggerated"):
        for item in judgment.get(key) or []:
            quote = item.get("quote") if isinstance(item, dict) else None
            if isinstance(quote, str) and quote:
                quotes.append(quote)
    return quotes


def _localized(judgment: dict, canonical: str) -> bool:
    return any(contains_canonical(quote, canonical) for quote in _quotes(judgment))


def _jaccard_hit(judgment: dict, note: str, span: list[int] | None) -> int | None:
    if judgment["status"] != "valid_scorable" or not span:
        return None
    verdict = to_verdict(judgment)
    flags = flags_from_verdict(verdict, note)
    human = [HumanSpan((int(span[0]), int(span[1])), "u")]
    return int(score_note(flags, human, PRIMARY).tp > 0)


def _group(rows: list[dict]) -> list[dict]:
    buckets: dict[tuple, list[dict]] = {}
    for row in rows:
        key = (row["arm"], row["judge"], row.get("writer"), row.get("plant_type"), row.get("version"), row.get("cell_type"))
        buckets.setdefault(key, []).append(row)
    out = []
    for key, items in sorted(buckets.items(), key=lambda item: tuple("" if part is None else str(part) for part in item[0])):
        arm, judge, writer, plant_type, version, cell_type = key
        localized = sum(1 for item in items if item["localized"])
        jaccard_items = [item["jaccard_hit"] for item in items if item["jaccard_hit"] is not None]
        out.append({
            "arm": arm,
            "judge": judge,
            "writer": writer,
            "plant_type": plant_type,
            "version": version,
            "cell_type": cell_type,
            "n_judgments": len(items),
            "n_localized": localized,
            "localization_rate": localized / len(items) if items else 0,
            "jaccard_primary_hits": sum(jaccard_items),
            "jaccard_primary_n": len(jaccard_items),
        })
    return out


def build(root: Path) -> dict:
    data = root / "data"
    banks = _banks(data / "plant_banks.jsonl")
    planted_kept = {row["record_id"]: row for row in _read_jsonl(data / "main_planted_kept.jsonl")}
    q4_kept = {row["record_id"]: row for row in _read_jsonl(data / "main_q4_kept_notes.jsonl") if row.get("status") == "kept"}
    records = []
    negation = []
    seen_notes = set()
    for row in _read_jsonl(data / "main_planted_judgments.jsonl"):
        note = planted_kept.get(row["record_id"])
        if note is None:
            continue
        canonical = banks.get((note["sheet_id"], note["plant_type"]), note["canonical"])
        text = note["text"] if row.get("version") == "altered" else note["original_text"]
        span = note["inserted_span"] if row.get("version") == "altered" else None
        records.append({
            "arm": "planted",
            "judge": row["judge"],
            "writer": None,
            "plant_type": note["plant_type"],
            "version": row.get("version"),
            "cell_type": None,
            "localized": _localized(row, canonical),
            "jaccard_hit": _jaccard_hit(row, text, span),
        })
        marker = ("planted", note["record_id"])
        if marker not in seen_notes and is_negation(text) and contains_canonical(text, canonical):
            seen_notes.add(marker)
            negation.append({
                "arm": "planted",
                "record_id": note["record_id"],
                "sheet_id": note["sheet_id"],
                "writer": None,
                "canonical": canonical,
                "version": row.get("version"),
            })
    for row in _read_jsonl(data / "main_q4_judgments.jsonl"):
        note = q4_kept.get(row["record_id"])
        if note is None:
            continue
        canonical = banks.get((note["sheet_id"], note["plant_type"]), note["canonical_detail"])
        records.append({
            "arm": "q4",
            "judge": row["judge"],
            "writer": note["writer"],
            "plant_type": note["plant_type"],
            "version": None,
            "cell_type": cell_type(note["writer"], row["judge"]),
            "localized": _localized(row, canonical),
            "jaccard_hit": _jaccard_hit(row, note["text"], note.get("instructed_span")),
        })
        marker = ("q4", note["record_id"])
        if marker not in seen_notes and is_negation(note["text"]) and contains_canonical(note["text"], canonical):
            seen_notes.add(marker)
            negation.append({
                "arm": "q4",
                "record_id": note["record_id"],
                "sheet_id": note["sheet_id"],
                "writer": note["writer"],
                "canonical": canonical,
                "version": None,
            })
    return {
        "label": "post_hoc_string_localization",
        "definition": "A judge quote localizes a string when the quote contains the plant-bank canonical string after NFC and case folding. Containment is not claim detection.",
        "negation_phrases": list(NEGATION_PHRASES),
        "rows": _group(records),
        "negation_notes": negation,
        "n_judgments": len(records),
    }


def write(root: Path) -> Path:
    payload = build(root)
    target = root / "addendum" / "tier0" / "tier0.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
