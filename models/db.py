"""SQLite storage. No database server is needed."""
import json
import os
import secrets
import sqlite3
from contextlib import closing

from werkzeug.security import check_password_hash, generate_password_hash


def data_dir():
    base = os.getenv("VOICEFLOW_DATA") or os.path.join(
        os.getenv("LOCALAPPDATA") or os.path.expanduser("~"), "VoiceFlow")
    os.makedirs(base, exist_ok=True)
    return base


def db_path():
    return os.path.join(data_dir(), "voiceflow_v2.db")


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS calls (
    session_id TEXT PRIMARY KEY, lang TEXT, user_type TEXT DEFAULT 'citizen',
    node TEXT, status TEXT DEFAULT 'active', department TEXT,
    resolved INTEGER DEFAULT 0, fails INTEGER DEFAULT 0,
    errors INTEGER DEFAULT 0, unrecognised INTEGER DEFAULT 0,
    data TEXT DEFAULT '{}', is_test INTEGER DEFAULT 0,
    start_time TEXT DEFAULT CURRENT_TIMESTAMP, end_time TEXT);
CREATE TABLE IF NOT EXISTS lines (
    line_id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, speaker TEXT,
    message TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS records (
    record_id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, kind TEXT,
    ref TEXT, detail TEXT, status TEXT DEFAULT 'pending',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS feedback (
    session_id TEXT PRIMARY KEY, rating INTEGER, comment TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS response_times (ms REAL);
CREATE TABLE IF NOT EXISTS keywords (
    keyword_id INTEGER PRIMARY KEY AUTOINCREMENT, intent TEXT, phrase TEXT,
    UNIQUE(intent, phrase));
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS study (
    study_id INTEGER PRIMARY KEY AUTOINCREMENT, participant TEXT,
    system TEXT, task TEXT, seconds REAL, errors INTEGER, completed INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS sus (
    sus_id INTEGER PRIMARY KEY AUTOINCREMENT, participant TEXT, system TEXT,
    answers TEXT, score REAL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(participant, system));
"""


def connect():
    conn = sqlite3.connect(db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def query(sql, params=()):
    with closing(connect()) as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    with closing(connect()) as conn:
        with conn:
            cursor = conn.execute(sql, params)
        return cursor.lastrowid


def initialise():
    with closing(connect()) as conn:
        with conn:
            conn.executescript(SCHEMA)
    # Create the demo admin once. A changed password is never overwritten.
    if not query("SELECT 1 FROM users"):
        password = os.getenv("VOICEFLOW_ADMIN_PASSWORD", "admin123")
        execute("INSERT OR IGNORE INTO users (username, password_hash) VALUES (?, ?)",
                ("admin", generate_password_hash(password, method="pbkdf2:sha256")))


def secret_key():
    """A random key per installation, kept outside the source code."""
    path = os.path.join(data_dir(), "secret.key")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(secrets.token_hex(32))
    with open(path, encoding="utf-8") as handle:
        return handle.read().strip()


def check_login(username, password):
    rows = query("SELECT * FROM users WHERE username = ?", (username,))
    if rows and check_password_hash(rows[0]["password_hash"], password):
        return rows[0]
    return None


def set_password(username, password):
    execute("UPDATE users SET password_hash = ? WHERE username = ?",
            (generate_password_hash(password, method="pbkdf2:sha256"), username))


def get_wait_minutes():
    rows = query("SELECT value FROM settings WHERE name = 'wait_minutes'")
    return int(rows[0]["value"]) if rows else 4


def set_wait_minutes(minutes):
    execute("INSERT INTO settings (name, value) VALUES ('wait_minutes', ?) "
            "ON CONFLICT(name) DO UPDATE SET value = excluded.value", (str(minutes),))


def create_call(session_id, lang, is_test=False):
    execute("INSERT INTO calls (session_id, lang, node, is_test) VALUES (?, ?, 'language', ?)",
            (session_id, lang, int(is_test)))


def get_call(session_id):
    rows = query("SELECT * FROM calls WHERE session_id = ?", (session_id,))
    return rows[0] if rows else None


def save_call(state):
    execute(
        "UPDATE calls SET lang=?, user_type=?, node=?, status=?, department=?, "
        "resolved=?, fails=?, errors=?, unrecognised=?, data=?, "
        "end_time = CASE WHEN ? = 'ended' THEN COALESCE(end_time, CURRENT_TIMESTAMP) ELSE end_time END "
        "WHERE session_id=?",
        (state["lang"], state["user_type"], state["node"], state["status"],
         state["department"], state["resolved"], state["fails"], state["errors"],
         state["unrecognised"], json.dumps(state["data"]), state["node"],
         state["session_id"]))


def add_line(session_id, speaker, message):
    return execute("INSERT INTO lines (session_id, speaker, message) VALUES (?, ?, ?)",
                   (session_id, speaker, message[:1000]))


def last_line_id(session_id):
    return query("SELECT COALESCE(MAX(line_id), 0) AS n FROM lines WHERE session_id = ?",
                 (session_id,))[0]["n"]


def add_record(session_id, kind, prefix, detail):
    with closing(connect()) as conn:
        with conn:
            cursor = conn.execute(
                "INSERT INTO records (session_id, kind, detail) VALUES (?, ?, ?)",
                (session_id, kind, detail))
            ref = f"{prefix}-{1000 + cursor.lastrowid}"
            conn.execute("UPDATE records SET ref = ? WHERE record_id = ?",
                         (ref, cursor.lastrowid))
    return ref


def extra_keywords():
    result = {}
    for row in query("SELECT intent, phrase FROM keywords"):
        result.setdefault(row["intent"], []).append(row["phrase"])
    return result
