"""Caller-side API: the simulator talks to these endpoints."""
import secrets
import time

from flask import Blueprint, jsonify, request, session

from models import db
from services import flow

call_bp = Blueprint("call", __name__, url_prefix="/api/call")


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@call_bp.post("/start")
def start():
    data = body()
    if session.get("call_id"):
        flow.hang_up(session["call_id"])
    session["call_id"] = secrets.token_hex(12)
    lang = "ms" if data.get("language") == "ms" else "en"
    return jsonify(flow.start(session["call_id"], lang, bool(data.get("test"))))


@call_bp.post("/input")
def process():
    data, started = body(), time.perf_counter()
    key = str(data.get("key") or "")[:1]
    if key and key not in "0123456789*#":
        return jsonify(error="Unknown key"), 400
    alternatives = data.get("alternatives")
    alternatives = [str(a)[:300] for a in alternatives if str(a).strip()][:5] \
        if isinstance(alternatives, list) else []
    typed = str(data.get("text") or "").strip()[:300]
    if not (key or alternatives or typed):
        return jsonify(error="Nothing was heard"), 400
    turn = flow.handle(session.get("call_id", ""), key or None, alternatives, typed)
    if turn is None:
        return jsonify(error="No active call"), 409
    elapsed = (time.perf_counter() - started) * 1000
    db.execute("INSERT INTO response_times (ms) VALUES (?)", (elapsed,))
    turn["ms"] = round(elapsed, 1)
    return jsonify(turn)


@call_bp.post("/end")
def end():
    flow.hang_up(session.get("call_id", ""))
    return jsonify(success=True)


@call_bp.get("/poll")
def poll():
    """Lets the caller hear messages typed by a live agent."""
    call = db.get_call(session.get("call_id", ""))
    if not call:
        return jsonify(messages=[])
    try:
        after = int(request.args.get("after", 0))
    except ValueError:
        after = 0
    rows = db.query("SELECT line_id, message FROM lines WHERE session_id = ? "
                    "AND speaker = 'agent' AND line_id > ? ORDER BY line_id",
                    (call["session_id"], after))
    return jsonify(messages=rows, node=call["node"])


@call_bp.post("/feedback")
def feedback():
    data, call_id = body(), session.get("call_id")
    try:
        rating = int(data.get("rating"))
    except (TypeError, ValueError):
        rating = 0
    if not call_id or not 1 <= rating <= 5:
        return jsonify(error="Choose 1 to 5 stars after making a call"), 400
    db.execute("INSERT INTO feedback (session_id, rating, comment) VALUES (?, ?, ?) "
               "ON CONFLICT(session_id) DO UPDATE SET rating=excluded.rating, comment=excluded.comment",
               (call_id, rating, str(data.get("comment") or "").strip()[:1000]))
    return jsonify(success=True)
