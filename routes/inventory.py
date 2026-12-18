from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from services.inventory_services import get_inventory, restock_inventory, update_inventory
from validation import ValidationError, error, json_body

inventory_bp = Blueprint("inventory", __name__)


def _user_id() -> int:
    return int(get_jwt_identity())


@inventory_bp.route("/", methods=["GET"])
@jwt_required()
def index():
    return jsonify({"message": "Missing product id, use /api/inventory/<product_id>"}), 400


@inventory_bp.route("/<int:p_id>", methods=["GET"])
@jwt_required()
def inventory_route(p_id):
    return get_inventory(user_id=_user_id(), product_id=p_id)


@inventory_bp.route("/<int:p_id>", methods=["PUT"])
@jwt_required()
def update_inventory_route(p_id):
    try:
        data = json_body()
    except ValidationError as e:
        return error(e)
    return update_inventory(user_id=_user_id(), product_id=p_id, data=data)


@inventory_bp.route("/<int:p_id>", methods=["PATCH"])
@jwt_required()
def restock_inventory_route(p_id):
    try:
        data = json_body()
    except ValidationError as e:
        return error(e)
    return restock_inventory(user_id=_user_id(), product_id=p_id, data=data)
