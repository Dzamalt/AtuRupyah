from flask import Blueprint, jsonify, render_template

from extensions import db

default_bp = Blueprint("default", __name__)


@default_bp.route("/")
def index():
    return render_template("index.html")


@default_bp.route("/wiki")
def wiki():
    return render_template("wiki.html")


@default_bp.route("/api/health")
def health():
    try:
        db.session.execute(db.text("SELECT 1"))
        return jsonify({"status": "ok", "database": "ok"}), 200
    except Exception:
        return jsonify({"status": "error", "database": "unreachable"}), 503
