"""Figures 4-6, drawn from results/*.csv only (nothing is recomputed; no CSV is written)."""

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
           title="Problem details per note, split into unsupported and exaggerated.")
    ax.legend(loc="upper center", ncol=2)
    save(fig, "fig4_problem_mix.png", "60 notes per condition. Intervals are 95% cluster bootstrap CIs.\n"
         "Whiskers are the 95% CI for the total, not for the orange segment.")


def fig5() -> None:
    d = pd.read_csv(RESULTS / "q2_draft.csv")
    d = d[(d.condition == "A") & (d.scope == "problem") & (d.nonscorable == "excluded")].set_index("judge").loc[JUDGES]
    x = np.arange(len(JUDGES))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for off, col, label in ((-0.2, "tp_fn", "Notes a person marked as having a problem"),
                            (0.2, "tp_fp", "Notes the judge flagged")):
        bars = ax.bar(x + off, d[col], 0.4, label=label)
        for bar, v, n in zip(bars, d[col], d.n_notes):
            ax.text(bar.get_x() + bar.get_width() / 2, v, f"{v} / {n}", ha="center", va="bottom")
    ax.set(xticks=x, xticklabels=[f"{j}\n(n = {n})" for j, n in zip(JUDGES, d.n_notes)], xlabel="Judge",
           ylabel="Notes", ylim=(0, d.n_notes.max()), title="On ordinary notes, J1 and J2 flag few notes. J3 flags more.")
    ax.legend(loc="upper left")
    save(fig, "fig5_natural_notes.png",
         "Condition A. J1 and J2 are out of 60 notes. J3 is out of 55 because 5 verdicts could not be scored.")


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
           yticks=range(0, 121, 20), title="gpt-6-luna omitted the instructed detail 19 times. The other writers never did.")
    ax.legend(loc="upper center", ncol=3)
    save(fig, "fig6_q4_writers.png")


def main() -> None:
    matplotlib.use("Agg")
    fig4()
    fig5()
    fig6()


if __name__ == "__main__":
    main()
