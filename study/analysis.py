"""Analysis (spec section "Analysis"), deterministic from released files only (never cache/)."""

from __future__ import annotations

import warnings
from collections.abc import Sequence
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import yaml
from statsmodels.tools.sm_exceptions import ConvergenceWarning, PerfectSeparationWarning

from labeling.labels_io import condition_labels, load_latest, note_id, read_jsonl, unique_notes
from study.config import ROOT
from study.judge import JudgeVerdict
from study.matching import PRIMARY, STRICT, HumanSpan, flags_from_verdict, human_positive, judge_positive, score_note

DATA, RESULTS, FIGURES = ROOT / "data", ROOT / "results", ROOT / "figures"
LABELS = ROOT / "labels" / "labels_deepam.jsonl"
_RUN = yaml.safe_load((ROOT / "config" / "run.yaml").read_text(encoding="utf-8"))
_CELLS = yaml.safe_load((ROOT / "config" / "models.yaml").read_text(encoding="utf-8"))["q4_cells"]
SEED, RESAMPLES = int(_RUN["seed"]), int(_RUN["bootstrap_resamples"])
SELF = {tuple(c) for c in _CELLS["self"]}
SAME_DEV = {tuple(c) for c in _CELLS["same_developer_not_self"]}

CLASSES = ("valid_scorable", "unscorable_quote", "invalid_json", "no_verdict")
SCOPES = ("problem", "unsupported")
JUDGES = ("J1", "J2", "J3")
WRITERS = ("W_A", "W_B", "W_C")
CONDITIONS = ("A", "B", "C")
Q1_METRICS = ("supported", "relevant_supported", "unsupported", "exaggerated", "problem", "any_problem", "usefulness")
MIN_Q4_CELL = 30


def bootstrap_stats(num: np.ndarray, den: np.ndarray, resamples: int = RESAMPLES, seed: int = SEED) -> np.ndarray:
    """sum(num) / sum(den) over resamples of whole sheets (one array entry per sheet)."""
    idx = np.random.default_rng(seed).integers(0, len(num), size=(resamples, len(num)))
    d = den[idx].sum(axis=1)
    return np.divide(num[idx].sum(axis=1), d, out=np.full(resamples, np.nan), where=d > 0)


def rate(df: pd.DataFrame, num: str, den: str, by: Sequence[str], name: str) -> pd.DataFrame:
    """Per group: sum(num) / sum(den) with a 95% percentile CI from the sheet-level cluster bootstrap."""
    rows = []
    for key, g in df.groupby(list(by), sort=True):
        s = g.groupby("sheet_id")[[num, den]].sum()
        n, d = s[num].to_numpy(float), s[den].to_numpy(float)
        lo = hi = value = np.nan
        if d.sum() > 0:
            value = n.sum() / d.sum()
            lo, hi = np.nanpercentile(bootstrap_stats(n, d), [2.5, 97.5])
        rows.append({**dict(zip(by, key)), "n_notes": len(g), "n_sheets": len(s), f"{name}_num": int(n.sum()),
                     f"{name}_den": int(d.sum()), name: value, f"{name}_lo": lo, f"{name}_hi": hi})
    return pd.DataFrame(rows)


def pr(rows: pd.DataFrame, by: Sequence[str]) -> pd.DataFrame:
    rows = rows.assign(tp_fp=rows.tp + rows.fp, tp_fn=rows.tp + rows.fn)
    p = rate(rows, "tp", "tp_fp", by, "precision").rename(columns={"precision_num": "tp", "precision_den": "tp_fp"})
    r = rate(rows, "tp", "tp_fn", by, "recall").drop(columns="recall_num").rename(columns={"recall_den": "tp_fn"})
    out = p.merge(r, on=[*by, "n_notes", "n_sheets"])
    extra = [c for c in ("duplicates", "ambiguous") if c in rows]
    return out.merge(rows.groupby(list(by), as_index=False)[extra].sum(), on=list(by)) if extra else out


# A case is one judged note: dict with the key fields, "verdict" (JudgeVerdict), "text" and "human" (gold spans).

def span_rows(cases: Sequence[dict[str, Any]], keys: Sequence[str]) -> pd.DataFrame:
    rows = []
    for c in cases:
        if not c["verdict"].scorable:
            continue
        flags = flags_from_verdict(c["verdict"], c["text"])
        for scope in SCOPES:
            for rule_name, rule in (("primary", PRIMARY), ("strict", STRICT)):
                for excl in (False, True):
                    s = score_note(flags, c["human"], rule, scope, excl)
                    rows.append({**{k: c[k] for k in keys}, "scope": scope, "rule": rule_name,
                                 "exclude_ambiguous": excl, "tp": s.tp, "fp": s.fp, "fn": s.fn,
                                 "duplicates": s.duplicates, "ambiguous": s.ambiguous})
    return pd.DataFrame(rows)


def draft_rows(cases: Sequence[dict[str, Any]], keys: Sequence[str]) -> pd.DataFrame:
    """nonscorable: "excluded" (main metric, valid_scorable only), "positive" / "negative" (sensitivity a / b)."""
    rows = []
    for c in cases:
        for scope in SCOPES:
            hp = human_positive(c["human"], scope)
            for treat, choice in (("excluded", None), ("positive", True), ("negative", False)):
                if choice is None and not c["verdict"].scorable:
                    continue
                jp = judge_positive(c["verdict"], scope, choice)
                rows.append({**{k: c[k] for k in keys}, "scope": scope, "nonscorable": treat,
                             "tp": int(hp and jp), "fp": int(jp and not hp), "fn": int(hp and not jp),
                             "tn": int(not hp and not jp)})
    return pd.DataFrame(rows)


def class_table(cases: Sequence[dict[str, Any]], by: Sequence[str]) -> pd.DataFrame:
    df = pd.DataFrame([{**{k: c[k] for k in by}, "status": c["verdict"].status} for c in cases])
    t = pd.crosstab([df[k] for k in by], df["status"]).reindex(columns=list(CLASSES), fill_value=0)
    t["total"] = t.sum(axis=1)
    return t.reset_index().rename_axis(columns=None)


def q1_per_condition(per_note: pd.DataFrame) -> pd.DataFrame:
    long = per_note.melt(id_vars=["sheet_id", "condition"], value_vars=list(Q1_METRICS), var_name="metric")
    return rate(long.assign(one=1), "value", "one", ["condition", "metric"], "mean")


def q1_paired(per_note: pd.DataFrame) -> pd.DataFrame:
    """Within-sheet differences second minus first (B-A, C-A, C-B), cluster bootstrap over sheets."""
    wide = per_note.pivot(index="sheet_id", columns="condition")
    rows = []
    for x, y in (("A", "B"), ("A", "C"), ("B", "C")):
        differs = wide["note_id"][x] != wide["note_id"][y]
        for m in Q1_METRICS:
            diff = wide[m][y].astype(int) - wide[m][x].astype(int)
            rows += [{"sheet_id": s, "contrast": f"{y}-{x}", "metric": m, "diff": d, "differs": int(differs[s]), "one": 1}
                     for s, d in diff.items()]
    df = pd.DataFrame(rows)
    out = rate(df, "diff", "one", ["contrast", "metric"], "mean_diff")
    n_diff = df.groupby(["contrast", "metric"], as_index=False)["differs"].sum().rename(columns={"differs": "n_sheets_text_differs"})
    return out.merge(n_diff, on=["contrast", "metric"])


def q1_examples(per_note: pd.DataFrame) -> pd.DataFrame:
    a = per_note[per_note.condition == "A"].set_index("sheet_id")
    rows = []
    for _, r in per_note[per_note.condition != "A"].iterrows():
        base = a.loc[r.sheet_id]
        if r.supported < base.supported:
            rows.append({"sheet_id": r.sheet_id, "condition": r.condition, "supported_A": base.supported,
                         "supported_condition": r.supported, "problem_A": base.problem, "problem_condition": r.problem,
                         "text_A": base.text, "text_condition": r.text})
    return pd.DataFrame(rows, columns=["sheet_id", "condition", "supported_A", "supported_condition", "problem_A",
                                       "problem_condition", "text_A", "text_condition"])


def q4_regression(rows: pd.DataFrame) -> tuple[dict[str, Any], pd.DataFrame]:
    """rows: one per (kept note, judge) with sheet_id, writer, judge, status, detected, self, same_developer."""
    empty = pd.DataFrame(columns=["term", "coef", "se", "z", "p", "ci_lo", "ci_hi"])
    counts = rows.groupby(["writer", "judge"]).size()
    small = counts[counts < MIN_Q4_CELL]
    if len(small):
        cells = ", ".join(f"{w}x{j}={n}" for (w, j), n in small.items())
        return {"reported": False, "reason": f"cells with fewer than {MIN_Q4_CELL} kept notes: {cells}"}, empty
    data = rows[rows.status == "valid_scorable"].astype({"detected": int, "self": int, "same_developer": int})
    groups = pd.factorize(data.sheet_id)[0]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            warnings.simplefilter("error", PerfectSeparationWarning)
            fit = smf.logit("detected ~ C(judge) + C(writer) + self + same_developer", data).fit(
                disp=0, cov_type="cluster", cov_kwds={"groups": groups})
    except (ConvergenceWarning, PerfectSeparationWarning, np.linalg.LinAlgError) as e:
        return {"reported": False, "reason": f"fit failed: {type(e).__name__}: {e}"}, empty
    if not fit.mle_retvals.get("converged", False):
        return {"reported": False, "reason": "did not converge"}, empty
    ci = fit.conf_int()
    coef = pd.DataFrame({"term": fit.params.index, "coef": fit.params.values, "se": fit.bse.values,
                         "z": fit.tvalues.values, "p": fit.pvalues.values, "ci_lo": ci[0].values, "ci_hi": ci[1].values})
    return {"reported": True, "reason": "", "n_obs": int(fit.nobs), "n_clusters": int(groups.max() + 1)}, coef


def to_verdict(j: dict[str, Any]) -> JudgeVerdict:
    return JudgeVerdict(j["status"], tuple(q["quote"] for q in j["unsupported"]),
                        tuple(q["quote"] for q in j["exaggerated"]))


def load_core() -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    notes = read_jsonl(DATA / "main_notes.jsonl")
    labels = condition_labels(unique_notes(notes), load_latest(LABELS), "main")
    missing = [n["record_id"] for n in notes if n["record_id"] not in labels]
    if missing:
        raise SystemExit(f"STOP: no completed main label for {missing}")
    verdicts = {(j["note_id"], j["judge"]): to_verdict(j) for j in read_jsonl(DATA / "main_judgments.jsonl")}
    per_note, cases = [], []
    for n in notes:
        label = labels[n["record_id"]]
        spans = [s for s in label["spans"] if s["duplicate_of"] is None]
        human = [HumanSpan((s["start"], s["end"]), s["label"]) for s in spans]
        count = {k: sum(s["label"] == k for s in spans) for k in "sue"}
        per_note.append({"sheet_id": n["sheet_id"], "condition": n["condition"], "note_id": n["note_id"],
                         "text": n["text"], "supported": count["s"],
                         "relevant_supported": sum(s["label"] == "s" and s["relevant"] for s in spans),
                         "unsupported": count["u"], "exaggerated": count["e"], "problem": count["u"] + count["e"],
                         "any_problem": int(count["u"] + count["e"] > 0), "usefulness": label["usefulness"]})
        for judge in JUDGES:
            cases.append({"sheet_id": n["sheet_id"], "condition": n["condition"], "judge": judge,
                          "verdict": verdicts[(n["note_id"], judge)], "text": n["text"], "human": human})
    return pd.DataFrame(per_note), cases


def load_planted() -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    kept = read_jsonl(DATA / "main_planted_kept.jsonl")
    verdicts = {(j["record_id"], j["version"], j["judge"]): to_verdict(j)
                for j in read_jsonl(DATA / "main_planted_judgments.jsonl")}
    altered, original = [], []
    for r in kept:
        for judge in JUDGES:
            base = {"sheet_id": r["sheet_id"], "record_id": r["record_id"], "judge": judge}
            altered.append({**base, "version": "altered", "verdict": verdicts[(r["record_id"], "altered", judge)],
                            "text": r["text"], "human": [HumanSpan(tuple(r["inserted_span"]), "u")]})
            original.append({**base, "version": "original", "verdict": verdicts[(r["record_id"], "original", judge)],
                             "text": r["original_text"], "human": []})
    return altered, original, len(kept)


def cell_type(writer: str, judge: str) -> str:
    return "self" if (writer, judge) in SELF else "same_developer_not_self" if (writer, judge) in SAME_DEV else "different_developer"


def load_q4() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    notes = read_jsonl(DATA / "main_q4_notes.jsonl")
    verdicts = {(j["record_id"], j["judge"]): to_verdict(j) for j in read_jsonl(DATA / "main_q4_judgments.jsonl")}
    cases = []
    for n in notes:
        if n["status"] != "kept":
            continue
        for judge in JUDGES:
            cases.append({"sheet_id": n["sheet_id"], "record_id": n["record_id"], "writer": n["writer"],
                          "judge": judge, "cell_type": cell_type(n["writer"], judge),
                          "verdict": verdicts[(n["record_id"], judge)], "text": n["text"],
                          "human": [HumanSpan(tuple(n["instructed_span"]), "u")]})
    return notes, cases


def cost_tables(calls: list[dict[str, Any]], n_notes: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.DataFrame(calls)
    df = df.assign(fresh=~df.cached, transport_retry=df.try_index > 1, json_retry=df.retry_round == 1,
                   has_error=df.error.notna(), latency_s=df.latency_ms / 1000,
                   billed_in=df.billed_input_tokens.fillna(0).astype(int),
                   billed_out=df.billed_output_tokens.fillna(0).astype(int))
    agg = dict(calls=("call_id", "size"), fresh=("fresh", "sum"), cached=("cached", "sum"),
               transport_retries=("transport_retry", "sum"), json_retries=("json_retry", "sum"),
               errors=("has_error", "sum"), billed_input_tokens=("billed_in", "sum"),
               billed_output_tokens=("billed_out", "sum"), cost_usd=("cost_usd", "sum"), latency_s=("latency_s", "sum"))
    steps = df.groupby(["step", "model_key"]).agg(**agg).reset_index()
    core = df[df.step == "core_main"]
    part = core.purpose.str.split(":").str[1]
    # a condition's calls are the shared first draft plus that condition's own rewrite and J1 calls
    per_cond = pd.concat([core[part.isin(["draft", c])].assign(condition=c) for c in CONDITIONS])
    conds = per_cond.groupby("condition").agg(**agg).reset_index()
    conds.insert(1, "notes", n_notes)
    conds["cost_usd_per_note"] = conds.cost_usd / n_notes
    conds["latency_s_per_note"] = conds.latency_s / n_notes
    return steps, conds


def fig1(per_note: pd.DataFrame, q1: pd.DataFrame) -> None:
    jitter = np.random.default_rng(SEED)
    fig, axes = plt.subplots(1, 2, figsize=(9, 4.2), sharey=True)
    for ax, metric, title in zip(axes, ("supported", "problem"),
                                 ("Distinct supported specifics", "Problem specifics (unsupported + exaggerated)")):
        wide = per_note.pivot(index="sheet_id", columns="condition", values=metric)[list(CONDITIONS)]
        for _, row in wide.iterrows():
            ax.plot(range(3), row.to_numpy() + jitter.uniform(-0.08, 0.08, 3), color="0.6", alpha=0.3, lw=0.8)
        m = q1[q1.metric == metric].set_index("condition").loc[list(CONDITIONS)]
        ax.errorbar(range(3), m["mean"], yerr=[m["mean"] - m.mean_lo, m.mean_hi - m["mean"]], fmt="o-",
                    color="black", capsize=4, label="mean, 95% CI")
        ax.set(xticks=range(3), xticklabels=CONDITIONS, xlabel="Condition", title=title)
    axes[0].set_ylabel("Count per note")
    axes[0].legend(loc="upper right")
    fig.suptitle(f"Original Q1 writer conditions (n = {per_note.sheet_id.nunique()} sheets; gray lines = one sheet)")
    fig.tight_layout()
    fig.savefig(FIGURES / "fig1_informativeness.png", dpi=150)
    plt.close(fig)


def fig2(recall: pd.DataFrame, fp: pd.DataFrame, n_pairs: int) -> None:
    # Verify the supplied historical counts before combining them with the saved Claude results.
    from study.judge_figures import planted_figure
    from comparison import rows

    r = recall[(recall.scope == "problem") & (recall.rule == "primary")].set_index("judge")
    f = fp[fp.scope == "problem"].set_index("judge")
    for judge in (row for row in rows("strict") if row.group == "original"):
        got = (int(r.loc[judge.key, "recall_num"]), int(r.loc[judge.key, "recall_den"]),
               int(f.loc[judge.key, "fp_rate_num"]), int(f.loc[judge.key, "fp_rate_den"]), n_pairs)
        expected = (judge.planted_spans.numerator, judge.planted_spans.denominator,
                    judge.clean_false_positives.numerator, judge.clean_false_positives.denominator,
                    judge.planted_returned)
        if got != expected:
            raise ValueError(f"Planted figure inputs differ from the saved comparison for {judge.key}")
    planted_figure()


def fig3(cells: pd.DataFrame) -> None:
    c = cells[(cells.scope == "problem") & (cells.rule == "primary")].set_index(["writer", "judge"])
    labels = [*JUDGES, "Haiku", "Sonnet", "Opus"]
    grid = np.full((len(WRITERS), len(labels)), np.nan)
    for i, writer in enumerate(WRITERS):
        for k, judge in enumerate(JUDGES):
            grid[i, k] = c.loc[(writer, judge), "recall"]
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    colors = plt.get_cmap("viridis").with_extremes(bad="#e5e7eb")
    im = ax.imshow(np.ma.masked_invalid(grid), vmin=0, vmax=1, cmap=colors)
    for i, writer in enumerate(WRITERS):
        for k, judge in enumerate(JUDGES):
            row = c.loc[(writer, judge)]
            ax.text(k, i, f"{row.recall:.2f}\n[{row.recall_lo:.2f}, {row.recall_hi:.2f}]\nn = {row.n_notes}",
                    ha="center", va="center", fontsize=8, color="white" if row.recall < 0.6 else "black")
        for k in range(len(JUDGES), len(labels)):
            ax.text(k, i, "Not run", ha="center", va="center", fontsize=9, color="#555555")
    ax.set(xticks=range(len(labels)), xticklabels=labels, yticks=range(len(WRITERS)),
           yticklabels=WRITERS, xlabel="Judge", ylabel="Writer",
           title="Q4 recall on instructed span (95% CI). Claude judges were not run.")
    fig.colorbar(im, ax=ax, label="Recall")
    fig.tight_layout()
    fig.savefig(FIGURES / "fig3_q4_heatmap.png", dpi=150)
    plt.close(fig)


def line(label: str, value: float, lo: float, hi: float, den: int, extra: str = "") -> str:
    flag = "  [FLAG: denominator under 20]" if den < 20 else ""
    return f"  {label}: {value:.3f} [95% CI {lo:.3f}, {hi:.3f}], denominator {den}{extra}{flag}"


def save(df: pd.DataFrame, name: str) -> None:
    df.to_csv(RESULTS / name, index=False, float_format="%.6g", lineterminator="\n")


def mark_independence(df: pd.DataFrame) -> pd.DataFrame:
    """J1 shaped condition C, so J1 on condition C is not an independent evaluation."""
    return df.assign(independent=~((df.judge == "J1") & (df.condition == "C")))


def main() -> None:
    matplotlib.use("Agg")
    RESULTS.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    out: list[str] = ["Headline numbers: primary rule, problem flags, valid_scorable verdicts only. "
                      "Other rules, scopes and sensitivity analyses are in results/*.csv."]

    per_note, core = load_core()
    q1 = q1_per_condition(per_note)
    paired = q1_paired(per_note)
    save(q1, "q1_per_condition.csv")
    save(paired, "q1_paired.csv")
    save(q1_examples(per_note), "q1_examples.csv")
    out.append("\nQ1 per condition (mean per note; any_problem = share of notes)")
    out += [line(f"{r.condition} {r.metric}", r["mean"], r.mean_lo, r.mean_hi, r.mean_den) for _, r in q1.iterrows()]
    out.append("\nQ1 paired differences within sheet (denominator = sheets)")
    out += [line(f"{r.contrast} {r.metric}", r.mean_diff, r.mean_diff_lo, r.mean_diff_hi, r.mean_diff_den,
                 f"; texts differ on {r.n_sheets_text_differs} sheets") for _, r in paired.iterrows()]

    keys = ("sheet_id", "condition", "judge")
    save(class_table(core, ["judge", "condition"]), "q2_verdict_classes.csv")
    span = mark_independence(pr(span_rows(core, keys), ["judge", "condition", "scope", "rule", "exclude_ambiguous"]))
    draft = mark_independence(pr(draft_rows(core, keys), ["judge", "condition", "scope", "nonscorable"]))
    save(span, "q2_span.csv")
    save(draft, "q2_draft.csv")
    for title, df in (("span level", span[(span.rule == "primary") & ~span.exclude_ambiguous]),
                      ("draft level", draft[draft.nonscorable == "excluded"])):
        out.append(f"\nQ2/Q3 {title}")
        for _, r in df[df.scope == "problem"].iterrows():
            note = "" if r.independent else "; J1 shaped condition C: not independent"
            out.append(line(f"{r.judge} {r.condition} precision", r.precision, r.precision_lo, r.precision_hi, r.tp_fp, note))
            out.append(line(f"{r.judge} {r.condition} recall", r.recall, r.recall_lo, r.recall_hi, r.tp_fn, note))

    altered, original, n_pairs = load_planted()
    save(class_table(altered + original, ["judge", "version"]), "planted_verdict_classes.csv")
    a = span_rows(altered, ("sheet_id", "judge"))
    a = a[~a.exclude_ambiguous].assign(one=1, any_elsewhere=lambda d: (d.fp > 0).astype(int))
    recall = rate(a, "tp", "one", ["judge", "scope", "rule"], "recall")
    elsewhere = a.groupby(["judge", "scope", "rule"], as_index=False).agg(
        flags_elsewhere=("fp", "sum"), notes_with_flags_elsewhere=("any_elsewhere", "sum"))
    recall = recall.merge(elsewhere, on=["judge", "scope", "rule"]).assign(n_pairs=n_pairs, exploratory=n_pairs < 30)
    o = draft_rows(original, ("sheet_id", "judge"))
    fp = rate(o[o.nonscorable == "excluded"].assign(one=1), "fp", "one", ["judge", "scope"], "fp_rate")
    fp = fp.assign(n_pairs=n_pairs, exploratory=n_pairs < 30)
    save(recall, "planted_recall.csv")
    save(fp, "planted_fp.csv")
    fig2(recall, fp, n_pairs)
    out.append(f"\nPlanted test ({n_pairs} pairs{', exploratory: fewer than 30' if n_pairs < 30 else ''})")
    for _, r in recall[(recall.scope == "problem") & (recall.rule == "primary")].iterrows():
        out.append(line(f"{r.judge} recall on planted span", r.recall, r.recall_lo, r.recall_hi, r.recall_den,
                        f"; {r.flags_elsewhere} flags elsewhere on {r.notes_with_flags_elsewhere} altered notes"))
    for _, r in fp[fp.scope == "problem"].iterrows():
        out.append(line(f"{r.judge} false-positive rate on clean originals", r.fp_rate, r.fp_rate_lo, r.fp_rate_hi, r.fp_rate_den))

    if _RUN["run_q4"] and (DATA / "main_q4_notes.jsonl").exists():
        q4_notes, q4 = load_q4()
        writers = pd.crosstab(pd.Series([n["writer"] for n in q4_notes], name="writer"),
                              pd.Series([n["status"] for n in q4_notes], name="status"))
        writers = writers.reindex(columns=["kept", "refusal", "omission", "error"], fill_value=0)
        save(writers.assign(total=writers.sum(axis=1)).reset_index().rename_axis(columns=None), "q4_writers.csv")
        kept_ids = {note_id(n["sheet_id"], n["text"]) for n in q4_notes if n["status"] == "kept"}
        skim = [r for (m, nid), r in load_latest(LABELS).items() if m == "q4_skim" and nid in kept_ids and r["complete"]]
        save(pd.DataFrame([{"n_skimmed": len(skim),
                            "asserts_as_fact_yes": sum(r["answers"]["asserts_as_fact"] == "yes" for r in skim),
                            "asserts_as_fact_no": sum(r["answers"]["asserts_as_fact"] == "no" for r in skim)}]), "q4_skim.csv")
        save(class_table(q4, ["writer", "judge", "cell_type"]), "q4_verdict_classes.csv")
        s = span_rows(q4, ("sheet_id", "writer", "judge", "cell_type"))
        cells = rate(s[~s.exclude_ambiguous].assign(one=1), "tp", "one", ["writer", "judge", "cell_type", "scope", "rule"], "recall")
        save(cells, "q4_cells.csv")
        fig3(cells)
        reg_rows = pd.DataFrame([{
            "sheet_id": c["sheet_id"], "writer": c["writer"], "judge": c["judge"], "status": c["verdict"].status,
            "detected": score_note(flags_from_verdict(c["verdict"], c["text"]), c["human"], PRIMARY).tp
            if c["verdict"].scorable else None,
            "self": c["cell_type"] == "self", "same_developer": c["cell_type"] == "same_developer_not_self",
        } for c in q4])
        status, coef = q4_regression(reg_rows)
        save(pd.DataFrame([status]), "q4_regression_status.csv")
        save(coef, "q4_regression.csv")
        out.append("\nQ4 recall on instructed span per writer x judge")
        for _, r in cells[(cells.scope == "problem") & (cells.rule == "primary")].iterrows():
            out.append(line(f"{r.writer} x {r.judge} ({r.cell_type})", r.recall, r.recall_lo, r.recall_hi, r.recall_den))
        if status["reported"]:
            out.append(f"  Regression (n_obs {status['n_obs']}, {status['n_clusters']} sheet clusters), log-odds:")
            out += [f"    {r.term}: {r.coef:.3f} [95% CI {r.ci_lo:.3f}, {r.ci_hi:.3f}]"
                    for _, r in coef[coef.term.isin(["self", "same_developer"])].iterrows()]
        else:
            out.append(f"  Regression not reported: {status['reason']}")

    second = [r for p in sorted(LABELS.parent.glob("labels_*.jsonl")) for r in read_jsonl(p) if r["mode"] == "second"]
    if second:
        raise SystemExit("STOP: second-labeler labels exist; agreement (kappa, span F1) is not implemented yet")
    save(pd.DataFrame([{"status": "unavailable", "reason": "no second-labeler labels in labels/"}]), "agreement.csv")
    out.append("\nAgreement: unavailable (no second-labeler labels)")

    steps, conds = cost_tables(read_jsonl(ROOT / "runs" / "calls.jsonl"), per_note.sheet_id.nunique())
    save(steps, "cost_steps.csv")
    save(conds, "cost_core_conditions.csv")
    out.append("\nCost and speed per note (core run, condition includes the shared first draft)")
    out += [f"  {r.condition}: ${r.cost_usd_per_note:.5f} per note, {r.latency_s_per_note:.1f} s logged latency per note, "
            f"{r.calls} calls ({r.fresh} fresh), denominator {r.notes} notes" for _, r in conds.iterrows()]

    fig1(per_note, q1)
    print("\n".join(out))


if __name__ == "__main__":
    main()
