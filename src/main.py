from __future__ import annotations

from pathlib import Path

from flask import Flask, g, jsonify, make_response, redirect, request
from werkzeug.exceptions import HTTPException

from api import api_bp
from .database import init_db
from .deps import initials, render_page
from .routers import admin, auth, cabinet, catalog
from .security import add_flash, get_session_data, set_session_cookie

BASE_SRC_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_SRC_DIR / "static"
TEMPLATES_DIR = BASE_SRC_DIR / "templates"

def create_app() -> Flask:
    init_db()

    app = Flask(
        __name__,
        static_folder=str(STATIC_DIR),
        static_url_path="/static",
        template_folder=str(TEMPLATES_DIR),
    )
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.jinja_env.filters["initials"] = initials

    @app.before_request
    def _load_session():
        get_session_data()

    @app.after_request
    def _finalize_response(response):
        if getattr(g, "session_dirty", False) and not getattr(g, "session_override", False):
            set_session_cookie(response, g.session_data)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(HTTPException)
    def _handle_http_error(exc: HTTPException):
        code = exc.code or 500
        detail = exc.description or exc.name
        if request.path.startswith("/api/"):
            return make_response(jsonify({"ok": False, "detail": detail}), code)
        if code == 401:
            add_flash("Пожалуйста, войдите в аккаунт для доступа к разделу.", "info")
            resp = redirect(f"/login?next={request.path}", code=303)
            set_session_cookie(resp, g.session_data)
            g.session_override = True
            return resp
        return render_page("error.html", code, status_code=code, message=str(detail))

    app.register_blueprint(catalog.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(cabinet.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(api_bp)

    return app

app = create_app()
