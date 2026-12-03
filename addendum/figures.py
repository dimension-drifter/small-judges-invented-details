"""README figures for study 1, drawn only from released result files.

Run: .venv\\Scripts\\python.exe -m addendum.figures
Writes addendum/figures/study1_overview.png from results/q2_span.csv and results/planted_recall.csv,
and addendum/figures/string_localization.png from addendum/tier0/tier0.json.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "addendum" / "figures"

INK = "#191919"
INK_2 = "#666666"
RULE = "#d9d9d9"
GRID = "#efefef"
PLANTED = "#257de0"
NATURAL = "#f47230"
JACCARD = "#9c9c9c"
JUDGES = {"J1": "J1  gpt-oss-20b", "J2": "J2  gpt-oss-120b", "J3": "J3  gemini-3.5-flash-lite"}


def _style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.5,
            "axes.edgecolor": RULE,
            "axes.labelcolor": INK_2,
            "xtick.color": INK_2,
            "ytick.color": INK,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )


def _rows(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _header(fig, title: str, subtitle: str, note: str) -> None:
    fig.text(0.02, 0.965, title, fontsize=13.5, fontweight="bold", color=INK, va="top")
    fig.text(0.02, 0.89, subtitle, fontsize=10, color=INK_2, va="top")
    fig.text(0.02, 0.025, note, fontsize=8.5, color=INK_2, va="bottom")


def overview() -> Path:
    natural = {
        row["judge"]: (int(row["tp"]), int(row["tp_fn"]))
        for row in _rows(ROOT / "results" / "q2_span.csv")
        if row["condition"] == "A" and row["scope"] == "problem" and row["rule"] == "primary"
        and row["exclude_ambiguous"] == "False"
    }
    planted = {
        row["judge"]: (int(row["recall_num"]), int(row["recall_den"]))
        for row in _rows(ROOT / "results" / "planted_recall.csv")
        if row["scope"] == "problem" and row["rule"] == "primary"
    }
    fig, ax = plt.subplots(figsize=(10, 4.4))
    fig.subplots_adjust(left=0.27, right=0.95, top=0.70, bottom=0.2)
    ys = [2, 1, 0]
    for judge, y in zip(JUDGES, ys):
        caught_n, total_n = natural[judge]
        caught_p, total_p = planted[judge]
        x_n = 100 * caught_n / total_n
        x_p = 100 * caught_p / total_p
        ax.plot([x_n, x_p], [y, y], color=RULE, linewidth=2, zorder=1)
        ax.scatter([x_n], [y], s=100, color=NATURAL, edgecolors="white", linewidths=2, zorder=3)
        ax.scatter([x_p], [y], s=100, color=PLANTED, edgecolors="white", linewidths=2, zorder=3)
        ax.text(x_n + 2, y + 0.22, f"{caught_n}/{total_n}", ha="left", va="bottom", fontsize=9.5, color=INK)
        ax.text(x_p - 2, y + 0.22, f"{caught_p}/{total_p}", ha="right", va="bottom", fontsize=9.5, color=INK)
    ax.set_yticks(ys, list(JUDGES.values()))
    ax.tick_params(axis="y", length=0, pad=10)
    ax.set_xlim(-4, 104)
    ax.set_ylim(-0.6, 2.7)
    ax.set_xticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
    ax.xaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    ax.set_xlabel("Problem claims the judge caught (span level, primary rule)")
    handles = [
        plt.Line2D([], [], marker="o", linestyle="", markersize=9, color=NATURAL,
                   label="Writer's own problems (15, human-labeled)"),
        plt.Line2D([], [], marker="o", linestyle="", markersize=9, color=PLANTED,
                   label="Planted invented detail (27 notes)"),
    ]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.265, 0.83), ncol=2, frameon=False, fontsize=9.5,
               handletextpad=0.3, columnspacing=1.4)
    _header(
        fig,
        "Study 1: judges caught planted errors, not the ones the writer made",
        "Same three judges and prompt. 11 of the 15 natural problems were overstatements, not contradicted facts.",
        "Condition A notes. Planted test is exploratory (fewer than 30 pairs). Sources: results/q2_span.csv, results/planted_recall.csv.",
    )
    path = OUT / "study1_overview.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def localization() -> Path:
    data = json.loads((ROOT / "addendum" / "tier0" / "tier0.json").read_text(encoding="utf-8"))
    totals: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for row in data["rows"]:
        if row["arm"] == "planted" and row.get("version") != "altered":
            continue
        entry = totals[(row["arm"], row["judge"])]
        entry[0] += row["n_localized"]
        entry[1] += row["n_judgments"]
        entry[2] += row.get("jaccard_primary_hits") or 0
        entry[3] += row.get("jaccard_primary_n") or 0
    order = [("planted", j) for j in JUDGES] + [("q4", j) for j in JUDGES]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    fig.subplots_adjust(left=0.32, right=0.95, top=0.74, bottom=0.17)
    positions = [5.4, 4.4, 3.4, 2.0, 1.0, 0.0]
    labels = []
    for (arm, judge), y in zip(order, positions):
        local, n_local, hits, n_hits = totals[(arm, judge)]
        x_l = 100 * local / n_local
        x_j = 100 * hits / n_hits
        ax.plot([x_j, x_l], [y, y], color=RULE, linewidth=2, zorder=1)
        ax.scatter([x_j], [y], s=90, color=JACCARD, edgecolors="white", linewidths=2, zorder=3)
        ax.scatter([x_l], [y], s=90, color=PLANTED, edgecolors="white", linewidths=2, zorder=3)
        left_x, right_x = (x_j, x_l) if x_j <= x_l else (x_l, x_j)
        left_text = f"{hits}/{n_hits}" if x_j <= x_l else f"{local}/{n_local}"
        right_text = f"{local}/{n_local}" if x_j <= x_l else f"{hits}/{n_hits}"
        ax.text(left_x - 1.2, y, left_text, ha="right", va="center", fontsize=9.2, color=INK)
        ax.text(right_x + 1.2, y, right_text, ha="left", va="center", fontsize=9.2, color=INK)
        arm_name = "Planted" if arm == "planted" else "Instructed (Q4)"
        labels.append(f"{arm_name}, {JUDGES[judge]}")
    ax.set_yticks(positions, labels)
    ax.tick_params(axis="y", length=0, pad=10)
    ax.set_xlim(40, 108)
    ax.set_xticks(range(40, 101, 10), [f"{v}%" for v in range(40, 101, 10)])
    ax.xaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    ax.axhline(2.7, color=RULE, linewidth=1)
    ax.set_xlabel("Share of judgments that point to the inserted detail")
    handles = [
        plt.Line2D([], [], marker="o", linestyle="", markersize=9, color=JACCARD,
                   label="Published rule: quote overlaps the gold span (Jaccard 0.3)"),
        plt.Line2D([], [], marker="o", linestyle="", markersize=9, color=PLANTED,
                   label="Addendum: quote contains the detail's string"),
    ]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.315, 0.865), ncol=1, frameon=False, fontsize=9.5,
               handletextpad=0.3)
    _header(
        fig,
        "Most instructed-detail misses were about quote length, not where the judge looked",
        "Post hoc rescoring of the released judgments. Containing the string is localization, not proof the judge understood the claim.",
        "Jaccard counts use scorable verdicts only, so a judge can score lower on localization. Source: addendum/tier0/tier0.json.",
    )
    path = OUT / "string_localization.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def main() -> None:
    _style()
    OUT.mkdir(exist_ok=True)
    for path in (overview(), localization()):
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
