import os
import sqlite3

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.exceptions import HTTPException

from config import load_config
from extensions import db
from schemas import ma

load_dotenv()


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()


def _register_error_handlers(app: Flask, jwt: JWTManager):
    @app.errorhandler(HTTPException)
    def handle_http_error(err):
        if request.path.startswith("/api"):
            return jsonify({"message": err.description, "status": err.code}), err.code
        return err

    @app.errorhandler(Exception)
    def handle_unexpected(err):
        app.logger.exception("Unhandled error")
        db.session.rollback()
        return jsonify({"message": "Something went wrong on the server"}), 500

    @jwt.expired_token_loader
    def expired(_header, _payload):
        return jsonify({"message": "Your session has expired. Please log in again."}), 401

    @jwt.invalid_token_loader
    def invalid(reason):
        return jsonify({"message": "Invalid token", "detail": reason}), 401

    @jwt.unauthorized_loader
    def missing(reason):
        return jsonify({"message": "Missing access token", "detail": reason}), 401


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(load_config())
    if test_config:
        app.config.update(test_config)
    app.url_map.strict_slashes = False
    app.json.sort_keys = False  # keep "best_product" in best-seller order

    db.init_app(app)
    ma.init_app(app)
    jwt = JWTManager(app)
    CORS(app, origins=app.config["CORS_ORIGINS"])

    from routes.auth import auth_bp
    from routes.default import default_bp
    from routes.forecasts import forecasts_bp
    from routes.inventory import inventory_bp
    from routes.products import products_bp
    from routes.sales import sales_bp

    app.register_blueprint(default_bp)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(products_bp, url_prefix="/api/products")
    app.register_blueprint(inventory_bp, url_prefix="/api/inventory")
    app.register_blueprint(sales_bp, url_prefix="/api/sales")
    app.register_blueprint(forecasts_bp, url_prefix="/api/forecasts")

    _register_error_handlers(app, jwt)

    with app.app_context():
        try:
            db.create_all()
        except Exception as exc:  # keep serving so /api/health can report it
            app.logger.error(
                "Could not connect to the database: %s\n"
                "Check DB_URI. On IPv4-only hosts such as Render, use the "
                "Supabase 'Session pooler' connection string, not the direct "
                "db.<project>.supabase.co one.", exc
            )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", port=int(os.getenv("PORT", "5000")))
