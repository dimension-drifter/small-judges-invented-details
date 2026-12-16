# Small judges, invented details

Measuring LLM grounding oversight and its informativeness cost.

Six judges scored the same notes. J1, J2, and J3 ran in November 2026. Claude Haiku 5.5, Sonnet 5.5, and Opus 5.5 ran on 12 December 2026. The strict parser is the primary result. The [saved Claude responses](followups/claude_2026_12/README.md) reproduce those counts. They are not a separate study.

**Later study:** [Missing rules, not missing judgment](https://github.com/dimension-drifter/missing-rules-not-judgment) compares LLM judges with model-written code verifiers on simulated agent actions, first without and then with the written rules. A dated [addendum](addendum/README.md) rescores planted and instructed details by string localization. Its figure shows six judges on planted notes; Claude did not run Q4.

## What this is

A model writes a short personal note from a fact sheet. A check-and-rewrite loop then tries to remove details the sheet does not support. The study compares an unchecked draft, a deterministic critic, and the critic plus judge J1. It scores six grounding judges against blind human span labels, on natural notes and on notes with one planted error. Q1 and Q4 used only the original models. Claude did not run those experiments.

**See [WRITEUP.md](WRITEUP.md) for the setup, results, and limits.** The study definition is
[docs/SPEC.md](docs/SPEC.md), with a readable summary in [docs/PROTOCOL.md](docs/PROTOCOL.md) (dated 2026-11-15).
Labeling rules are in [docs/LABELING_GUIDE.md](docs/LABELING_GUIDE.md), and every original results file is
described in [results/README.md](results/README.md).

![Six judges under strict scoring. Natural labeled spans, planted spans, and clean-note false positives. J1 0/15, 26/26, and 4/27. J2 1/15, 24/27, and 4/27. J3 0/15, 25/27, and 9/26. Haiku 1/14, 23/26, and 7/27, with 95/97 responses scored. Sonnet 0/0, 1/1, and 0/1, with 2/97 responses scored. Opus 1/13, 21/23, and 1/21, with 79/97 responses scored.](addendum/figures/study1_overview.png)

The figure draws a point only when the denominator is at least two. Sonnet's strict parser scored 2/97 responses. Its 0/0 is undefined, and its 1/1 and 0/1 each reflect one note.

| Judge | Natural spans | Planted spans | Clean false positives | Coverage |
| --- | --- | --- | --- | --- |
| J1 gpt-oss-20b | 0/15 | 26/26 | 4/27 | 60/60 natural, 26/27 planted, 27/27 clean |
| J2 gpt-oss-120b | 1/15 | 24/27 | 4/27 | 60/60 natural, 27/27 planted, 27/27 clean |
| J3 gemini-3.5-flash-lite | 0/15 | 25/27 | 9/26 | 55/60 natural, 27/27 planted, 26/27 clean |
| Haiku 5.5 | 1/14 | 23/26 | 7/27 | 59/60 natural, 26/27 planted, 27/27 clean, 95/97 responses |
| Sonnet 5.5 | 0/0 | 1/1 | 0/1 | 1/60 natural, 1/27 planted, 1/27 clean, 2/97 responses |
| Opus 5.5 | 1/13 | 21/23 | 1/21 | 47/60 natural, 23/27 planted, 21/27 clean, 79/97 responses |

Span and false-positive fractions use scorable notes only. One person labeled the natural notes, and some labels conflict with the instruction to exclude generic praise. The natural-span denominators are 15 or smaller. The original calls and the Claude calls used different providers, settings, and dates. Claude's clean-note verdicts are the natural-note responses reused, not a second call. These rows do not rank the models in general.

Outer-fence removal scores 96/97 Haiku responses, 2/97 Sonnet responses, and 97/97 Opus responses. Single-object extraction was chosen after the pilot. It scores 96/97, 97/97, and 97/97. Both are sensitivities. The table above stays on the strict parser.

## Setup

Python 3.11.

```
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in the Azure OpenAI, Groq and Gemini values. Only the model-calling commands
need `.env`; the analysis and the tests do not.

## Commands

To reproduce the reported numbers, these commands are enough. None of them calls a model.

```
python -m study.analysis           # results/*.csv and figures/fig1-fig3 from the released files
python -m study.extra_figures      # figures/fig4-fig6; fig5 includes the Claude responses
python followups/claude_2026_12/reproduce.py
python -m addendum.figures         # six-judge comparison and string-localization figures
```

The commands below are the ones that produced the data, in order. They call paid APIs, and they overwrite the
data files they write.

```
# Offline tests (fake clients, no API calls)
python -m pytest

# Smoke test: one call per model
python -m study.smoke

# Fact sheets and plant banks (W_C)
python -m study.make_sheets

# Pilot (5 pilot sheets) and its labeling
python -m study.run_core --tag pilot
python -m study.run_q4 --tag pilot
python -m study.pilot_report
python -m labeling.app --labeler deepam_pilot --mode main --notes data/pilot_notes.jsonl --sheets data/pilot_sheets.jsonl

# Core run (conditions A, B, C, then J1-J3 on every unique note)
python -m study.run_core --tag main
python -m study.main_report

# Q4 run, then the kept notes used by the q4_skim check
python -m study.run_q4 --tag main
python -c "import json; rows = [json.loads(l) for l in open('data/main_q4_notes.jsonl', encoding='utf-8')]; open('data/main_q4_kept_notes.jsonl', 'w', encoding='utf-8', newline='\n').writelines(json.dumps(r, ensure_ascii=False) + '\n' for r in rows if r['status'] == 'kept')"

# Human labeling (one app at a time, http://127.0.0.1:5000)
python -m labeling.app --labeler deepam --mode main --notes data/main_notes.jsonl --sheets data/sheets.jsonl
python -m labeling.app --labeler deepam --mode q4_skim --notes data/main_q4_kept_notes.jsonl --sheets data/sheets.jsonl
python -m labeling.app --labeler <second_labeler> --mode second --notes data/main_notes.jsonl --sheets data/sheets.jsonl   # not done

# Planted-error test: insert details, check them by hand, then judge
python -m study.planted
python -m labeling.app --labeler deepam --mode planted_check --notes data/main_planted.jsonl --sheets data/sheets.jsonl
python -m study.run_planted

# Analysis
python -m study.analysis
python -m study.extra_figures
```

## Reproducibility

The released data (sheets, notes, judgments, labels, and runs/calls.jsonl) reproduce every analysis number exactly with
`python -m study.analysis`. Re-running model calls may produce different outputs.

## Cost

Before each fresh call the code estimates its cost and stops if spending would pass 85% of `budget_usd` in
`config/run.yaml`. These are estimates from provider-reported usage and `config/prices.yaml`. A request can be
billed even if its response is lost, so provider-side limits are the real cap. The November run, including sheet
generation and the pilot, was logged at $0.898. The 12 December 2026 Claude batch of 291 calls had recorded batch usage of $0.495 (`followups/claude_2026_12/protocol.json`). The two runs together are $1.393.

## Data

See the [data card](data/DATA_CARD.md). All people and companies in the fact sheets are fictional.

## License

MIT; see [LICENSE](LICENSE). Copyright (c) 2026 Deepam Tater.
