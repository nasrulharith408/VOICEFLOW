from flask import Blueprint, render_template, jsonify, session, redirect
from models.db import execute_query

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def _logged_in():
    return 'user_id' in session


@admin_bp.route('/dashboard')
def dashboard_page():
    if not _logged_in():
        return redirect('/login')
    return render_template('dashboard.html', username=session['username'])


@admin_bp.route('/api/stats')
def stats():
    if not _logged_in():
        return jsonify({'error': 'Not logged in'}), 401
    try:
        total = execute_query(
            "SELECT COUNT(*) AS c FROM call_sessions", fetch=True)[0]['c']
        resolved = execute_query(
            "SELECT COUNT(*) AS c FROM call_sessions WHERE resolved = TRUE",
            fetch=True)[0]['c']
        avg = execute_query(
            "SELECT AVG(rating) AS a FROM user_feedback", fetch=True)[0]['a']
        by_dept = execute_query(
            "SELECT department_routed AS dept, COUNT(*) AS count "
            "FROM call_sessions WHERE department_routed IS NOT NULL "
            "GROUP BY department_routed ORDER BY count DESC", fetch=True)

        avg_time = execute_query(
            "SELECT AVG(TIMESTAMPDIFF(SECOND, start_time, end_time)) AS s "
            "FROM call_sessions WHERE end_time IS NOT NULL", fetch=True)[0]['s']

        fallback_count = execute_query(
            "SELECT COUNT(*) AS c FROM call_transcripts WHERE speaker='system' "
            "AND (message LIKE '%didn''t%' OR message LIKE '%tidak dapat%' OR message LIKE '%tidak faham%')",
            fetch=True)[0]['c']
        callback_count = execute_query(
            "SELECT COUNT(*) AS c FROM callback_requests", fetch=True)[0]['c']

        return jsonify({
            'total_calls': total,
            'resolved_calls': resolved,
            'resolution_rate': round((resolved / total) * 100, 1) if total else 0,
            'avg_rating': round(float(avg), 2) if avg else 0,
            'avg_time_sec': round(float(avg_time), 1) if avg_time else 0,
            'fallback_count': fallback_count,
            'callback_count': callback_count,
            'by_department': by_dept
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/api/recent_calls')
def recent_calls():
    if not _logged_in():
        return jsonify({'error': 'Not logged in'}), 401
    try:
        calls = execute_query(
            """SELECT s.session_id, s.start_time, s.status,
                      s.department_routed, s.resolved, f.rating
               FROM call_sessions s
               LEFT JOIN user_feedback f ON s.session_id = f.session_id
               ORDER BY s.start_time DESC LIMIT 50""", fetch=True)
        for c in calls:
            if c['start_time']:
                c['start_time'] = c['start_time'].strftime('%Y-%m-%d %H:%M')
        return jsonify(calls)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/transcript/<session_id>')
def transcript_page(session_id):
    if not _logged_in():
        return redirect('/login')
    return render_template('transcript.html', session_id=session_id)


@admin_bp.route('/api/transcript/<session_id>')
def transcript_api(session_id):
    if not _logged_in():
        return jsonify({'error': 'Not logged in'}), 401
    try:
        rows = execute_query(
            "SELECT speaker, message, created_at FROM call_transcripts "
            "WHERE session_id=%s ORDER BY transcript_id ASC",
            (session_id,), fetch=True)
        for r in rows:
            if r['created_at']:
                r['created_at'] = r['created_at'].strftime('%H:%M:%S')
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500