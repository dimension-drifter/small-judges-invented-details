# Small judges, invented details

Measuring LLM grounding oversight and its informativeness cost.

**Follow-up study:** [Missing rules, not missing judgment](https://github.com/dimension-drifter/missing-rules-not-judgment) is the second study in this line. It compares LLM judges with model-written code verifiers on simulated agent actions, first without and then with the written rules. A dated [addendum](addendum/README.md) rescoring this study's planted and instructed details by string localization is also included.

The [December 12 Claude judge follow-up](followups/claude_2026_12/README.md) reports exploratory results on the same notes and original labels. It does not replace the original analysis.

## What this is

A small study of one pattern: a model writes a short personal note from a fact sheet, then a check-and-rewrite
loop tries to remove details the sheet does not support. It compares an unchecked draft, a deterministic critic, and
the critic plus an LLM judge. It measures three LLM grounding judges against blind human span labels, on natural
notes, on notes with one planted error, and on notes where writers were told to include an invented detail. The
repository holds the code, prompts, fictional fact sheets, every model output and call record, the human labels,
and the analysis.

**See [WRITEUP.md](WRITEUP.md) for the setup, results and limits.** The study definition is
[docs/SPEC.md](docs/SPEC.md), with a readable summary in [docs/PROTOCOL.md](docs/PROTOCOL.md) (dated 2026-11-15).
Labeling rules are in [docs/LABELING_GUIDE.md](docs/LABELING_GUIDE.md), and every results file and column is
described in [results/README.md](results/README.md).

![Dumbbell chart for study 1. Problem claims caught on the writer's own notes versus planted invented details: J1 gpt-oss-20b 0 of 15 versus 26 of 26, J2 gpt-oss-120b 1 of 15 versus 24 of 27, J3 gemini-3.5-flash-lite 0 of 15 versus 25 of 27.](addendum/figures/study1_overview.png)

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

To reproduce the reported numbers, only the analysis command is needed:

```
python -m study.analysis           # results/*.csv and figures/fig1-fig3 from the released files
python -m study.extra_figures      # figures/fig4-fig6, drawn from results/*.csv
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
billed even if its response is lost, so provider-side limits are the real cap. The whole study, including sheet
generation and the pilot, was logged at $0.898.

## Data

See the [data card](data/DATA_CARD.md). All people and companies in the fact sheets are fictional.

## License

MIT; see [LICENSE](LICENSE). Copyright (c) 2026 Deepam Tater.
