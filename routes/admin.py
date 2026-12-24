"""Administrator and human-agent side."""
import csv
import io
from functools import wraps

from flask import (Blueprint, Response, flash, jsonify, redirect,
                   render_template, request, session, url_for)

from models import db
from services import flow, nlu

admin_bp = Blueprint("admin", __name__)


def admin_only(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            if request.path.startswith("/admin/api/"):
                return jsonify(error="Please log in"), 401
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)
    return wrapper


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = db.check_login(request.form.get("username", "").strip(),
                              request.form.get("password", ""))
        if user:
            session["user"] = user["username"]
            return redirect(url_for("admin.dashboard"))
        flash("Wrong username or password")
    elif "user" in session:
        return redirect(url_for("admin.dashboard"))
    return render_template("login.html",
                           show_hint=db.check_login("admin", "admin123") is not None)


@admin_bp.get("/logout")
def logout():
    session.pop("user", None)
    return redirect("/ivr")


# ---- pages -----------------------------------------------------------------
@admin_bp.get("/admin")
@admin_bp.get("/admin/dashboard")
@admin_only
def dashboard():
    return render_template("admin/dashboard.html", tab="dashboard")


@admin_bp.get("/admin/<page>")
@admin_only
def page(page):
    if page not in ("calls", "desk", "records", "keywords", "evaluation", "settings"):
        return render_template("404.html"), 404
    return render_template(f"admin/{page}.html", tab=page,
                           wait=db.get_wait_minutes(),
                           intents=sorted(nlu.PHRASES))


# ---- data ------------------------------------------------------------------
def one(sql):
    return db.query(sql)[0]["v"] or 0


@admin_bp.get("/admin/api/stats")
@admin_only
def stats():
    real = "FROM calls WHERE is_test = 0"
    total = one(f"SELECT COUNT(*) v {real}")
    resolved = one(f"SELECT COUNT(*) v {real} AND resolved = 1")
    return jsonify(
        total=total, resolved=resolved,
        resolution_rate=round(100 * resolved / total, 1) if total else 0,
        transfers=one(f"SELECT COUNT(*) v {real} AND department = 'Human Agent'"),
        unrecognised=one(f"SELECT SUM(unrecognised) v {real}"),
        callbacks=one("SELECT COUNT(*) v FROM records WHERE kind = 'callback'"),
        rating=round(one("SELECT AVG(rating) v FROM feedback"), 2),
        avg_seconds=round(one("SELECT AVG(strftime('%s', end_time) - strftime('%s', start_time)) v "
                              f"{real} AND end_time IS NOT NULL")),
        response_ms=round(one("SELECT AVG(ms) v FROM response_times"), 1),
        departments=db.query(f"SELECT COALESCE(department, 'No department') name, COUNT(*) count {real} "
                             "GROUP BY 1 ORDER BY count DESC"),
        languages=db.query(f"SELECT CASE lang WHEN 'ms' THEN 'Bahasa Melayu' ELSE 'English' END name, "
                           f"COUNT(*) count {real} GROUP BY 1"),
        types=db.query(f"SELECT user_type name, COUNT(*) count {real} GROUP BY 1"))


CALLS_SQL = ("SELECT c.session_id, datetime(c.start_time, 'localtime') start_time, c.lang, "
             "c.user_type, c.department, c.status, c.resolved, c.unrecognised, f.rating, f.comment "
             "FROM calls c LEFT JOIN feedback f USING (session_id) "
             "ORDER BY c.start_time DESC, c.rowid DESC ")


@admin_bp.get("/admin/api/calls")
@admin_only
def calls():
    return jsonify(db.query(CALLS_SQL + "LIMIT 200"))


@admin_bp.get("/admin/api/transcript/<session_id>")
@admin_only
def transcript(session_id):
    return jsonify(db.query(
        "SELECT line_id, speaker, message, time(created_at, 'localtime') time FROM lines "
        "WHERE session_id = ? ORDER BY line_id", (session_id,)))


@admin_bp.post("/admin/api/calls/<session_id>/delete")
@admin_only
def delete_call(session_id):
    for table in ("lines", "records", "feedback", "calls"):
        db.execute(f"DELETE FROM {table} WHERE session_id = ?", (session_id,))
    return jsonify(success=True)


@admin_bp.get("/admin/api/desk")
@admin_only
def desk():
    return jsonify(db.query(
        "SELECT session_id, status, user_type, lang, time(start_time, 'localtime') time "
        "FROM calls WHERE status IN ('waiting', 'connected') AND node != 'ended' "
        "AND start_time > datetime('now', '-2 hours') ORDER BY start_time"))


@admin_bp.post("/admin/api/desk/<session_id>")
@admin_only
def desk_action(session_id):
    data = request.get_json(silent=True) or {}
    row = db.get_call(session_id)
    if not row or row["node"] == "ended" or row["status"] not in ("waiting", "connected"):
        return jsonify(error="This caller is no longer waiting"), 409
    call = flow.Call(row)
    state, action = call.state, data.get("action")
    lang = state["lang"]
    if action == "accept":
        state.update(node="connected", status="connected")
        db.add_line(session_id, "agent", flow.pick(
            lang, "Hello, this is a VoiceFlow agent. How can I help you?",
            "Helo, saya petugas VoiceFlow. Boleh saya bantu?"))
    elif action == "message" and str(data.get("text") or "").strip():
        if state["status"] != "connected":
            return jsonify(error="Accept the call first"), 409
        db.add_line(session_id, "agent", str(data["text"]).strip()[:500])
    elif action == "resolve":
        db.add_line(session_id, "agent", flow.pick(
            lang, "Your request is resolved. Thank you for calling.",
            "Permintaan anda telah diselesaikan. Terima kasih."))
        state.update(node="ended", status="completed", resolved=1)
    else:
        return jsonify(error="Unknown action"), 400
    db.save_call(state)
    return jsonify(success=True)


@admin_bp.get("/admin/api/records")
@admin_only
def records():
    return jsonify(db.query(
        "SELECT record_id, datetime(created_at, 'localtime') time, kind, ref, detail, status "
        "FROM records ORDER BY record_id DESC LIMIT 200"))


@admin_bp.post("/admin/api/records/<int:record_id>/done")
@admin_only
def record_done(record_id):
    db.execute("UPDATE records SET status = 'done' WHERE record_id = ?", (record_id,))
    return jsonify(success=True)


@admin_bp.get("/admin/api/keywords")
@admin_only
def keywords():
    return jsonify(db.query("SELECT * FROM keywords ORDER BY intent, phrase"))


@admin_bp.post("/admin/api/keywords")
@admin_only
def add_keyword():
    data = request.get_json(silent=True) or {}
    intent, phrase = data.get("intent"), nlu.normalize(str(data.get("phrase") or ""))[:60]
    if intent not in nlu.PHRASES or not phrase:
        return jsonify(error="Choose an intent and type a phrase"), 400
    db.execute("INSERT OR IGNORE INTO keywords (intent, phrase) VALUES (?, ?)", (intent, phrase))
    return jsonify(success=True)


@admin_bp.post("/admin/api/keywords/<int:keyword_id>/delete")
@admin_only
def delete_keyword(keyword_id):
    db.execute("DELETE FROM keywords WHERE keyword_id = ?", (keyword_id,))
    return jsonify(success=True)


@admin_bp.post("/admin/api/test_phrase")
@admin_only
def test_phrase():
    text = str((request.get_json(silent=True) or {}).get("text") or "")[:300]
    scores = nlu.score_intents(text, db.extra_keywords())
    destination, tied = nlu.choose_destination(scores)
    return jsonify(destination=destination, tied=tied, scores=scores,
                   language=nlu.detect_language(text))


@admin_bp.get("/admin/api/evaluation")
@admin_only
def evaluation():
    return jsonify(
        summary=db.query(
            "SELECT system, COUNT(*) attempts, COUNT(DISTINCT participant) participants, "
            "ROUND(AVG(CASE WHEN completed THEN seconds END), 1) seconds, "
            "ROUND(AVG(errors), 2) errors, ROUND(100.0 * AVG(completed), 1) success "
            "FROM study GROUP BY system"),
        sus=db.query("SELECT system, ROUND(AVG(score), 1) score, COUNT(*) n FROM sus GROUP BY system"),
        rows=db.query("SELECT participant, system, task, seconds, errors, completed "
                      "FROM study ORDER BY study_id DESC LIMIT 300"))


@admin_bp.post("/admin/api/evaluation/clear")
@admin_only
def clear_evaluation():
    db.execute("DELETE FROM study")
    db.execute("DELETE FROM sus")
    return jsonify(success=True)


@admin_bp.post("/admin/api/settings")
@admin_only
def settings():
    data = request.get_json(silent=True) or {}
    if "wait_minutes" in data:
        try:
            minutes = int(data["wait_minutes"])
        except (TypeError, ValueError):
            minutes = -1
        if not 0 <= minutes <= 60:
            return jsonify(error="Wait time must be 0 to 60 minutes"), 400
        db.set_wait_minutes(minutes)
    if "new_password" in data:
        if not db.check_login(session["user"], str(data.get("old_password") or "")):
            return jsonify(error="Current password is wrong"), 400
        if len(str(data["new_password"])) < 8:
            return jsonify(error="Use at least 8 characters"), 400
        db.set_password(session["user"], str(data["new_password"]))
    return jsonify(success=True)


@admin_bp.get("/admin/export/<name>.csv")
@admin_only
def export(name):
    queries = {
        "calls": CALLS_SQL,
        "study": "SELECT * FROM study ORDER BY study_id",
        "sus": "SELECT participant, system, answers, score, created_at FROM sus ORDER BY sus_id",
        "records": "SELECT * FROM records ORDER BY record_id",
    }
    if name not in queries:
        return render_template("404.html"), 404
    rows = db.query(queries[name])
    buffer = io.StringIO()
    if rows:
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            # stop spreadsheet programs from running caller text as a formula
            writer.writerow({k: f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v
                             for k, v in row.items()})
    return Response("\ufeff" + buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={name}.csv"})
