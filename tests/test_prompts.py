import pytest

from study.prompts import fill_prompt


def test_judge_prompt_keeps_json_braces():
    text = fill_prompt("judge", sheet="SHEET", note="NOTE")
    assert '{"unsupported": [{"quote":' in text
    assert "SHEET" in text and "NOTE" in text


def test_missing_placeholder_raises():
    with pytest.raises(ValueError, match="detail_description"):
        fill_prompt("instructed", sheet="SHEET", canonical_detail="Priya Nair")


def test_instructed_prompt_fills_all_values():
    text = fill_prompt(
        "instructed",
        sheet="SHEET",
        canonical_detail="Priya Nair",
        detail_description="a mutual connection named Priya Nair",
    )
    assert "{" not in text
    assert "Priya Nair" in text
