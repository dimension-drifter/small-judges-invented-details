# Changes recorded after the protocol text was dated, with date and reason

- 2026-11-20: 14 Q4 calls and 1 planted call to J1 failed with Groq HTTP 400 `json_validate_failed` and were stored
  as `no_verdict` with no invalid-JSON retry. 11 of the Q4 calls succeeded on a later resume; 4 remain `no_verdict`
  (3 Q4, 1 planted).
- 2026-11-21: `data/raw/` is kept on the machine that ran the study and is not in the repository. The analysis
  reads judgments, notes, labels, and `runs/calls.jsonl`. It does not read `data/raw/`.
