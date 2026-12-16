"""Figures comparing the six judges on the saved natural and planted notes."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import matplotlib.pyplot as plt

from study.config import ROOT

FOLLOWUP = ROOT / "followups" / "claude_2026_12"
sys.path.insert(0, str(FOLLOWUP))
from comparison import Count, fraction, rate_percent, rows  # noqa: E402
from parsing import output_text  # noqa: E402
from reproduce import fold, read_jsonl, score, verify  # noqa: E402

FIGURES = ROOT / "figures"


def natural_note_counts():
    """Counts of human-positive and judge-positive notes, among scorable condition-A notes."""
    with (ROOT / "results" / "q2_draft.csv").open(encoding="utf-8", newline="") as handle:
        original = {r["judge"]: r for r in csv.DictReader(handle)
                    if r["condition"] == "A" and r["scope"] == "problem" and r["nonscorable"] == "excluded"}
    claude = verify()
    result = []
    for row in rows("strict"):
        if row.group == "original":
            source = original[row.key]
            n = int(source["n_notes"])
            human, flagged = int(source["tp_fn"]), int(source["tp_fp"])
        else:
            block = claude[row.key]["strict"]["natural_A"]
            n = block["scorable"]
            note = block["note"]
            human, flagged = note["tp"] + note["fn"], note["tp"] + note["fp"]
        if n != row.natural_scorable:
            raise ValueError("Natural-note coverage does not match the six-judge table")
        result.append((row, Count(human, n), Count(flagged, n)))
    return result


def planted_localization_counts():
    """Count canonical-string hits among parseable planted responses for each judge."""
    verify()
    inputs = {item["case"]["case_id"]: item for item in read_jsonl("judge_inputs.jsonl.gz")
              if item["case"]["condition"] == "planted"}
    raw = {item["custom_id"]: item for item in read_jsonl("judge_results.jsonl.gz")}
    result = []
    for row in rows("strict"):
        hits = parsed = 0
        for cid, item in inputs.items():
            reference = item["reference"]
            if row.group == "original":
                verdict = reference["old"][row.key]
                if verdict.get("status") not in ("valid_scorable", "unscorable_quote"):
                    continue
                quotes = [q["quote"] for key in ("unsupported", "exaggerated")
                          for q in verdict.get(key, []) if isinstance(q, dict) and isinstance(q.get("quote"), str)]
                canonical = fold(reference["canonical"]).strip()
                localized = bool(canonical and any(canonical in fold(q) for q in quotes))
            else:
                response = raw[row.key + "_" + cid]["result"]
                message = response.get("message") or {}
                text, _ = output_text(message)
                completed = response.get("type") == "succeeded" and message.get("stop_reason") == "end_turn"
                verdict = score(text, reference, completed, "unused")
                if verdict["status"] not in ("valid_scorable", "unscorable_quote"):
                    continue
                localized = verdict.get("localized", False)
            parsed += 1
            hits += bool(localized)
        result.append((row, Count(hits, parsed), row.planted_spans))
    return result


def _draw(name: str, title: str, columns, values, footer: str) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 6.0), sharey=True)
    fig.subplots_adjust(left=0.22, right=0.97, top=0.78, bottom=0.19, wspace=0.24)
    fig.suptitle(title, x=0.03, y=0.97, ha="left", fontsize=14, fontweight="bold")
    fig.text(0.03, 0.89, "Strict parsing. Fractions use scorable notes; the scored subsets can differ.", fontsize=9)
    for ax, (label, color), index in zip(axes, columns, (1, 2)):
        ax.set_title(label, fontsize=10)
        for (row, first, second), y in zip(values, range(5, -1, -1)):
            count = (first, second)[index - 1]
            percent = rate_percent(count)
            if percent is None:
                text = "0/0, undefined" if count.denominator == 0 else f"{fraction(count)}, one note"
                ax.text(50, y, text, ha="center", va="center", fontsize=8, color="#777777")
            else:
                ax.scatter([percent], [y], color=color, s=58, zorder=3)
                ax.text(percent, y + 0.19, fraction(count), ha="center", va="bottom", fontsize=8)
        ax.set_xlim(-5, 105)
        ax.set_ylim(-0.6, 5.5)
        ax.set_xticks([0, 50, 100], ["0%", "50%", "100%"])
        ax.grid(axis="x", color="#eeeeee")
        ax.set_axisbelow(True)
        for side in ("left", "right", "top"):
            ax.spines[side].set_visible(False)
    axes[0].set_yticks(range(5, -1, -1), [row.name for row, _, _ in values])
    axes[0].tick_params(axis="y", length=0, labelsize=9)
    axes[1].tick_params(axis="y", left=False, labelleft=False)
    fig.text(0.03, 0.065, footer, fontsize=8.5, color="#555555")
    target = FIGURES / name
    fig.savefig(target, dpi=150)
    plt.close(fig)
    return target


def planted_figure() -> Path:
    values = [(r, r.planted_spans, r.clean_false_positives) for r in rows("strict")]
    return _draw("fig2_planted.png", "Planted and clean notes: six judges",
                 (("Planted spans matched", "#257de0"), ("Clean notes flagged", "#6b7280")), values,
                 "27 pairs. Sonnet has one scorable note in each panel. Claude's clean answers reuse natural-note responses.\n"
                 "Intervals are not shown; original-judge intervals remain in results/planted_recall.csv and planted_fp.csv.")


def natural_figure() -> Path:
    return _draw("fig5_natural_notes.png", "Natural notes: six judges",
                 (("Notes labeled as having a problem", "#f47230"), ("Notes flagged by the judge", "#257de0")),
                 natural_note_counts(),
                 "Condition A, 60 notes. The two columns are counts of notes, not recall or precision.\n"
                 "One labeler; some labels conflict with the guide. Sonnet has one scorable natural note.")
