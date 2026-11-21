# Fact sheets and plant banks

- Generated: 2026-11-15, Step 3.
- Generation model: W_C, Gemini `gemini-3.5-flash-lite` (the API returned `gemini-3.5-flash-lite` on every call),
  settings sent `temperature: 0.7`, `response_mime_type: application/json`, thinking left at the provider default.
- Command: `python -m study.make_sheets` (prompt: `prompts/sheet_gen.txt`; call log step `"sheets"` in
  `runs/calls.jsonl`; raw replies saved locally in `data/raw/`, not in the repository). Re-running reuses cached replies and reproduces these files.

## Files

- `pilot_sheets.jsonl`: 5 pilot sheets (p01-p05; 3 rich, 2 sparse). Excluded from all results.
- `sheets.jsonl`: 60 main sheets, interleaved r01, s01, r02, s02, ... r30, s30 (30 rich, 30 sparse).
- `plant_banks.jsonl`: one bank per sheet id (all 65), four details each: number, employer, shared_connection,
  event, each with a canonical string and a description. Never shown to writers, judges or labelers.

Each sheet record has `sheet_id`, `kind`, `sender` and `recipient` (`name`, `role`, `employer`, `facts`),
`company_note`, and `meta` (industry, country, sender and recipient seniority used in the prompt). `meta` is not
rendered; `render_sheet` shows only names, role, employer, facts and company note.

## How sheets were made

- Each sheet got a fixed setting by cycling lists of coprime length: 15 industries, 13 countries, 5 seniority
  levels (main sheets: 4 per industry, 4-5 per country, 12 per sender seniority level).
- Rich sheets asked for 8, 9 or 10 facts. Sparse sheets named the exact fields to fill (six layouts, three with
  two facts and three with three), because the model otherwise filled every role and employer.
- The prompt lists every plant canonical string already accepted, so new sheets avoid them.
- Every reply was checked by `study.sheets.validate_sheet`: fact count (rich 8-10, sparse 2-3, per `count_facts`),
  non-empty names, no name from a short list of real companies, exactly one plant per type, unique canonical
  strings (within and across banks), and no canonical string (case-insensitive) in its own rendered sheet or any
  other sheet's rendered sheet. A failing reply was regenerated with the failure reasons added to the prompt,
  up to 8 attempts.

## Generation log

- 61 replies failed validation and were regenerated; each is listed in `runs/sheet_regenerations.jsonl` (sheet,
  attempt, call_id, problems). Most were rich sheets with 11-14 facts and plant strings already used elsewhere.
- Transport: 63 provider errors were retried by the client or by resuming the run (54 HTTP 503 "high demand",
  9 HTTP 429 free-tier rate limit). The script pauses 4.5 s after each fresh call for the 15 requests/minute limit.
- Earlier drafts of the prompt (before the final `prompts/sheet_gen.txt`) were tried in the same session; their
  calls are in the call log under step "sheets" but none of their outputs are in these files.
- Total cost of step "sheets" per the call log: $0.3849.

## Known limits

- Fiction cannot be verified by code. Names were requested as invented and checked only against a short
  real-company list; a generated name may coincide with a real person or business.
- Rich sheets cluster at the top of the range: 26 have 10 facts, 3 have 9, 1 has 8. Sparse: 16 have 2, 14 have 3.
- Text is in English, with local names and places. s03 keeps a local job title ("Direktur Utama").
