import os
import re
import sqlite3
import sys


def _app_data_dir():
    base = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
    directory = os.path.join(base, "VoiceFlow")
    os.makedirs(directory, exist_ok=True)
    return directory


DB_PATH = os.path.join(_app_data_dir(), "voiceflow.db")


def _sqlite_query(query):
    query = re.sub(
        r"TIMESTAMPDIFF\s*\(\s*SECOND\s*,\s*([^,]+),\s*([^)]+)\)",
        lambda match:
        f"CAST((strftime('%s', {match.group(2).strip()}) - "
        f"strftime('%s', {match.group(1).strip()})) AS INTEGER)",
        query,
        flags=re.I,
    )
    query = re.sub(r"\bNOW\(\)", "CURRENT_TIMESTAMP", query, flags=re.I)
    query = re.sub(r"\bTRUE\b", "1", query, flags=re.I)
    query = re.sub(r"\bFALSE\b", "0", query, flags=re.I)
    query = re.sub(r"%s", "?", query)
    query = re.sub(r"\bINT\s+AUTO_INCREMENT\s+PRIMARY\s+KEY\b", "INTEGER PRIMARY KEY AUTOINCREMENT", query, flags=re.I)
    return query


def initialize_database():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR(50) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS call_sessions (
            session_id VARCHAR(64) PRIMARY KEY,
            user_type VARCHAR(30),
            status VARCHAR(20) DEFAULT 'active',
            department_routed VARCHAR(50),
            resolved BOOLEAN DEFAULT 0,
            start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_time TIMESTAMP,
            fallback_count INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS call_transcripts (
            transcript_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id VARCHAR(64),
            speaker VARCHAR(20),
            message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS user_feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id VARCHAR(64),
            rating INTEGER,
            comment TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS menu_options (
            menu_id INTEGER PRIMARY KEY AUTOINCREMENT,
            department VARCHAR(50),
            keywords TEXT,
            response_message TEXT,
            active BOOLEAN DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS callback_requests (
            callback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id VARCHAR(64),
            phone_number VARCHAR(30),
            status VARCHAR(20) DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    columns = {
        row[1] for row in conn.execute("PRAGMA table_info(call_sessions)").fetchall()
    }
    if "fallback_count" not in columns:
        conn.execute("ALTER TABLE call_sessions ADD COLUMN fallback_count INTEGER DEFAULT 0")
    if conn.execute("SELECT COUNT(*) FROM menu_options").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO menu_options (department, keywords, response_message, active) "
            "VALUES (?, ?, ?, 1)",
            [
                ("Human Operator", "human, operator, person, representative, agent", "Connecting you to a human operator."),
                ("Technical Support", "internet, wifi, broken, error, technical, password, login", "Connecting you to Technical Support."),
                ("Billing", "bill, billing, pay, payment, invoice, refund, balance", "Connecting you to Billing."),
                ("Appointments", "appointment, book, booking, schedule, reserve, meeting", "Connecting you to Appointments."),
                ("Account", "account, profile, membership, register, username, details", "Connecting you to Account."),
            ],
        )
    conn.commit()
    conn.close()


initialize_database()


def execute_query(query, params=None, fetch=False):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(_sqlite_query(query), params or ())

    if fetch:
        result = [dict(row) for row in cursor.fetchall()]
    else:
        conn.commit()
        result = cursor.lastrowid

    cursor.close()
    conn.close()
    return result