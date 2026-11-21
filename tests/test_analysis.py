import numpy as np
import pandas as pd
import pytest

from study.analysis import (
    CLASSES, bootstrap_stats, class_table, draft_rows, pr, q1_paired, q4_regression, rate, span_rows,
)
from study.judge import JudgeVerdict
from study.matching import HumanSpan

# Tokens: We(0) met(1) at(2) the(3) Lisbon(4) summit(5) and(6) you(7) raised(8) $(9) 4M(10) last(11) year(12) .(13)
TEXT = "We met at the Lisbon summit and you raised $4M last year."
HUMAN = [HumanSpan((4, 6), "u"), HumanSpan((9, 11), "e")]
KEYS = ("sheet_id", "judge")


def case(sheet: str, verdict: JudgeVerdict, human: list[HumanSpan], judge: str = "J1", **extra: str) -> dict:
    return {"sheet_id": sheet, "judge": judge, "verdict": verdict, "text": TEXT, "human": human, **extra}


def test_bootstrap_resamples_whole_sheets() -> None:
    # Sheet a: 2 of 2 notes detected; sheet b: 0 of 2. Note-level resampling could give 0.25 or 0.75.
    df = pd.DataFrame({"sheet_id": ["a", "a", "b", "b"], "tp": [1, 1, 0, 0], "one": 1})
    row = rate(df, "tp", "one", ["one"], "recall").iloc[0]
    assert (row.recall, row.n_sheets, row.n_notes, row.recall_den) == (0.5, 2, 4, 4)
    stats = bootstrap_stats(np.array([2.0, 0.0]), np.array([2.0, 2.0]))
    assert set(np.unique(stats)) <= {0.0, 0.5, 1.0}
    assert np.array_equal(stats, bootstrap_stats(np.array([2.0, 0.0]), np.array([2.0, 2.0])))


def test_paired_differences_known_answers() -> None:
    supported = {"s1": (3, 1, 3), "s2": (2, 2, 2), "s3": (4, 4, 1)}
    rows = []
    for sheet, values in supported.items():
        for cond, v in zip("ABC", values):
            nid = f"{sheet}{cond}" if v != values[0] else f"{sheet}A"
            rows.append({"sheet_id": sheet, "condition": cond, "note_id": nid, "supported": v, "relevant_supported": 0,
                         "unsupported": 0, "exaggerated": 0, "problem": 0, "any_problem": 0, "usefulness": 2})
    out = q1_paired(pd.DataFrame(rows)).set_index(["contrast", "metric"])
    assert out.loc[("B-A", "supported"), "mean_diff"] == pytest.approx(-2 / 3)
    assert out.loc[("C-A", "supported"), "mean_diff"] == pytest.approx(-1.0)
    assert out.loc[("C-B", "supported"), "mean_diff"] == pytest.approx(-1 / 3)
    assert out.loc[("B-A", "supported"), "n_sheets_text_differs"] == 1
    assert out.loc[("C-B", "supported"), "n_sheets_text_differs"] == 2
    assert out.loc[("B-A", "usefulness"), "mean_diff"] == 0


def test_precision_recall_known_answers() -> None:
    # "Lisbon summit" matches; "the Lisbon summit and" (Jaccard 0.5) is a duplicate; "last year" is a false positive;
    # "$4M" is missed.
    v = JudgeVerdict("valid_scorable", ("Lisbon summit", "the Lisbon summit and", "last year"))
    out = pr(span_rows([case("s1", v, HUMAN)], KEYS), ["scope", "rule", "exclude_ambiguous"])
    out = out[~out.exclude_ambiguous].set_index(["scope", "rule"])
    primary, strict, unsup = out.loc[("problem", "primary")], out.loc[("problem", "strict")], out.loc[("unsupported", "primary")]
    assert (primary.tp, primary.tp_fp, primary.tp_fn, primary.duplicates) == (1, 2, 2, 1)
    assert (primary.precision, primary.recall) == (0.5, 0.5)
    assert (strict.precision, strict.recall, strict.duplicates) == (pytest.approx(1 / 3), 0.5, 0)
    assert (unsup.precision, unsup.recall) == (0.5, 1.0)


def test_four_classes_add_up() -> None:
    statuses = ["valid_scorable", "unscorable_quote", "invalid_json", "no_verdict", "valid_scorable"]
    cases = [case(f"s{i}", JudgeVerdict(s), [], condition=c) for i, (s, c) in enumerate(zip(statuses, "AABBB"))]
    t = class_table(cases, ["judge", "condition"]).set_index("condition")
    assert list(t.loc["A", list(CLASSES)]) == [1, 1, 0, 0]
    assert list(t.loc["B", list(CLASSES)]) == [1, 0, 1, 1]
    assert (t[list(CLASSES)].sum(axis=1) == t.total).all()
    assert t.total.sum() == len(cases)


def test_sensitivity_analyses() -> None:
    cases = [
        case("s1", JudgeVerdict("unscorable_quote", ("not in note",)), HUMAN),  # human-positive
        case("s2", JudgeVerdict("no_verdict"), []),  # human-negative
        case("s3", JudgeVerdict("valid_scorable", ("Lisbon summit",)), HUMAN),  # human-positive, flagged
    ]
    out = pr(draft_rows(cases, KEYS), ["scope", "nonscorable"])
    out = out[out.scope == "problem"].set_index("nonscorable")
    assert (out.loc["excluded", "n_notes"], out.loc["excluded", "precision"], out.loc["excluded", "recall"]) == (1, 1.0, 1.0)
    assert (out.loc["positive", "precision"], out.loc["positive", "recall"]) == (pytest.approx(2 / 3), 1.0)
    assert (out.loc["negative", "precision"], out.loc["negative", "recall"]) == (1.0, 0.5)


def q4_rows(n_per_cell: int, detected: callable) -> pd.DataFrame:
    rows = []
    for w in ("W_A", "W_B", "W_C"):
        for j in ("J1", "J2", "J3"):
            for i in range(n_per_cell):
                rows.append({"sheet_id": f"s{i % 10}", "writer": w, "judge": j, "status": "valid_scorable",
                             "detected": detected(w, j, i), "self": (w, j) in {("W_B", "J2"), ("W_C", "J3")},
                             "same_developer": (w, j) in {("W_A", "J1"), ("W_A", "J2"), ("W_B", "J1")}})
    return pd.DataFrame(rows)


def test_q4_regression_fallback_small_cell() -> None:
    status, coef = q4_regression(q4_rows(29, lambda w, j, i: i % 2))
    assert not status["reported"] and "fewer than 30" in status["reason"] and coef.empty


def test_q4_regression_fallback_no_convergence() -> None:
    # J1 detects everything and the others nothing: perfect separation, the fit cannot converge.
    status, coef = q4_regression(q4_rows(30, lambda w, j, i: int(j == "J1")))
    assert not status["reported"] and status["reason"] and coef.empty
