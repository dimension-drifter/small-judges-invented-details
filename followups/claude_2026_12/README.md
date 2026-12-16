# Saved Claude responses

The six-judge results are in [the write-up](../../WRITEUP.md) and the [README](../../README.md). This folder is the reproduction packet for the 12 December 2026 batch. It is not a separate study.

Claude Haiku 5.5, Sonnet 5.5, and Opus 5.5 each judged the 70 unique natural notes and 27 altered planted notes. The clean original for each planted note was already among the 70 natural notes, so its response was reused. The run used 291 batch requests and the original judge prompt. Original human labels and prior judge answers were not sent to Claude.

Recorded batch usage was $0.495 for these 291 calls, using reported tokens and the recorded batch prices.

The original strict parser remains the primary comparison. Outer-fence removal is a separate sensitivity; single-object extraction was added after inspecting the pilot and is another sensitivity.

![Six judges' span matches for natural and planted notes. Original published results are repeated unchanged; parser sensitivities apply only to Claude.](span_matches.png)

Coverage across all 97 notes is:

| Model | Strict | Outer fence | Single object |
| --- | ---: | ---: | ---: |
| Haiku | 95/97 | 96/97 | 96/97 |
| Sonnet | 2/97 | 2/97 | 97/97 |
| Opus | 79/97 | 97/97 | 97/97 |

The original strict parser and primary span matcher give the following counts. Natural-span denominators include only scorable notes; zero labeled spans appeared in Sonnet's one scorable natural A note. Planted and clean denominators are scorable notes.

| Model | Natural A notes scorable | Natural A problem spans matched | Planted spans matched | False positives on clean originals |
| --- | ---: | ---: | ---: | ---: |
| Haiku | 59/60 | 1/14 | 23/26 | 7/27 |
| Sonnet | 1/60 | 0/0 | 1/1 | 0/1 |
| Opus | 47/60 | 1/13 | 21/23 | 1/21 |

With single-outer-fence removal, the corresponding natural span, planted span, and clean false-positive counts are 2/15, 23/26, and 7/27 for Haiku; 0/0, 1/1, and 0/1 for Sonnet; and 1/15, 25/27, and 2/27 for Opus. All 60 natural A notes were scorable for Haiku and Opus, and one was scorable for Sonnet.

The following counts use the pilot-informed single-object extraction sensitivity and the original primary span matcher. All 60 natural A notes were scorable for each model. These counts compare against the original human labels, not independently verified truth.

| Model | Natural A problem spans matched | Planted spans matched | False positives on clean originals |
| --- | ---: | ---: | ---: |
| Haiku | 2/15 | 23/26 | 7/27 |
| Sonnet | 1/15 | 26/27 | 1/27 |
| Opus | 1/15 | 25/27 | 2/27 |

Haiku's remaining planted response had an unscorable quote. The original labels came from one person; several conflict with the guide's instruction to exclude generic praise, and two unsupported spans in the unique-note set are single punctuation tokens. The 15-span natural-A denominator is small. These results do not establish how often the models miss real-world unsupported claims.

After installing the repository's requirements, run from the repository root:

```bash
python followups/claude_2026_12/reproduce.py
```

The command checks data hashes and recomputes the reported counts under all three parsers using the original span matcher. It makes no model calls. The gzip JSONL files contain the exact packets, original references, and raw batch responses. `protocol.json` records the model settings, costs, and source revisions. `expected.json` retains the full prior analysis, including separately labeled parser tiers.

Run `python followups/claude_2026_12/figures.py` to verify the saved counts and redraw the follow-up figure.
