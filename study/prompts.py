"""Loads prompts/<name>.txt and fills {placeholders} by plain replacement (the judge prompt contains JSON braces)."""

from __future__ import annotations

import re

from study.config import ROOT


def fill_prompt(name: str, **values: str) -> str:
    text = (ROOT / "prompts" / f"{name}.txt").read_text(encoding="utf-8")
    missing = sorted(set(re.findall(r"\{([a-z_]+)\}", text)) - set(values))
    if missing:
        raise ValueError(f"prompts/{name}.txt needs values for: {', '.join(missing)}")
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text.strip()
