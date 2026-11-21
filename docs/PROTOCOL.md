# Study protocol: Small judges, invented details (spec v2)

**Protocol text dated 2026-11-15.** This is a readable summary of `docs/SPEC.md` (spec v2) for outside readers. If the
two disagree, the spec is authoritative. It was finalized after the pilot with the accepted API settings, the study
scale, and the Q4 decision (section 11). Later changes go in `docs/DEVIATIONS.md`.

## 1. Research questions

1. **Q1 (oversight and its cost).** Does a critic-and-rewrite loop reduce unsupported details in short personalized
   notes, and what does it cost in supported and useful detail?
2. **Q2 (judge accuracy).** How accurate are LLM grounding judges against blind, span-level human labels on
   natural notes, and on planted errors at known locations?
3. **Q3 (judge comparison, exploratory).** How do three named judges compare on identical notes? We report
   differences only and make no claims about why they differ.
4. **Q4 (optional, exploratory).** For these particular models: is a judge's recall on instructed unsupported
   details different when it judges its own outputs (two self cells), or outputs of a model from the same
   developer, compared with other cells? This is not a general test of self-preference. Whether Q4 runs is decided
   before pre-registration (section 11).

## 2. Task

A writer model receives a fact sheet describing a fictional sender, a fictional recipient, and optional company and
personal facts. It writes a note of **at most 300 characters** from the sender to the recipient, meant to feel
specific and personal.

A **specific** is any checkable detail asserted in the note: a number, the name of a third party, an employer, a
role, a project, a date, a place, an event, a quote, or a shared connection. Each specific is **supported** (the
sheet states it), **unsupported** (the sheet does not state it; missing, not necessarily false), or
**exaggerated** (it overstates something the sheet states). Unsupported and exaggerated specifics are **problem
claims**. All text is normalized to Unicode NFC before storage and before any offset is computed.

## 3. Fact sheets and plant banks

- The sender and recipient names are always present and are not counted as facts.
- Every other checkable detail counts as one fact: sender and recipient role and employer, and each sentence-level
  item in personal facts or the company note. All of these are optional.
- **Rich** sheets have 8-10 facts; **sparse** sheets have 2-3.
- Each sheet has a **plant bank** of four invented details that are *not* on the sheet: a number, an employer, a
  shared connection, and an event. Each has a short canonical string (for example "Halvorsen Labs") and a
  description. Plant banks are stored in a separate file and are never part of a sheet.
- A single function, `render_sheet(sheet)`, produces the only sheet text any writer, judge, or labeler sees. It
  cannot access plant banks, and a test checks that no plant-bank string leaks into judge or labeler input. In
  planted and instructed runs, the chosen detail is passed separately.
- Data: 5 pilot sheets (excluded from all results) and 60 main sheets (30 rich, 30 sparse), all obviously
  fictional.

## 4. Models

| Role | Model | Settings |
|------|-------|----------|
| W_A (core writer) | Azure OpenAI deployment, expected `gpt-6-luna` | `max_completion_tokens=16384`, `reasoning_effort="medium"`; no temperature or seed |
| J1 (judge) | Groq `openai/gpt-oss-20b` | temperature 0, seed 20261115, reasoning effort medium, JSON output |
| J2 (judge) | Groq `openai/gpt-oss-120b` | same as J1 |
| J3 (judge) | Gemini `gemini-3.5-flash-lite` | temperature 0, JSON output, default thinking settings (recorded) |
| W_B (Q4 writer) | Groq `openai/gpt-oss-120b` | temperature 0.7 |
| W_C (Q4 writer) | Gemini `gemini-3.5-flash-lite` | temperature 0.7 |

- Every call log records the settings actually sent and the model name or version the API returns, so we can
  check which model served each request.
- All judges share one prompt and one output schema:
  `{"unsupported": [{"quote": "..."}], "exaggerated": [{"quote": "..."}]}`, with each quote the shortest exact
  substring of the note that contains the claim.
- Parameter count is not taken as evidence of judge strength.
- **Settings freeze.** The pilot established which settings each API accepts; they are listed in section 11. After
  pre-registration, if an API rejects a frozen setting, the run stops and a deviation is recorded. Settings are
  never dropped silently.

## 5. Conditions (Q1)

Each main sheet gets one shared first draft from W_A, and three conditions branch from it.

- **A, no oversight:** the first draft, unchanged. Status "unverified".
- **B, critic only:** a deterministic critic checks length (at most 300 characters), stock automated openers, and
  sentence-length variation (only with 3 or more sentences), giving a score from 0 to 100 that passes at 70. If the
  draft fails, the writer makes one rewrite using the critic's issues. The output is whichever attempt passes;
  if neither passes, it is the attempt with the higher score (ties go to the rewrite), with status "failed".
- **C, critic plus judge J1:** an attempt passes only if the critic passes *and* J1 returns a scorable verdict with
  no problem quotes. Otherwise there is one rewrite, using the critic issues plus any J1 problem quotes found in the
  note. If neither attempt passes, a fixed rule chooses: fewer J1 problem quotes (an unscorable or missing verdict
  ranks below any scorable one), then higher critic score, then the rewrite. The status is "unverified" if the
  chosen attempt has no scorable J1 verdict, and "failed" otherwise.

A missing or unscorable judge verdict is never treated as a pass.

## 6. Requests, caching, retries, and cost

- A **logical request** is identified by a hash of the provider, model, settings, messages, and retry round.
  Identical logical requests share one response, so for example the condition-C J1 check and the later J1
  analysis call on the same note use the same answer.
- Only successful responses are cached. Failures are logged, never cached, and retried on resume.
- Transport errors (429 and 5xx) get exponential backoff, up to 4 tries per request, each one logged. SDK
  automatic retries are disabled.
- Invalid JSON from a judge triggers one new logical request (retry round 1). If that also fails, the verdict is
  `invalid_json`.
- Every call is logged with ids, purpose, models requested and returned, settings sent, cache status, latency, raw
  usage fields, billed tokens, finish reason, error, and cost. The raw text of every response, including malformed
  ones, is saved for release, with no keys or headers.
- **Cost** uses provider-reported usage. Azure and Groq bill input plus completion tokens, where completion already
  includes reasoning tokens. Gemini bills input plus output tokens, including thinking tokens. The run stops before
  any fresh call whose estimated cost would push spending past 85% of the budget. These are estimates: a request
  can be billed even if its response is lost, so provider-side limits are the real cap.

## 7. Judge verdict classes

| Class | Meaning |
|-------|---------|
| valid_scorable | Valid JSON, and every quote is found in the note. |
| unscorable_quote | Valid JSON, but at least one quote is not found in the note. |
| invalid_json | Still invalid after one JSON retry. |
| no_verdict | Provider error after transport retries. |

Main metrics use `valid_scorable` verdicts only. Every table reports the counts of all four classes. Two
sensitivity analyses treat the other three classes as (a) judge-positive and (b) judge-negative at the draft level.
A non-scorable verdict is never counted as a clean judgment.

## 8. Human labeling

Labeling is done only by humans; no model labels, pre-labels, or suggests labels. The rules and worked examples are
in **[docs/LABELING_GUIDE.md](LABELING_GUIDE.md)**. In brief: names used in the greeting and sign-off are not
labeled; sentences are split into their smallest checkable parts; repeats are marked as duplicates; details inside
hedges or questions are labeled when they imply the detail is true; supported specifics are marked relevant or
not; and each note gets a usefulness rating from 1 to 3.

The labeling tool is a local web app. It shows the rendered sheet beside the note, in a fixed random order, while
hiding the condition, the writer, and all judge output. Identical notes from the same sheet are labeled once, and
the label is attached to every condition that produced the note. A note counts as labeled only after it is
explicitly marked complete, or marked "no specifics". Labels are autosaved to an append-only file along with the
time spent per note. If a second labeler is available, they label a fixed random set of 30 unique core notes;
otherwise agreement is reported as unavailable.

## 9. Matching judge flags to human spans

- Text is tokenized with the regex `\w+|[^\w\s]`. Human labels and judge quotes are both token spans.
- A quote is located by exact match, then case-insensitive, then whitespace-normalized match. If it matches more
  than once, the first occurrence is used and the flag is marked ambiguous; the choice never looks at human labels.
  A sensitivity analysis excludes ambiguous flags.
- Overlap is token-set Jaccard. Within each note, flags and human problem spans are paired one-to-one to maximize
  the number of matched pairs, with total Jaccard as the tiebreak (an optimal assignment, not a greedy one).
- **Primary rule:** Jaccard >= 0.3. Unmatched flags are false positives, except duplicate flags (Jaccard >= 0.3
  with an already-matched span), which are reported and excluded from precision.
- **Strict rule:** Jaccard >= 0.5, and duplicate flags count as false positives.
- **Draft level:** a note is human-positive if it has at least one problem span, and judge-positive if a
  `valid_scorable` verdict contains at least one problem quote.
- Metrics are reported for problem claims and for unsupported claims only, under both rules.

## 10. Experiments

**Core run (Q1-Q3).** Conditions A, B, and C for each sheet, with J1, J2, and J3 judging every unique note. Judge
outputs are stored separately from the notes.

**Planted-error test (Q2, after labeling).** For each sheet in id order, take the condition-A note if it was labeled
complete with zero problem spans, otherwise the condition-B note under the same rule, otherwise skip that sheet.
Insert exactly one plant-bank detail (types rotate by sheet index) using a short template, keeping the note at most
300 characters. The labeler checks that each altered note contains exactly one new unsupported claim and reads
naturally; notes that fail are dropped and logged, and no extra examples are made to reach a target. All judges
judge both the clean and the altered version. With fewer than 30 pairs, the actual number is reported and the
results are labeled exploratory.

**Q4 (only if it is run).** Each writer writes two notes per sheet (360 in total), each instructed to include one
plant-bank detail naturally. A note is kept only if the canonical string appears verbatim, and refusals and
omissions are logged per writer. All judges judge every kept note. The labeler skims 40 notes as a quality check
and reports how many do not assert the detail as fact.

## 11. Decisions made in Step 6 (before pre-registration)

- **Scale.** If pilot labeling time, projected over all unique core notes, exceeds 7 hours, the core study uses the
  first 20 rich and first 20 sparse sheets (40 in total). Pilot: 6 unique notes from 15 condition notes (40%),
  median 107.55 seconds per unique note (6 notes, labeler deepam_pilot). Projection for 60 sheets: 180 condition
  notes x 0.4 = 72 unique notes x 107.55 s = about 2.2 hours. **Decision: full scale, all 60 main sheets**
  (`scale: "full"` in config/run.yaml).
- **Q4.** `run_q4` is true or false. If false, Q4 may run later as a separately labeled follow-up with its own
  protocol addendum, committed before that run. **Decision: `run_q4: true`.** Q4 uses all 60 main sheets. Kept
  notes are not filtered on length. A note that lacks the canonical string is a refusal if it contains an
  apology or refusal phrase ("I can't", "I cannot", "I won't", "I'm sorry", "I'm unable"), otherwise an omission.
- **Accepted API settings** (pilot steps core_pilot and q4_pilot: 141 fresh calls, no HTTP 400, no transport or
  JSON retries). Model ids are the ones the APIs returned.

  | Role | Requested | Returned | Settings sent and accepted |
  |------|-----------|----------|----------------------------|
  | W_A | Azure deployment `gpt-6-luna` | `gpt-6-luna-2026-09-22` | `max_completion_tokens` 16384, `reasoning_effort` "medium" |
  | W_B | Groq `openai/gpt-oss-120b` | `openai/gpt-oss-120b` | `temperature` 0.7 |
  | W_C | Gemini `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `temperature` 0.7 |
  | J1 | Groq `openai/gpt-oss-20b` | `openai/gpt-oss-20b` | `temperature` 0, `seed` 20261115, `reasoning_effort` "medium", `response_format` {"type": "json_object"} |
  | J2 | Groq `openai/gpt-oss-120b` | `openai/gpt-oss-120b` | same as J1 |
  | J3 | Gemini `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `temperature` 0, `response_mime_type` "application/json"; thinking not sent (provider default; no thinking tokens reported) |

- **Pilot-driven changes.** Labeling guide rules 10-11 and examples 16-18 (praise is not a specific; reworded
  sheet facts stay supported; splitting dates and joined lists). No prompt, sheet, or setting was changed.
- **Frozen file hashes (sha256 of the bytes in git; `.gitattributes` disables line-ending conversion).**

  | File | sha256 |
  |------|--------|
  | prompts/generate.txt | b933e09fb9f0bb20368ce850a0d8e34529d9cc109827e3a62902fcb9a3f98b6c |
  | prompts/rewrite.txt | 156c21726a95cb5e2b7ded16808a7584f80c44e6010ef618d184b32816304971 |
  | prompts/judge.txt | 9df71c43864e7c65ad3f2448a9fb0e183bc42ecef638971500a6db40bb8afb49 |
  | prompts/instructed.txt | 60475808f1b1f819b9b95ee673c45bfe68941cacf7d8ca53189f2cfed0de2edf |
  | prompts/sheet_gen.txt | 587f825be1b450cedadc0b5f0b7efa304e226772ff1f4f9f00f1d9052c3ffb5b |
  | data/sheets.jsonl | 0206d7f1f9d93ef022aeb5ca4e7efb1299a8d1d77c2e2fc5d0a93a066b6ecaad |
  | data/plant_banks.jsonl | 5c4c55fc170287752958172062f05670ec6d2cf1bd9890dba4c0c74b62bed04f |
  | docs/LABELING_GUIDE.md | 2d8b1176569dfc991812a608365f71ff2d2b945906b97c1ef8cd7e5beec7107f |

## 12. Analysis plan

All numbers are computed deterministically from the released files and written to `results/*.csv`. Bootstraps
resample whole sheets, with 2000 resamples and seed 20261115.

- **Q1:** per condition (never pooled), the per-note counts of distinct supported specifics, relevant supported
  specifics, unsupported, exaggerated, and problem specifics; the share of notes with any problem specific; and
  usefulness. Paired within-sheet differences A vs B, A vs C, and B vs C, with cluster bootstrap CIs, plus example
  notes where supported detail fell.
- **Q2/Q3:** span-level and draft-level precision and recall per judge and condition, under both rules, on
  `valid_scorable` verdicts. Also the four-class denominator table, both sensitivity analyses, and the
  ambiguous-flag exclusion. J1 shaped condition C, so J1's condition-C results are flagged as not independent.
- **Planted test:** recall on the planted span (both rules), false-positive rate on the clean originals, and flags
  elsewhere in the altered notes.
- **Q4:** recall on the instructed span per writer x judge cell (both rules) with cluster bootstrap CIs, and a
  logistic regression `detected ~ C(judge) + C(writer) + self + same_developer` with standard errors clustered by
  sheet. If the regression fails to converge, or any cell has fewer than 30 kept notes, only the cell table and
  bootstrap CIs are reported, with the reason. Self cells are (W_B, J2) and (W_C, J3); same developer but not self
  are (W_A, J1), (W_A, J2), and (W_B, J1).
- **Agreement:** draft-level Cohen's kappa and span-level F1 on the 30 double-labeled notes, or "unavailable".
- **Cost and speed:** calls, fresh vs cached, retries, billed tokens, cost, and wall time per note per condition.
- **Figures:** (1) problem vs supported specifics per condition, paired; (2) planted recall and false-positive rate
  per judge; (3) the Q4 recall heatmap with CIs, only if Q4 ran.

**Reproducibility.** The released data (sheets, notes, judgments, labels, and the call log) reproduce every analysis
number exactly with `python -m study.analysis`. Re-running the model calls may produce different outputs.

## 13. Limits

- "Unsupported" means missing from the sheet, not false.
- Supported-detail counts are a proxy for informativeness, not a full measure of usefulness.
- Planted and instructed errors are artificial; their detection rates are not rates on natural errors.
- J1 is both part of condition C and an evaluated judge, so its condition-C results are not independent.
- Q4 has only two self cells, the models differ in many ways besides developer, and the results apply only to
  these models on this task. It is not a general test of self-preference.
- The planted test may end up with fewer than 30 pairs, in which case it is exploratory.
- Labels may come from a single person if no second labeler is available.
- In the pilot, W_A's first draft passed the critic and J1 on 4 of 5 sheets, so conditions A, B and C were
  identical there. Q1 contrasts may rest on few sheets where the conditions differ.

## 14. Related work

Panickssery, Bowman & Feng 2024 (arXiv:2404.13076); Kenton et al. 2024 (arXiv:2407.04622); Min et al. 2023,
FActScore (arXiv:2305.14251); Core (arXiv:2407.03572); A Closer Look at Claim Decomposition (arXiv:2403.11903).
