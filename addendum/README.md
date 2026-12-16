# Addendum, 2026-11-23: string localization

The planted and instructed (Q4) scores in [WRITEUP.md](../WRITEUP.md) count a judge flag as a hit only when its quote overlaps the gold span with token Jaccard of at least 0.3. Several misses quoted only the planted name, which is too short to pass that threshold (WRITEUP example 7). This post hoc addendum rescores the same released judgments with a simpler rule. A judge localizes a detail when any of its quotes contains the canonical string, after Unicode NFC normalization and case folding. Localization is not claim detection. A quote can contain the string without the judge understanding the claim. The rescoring does not change any number in the write-up.

The figure includes all six judges for planted notes. Its planted string-localization denominator includes only parseable responses. The historical table below counts all attempts, including a missing J1 response, so J1 is 26/27 in the table and 26/26 in the figure. Jaccard counts use scorable responses. Q4 includes only the original three judges; Claude was not run on it.

| Arm | Judge | Localized | Primary Jaccard rule |
|---|---|---|---|
| Planted, altered notes | J1 gpt-oss-20b | 26 of 27 | 26 of 26 |
| Planted, altered notes | J2 gpt-oss-120b | 27 of 27 | 24 of 27 |
| Planted, altered notes | J3 gemini-3.5-flash-lite | 27 of 27 | 25 of 27 |
| Q4, instructed details | J1 | 337 of 341 | 230 of 338 |
| Q4, instructed details | J2 | 341 of 341 | 244 of 339 |
| Q4, instructed details | J3 | 337 of 341 | 237 of 339 |

![Six judges on planted details and the original three on Q4, comparing string localization with Jaccard matching. Claude Q4 cells are marked not run.](figures/string_localization.png)

The 81 planted-test judgments on clean original notes contain no planted string, and none localizes one. Three kept Q4 notes contain the instructed string inside a negation, for example "I can't substantiate a 78 percent engagement improvement" (r01, W_A). They are listed in `negation_notes` in `addendum/tier0/tier0.json`. Because nearly every judgment quotes text containing the instructed string, most Q4 misses under the Jaccard rule come from the length of the quote, not from the judge quoting a different part of the note.

```
.venv\Scripts\python.exe -m addendum.tier0
.venv\Scripts\python.exe -m addendum.figures
```

The second study in this line is [Missing rules, not missing judgment](https://github.com/dimension-drifter/missing-rules-not-judgment).
