"""Figures 4-6. Figure 5 includes saved Claude responses; no CSV is written."""

from __future__ import annotations

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from study.config import ROOT

RESULTS, FIGURES = ROOT / "results", ROOT / "figures"
CONDITIONS = ["A", "B", "C"]
JUDGES = ["J1", "J2", "J3"]
WRITERS = ["W_A", "W_B", "W_C"]


def save(fig: plt.Figure, name: str, caption: str | None = None) -> None:
    if caption:
        fig.text(0.5, 0.01, caption, ha="center", va="bottom")
        fig.tight_layout(rect=(0, 0.01 + 0.05 * (caption.count("\n") + 1), 1, 1))
    else:
        fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=150)
    plt.close(fig)


def fig4() -> None:
    q1 = pd.read_csv(RESULTS / "q1_per_condition.csv").set_index(["metric", "condition"])
    u, e = q1.loc["unsupported"].loc[CONDITIONS], q1.loc["exaggerated"].loc[CONDITIONS]
    p = q1.loc["problem"].loc[CONDITIONS]
    x = np.arange(len(CONDITIONS))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(x, u["mean"], 0.5, label="Unsupported")
    ax.bar(x, e["mean"], 0.5, bottom=u["mean"], label="Exaggerated")
    ax.errorbar(x, p["mean"], yerr=[p["mean"] - p.mean_lo, p.mean_hi - p["mean"]], fmt="none", color="black", capsize=4)
    ax.set(xticks=x, xticklabels=CONDITIONS, xlabel="Condition", ylabel="Mean per note", ylim=(0, 0.55),
           title="Q1 writer conditions: problem details per note.")
    ax.legend(loc="upper center", ncol=2)
    save(fig, "fig4_problem_mix.png", "60 notes per condition. Intervals are 95% cluster bootstrap CIs.\n"
         "Whiskers are the 95% CI for the total, not for the orange segment.")


def fig5() -> None:
    from study.judge_figures import natural_figure

    natural_figure()


def fig6() -> None:
    w = pd.read_csv(RESULTS / "q4_writers.csv").set_index("writer").loc[WRITERS]
    x = np.arange(len(WRITERS))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    bottom = np.zeros(len(WRITERS))
    for col in ("kept", "omission", "error"):
        bars = ax.bar(x, w[col], 0.5, bottom=bottom, label=col.capitalize())
        for bar, v, b in zip(bars, w[col], bottom):
            if v > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, b + v / 2, str(int(v)), ha="center", va="center")
        bottom += w[col].to_numpy()
    ax.set(xticks=x, xticklabels=WRITERS, xlabel="Writer", ylabel="Notes (120 requested per writer)", ylim=(0, 140),
           yticks=range(0, 121, 20), title="Q4 writers: gpt-6-luna omitted the detail 19 times; the other two did not.")
    ax.legend(loc="upper center", ncol=3)
    save(fig, "fig6_q4_writers.png", "Writer outputs only. Claude was not used as a Q4 writer.")


def main() -> None:
    matplotlib.use("Agg")
    fig4()
    fig5()
    fig6()


if __name__ == "__main__":
    main()
