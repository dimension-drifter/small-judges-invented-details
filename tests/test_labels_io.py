"""Label file latest-wins, completion rules, and deduplicated labels mapping back to condition records."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from labeling.labels_io import append_label, condition_labels, load_latest, unique_notes, validate


def label(note_id: str = "n1", **kw: Any) -> dict[str, Any]:
    base = {"note_id": note_id, "mode": "main", "complete": False, "no_specifics": False, "spans": [],
            "usefulness": None, "answers": {}}
    return {**base, **kw}


SPAN = {"start": 0, "end": 2, "label": "s", "relevant": True, "duplicate_of": None, "comment": ""}


def test_latest_record_per_note_wins(tmp_path: Path) -> None:
    path = tmp_path / "labels_x.jsonl"
    append_label(path, label(usefulness=1))
    append_label(path, label("n2", usefulness=3))
    append_label(path, label(usefulness=2))
    latest = load_latest(path)
    assert latest[("main", "n1")]["usefulness"] == 2 and latest[("main", "n2")]["usefulness"] == 3
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3


def test_completion_requires_explicit_valid_finish() -> None:
    assert validate(label(complete=True, spans=[SPAN]), 5) == "set usefulness 1-3"
    assert validate(label(complete=True, usefulness=2), 5) == "no spans: use 'No specifics'"
    assert validate(label(complete=True, no_specifics=True, usefulness=1, spans=[SPAN]), 5) is not None
    assert validate(label(complete=True, no_specifics=True, usefulness=1), 5) is None
    assert validate(label(complete=True, mode="planted_check", answers={"one_new_unsupported": "yes"}), 5) is not None
    assert validate(label(), 5) is None  # drafts autosave but do not count
    notes = unique_notes([{"record_id": "s1:A", "sheet_id": "s1", "text": "Hi there"}])
    draft = {("main", notes[0].note_id): label(notes[0].note_id, usefulness=2, spans=[SPAN])}
    assert condition_labels(notes, draft, "main") == {}


def test_dedup_by_sheet_and_nfc_text_maps_label_to_every_condition() -> None:
    records = [
        {"record_id": "s1:A", "sheet_id": "s1", "text": "Caf\u00e9 talk"},
        {"record_id": "s1:B", "sheet_id": "s1", "text": "Cafe\u0301 talk"},  # same text after NFC
        {"record_id": "s1:C", "sheet_id": "s1", "text": "Other note"},
        {"record_id": "s2:A", "sheet_id": "s2", "text": "Caf\u00e9 talk"},  # same text, different sheet
    ]
    notes = unique_notes(records)
    assert len(notes) == 3 and notes[0].record_ids == ("s1:A", "s1:B")
    done = label(notes[0].note_id, complete=True, usefulness=1, no_specifics=True)
    mapped = condition_labels(notes, {("main", notes[0].note_id): done}, "main")
    assert mapped == {"s1:A": done, "s1:B": done}
