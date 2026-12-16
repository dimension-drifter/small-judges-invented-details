"""Check six-judge plots against the saved evidence and missing Q4 results."""

import runpy
from unittest.mock import patch

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from study.analysis import fig2, fig3
from study.config import ROOT
from study.judge_figures import natural_note_counts, planted_figure, planted_localization_counts


def test_natural_note_counts_use_each_judges_scorable_subset() -> None:
    data = {row.key: (human, flagged) for row, human, flagged in natural_note_counts()}
    assert set(data) == {"J1", "J2", "J3", "h", "s", "o"}
    assert (data["J1"][0].numerator, data["J1"][0].denominator) == (12, 60)
    assert (data["J1"][1].numerator, data["J1"][1].denominator) == (7, 60)
    assert (data["h"][0].numerator, data["h"][0].denominator) == (11, 59)
    assert (data["h"][1].numerator, data["h"][1].denominator) == (14, 59)
    assert (data["s"][0].numerator, data["s"][0].denominator) == (0, 1)
    assert (data["o"][0].numerator, data["o"][0].denominator) == (10, 47)


def test_localization_excludes_unparseable_responses_without_losing_jaccard_coverage() -> None:
    data = {row.key: (local, jaccard) for row, local, jaccard in planted_localization_counts()}
    assert (data["J1"][0].numerator, data["J1"][0].denominator) == (26, 26)
    assert (data["h"][0].numerator, data["h"][0].denominator) == (27, 27)
    assert (data["h"][1].numerator, data["h"][1].denominator) == (23, 26)
    assert (data["s"][0].numerator, data["s"][0].denominator) == (1, 1)
    assert (data["o"][0].numerator, data["o"][0].denominator) == (23, 23)


def test_planted_figure_displays_six_judges_and_suppresses_one_note_rates() -> None:
    with patch("matplotlib.figure.Figure.savefig"), patch("matplotlib.pyplot.close"):
        planted_figure()
        fig = plt.gcf()
        labels = [label.get_text() for label in fig.axes[0].get_yticklabels()]
        assert len(labels) == 6
        assert any("Sonnet" in label for label in labels)
        assert any("1/1, one note" == text.get_text() for text in fig.axes[0].texts)
        assert any("0/1, one note" == text.get_text() for text in fig.axes[1].texts)
        assert len(fig.axes[0].collections) == len(fig.axes[1].collections) == 5
    plt.close("all")


def test_planted_figure_rejects_historical_counts_that_disagree_with_the_comparison() -> None:
    recall = pd.read_csv(ROOT / "results" / "planted_recall.csv")
    fp = pd.read_csv(ROOT / "results" / "planted_fp.csv")
    selected = (recall.judge == "J1") & (recall.scope == "problem") & (recall.rule == "primary")
    recall.loc[selected, "recall_num"] += 1
    with pytest.raises(ValueError, match="Planted figure inputs differ"):
        fig2(recall, fp, 27)


def test_sensitivity_figure_keeps_original_judges_in_each_panel() -> None:
    script = runpy.run_path(str(ROOT / "followups" / "claude_2026_12" / "figures.py"))
    with patch("matplotlib.figure.Figure.savefig"), patch("matplotlib.pyplot.close"):
        script["draw"]()
        fig = plt.gcf()
        assert len(fig.axes) == 3
        for ax in fig.axes:
            labels = [text.get_text() for text in ax.texts]
            for name in ("J1", "J2", "J3", "Haiku", "Sonnet", "Opus"):
                assert any(name in label for label in labels)
    plt.close("all")


def test_q4_has_three_missing_claude_columns_not_zero_scores() -> None:
    cells = pd.read_csv(ROOT / "results" / "q4_cells.csv")
    with patch("matplotlib.figure.Figure.savefig"), patch("matplotlib.pyplot.close"):
        fig3(cells)
        ax = plt.gcf().axes[0]
        grid = ax.images[0].get_array()
        mask = np.ma.getmaskarray(grid)
        assert grid.shape == (3, 6)
        assert not mask[:, :3].any()
        assert mask[:, 3:].all()
        assert sum(text.get_text() == "Not run" for text in ax.texts) == 9
    plt.close("all")
