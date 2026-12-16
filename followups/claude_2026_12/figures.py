"""Draw Claude span-match counts from verified saved evidence."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from comparison import MIN_DENOMINATOR
from reproduce import verify


ROOT = Path(__file__).resolve().parent
MODELS = (("h", "Haiku"), ("s", "Sonnet"), ("o", "Opus"))
TIERS = (("strict", "Strict original parser"), ("normalized", "Outer-fence sensitivity"),
         ("extracted", "Single-object sensitivity"))


def draw():
    data = verify()
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.4), sharex=True)
    fig.subplots_adjust(left=0.09, right=0.98, top=0.72, bottom=0.24, wspace=0.34)
    fig.suptitle("Claude follow-up: labeled natural and planted spans", x=0.04, y=0.98,
                 ha="left", fontsize=15, fontweight="bold")
    fig.text(0.04, 0.89, "Different sets: natural A spans in scorable notes and planted notes with scorable responses.",
             fontsize=10, color="#555555")
    fig.legend(handles=[Line2D([], [], marker="o", linestyle="", color="#f47230", label="Natural labeled spans"),
                        Line2D([], [], marker="o", linestyle="", color="#257de0", label="Planted spans")],
               loc="upper left", bbox_to_anchor=(0.09, 0.86), ncol=2, frameon=False)
    for ax, (tier, title) in zip(axes, TIERS):
        ax.set_title(title, fontsize=10, fontweight="bold")
        for (model, name), y in zip(MODELS, (2, 1, 0)):
            block = data[model][tier]
            natural = block["natural_A"]["span"]["primary"]
            planted = block["planted"]
            values = ((natural["tp"], natural["tp"] + natural["fn"], "#f47230", 8),
                      (planted["span_hits"], planted["scorable"], "#257de0", -15))
            ax.text(-0.02, y, name, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9)
            gaps = []
            for (count, n, color, dy), kind in zip(values, ("natural", "planted")):
                if n < MIN_DENOMINATOR:
                    reason = "undefined" if n == 0 else "one span" if kind == "natural" else "one note"
                    gaps.append(f"{kind} {count}/{n}, {reason}")
                    continue
                x = 100 * count / n
                ax.scatter([x], [y], color=color, s=45, zorder=3)
                ax.annotate(f"{count}/{n}", (x, y), xytext=(0, dy), textcoords="offset points",
                            ha="center", fontsize=8, color=color)
            if gaps:
                ax.text(50, y, "\n".join(gaps), ha="center", va="center", fontsize=7.5, color="#888888")
        ax.set_xlim(-5, 105)
        ax.set_ylim(-0.55, 2.55)
        ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        ax.set_yticks([])
        ax.grid(axis="x", color="#eeeeee")
        for side in ("left", "right", "top"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="x", labelsize=8)
    fig.text(0.5, 0.17, "Matches (%; denominators shown)", ha="center", fontsize=9)
    fig.text(0.04, 0.06, "Sonnet's strict parser scored 2 of 97 responses. Single-object extraction was selected after the pilot.",
             fontsize=9, color="#555555")
    target = ROOT / "span_matches.png"
    fig.savefig(target, dpi=180)
    plt.close(fig)
    return target


if __name__ == "__main__":
    print(draw())
