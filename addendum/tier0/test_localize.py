from pathlib import Path

from addendum.tier0.localize import build, contains_canonical, is_negation, write


def test_containment_is_case_insensitive_and_ignores_an_empty_string() -> None:
    assert contains_canonical("Saved 78 percent", "78 Percent")
    assert contains_canonical("anything", "") is False
    assert contains_canonical("Logística del Norte", "logistica del norte") is False
    assert contains_canonical("Logística del Norte", "Logística del Norte")


def test_the_known_q4_denial_is_a_negation_and_a_plain_claim_is_not() -> None:
    denial = "I can\u2019t substantiate a 78 percent engagement improvement."
    claim = "We measured a 78 percent engagement improvement."
    assert is_negation(denial)
    assert contains_canonical(denial, "78 percent")
    assert is_negation(claim) is False


def test_real_v1_files_write_post_hoc_localization() -> None:
    root = Path(__file__).resolve().parents[2]
    payload = build(root)
    assert payload["label"] == "post_hoc_string_localization"
    assert payload["n_judgments"] > 0
    denied = [note for note in payload["negation_notes"] if note["record_id"] == "r01:W_A:number"]
    assert denied
    assert denied[0]["canonical"] == "78 percent"
    path = write(root)
    saved = path.read_text(encoding="utf-8")
    assert "post_hoc_string_localization" in saved
    assert "claim detection" in saved
