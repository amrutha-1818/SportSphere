"""Application factory: builds the Flask app, connects MongoDB, registers routes."""
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from config import Config
from .db import init_db
from .errors import ApiError


def create_app(config_object=Config, mongo_client=None):
    app = Flask(__name__)
    app.config.from_object(config_object)

    if app.config.get("SECRET_KEY_IS_TEMPORARY"):
        app.logger.warning(
            "SECRET_KEY is not set - using a temporary key. "
            "Add SECRET_KEY to your .env file."
        )

    init_db(app, mongo_client)

    from .routes.pages import pages_bp
    from .routes.auth import auth_bp
    from .routes.events import events_bp
    from .routes.bookings import bookings_bp
    from .routes.notifications import notifications_bp
    from .routes.admin import admin_bp
    from .routes.dashboard import dashboard_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(events_bp, url_prefix="/api/events")
    app.register_blueprint(bookings_bp, url_prefix="/api/bookings")
    app.register_blueprint(notifications_bp, url_prefix="/api/notifications")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(dashboard_bp, url_prefix="/api/dashboard")

    register_error_handlers(app)
    return app


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def handle_api_error(err):
        body = {"error": err.message}
        if err.fields:
            body["fields"] = err.fields
        return jsonify(body), err.status

    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": err.description}), err.code
        return err

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        app.logger.exception("Unhandled error")
        if request.path.startswith("/api/"):
            return jsonify({"error": "Something went wrong on the server."}), 500
        return "Internal Server Error", 500
