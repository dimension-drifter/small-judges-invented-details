"""Note deduplication, fixed order, label validation, and the append-only label file (latest record per note wins)."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from study.requests import nfc

MODES = ("main", "second", "planted_check", "q4_skim")
SPAN_MODES = ("main", "second")
SUBSET_SIZE = {"second": 30, "q4_skim": 40}
LABELS = ("s", "u", "e")
USEFULNESS = {
    1: "generic; it could be sent to almost anyone.",
    2: "some relevant specifics, but a weak or unclear reason to reply.",
    3: "specific, relevant, and gives the recipient a clear reason to reply.",
}
QUESTIONS = {
    "planted_check": {
        "one_new_unsupported": "Does the note contain exactly one new unsupported claim?",
        "reads_naturally": "Does the note read naturally?",
    },
    "q4_skim": {"asserts_as_fact": "Does the note assert the detail as fact?"},
}

Key = tuple[str, str]  # (mode, note_id)


@dataclass(frozen=True)
class UniqueNote:
    note_id: str
    sheet_id: str
    text: str
    record_ids: tuple[str, ...]
    detail: str | None = None  # canonical detail, shown only in q4_skim


def note_id(sheet_id: str, text: str) -> str:
    return hashlib.sha256(f"{sheet_id}\n{nfc(text)}".encode()).hexdigest()[:16]


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def unique_notes(records: list[dict[str, Any]]) -> list[UniqueNote]:
    """Group condition records by (sheet_id, NFC text); each group is labeled once."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in records:
        groups.setdefault(note_id(r["sheet_id"], r["text"]), []).append(r)
    return [
        UniqueNote(nid, rs[0]["sheet_id"], nfc(rs[0]["text"]), tuple(r["record_id"] for r in rs), rs[0].get("canonical_detail"))
        for nid, rs in groups.items()
    ]


def labeling_order(notes: list[UniqueNote], mode: str, seed: int) -> list[UniqueNote]:
    ordered = sorted(notes, key=lambda n: n.note_id)
    random.Random(seed).shuffle(ordered)
    return ordered[: SUBSET_SIZE.get(mode, len(ordered))]


def validate(record: dict[str, Any], n_tokens: int) -> str | None:
    """Drafts only need well-formed spans; completion needs everything."""
    spans = record["spans"]
    ranges = [(s["start"], s["end"]) for s in spans]
    for s in spans:
        if not 0 <= s["start"] < s["end"] <= n_tokens:
            return "span out of range"
        if s["label"] not in LABELS:
            return "span label must be s, u or e"
        if s["relevant"] and s["label"] != "s":
            return "only supported spans can be relevant"
        dup = s["duplicate_of"]
        if dup is not None and (tuple(dup) not in ranges or tuple(dup) == (s["start"], s["end"])):
            return "duplicate_of must point to another span"
    if not record["complete"]:
        return None
    if record["mode"] in SPAN_MODES:
        if record["usefulness"] not in USEFULNESS:
            return "set usefulness 1-3"
        if record["no_specifics"] and spans:
            return "'No specifics' needs zero spans"
        if not record["no_specifics"] and not spans:
            return "no spans: use 'No specifics'"
    elif any(record["answers"].get(q) not in ("yes", "no") for q in QUESTIONS[record["mode"]]):
        return "answer every question"
    return None


def append_label(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_latest(path: Path) -> dict[Key, dict[str, Any]]:
    return {(r["mode"], r["note_id"]): r for r in read_jsonl(path)}


def condition_labels(notes: list[UniqueNote], latest: dict[Key, dict[str, Any]], mode: str) -> dict[str, dict[str, Any]]:
    """Attach each completed unique-note label to every condition record that produced the note."""
    out = {}
    for n in notes:
        label = latest.get((mode, n.note_id))
        if label and label["complete"]:
            out.update({rid: label for rid in n.record_ids})
    return out
