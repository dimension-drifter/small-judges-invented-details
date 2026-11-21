"""Smoke test: one call each to W_A, J1, J2, J3, W_C with the settings in config/models.yaml."""

from __future__ import annotations

import json

from study.clients import Caller
from study.config import load_config


def main() -> None:
    caller = Caller(load_config())
    call_ids = []
    for role, key in [("writer", "W_A"), ("judge", "J1"), ("judge", "J2"), ("judge", "J3"), ("writer", "W_C")]:
        result = caller.call_model(
            role, key, [{"role": "user", "content": "Reply with the single word OK."}], json_mode=role == "judge",
            purpose=f"smoke:{key}", step="smoke",
        )
        call_ids.append(result.call_id)
    wanted = set(call_ids)
    for record in caller.log.records():
        if record["call_id"] in wanted:
            print(json.dumps(record, indent=2, ensure_ascii=False))
            raw = (caller.log.raw_dir / f"{record['call_id']}.txt").read_text(encoding="utf-8")
            print(f"raw text: {raw!r}\n")
    print(f"total spent per call log: ${caller.budget.spent_usd:.6f}")


if __name__ == "__main__":
    main()
