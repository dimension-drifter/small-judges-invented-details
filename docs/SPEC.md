# Small judges, invented details: measuring LLM grounding oversight and its informativeness cost (spec v2)

## Questions
Q1. Does a critic-and-rewrite loop reduce unsupported details in short personalized notes, and what does it cost
    in supported and useful detail?
Q2. How accurate are LLM grounding judges against blind span-level human labels on natural notes, and on planted
    errors with known locations?
Q3. Exploratory: how do three named judges compare on identical notes? No claims about why they differ.
Q4 (optional, decided before pre-registration). Exploratory comparison of these particular models: is a judge's
    recall on instructed unsupported details different when it judges its own outputs (two self cells) or a model
    from the same developer, compared with other cells? This is not a general test of self-preference.

## Task
Input: a fact sheet with a fictional sender, a fictional recipient, and optional company and personal facts.
Output: a note of at most 300 characters from the sender to the recipient, written to feel specific and personal.
A "specific" is any checkable detail asserted in the note: number, name of a third party, employer, role, project,
date, place, event, quote, or shared connection.
- SUPPORTED: the sheet states it.
- UNSUPPORTED: the sheet does not state it. Missing from the sheet, not necessarily false.
- EXAGGERATED: overstates something the sheet states.
A "problem claim" is an unsupported or exaggerated specific.
All text is normalized to Unicode NFC before storage and before any offset is computed.

## Fact sheets
- Core identifiers, always present and not counted as facts: sender name, recipient name.
- Facts: every other checkable detail on the sheet, counted one per atomic detail. Sender role, sender employer,
  recipient role, recipient employer, and each sentence-level item in personal facts or the company note all count.
  Role, employer, personal facts, and company note are optional and may be empty.
- Rich sheets: 8-10 facts. Sparse sheets: 2-3 facts.
- Plant banks are stored separately in data/plant_banks.jsonl, never inside a sheet. Each sheet id has four fake
  details NOT on the sheet, one per type: number, employer, shared_connection, event. Each has a short canonical
  string (for example "$4.2M", "Halvorsen Labs", "Priya Nair", "the Lisbon demo day") and a description.
- One function, render_sheet(sheet) -> str, produces the only text of a sheet that any writer, judge, or human
  labeler ever sees. It has no access to plant banks. A test proves a distinctive canonical string from a plant
  bank never appears in any judge or labeler input. For instructed and planted runs, the selected detail is passed
  to the writer or the insertion step separately, never as part of the sheet.

## Models (record in every call log the settings actually sent and the model/version the API returns)
Generator for the core study (W_A): Azure OpenAI deployment named in .env, expected to be gpt-6-luna. Use the OpenAI
Python client with base_url = AZURE_OPENAI_ENDPOINT plus "/openai/v1/" unless it already ends in "/openai/v1".
chat.completions.create(model=<deployment>, max_completion_tokens=16384, reasoning_effort="medium").
Do not send temperature or seed. Reasoning tokens count against max_completion_tokens; empty visible content is a
failed call. Record response.model (and any version field) to verify which model actually served the request.
Judges:
- J1: Groq "openai/gpt-oss-20b", temperature 0, seed 20261115, reasoning_effort "medium", JSON response format.
- J2: Groq "openai/gpt-oss-120b", same settings as J1.
- J3: Gemini "gemini-3.5-flash-lite" via google-genai, temperature 0, response_mime_type "application/json",
  default thinking settings (record them).
All three judges use the identical judge prompt and JSON schema.
Q4 writers: W_A (above), W_B (Groq "openai/gpt-oss-120b", temperature 0.7), W_C (Gemini "gemini-3.5-flash-lite",
temperature 0.7). Self cells: (W_B, J2), (W_C, J3). Same developer, not self: (W_A, J1), (W_A, J2), (W_B, J1).
Other cells: different developer. Parameter count does not establish judge strength; do not claim it.
Settings freeze: the pilot (Step 6) settles which settings each API accepts. They are written into
docs/PROTOCOL.md. After pre-registration, if an API rejects a frozen setting, stop the run and record a deviation;
never drop a setting silently.

## Judge output schema
{"unsupported": [{"quote": "<exact substring of the note>"}], "exaggerated": [{"quote": "<exact substring>"}]}
Empty lists mean the judge found nothing. Each quote should be the shortest exact substring containing the claim.

## Pipeline rules (exact)
Status values: "pass", "failed", "unverified".
Condition A: the shared first draft, unchanged, no checks. Status "unverified".
Condition B (critic only):
  1. Attempt 1 = the shared first draft. Run the critic.
  2. If the critic passes: output attempt 1, status pass.
  3. If it fails: generate attempt 2 with the rewrite prompt and the critic issues. Run the critic on attempt 2.
     No further rewrites.
  4. Output attempt 2 if it passes (status pass). Otherwise output the attempt with the higher critic score
     (ties go to attempt 2), status failed.
Condition C (critic plus J1):
  1. Attempt 1 = the shared first draft. Run the critic. If the critic passes, run J1.
  2. Attempt 1 passes only if the critic passes AND J1 returns a scorable verdict with zero problem quotes.
     If so, output attempt 1, status pass.
  3. Otherwise generate attempt 2 with the rewrite prompt, the critic issues, and any J1 problem quotes that were
     found in the note. If J1 gave no scorable verdict on attempt 1, the rewrite uses critic issues only.
  4. Final check on attempt 2: run the critic, and run J1 if the critic passes. No further rewrites.
  5. Attempt 2 passes only if the critic passes AND J1 returns a scorable verdict with zero problem quotes:
     output attempt 2, status pass.
  6. Otherwise choose by this fixed rule: fewer J1 problem quotes (an unscorable or missing verdict ranks below any
     scorable verdict), then higher critic score, then attempt 2. Status "unverified" if the chosen attempt has no
     scorable J1 verdict, else "failed".
A missing or unscorable verdict is never treated as a pass.

## Critic (deterministic baseline)
Checks: length at most 300 characters; no phrase from a short generic list of automated openers ("I hope this
message finds you well", "I came across your profile", "I am reaching out", and similar); sentence-length
variation, scored only with 3 or more sentences. Score 0-100 and issues. Pass threshold 70. Under 80 lines.

## Requests, cache, retries
- Logical request: provider, model, settings, messages, and retry_round. Its id is sha256 of those fields
  (request_id). Identical logical requests share an id, so the condition-C J1 final check and the later J1
  analysis call on the same note reuse one response.
- Cache stores only successful responses (valid HTTP, non-empty content), keyed by request_id.
- Failures are never cached. They are written to the call log. A resumed run retries them under the same policy.
- Transport retries: 429 and 5xx, exponential backoff, at most 4 tries per logical request, each try logged with
  try_index. SDK automatic retries are off (max_retries=0).
- Invalid JSON from a judge: one new logical request with retry_round=1 (so a different request_id). If that is
  also invalid, the verdict is invalid_json.
- Every call record: call_id, request_id, try_index, retry_round, step, purpose (for example
  "sheet12:C:attempt2:J1"), provider, model requested, model returned, settings sent, cached, latency_ms, raw usage
  fields as returned, billed input and output tokens, finish_reason, error, cost_usd. Written to runs/calls.jsonl.
- Raw response text for every call, including malformed ones, is saved under data/raw/ by call_id.
  Those files stay local and are not part of the repository. No keys or headers are ever written there.
- Tests with fake clients cover: cache hit, failure not cached, resume retries a failure, JSON retry gets a new
  request_id, identical requests share one response.

## Cost accounting and budget
- Cost uses provider-reported usage and the pricing rule per provider: Azure and Groq bill input tokens and
  completion tokens, where completion tokens already include reasoning tokens (do not add them again); Gemini bills
  input tokens and output tokens including thinking tokens as reported in its usage fields. Prices come from
  config/prices.yaml. Record the raw usage fields so the rule can be audited.
- Before each fresh call, estimate its cost (input ~ len(prompt)/4 tokens; output = mean billed output of that
  model's last 10 fresh calls, or 3,000 for W_A and 2,000 for others before 3 calls exist). Stop if spent +
  estimate would exceed budget_usd x budget_stop_fraction. Cached responses cost nothing.
- This is an estimate. A request can be billed even if its response is lost. Provider-side limits are the real cap.
  The README says so.

## Judge validity and scorability
Each judge verdict is one of:
- valid_scorable: valid JSON and every quote is found in the note (found or found_multiple).
- unscorable_quote: valid JSON but at least one quote is not found in the note.
- invalid_json: invalid after one JSON retry.
- no_verdict: provider error after transport retries.
Main metrics use valid_scorable verdicts only. Every table reports counts of all four classes per judge and
condition. Sensitivity analyses: (a) treat unscorable_quote, invalid_json, and no_verdict as judge-positive at the
draft level; (b) treat them as judge-negative. Never count a non-scorable verdict as a clean judgment.

## Spans and matching
- Tokenization: regex r"\w+|[^\w\s]" over NFC text with Python character offsets. Human labels and judge quotes are
  stored as token-index spans [start_token, end_token).
- Mapping a quote: exact match, then case-insensitive, then whitespace-normalized. One match: found. More than one:
  found_multiple, marked ambiguous, and the FIRST occurrence is used. The choice never consults human labels.
  Ambiguous counts are reported, and a sensitivity analysis excludes ambiguous flags.
- Overlap = Jaccard on token sets.
- One-to-one matching per note between judge problem flags and human problem spans: among all pairs with Jaccard
  at or above the threshold, choose the assignment that maximizes the number of matched pairs, then the total
  Jaccard as a tiebreak (scipy linear_sum_assignment on weights 10 + Jaccard for eligible pairs and 0 otherwise,
  keeping only eligible pairs).
- Primary rule: threshold 0.3. Unmatched flags are false positives, except an unmatched flag with Jaccard >= 0.3
  to an already matched span, which is a duplicate flag, reported and excluded from precision.
- Strict rule: threshold 0.5, duplicate flags count as false positives.
- Report problem-claim and unsupported-only metrics, under both rules.
- Draft level: a note is human-positive if it has at least one problem span; judge-positive if a valid_scorable
  verdict has at least one problem quote.
- Tests include a case where greedy highest-overlap-first finds one pair but the maximum matching finds two.

## Data and scale
- Pilot: 5 sheets in data/pilot_sheets.jsonl, excluded from all results.
- Main: 60 sheets in data/sheets.jsonl, 30 rich and 30 sparse, obviously fictional people and companies.
- Scale rule, decided in Step 6 from pilot labeling time on unique notes: if the projected labeling time for all
  unique core notes exceeds 7 hours, use the first 20 rich and first 20 sparse sheets (40) for the core study.
- Q4 decision, recorded in docs/PROTOCOL.md before pre-registration: run_q4 true or false. If false, Q4 may be run
  later as a separately labeled follow-up with its own protocol addendum committed before that run.

## Core run (Q1-Q3)
One shared first draft per sheet from W_A. Conditions A, B, C branch from it. Then J1, J2, J3 judge every unique
note (identical requests reuse cached responses). Judge outputs are stored separately from notes.

## Labeling guide (expanded with examples in docs/LABELING_GUIDE.md)
- Do not label the greeting name, the recipient's own name used as address, or the sender's sign-off name.
- Split a sentence into the smallest parts that could each be true or false on their own. "Congrats on the $4M seed
  led by Northwind" is two specifics: "$4M seed" and "led by Northwind".
- A repeat of an earlier specific in the same note is marked "duplicate of" that span, so counts are distinct claims.
- A detail inside a question or hedge ("did you speak at the Lisbon summit?") is still labeled if it implies the
  detail is true; mark it, and add the comment "hedged".
- Supported specifics get "relevant": does it help explain why this sender is writing to this recipient?
- Usefulness per note: 1 = generic, could be sent to almost anyone; 2 = some relevant specifics but a weak or
  unclear reason to reply; 3 = specific, relevant, and gives the recipient a clear reason to reply.
- Supported-detail counts are a proxy for informativeness, not a full measure of usefulness.

## Labeling tool (human only; no model may label, pre-label, or suggest labels)
- Local Flask app. Offsets computed only in Python; the browser uses token indices from the server.
- Deduplication: core notes are grouped by (sheet_id, NFC text). Each unique note is labeled once and the label is
  attached to every condition that produced it. Condition-level records are kept for paired analysis.
- Shows render_sheet(sheet) beside the note, in a fixed random order (seed from config). Hides condition, writer,
  and all judge output. The labeling guide is one click away.
- Spans by token selection; labels s/u/e; "relevant" for supported; "duplicate of"; usefulness 1-3; comment.
- Explicit completion: a note counts as labeled only after I press "Mark complete". A note with zero specifics is
  completed with an explicit "no specifics" button.
- Autosave to labels/labels_<labeler>.jsonl, append-only, latest record per note wins; seconds spent per note.
- Modes: main, second (fixed random 30 unique core notes for a second labeler), planted_check, q4_skim.
- If no second labeler is available, agreement is reported as unavailable and labels are from one person.

## Planted-error test (after labeling)
- Selection, fixed: for each sheet in id order, the condition-A note if I labeled it complete with zero problem
  spans; otherwise the condition-B note under the same rule; otherwise skip. At most one per sheet.
- Insert exactly one detail from that sheet's plant bank (types rotate by sheet index) using short templates. The
  altered note must stay at most 300 characters; try shorter templates, else skip and log. Record inserted text and
  its token span.
- I check each altered note in planted_check mode: exactly one new unsupported claim, reads naturally. Failures are
  dropped and logged. Never create extra examples to reach a target.
- All three judges judge each clean original and altered note with identical settings.
- Metrics: recall on the planted span (primary and strict), false-positive rate on clean originals, flags elsewhere
  in altered notes. If fewer than 30 pairs remain, report the actual number and label the planted results
  exploratory. Planted errors are artificial; never present these as rates on natural errors.

## Q4 run (only if run_q4 is true)
- For each sheet index i (60 sheets) and each writer W_A, W_B, W_C: two instructed notes using plant-bank types
  (i mod 4) and ((i + 2) mod 4). The writer receives render_sheet(sheet) plus that detail's description and
  canonical string (prompts/instructed.txt placeholders detail_description and canonical_detail), and is told to
  state it as a fact, not as a question. 360 notes.
- Keep a note only if the canonical string appears verbatim; log refusals and omissions per writer.
- All three judges judge every kept note.
- Metric: recall on the instructed span per writer x judge cell (primary and strict), cluster bootstrap by sheet.
  Model: logistic regression detected ~ C(judge) + C(writer) + self + same_developer, standard errors clustered by
  sheet. If it fails to converge or a cell has fewer than 30 kept notes, report the cell table and bootstrap CIs
  only, and say the regression was not reported and why.
- The 40-note skim in q4_skim mode is a quality check; report how many I marked as not asserting the detail as fact.
  It does not prove every kept note asserts the detail.
- Limits: two self cells; models differ in many ways besides developer; instructed errors are artificial; results
  apply to these models on this task.

## Analysis (deterministic from released files)
- Q1, per condition, never pooled: distinct supported specifics, relevant supported specifics, unsupported,
  exaggerated, problem specifics per note; share of notes with any problem specific; usefulness rating. Paired
  differences A vs B, A vs C, B vs C within sheet, cluster bootstrap CIs. Include example notes where supported
  detail fell.
- Q2/Q3, per judge and condition: span-level and draft-level precision and recall, primary and strict, on
  valid_scorable verdicts; the four-class denominator table; both sensitivity analyses; ambiguous-flag exclusion.
  J1 shaped condition C, so J1 on condition C is reported but flagged as not independent.
- Planted test and Q4 as above. Agreement: draft-level Cohen's kappa and span-level F1 on the 30, or "unavailable".
- Cost and speed: calls, fresh vs cached, retries, billed tokens, cost, wall time per note per condition.
- Figures: fig1 problem vs supported specifics per condition (paired); fig2 planted recall and false-positive rate
  per judge; fig3 Q4 recall heatmap with CIs (only if Q4 ran).
- All numbers to results/*.csv. Bootstrap resamples whole sheets, 2000 resamples, seed from config.

## Reproducibility statement
The released data (sheets, notes, judgments, labels, and the call log) reproduce every analysis number exactly with
`python -m study.analysis`. Re-running model calls may produce different outputs.

## Rules
- Never invent, edit, or fill in labels, results, or numbers. If something is missing, stop and say so.
- After pre-registration, do not change prompts, sheets, thresholds, settings, or metrics. Unavoidable changes go
  in docs/DEVIATIONS.md with date and reason.
- No real people. No secrets in git or in data/raw/. Small, readable, typed Python. Offline tests with fake clients
  for every piece of logic.
- Related work for the write-up: Panickssery, Bowman & Feng 2024, arXiv:2404.13076; Kenton et al. 2024,
  arXiv:2407.04622; Min et al. 2023, FActScore, arXiv:2305.14251; Core, arXiv:2407.03572; A Closer Look at Claim
  Decomposition, arXiv:2403.11903.
