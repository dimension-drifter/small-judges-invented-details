"""README figures for study 1.

Run: .venv\\Scripts\\python.exe -m addendum.figures
Writes addendum/figures/study1_overview.png for all six judges, and
addendum/figures/string_localization.png for the original three judges only.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "addendum" / "figures"
sys.path.insert(0, str(ROOT / "followups" / "claude_2026_12"))
from comparison import fraction, rate_percent, rows  # noqa: E402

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


def _tick(row) -> str:
    if row.responses_returned is None:
        return f"{row.name}\n{row.natural_scorable}/{row.natural_returned} natural notes"
    return f"{row.name}\n{row.responses_scorable}/{row.responses_returned} responses"


def _gap(count, field: str) -> str:
    if count.denominator == 0:
        return "0/0, no spans scored"
    return f"{fraction(count)}, one {'span' if field == 'natural_spans' else 'note'}"


def overview() -> Path:
    judged = rows("strict")
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 6.8), sharey=True)
    fig.subplots_adjust(left=0.22, right=0.98, top=0.74, bottom=0.16, wspace=0.16)
    ys = list(range(len(judged) - 1, -1, -1))
    panels = (
        ("Natural labeled spans", "natural_spans", NATURAL),
        ("Planted spans", "planted_spans", PLANTED),
        ("Clean-note false positives", "clean_false_positives", "#6b7280"),
    )
    for ax, (title, field, color) in zip(axes, panels):
        ax.set_title(title, fontsize=11, color=INK, pad=8)
        for row, y in zip(judged, ys):
            count = getattr(row, field)
            percent = rate_percent(count)
            if percent is None:
                ax.text(50, y, _gap(count, field), ha="center", va="center", fontsize=8, color="#888888")
                continue
            ax.scatter([percent], [y], s=70, color=color, edgecolors="white", linewidths=1.4, zorder=3)
            ax.text(percent, y + 0.22, fraction(count), ha="center", va="bottom", fontsize=8, color=INK)
        ax.set_xlim(-4, 108)
        ax.set_ylim(-0.65, len(judged) - 0.35)
        ax.set_xticks([0, 50, 100], ["0%", "50%", "100%"])
        ax.xaxis.grid(True, color=GRID, linewidth=1)
        ax.set_axisbelow(True)
        ax.tick_params(axis="x", labelsize=8, colors=INK_2)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    axes[0].set_yticks(ys, [_tick(row) for row in judged])
    axes[0].tick_params(axis="y", length=0, labelsize=8, colors=INK)
    for ax in axes[1:]:
        ax.tick_params(axis="y", left=False, labelleft=False)
    _header(
        fig,
        "Six judges on the same notes, strict scoring",
        "Points require a denominator of at least two. Sonnet scored 2 of 97 responses.",
        "One labeler. Some labels conflict with the guide. Claude ran on 2026-12-12 with other settings.",
    )
    path = OUT / "study1_overview.png"
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def localization() -> Path:
    from study.judge_figures import planted_localization_counts

    data = json.loads((ROOT / "addendum" / "tier0" / "tier0.json").read_text(encoding="utf-8"))
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for row in data["rows"]:
        if row["arm"] != "q4":
            continue
        entry = totals[row["judge"]]
        entry[0] += row["n_localized"]
        entry[1] += row["n_judgments"]
        entry[2] += row.get("jaccard_primary_hits") or 0
        entry[3] += row.get("jaccard_primary_n") or 0
    planted = planted_localization_counts()
    fig, ax = plt.subplots(figsize=(11, 8.6))
    fig.subplots_adjust(left=0.27, right=0.96, top=0.78, bottom=0.20)
    labels = []
    positions = list(range(11, -1, -1))
    for (row, local, jaccard), y in zip(planted, positions[:6]):
        labels.append("Planted, " + row.name)
        for count, color, dy in ((local, PLANTED, 8), (jaccard, JACCARD, -14)):
            percent = rate_percent(count)
            if percent is None:
                metric = "string" if color == PLANTED else "Jaccard"
                ax.text(48, y + (0.12 if color == PLANTED else -0.12),
                        f"{metric} {fraction(count)}, one response" if count.denominator else f"{metric} 0/0, undefined",
                        ha="center", va="center", fontsize=7.5, color=INK_2)
                continue
            ax.scatter([percent], [y], s=48, color=color, edgecolors="white", linewidths=1, zorder=3)
            ax.annotate(fraction(count), (percent, y), xytext=(0, dy), textcoords="offset points",
                        ha="center", fontsize=8, color=color)
    for (row, _, _), y in zip(planted, positions[6:]):
        labels.append("Q4, " + row.name)
        if row.group != "original":
            ax.text(50, y, "Not run", ha="center", va="center", fontsize=8.5, color=INK_2)
            continue
        local, n_local, hits, n_hits = totals[row.key]
        for num, den, color, dy in ((local, n_local, PLANTED, 8), (hits, n_hits, JACCARD, -14)):
            x = 100 * num / den
            ax.scatter([x], [y], s=48, color=color, edgecolors="white", linewidths=1, zorder=3)
            ax.annotate(f"{num}/{den}", (x, y), xytext=(0, dy), textcoords="offset points",
                        ha="center", fontsize=8, color=color)
    ax.set_yticks(positions, labels)
    ax.set_ylim(-0.65, 11.65)
    ax.tick_params(axis="y", length=0, pad=10, labelsize=8)
    ax.set_xlim(-4, 108)
    ax.set_xticks(range(0, 101, 20), [f"{v}%" for v in range(0, 101, 20)])
    ax.xaxis.grid(True, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    ax.axhline(5.5, color=RULE, linewidth=1)
    ax.set_xlabel("Fraction of responses; denominators shown")
    handles = [
        plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=PLANTED,
                   label="Canonical string localized"),
        plt.Line2D([], [], marker="o", linestyle="", markersize=8, color=JACCARD,
                   label="Published Jaccard rule"),
    ]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.27, 0.88), ncol=2, frameon=False, fontsize=9)
    _header(fig, "String localization and span matches: six judges",
            "Strict parser. Claude did not run Q4. A canonical-string match is not proof of claim detection.",
            "Planted string matches use parseable responses; Q4 string matches use all attempts. Jaccard uses scorable responses.")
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
