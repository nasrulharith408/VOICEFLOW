from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import bcrypt
from models.db import execute_query

auth_bp = Blueprint('auth', __name__)


def ensure_admin_user():
    """Automatically creates or fixes the default admin/admin123 account on startup."""
    try:
        # Create users table if it doesn't exist
        execute_query("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Hash admin123 properly using bcrypt
        hashed = bcrypt.hashpw(b"admin123", bcrypt.gensalt()).decode('utf-8')

        existing = execute_query(
            "SELECT * FROM users WHERE username = %s", ("admin",), fetch=True
        )
        if not existing:
            execute_query(
                "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
                ("admin", hashed)
            )
        else:
            # Ensure existing admin password works with bcrypt
            try:
                stored = existing[0]['password_hash'] or ''
                if not bcrypt.checkpw(b"admin123", stored.encode('utf-8')):
                    execute_query(
                        "UPDATE users SET password_hash = %s WHERE username = %s",
                        (hashed, "admin")
                    )
            except Exception:
                execute_query(
                    "UPDATE users SET password_hash = %s WHERE username = %s",
                    (hashed, "admin")
                )
    except Exception as e:
        print("Admin setup warning:", e)


# Run automatically when Flask loads this file
ensure_admin_user()


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('user_id'):
        return redirect(url_for('admin.dashboard_page'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        try:
            users = execute_query(
                "SELECT * FROM users WHERE username = %s", (username,), fetch=True
            )
        except Exception as e:
            flash(f'Database error: {e}')
            return render_template('login.html')

        if users:
            stored_hash = (users[0].get('password_hash') or '').strip()
            try:
                valid = bcrypt.checkpw(password.encode('utf-8'), stored_hash.encode('utf-8'))
            except Exception:
                valid = False

            if valid:
                session['user_id'] = users[0]['user_id']
                session['username'] = users[0]['username']
                return redirect(url_for('admin.dashboard_page'))

        flash('Wrong username or password')

    return render_template('login.html')


@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect('/')