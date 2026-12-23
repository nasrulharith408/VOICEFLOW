from flask import Flask, render_template, session, redirect
from config import Config
from routes.auth_routes import auth_bp
from routes.ivr_routes import ivr_bp
from routes.admin_routes import admin_bp
import secrets

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

app.register_blueprint(auth_bp)
app.register_blueprint(ivr_bp)
app.register_blueprint(admin_bp)

@app.route('/')
def home():
    return redirect('/ivr')

@app.route('/ivr')
def ivr_page():
    if 'call_session_id' not in session:
        session['call_session_id'] = secrets.token_hex(16)
    return render_template('ivr.html')

@app.route('/feedback')
def feedback_page():
    return render_template('feedback.html')
@app.route('/department/<dept_name>')
def department_page(dept_name):
    return render_template('department.html', dept=dept_name)

@app.route('/why-voiceflow')
def why_voiceflow():
    return render_template('why_voiceflow.html')


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)
