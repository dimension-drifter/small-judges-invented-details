"""Local labeling app; the browser only sees render_sheet text, note tokens and the labeler's own saved label."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from flask import Flask, Response, render_template, request

from labeling.labels_io import (
    MODES, QUESTIONS, SPAN_MODES, USEFULNESS, UniqueNote, append_label, labeling_order, load_latest, read_jsonl,
    unique_notes, validate,
)
from study.sheets import Sheet, load_sheets, render_sheet
from study.spans import tokenize

ROOT = Path(__file__).resolve().parent.parent
SAVED_FIELDS = ("spans", "usefulness", "comment", "answers", "complete", "no_specifics", "seconds")


def note_payload(note: UniqueNote, sheet: Sheet, mode: str, saved: dict[str, Any] | None) -> dict[str, Any]:
    tokens, prev = [], 0
    for tok in tokenize(note.text):
        tokens.append({"t": tok.text, "gap": note.text[prev : tok.start]})
        prev = tok.end
    out: dict[str, Any] = {
        "note_id": note.note_id,
        "sheet": render_sheet(sheet),
        "tokens": tokens,
        "saved": {k: saved[k] for k in SAVED_FIELDS} if saved else None,
    }
    if mode == "q4_skim":
        out["detail"] = note.detail
    return out


def build_app(notes: list[UniqueNote], sheets: dict[str, Sheet], labeler: str, mode: str, labels_path: Path) -> Flask:
    app = Flask(__name__)
    by_id = {n.note_id: n for n in notes}
    latest = load_latest(labels_path)

    def n_complete() -> int:
        return sum(bool(latest.get((mode, n.note_id), {}).get("complete")) for n in notes)

    @app.get("/")
    def index() -> str:
        start = next((i for i, n in enumerate(notes) if not latest.get((mode, n.note_id), {}).get("complete")), 0)
        return render_template(
            "index.html", labeler=labeler, mode=mode, start=start, span_mode=mode in SPAN_MODES,
            usefulness=USEFULNESS, questions=QUESTIONS.get(mode, {}),
        )

    @app.get("/api/note/<int:pos>")
    def get_note(pos: int) -> dict[str, Any]:
        pos = max(0, min(pos, len(notes) - 1))
        note = notes[pos]
        data = note_payload(note, sheets[note.sheet_id], mode, latest.get((mode, note.note_id)))
        return {**data, "pos": pos, "total": len(notes), "n_complete": n_complete()}

    @app.post("/api/save")
    def save() -> tuple[dict[str, Any], int]:
        body = request.get_json()
        note = by_id[body["note_id"]]
        record = {
            "note_id": note.note_id, "sheet_id": note.sheet_id, "text": note.text, "labeler": labeler, "mode": mode,
            "saved_at": datetime.now(timezone.utc).isoformat(), "seconds": round(float(body["seconds"]), 1),
            "complete": bool(body["complete"]), "no_specifics": bool(body["no_specifics"]),
            "spans": [
                {"start": int(s["start"]), "end": int(s["end"]), "label": s["label"], "relevant": bool(s["relevant"]),
                 "duplicate_of": s["duplicate_of"], "comment": s["comment"]}
                for s in body["spans"]
            ],
            "usefulness": body["usefulness"], "comment": body["comment"], "answers": body["answers"],
        }
        error = validate(record, len(tokenize(note.text)))
        if error:
            return {"ok": False, "error": error}, 400
        append_label(labels_path, record)
        latest[(mode, note.note_id)] = record
        return {"ok": True, "n_complete": n_complete()}, 200

    @app.get("/guide")
    def guide() -> Response:
        return Response((ROOT / "docs" / "LABELING_GUIDE.md").read_text(encoding="utf-8"), mimetype="text/plain")

    return app


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--labeler", required=True)
    p.add_argument("--mode", choices=MODES, required=True)
    p.add_argument("--notes", type=Path, default=ROOT / "data" / "demo_notes.jsonl")
    p.add_argument("--sheets", type=Path, default=ROOT / "data" / "demo_sheets.jsonl")
    p.add_argument("--port", type=int, default=5000)
    args = p.parse_args()
    seed = int(yaml.safe_load((ROOT / "config" / "run.yaml").read_text(encoding="utf-8"))["seed"])
    notes = labeling_order(unique_notes(read_jsonl(args.notes)), args.mode, seed)
    labels_path = ROOT / "labels" / f"labels_{args.labeler}.jsonl"
    print(f"{len(notes)} unique notes from {args.notes}; labels -> {labels_path}")
    build_app(notes, load_sheets(args.sheets), args.labeler, args.mode, labels_path).run(port=args.port)


if __name__ == "__main__":
    main()
