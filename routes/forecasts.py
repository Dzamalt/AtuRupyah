from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from services.forecasts_services import get_basic_dashboard, get_forecast, restock_overview
from validation import ValidationError, as_int, error

forecasts_bp = Blueprint("forecasts", __name__)


def _user_id() -> int:
    return int(get_jwt_identity())


def _int_arg(name: str, default: int, low: int, high: int) -> int:
    raw = request.args.get(name)
    if raw in (None, ""):
        return default
    value = as_int(raw, name, minimum=low)
    if value > high:
        raise ValidationError(f"{name} must be at most {high}")
    return value


@forecasts_bp.route("/", methods=["GET"])
@jwt_required()
def index():
    return jsonify({"message": "Use /api/forecasts/<product_id> or /api/forecasts/dashboard"}), 400


@forecasts_bp.route("/dashboard", methods=["GET"])
@jwt_required()
def get_basic_analysis_route():
    try:
        lead_time = _int_arg("lead_time", 7, 1, 90)
    except ValidationError as e:
        return error(e)
    return get_basic_dashboard(user_id=_user_id(), lead_time=lead_time)


@forecasts_bp.route("/restock", methods=["GET"])
@jwt_required()
def restock_route():
    try:
        lead_time = _int_arg("lead_time", 7, 1, 90)
    except ValidationError as e:
        return error(e)
    return jsonify(restock_overview(_user_id(), lead_time=lead_time)), 200


@forecasts_bp.route("/<int:p_id>", methods=["GET"])
@jwt_required()
def get_forecast_route(p_id):
    try:
        horizon = _int_arg("days", 14, 1, 60)
        lead_time = _int_arg("lead_time", 7, 1, 90)
    except ValidationError as e:
        return error(e)
    return get_forecast(user_id=_user_id(), product_id=p_id, horizon=horizon, lead_time=lead_time)
