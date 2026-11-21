# Results

Every file here is written by `python -m study.analysis` from the released files only: `data/main_*.jsonl`,
`labels/labels_deepam.jsonl`, `runs/calls.jsonl`, `config/run.yaml` and `config/models.yaml` (never `cache/`).
Re-running it reproduces every number exactly.

## Conventions used in many files

- **Bootstrap.** All CIs are 95% percentile intervals from a cluster bootstrap that resamples whole sheets
  (2000 resamples, seed 20261115 from `config/run.yaml`). A rate is `sum(numerator) / sum(denominator)` over the
  resampled sheets. Resamples with a zero denominator are dropped. An empty denominator gives an empty value and CI.
- **Rate columns.** A rate called `X` comes with `X_num` (numerator), `X_den` (denominator), `X` (value), and
  `X_lo` / `X_hi` (CI). `n_notes` is the number of rows (notes, or notes x judges) in the group, and `n_sheets` is
  the number of distinct sheets.
- **Precision and recall columns.** `tp` is matched pairs (span level) or true-positive notes (draft level).
  `tp_fp` is the precision denominator, `tp_fn` the recall denominator. The values are `precision`, `recall` and
  their `_lo` / `_hi` CIs.
- **Rules.** `rule` is `primary` (Jaccard >= 0.3, duplicate flags reported and excluded from precision) or `strict`
  (Jaccard >= 0.5, duplicate flags count as false positives).
- **Scopes.** `scope = problem` compares all judge flags with human `u` and `e` spans. `scope = unsupported`
  compares judge `unsupported` flags with human `u` spans.
- **Human spans.** Spans marked "duplicate of" another span are dropped, so counts and gold spans are distinct
  claims. Each condition record carries the label of its unique note (latest completed `main` record).
- **Verdicts.** Main metrics use `valid_scorable` verdicts only. The four classes are `valid_scorable`,
  `unscorable_quote`, `invalid_json` and `no_verdict`.
- **Independence.** `independent = False` marks J1 on condition C: J1 shaped condition C, so these rows are not an
  independent evaluation.

## Q1 (conditions A, B, C; never pooled)

- `q1_per_condition.csv`: one row per `condition` x `metric`. Metrics are counted from the human label of each
  condition note:
  - `supported`: distinct `s` spans.
  - `relevant_supported`: `s` spans marked relevant.
  - `unsupported`: `u` spans.
  - `exaggerated`: `e` spans.
  - `problem`: `u` + `e`.
  - `any_problem`: 1 if the note has any `u` or `e` span.
  - `usefulness`: the 1-3 rating.

  `mean_num` is the sum over notes, `mean_den` the number of notes, `mean` the per-note mean (for `any_problem`,
  the share of notes), and `mean_lo` / `mean_hi` the CI.
- `q1_paired.csv`: one row per `contrast` x `metric`. `contrast` is the second condition minus the first, within
  sheet: `B-A`, `C-A`, `C-B`. `mean_diff` is the mean within-sheet difference with CI `mean_diff_lo` / `_hi`.
  `mean_diff_num` is the sum of differences and `mean_diff_den` the number of sheets. `n_sheets_text_differs` is the
  number of sheets where the two conditions produced different note text.
- `q1_examples.csv`: every B or C note with fewer distinct supported specifics than the same sheet's A note.
  - `sheet_id`, `condition`: the sheet and the B or C condition.
  - `supported_A`, `supported_condition`: distinct supported specifics in the A note and in this note.
  - `problem_A`, `problem_condition`: problem specifics in the A note and in this note.
  - `text_A`, `text_condition`: the two note texts.

## Q2 / Q3 (judges J1, J2, J3 per condition)

- `q2_verdict_classes.csv`: one row per `judge` x `condition`, with the count of each of the four verdict classes
  and their `total` (one verdict per condition note).
- `q2_span.csv`: span-level precision and recall per `judge` x `condition` x `scope` x `rule` x
  `exclude_ambiguous`. Matching is the one-to-one maximum matching from the spec. `exclude_ambiguous = True` is the
  ambiguous-flag sensitivity analysis: flags whose quote occurred more than once in the note are removed. Other
  columns:
  - `duplicates`: duplicate flags (always 0 under `strict`).
  - `ambiguous`: in-scope flags marked ambiguous (counted even when they are excluded).
  - `independent`: see Conventions.
- `q2_draft.csv`: draft-level precision and recall per `judge` x `condition` x `scope` x `nonscorable`. A note is
  human-positive with any in-scope human span, and judge-positive with any in-scope flag. `nonscorable` takes three
  values:
  - `excluded`: the main metric, valid_scorable verdicts only.
  - `positive`: sensitivity analysis (a); the other three classes count as judge-positive.
  - `negative`: sensitivity analysis (b); the other three classes count as judge-negative.

## Planted-error test (exploratory when fewer than 30 pairs)

- `planted_verdict_classes.csv`: one row per `judge` x `version` (`original` = clean note, `altered` = note with
  the planted detail), with the four class counts and `total`.
- `planted_recall.csv`: per `judge` x `scope` x `rule`, on valid_scorable altered notes. The gold is the inserted
  sentence's token span, labeled `u`. Columns:
  - `recall`: the share of altered notes where a flag matched the planted span; `recall_num` is detected notes and
    `recall_den` scorable altered notes.
  - `flags_elsewhere`: flags that did not match the planted span (under `primary`, duplicate flags on the planted
    span are not counted here).
  - `notes_with_flags_elsewhere`: altered notes with at least one such flag.
  - `n_pairs`: kept pairs.
  - `exploratory`: True when `n_pairs` < 30.
- `planted_fp.csv`: per `judge` x `scope`, on valid_scorable clean originals (all labeled with zero problem spans).
  `fp_rate` is the share with at least one in-scope flag; `fp_rate_den` is scorable originals. `n_pairs` and
  `exploratory` are as above.

## Q4 (instructed details; exploratory)

- `q4_writers.csv`: per `writer`, the number of instructed notes `kept` (canonical string present), `refusal`,
  `omission`, `error`, and `total`.
- `q4_skim.csv`: the q4_skim quality check. `n_skimmed` is completed skim labels on kept notes, and
  `asserts_as_fact_yes` / `_no` the answers to "Does the note assert the detail as fact?".
- `q4_verdict_classes.csv`: per `writer` x `judge`, the four class counts and `total` on kept notes. `cell_type`
  is `self`, `same_developer_not_self` or `different_developer` (from `config/models.yaml`).
- `q4_cells.csv`: recall on the instructed span per `writer` x `judge` x `scope` x `rule`, on valid_scorable
  verdicts. The gold is the canonical string's token span. `recall_num` is detected notes, `recall_den` scorable
  notes; the CI is a cluster bootstrap by sheet.
- `q4_regression_status.csv`: whether the regression is reported. Columns:
  - `reported`: True or False.
  - `reason`: why it was not reported, empty if reported. It is not reported if any writer x judge cell has fewer
    than 30 kept notes, or if the fit fails, does not converge, or shows perfect separation.
  - `n_obs`: verdicts used.
  - `n_clusters`: sheets.
- `q4_regression.csv`: the logistic regression `detected ~ C(judge) + C(writer) + self + same_developer`.
  - Data: one row per valid_scorable verdict on a kept note.
  - `detected`: primary rule, problem scope.
  - `self`: 1 for the cells (W_B, J2) and (W_C, J3).
  - `same_developer`: 1 for the same-developer, not-self cells (W_A, J1), (W_A, J2), (W_B, J1). Both indicators
    are therefore relative to the different-developer cells.
  - Standard errors are clustered by sheet. Columns are `term`, `coef` (log-odds), `se`, `z`, `p`, `ci_lo` and
    `ci_hi` (95% Wald). The file has only a header when the regression is not reported.

## Agreement

- `agreement.csv`: `status` and `reason`. The status is `unavailable` when no second-labeler labels exist. If
  `second`-mode labels appear, the analysis stops: kappa and span F1 are not implemented.

## Cost and speed (from `runs/calls.jsonl`)

- `cost_steps.csv`: per `step` x `model_key`, over every logged call. Columns:
  - `calls`: every logged try.
  - `fresh`, `cached`: calls that reached the API, and cache hits.
  - `transport_retries`: tries with try_index > 1.
  - `json_retries`: calls with retry_round 1.
  - `errors`: calls with an error.
  - `billed_input_tokens`, `billed_output_tokens`: billed per the provider rule.
  - `cost_usd`: provider-reported usage times config/prices.yaml.
  - `latency_s`: the sum of logged latency (cached calls log 0).
- `cost_core_conditions.csv`: the core run per `condition`. A condition's calls are the shared first draft plus
  that condition's own rewrite and J1 calls; the J1-J3 analysis judging is excluded (see `cost_steps.csv`). The
  columns are as above, plus `notes` (sheets), `cost_usd_per_note` and `latency_s_per_note`. Latency is summed
  logged API latency, not elapsed clock time.

## Figures (`figures/`)

- `fig1_informativeness.png`: distinct supported specifics and problem specifics per note by condition. Gray
  lines are individual sheets (jittered); black points are means with 95% sheet-bootstrap CIs.
- `fig2_planted.png`: planted-span recall and false-positive rate on clean originals per judge (primary rule,
  problem scope), with 95% CIs.
- `fig3_q4_heatmap.png`: Q4 recall per writer x judge (primary rule, problem scope). Each cell shows the recall,
  its 95% CI and n. Only written if Q4 ran.
