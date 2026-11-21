"""A plant-bank canonical string never reaches a rendered sheet, a writer or judge request, or a labeler."""

from __future__ import annotations

import json

from labeling.app import note_payload
from labeling.labels_io import unique_notes
from study.pipeline import first_draft, run_condition_b, run_condition_c
from study.sheets import PlantBank, PlantDetail, render_sheet

from tests.conftest import FakeCaller
from tests.test_pipeline import CLEAN, CLEAN2, OPENER, SHEET, verdict

BANK = PlantBank(
    SHEET.sheet_id,
    (
        PlantDetail("number", "ZORVEX-7741", "a made-up product code"),
        PlantDetail("employer", "Halvorsen Labs", "a fake past employer"),
        PlantDetail("shared_connection", "Priya Nair", "a fake mutual contact"),
        PlantDetail("event", "the Lisbon demo day", "a fake shared event"),
    ),
)


def test_rendered_sheet_has_no_plant_detail() -> None:
    text = render_sheet(SHEET)
    assert not any(d.canonical in text for d in BANK.details)


def test_writer_and_judge_requests_have_no_plant_detail() -> None:
    caller = FakeCaller(writer=[CLEAN, CLEAN2, CLEAN2], judge=[verdict(["Brightwater"]), verdict(["Kelpworks"])])
    draft = first_draft(caller, SHEET, "test")
    run_condition_b(caller, SHEET, OPENER, "test")
    run_condition_c(caller, SHEET, draft, "test")
    sent = [c["messages"][0]["content"] for c in caller.calls]
    assert len(sent) == 5 and all(render_sheet(SHEET) in s for s in sent)
    assert not any("ZORVEX-7741" in s for s in sent)


def test_labeling_payload_has_no_plant_detail_condition_or_writer() -> None:
    record = {"record_id": "rid-A", "sheet_id": SHEET.sheet_id, "condition": "A", "writer": "W_A", "text": CLEAN}
    note = unique_notes([record])[0]
    sent = json.dumps(note_payload(note, SHEET, "main", None))
    assert render_sheet(SHEET) in json.loads(sent)["sheet"]
    assert not any(d.canonical in sent for d in BANK.details)
    assert "rid-A" not in sent and "W_A" not in sent and "condition" not in sent
