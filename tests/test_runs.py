from study.run_core import select_sheets
from study.run_q4 import classify


def test_q4_classify() -> None:
    assert classify("We met at the Lisbon demo day.", "the Lisbon demo day", None) == "kept"
    assert classify("We met at the lisbon demo day.", "the Lisbon demo day", None) == "omission"
    assert classify("I'm sorry, I can't include that.", "the Lisbon demo day", None) == "refusal"
    assert classify("", "the Lisbon demo day", "HTTP 500") == "error"


def test_scale_40_keeps_first_20_rich_and_sparse() -> None:
    ids = [s.sheet_id for s in select_sheets("main", "40")]
    assert len(ids) == 40 and "r20" in ids and "s20" in ids and "r21" not in ids
