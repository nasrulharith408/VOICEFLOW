"""Usability evaluation (thesis Phase 5): time, error rate and SUS."""
import json
import re

from flask import Blueprint, jsonify, request

from models import db

study_bp = Blueprint("study", __name__, url_prefix="/api/study")

SYSTEMS = ("traditional", "voiceflow")
TASKS = ("balance", "tech", "book", "account")


def _participant(data):
    code = str(data.get("participant") or "").strip().upper()
    return code if re.fullmatch(r"[A-Z0-9_-]{1,12}", code) else None


@study_bp.post("/result")
def result():
    data = request.get_json(silent=True) or {}
    participant = _participant(data)
    if not participant or data.get("system") not in SYSTEMS or data.get("task") not in TASKS:
        return jsonify(error="Invalid result"), 400
    try:
        seconds = max(0.0, min(float(data.get("seconds")), 3600.0))
        errors = max(0, min(int(data.get("errors")), 500))
    except (TypeError, ValueError):
        return jsonify(error="Invalid numbers"), 400
    db.execute("INSERT INTO study (participant, system, task, seconds, errors, completed) "
               "VALUES (?, ?, ?, ?, ?, ?)",
               (participant, data["system"], data["task"], round(seconds, 1), errors,
                int(bool(data.get("completed")))))
    return jsonify(success=True)


def sus_score(answers):
    """Standard SUS scoring: ten answers from 1 to 5 gives 0 to 100."""
    total = sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))
    return total * 2.5


@study_bp.post("/sus")
def sus():
    data = request.get_json(silent=True) or {}
    participant, answers = _participant(data), data.get("answers")
    valid = (isinstance(answers, list) and len(answers) == 10
             and all(isinstance(a, int) and 1 <= a <= 5 for a in answers))
    if not participant or data.get("system") not in SYSTEMS or not valid:
        return jsonify(error="Answer all ten questions"), 400
    score = sus_score(answers)
    db.execute("INSERT INTO sus (participant, system, answers, score) VALUES (?, ?, ?, ?) "
               "ON CONFLICT(participant, system) DO UPDATE SET answers=excluded.answers, score=excluded.score",
               (participant, data["system"], json.dumps(answers), score))
    return jsonify(success=True, score=score)
