import runpy
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FOLLOWUP = ROOT / "followups" / "claude_2026_12"


def test_saved_followup_reproduces_offline() -> None:
    result = subprocess.run([sys.executable, "-B", str(FOLLOWUP / "reproduce.py")], cwd=ROOT,
                            capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stderr
    assert "291 saved responses" in result.stdout
    assert "strict" in result.stdout
    assert "single-object" in result.stdout


def test_parser_rejects_ambiguous_json_without_changing_strict_input() -> None:
    functions = runpy.run_path(str(FOLLOWUP / "parsing.py"))
    extract = functions["single_json_object"]
    assert extract('before {"unsupported":[],"exaggerated":[]} after')[1] == "single_object"
    assert extract('nothing here')[1] == "zero_objects"
    assert extract('{"a":1} {"b":2}')[1] == "multiple_objects"
    fenced = '```json\n{"a":1}\n```'
    assert functions["strip_fence"](fenced) == '{"a":1}'
