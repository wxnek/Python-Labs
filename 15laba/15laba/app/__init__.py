"""Application factory for the Flask library application."""

import logging
import time

from flask import Flask, g, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from app.config import Config
from app.database import register_database_commands
from app.extensions import csrf, db
from app.routes import api_bp, web_bp
from app.services import ServiceError


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app.logger.setLevel(logging.INFO)

    db.init_app(app)
    csrf.init_app(app)
    csrf.exempt(api_bp)

    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp)

    @app.before_request
    def start_request_timer():
        g.request_started_at = time.perf_counter()

    @app.after_request
    def log_request(response):
        elapsed_ms = (time.perf_counter() - getattr(g, "request_started_at", time.perf_counter())) * 1000
        app.logger.info("%s %s -> %s (%.1f ms)", request.method, request.path, response.status_code, elapsed_ms)
        return response

    @app.errorhandler(ServiceError)
    def handle_service_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": {"message": error.message, "status": error.status_code}}), error.status_code
        template = "errors/404.html" if error.status_code == 404 else "errors/general.html"
        return render_template(template, message=error.message), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        status = error.code or 500
        message = error.description or "HTTP error"
        if request.path.startswith("/api/"):
            return jsonify({"error": {"message": message, "status": status}}), status
        if status == 404:
            return render_template("errors/404.html", message="Запрошенная страница не найдена."), 404
        return render_template("errors/general.html", message=message), status

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        if isinstance(error, HTTPException):
            return error
        app.logger.exception("Необработанная ошибка приложения")
        if request.path.startswith("/api/"):
            return jsonify({"error": {"message": "Внутренняя ошибка сервера.", "status": 500}}), 500
        return render_template("errors/general.html", message="Внутренняя ошибка сервера. Подробности записаны в журнал."), 500

    register_database_commands(app)
    return app
