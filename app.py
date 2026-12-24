"""VoiceFlow web application."""
from flask import Flask, jsonify, redirect, render_template, request

from models import db
from routes.admin import admin_bp
from routes.call import call_bp
from routes.study import study_bp


def create_app():
    db.initialise()
    app = Flask(__name__)
    app.secret_key = db.secret_key()
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      MAX_CONTENT_LENGTH=64 * 1024)
    for blueprint in (call_bp, study_bp, admin_bp):
        app.register_blueprint(blueprint)

    @app.before_request
    def block_cross_site_posts():
        # Other websites cannot send this header, so they cannot forge requests.
        if request.method == "POST" and "/api/" in request.path \
                and request.headers.get("X-VoiceFlow") != "1":
            return jsonify(error="Request refused"), 403
        return None

    @app.get("/")
    def home():
        return redirect("/ivr")

    @app.get("/ivr")
    def ivr():
        return render_template("ivr.html")

    @app.get("/traditional")
    def traditional():
        return render_template("traditional.html")

    @app.get("/evaluate")
    def evaluate():
        return render_template("evaluate.html")

    @app.get("/why-voiceflow")
    def why():
        return render_template("why.html")

    @app.get("/feedback")
    def feedback():
        return render_template("feedback.html")

    @app.errorhandler(404)
    def missing(_error):
        return render_template("404.html"), 404

    return app


app = create_app()
