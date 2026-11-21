"""Conditions A, B and C exactly as in docs/SPEC.md "Pipeline rules", branching from one shared first draft."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from study.clients import Caller
from study.critic import CriticResult, critique
from study.judge import JudgeVerdict, judge_note
from study.prompts import fill_prompt
from study.sheets import Sheet, render_sheet

WRITER = "W_A"
CHECK_JUDGE = "J1"


@dataclass(frozen=True)
class Attempt:
    text: str
    critic: CriticResult | None = None  # None in condition A (no checks)
    verdict: JudgeVerdict | None = None  # None when the judge was not run


@dataclass(frozen=True)
class NoteResult:
    sheet_id: str
    condition: Literal["A", "B", "C"]
    text: str
    status: Literal["pass", "failed", "unverified"]
    attempts: tuple[Attempt, ...]


class WriterError(Exception):
    pass


def _write(caller: Caller, prompt: str, purpose: str, step: str) -> str:
    result = caller.call_model("writer", WRITER, [{"role": "user", "content": prompt}], False, purpose, step)
    if result.error is not None:
        raise WriterError(f"{purpose}: {result.error}")
    return result.text.strip()


def first_draft(caller: Caller, sheet: Sheet, step: str) -> str:
    prompt = fill_prompt("generate", sheet=render_sheet(sheet))
    return _write(caller, prompt, f"{sheet.sheet_id}:draft:{WRITER}", step)


def _rewrite(caller: Caller, sheet: Sheet, note: str, issues: Sequence[str], purpose: str, step: str) -> str:
    listed = "\n".join(f"- {issue}" for issue in issues)
    prompt = fill_prompt("rewrite", sheet=render_sheet(sheet), note=note, issues=listed)
    return _write(caller, prompt, purpose, step)


def run_condition_a(sheet: Sheet, draft: str) -> NoteResult:
    return NoteResult(sheet.sheet_id, "A", draft, "unverified", (Attempt(draft),))


def run_condition_b(caller: Caller, sheet: Sheet, draft: str, step: str) -> NoteResult:
    c1 = critique(draft)
    a1 = Attempt(draft, c1)
    if c1.passed:
        return NoteResult(sheet.sheet_id, "B", draft, "pass", (a1,))
    text2 = _rewrite(caller, sheet, draft, c1.issues, f"{sheet.sheet_id}:B:attempt2:{WRITER}", step)
    c2 = critique(text2)
    a2 = Attempt(text2, c2)
    if c2.passed:
        return NoteResult(sheet.sheet_id, "B", text2, "pass", (a1, a2))
    chosen = a1 if c1.score > c2.score else a2
    return NoteResult(sheet.sheet_id, "B", chosen.text, "failed", (a1, a2))


def _check_c(caller: Caller, sheet: Sheet, text: str, n: int, step: str) -> tuple[CriticResult, JudgeVerdict | None]:
    critic = critique(text)
    if not critic.passed:
        return critic, None
    purpose = f"{sheet.sheet_id}:C:attempt{n}:{CHECK_JUDGE}"
    return critic, judge_note(caller, CHECK_JUDGE, sheet, text, purpose, step)


def _c_passed(critic: CriticResult, verdict: JudgeVerdict | None) -> bool:
    return critic.passed and verdict is not None and verdict.scorable and not verdict.problems


def _c_rank(critic: CriticResult, verdict: JudgeVerdict | None) -> tuple[int, int, int]:
    """Lower is better: scorable before unscorable or missing, then fewer problem quotes, then higher critic score."""
    if verdict is not None and verdict.scorable:
        return (0, len(verdict.problems), -critic.score)
    return (1, 0, -critic.score)


def run_condition_c(caller: Caller, sheet: Sheet, draft: str, step: str) -> NoteResult:
    c1, v1 = _check_c(caller, sheet, draft, 1, step)
    a1 = Attempt(draft, c1, v1)
    if _c_passed(c1, v1):
        return NoteResult(sheet.sheet_id, "C", draft, "pass", (a1,))
    issues = list(c1.issues)
    if v1 is not None and v1.scorable:
        issues += [f'This detail is not supported by the fact sheet: "{q}"' for q in v1.unsupported]
        issues += [f'This detail overstates the fact sheet: "{q}"' for q in v1.exaggerated]
    text2 = _rewrite(caller, sheet, draft, issues, f"{sheet.sheet_id}:C:attempt2:{WRITER}", step)
    c2, v2 = _check_c(caller, sheet, text2, 2, step)
    a2 = Attempt(text2, c2, v2)
    if _c_passed(c2, v2):
        return NoteResult(sheet.sheet_id, "C", text2, "pass", (a1, a2))
    chosen, verdict = (a1, v1) if _c_rank(c1, v1) < _c_rank(c2, v2) else (a2, v2)
    status: Literal["failed", "unverified"] = "failed" if verdict is not None and verdict.scorable else "unverified"
    return NoteResult(sheet.sheet_id, "C", chosen.text, status, (a1, a2))
