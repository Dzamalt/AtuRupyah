from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from schemas import product_with_stock
from services.products_services import (
    create_new_product, delete_product, get_product_by_id, get_products, update_product,
)
from validation import ValidationError, error, json_body

products_bp = Blueprint("products", __name__)


def _user_id() -> int:
    return int(get_jwt_identity())


@products_bp.route("/", methods=["GET"])
@jwt_required()
def get_all_products_route():
    """All of the user's products, newest first, each with its current stock."""
    return jsonify([product_with_stock(p) for p in get_products(_user_id())]), 200


@products_bp.route("/<int:p_id>", methods=["GET"])
@jwt_required()
def get_one_product_route(p_id):
    return get_product_by_id(user_id=_user_id(), product_id=p_id)


@products_bp.route("/", methods=["POST"])
@jwt_required()
def create_product_route():
    try:
        data = json_body()
    except ValidationError as e:
        return error(e)
    return create_new_product(_user_id(), data)


@products_bp.route("/<int:p_id>", methods=["PUT", "PATCH"])
@jwt_required()
def update_product_route(p_id):
    try:
        data = json_body()
    except ValidationError as e:
        return error(e)
    return update_product(user_id=_user_id(), product_id=p_id, data=data)


@products_bp.route("/<int:p_id>", methods=["DELETE"])
@jwt_required()
def delete_product_route(p_id):
    return delete_product(user_id=_user_id(), product_id=p_id)
