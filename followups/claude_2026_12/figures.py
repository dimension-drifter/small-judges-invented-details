"""Draw the six judges' saved span matches and Claude parser sensitivities."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from comparison import MIN_DENOMINATOR, fraction, rows
from reproduce import verify

ROOT = Path(__file__).resolve().parent
TIERS = (("strict", "Strict original parser"), ("normalized", "Outer-fence sensitivity"),
         ("extracted", "Single-object sensitivity"))


def draw():
    verify()
    original = [row for row in rows("strict") if row.group == "original"]
    fig, axes = plt.subplots(1, 3, figsize=(14, 6.6), sharex=True)
    fig.subplots_adjust(left=0.12, right=0.98, top=0.75, bottom=0.20, wspace=0.45)
    fig.suptitle("Six judges: natural and planted spans", x=0.03, y=0.98,
                 ha="left", fontsize=15, fontweight="bold")
    fig.text(0.03, 0.90, "Original judge results repeat unchanged. Parser sensitivities apply only to Claude.", fontsize=10)
    fig.legend(handles=[Line2D([], [], marker="o", linestyle="", color="#f47230", label="Natural labeled spans"),
                        Line2D([], [], marker="o", linestyle="", color="#257de0", label="Planted spans")],
               loc="upper left", bbox_to_anchor=(0.12, 0.87), ncol=2, frameon=False)
    for ax, (tier, title) in zip(axes, TIERS):
        selected = rows("strict") if tier == "strict" else original + rows(tier)
        ax.set_title(title, fontsize=10, fontweight="bold")
        for row, y in zip(selected, range(5, -1, -1)):
            label = row.name
            if row.responses_returned is not None:
                label += f"\n{row.responses_scorable}/{row.responses_returned} responses"
            ax.text(-0.02, y, label, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=8)
            gaps = []
            for kind, count, color, dy in (("natural", row.natural_spans, "#f47230", 8),
                                           ("planted", row.planted_spans, "#257de0", -15)):
                if count.denominator < MIN_DENOMINATOR:
                    reason = "undefined" if count.denominator == 0 else "one span" if kind == "natural" else "one note"
                    gaps.append(f"{kind} {fraction(count)}, {reason}")
                    continue
                x = 100 * count.numerator / count.denominator
                ax.scatter([x], [y], color=color, s=38, zorder=3)
                ax.annotate(fraction(count), (x, y), xytext=(0, dy), textcoords="offset points",
                            ha="center", fontsize=8, color=color)
            if gaps:
                ax.text(50, y, "\n".join(gaps), ha="center", va="center", fontsize=7.5, color="#777777")
        ax.set_xlim(-5, 105)
        ax.set_ylim(-0.55, 5.55)
        ax.set_xticks([0, 50, 100], ["0%", "50%", "100%"])
        ax.set_yticks([])
        ax.grid(axis="x", color="#eeeeee")
        for side in ("left", "right", "top"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="x", labelsize=8)
    fig.text(0.5, 0.14, "Matches (%; denominators shown)", ha="center", fontsize=9)
    fig.text(0.03, 0.05, "Different note sets; one labeler. Single-object extraction was selected after the pilot.",
             fontsize=9, color="#555555")
    target = ROOT / "span_matches.png"
    fig.savefig(target, dpi=180)
    plt.close(fig)
    return target


if __name__ == "__main__":
    print(draw())
