from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from services.sales_services import (
    create_product_sales, delete_sale, get_product_sales, get_sales_history,
)
from validation import ValidationError, as_int, error, json_body

sales_bp = Blueprint("sales", __name__)


def _user_id() -> int:
    return int(get_jwt_identity())


@sales_bp.route("/", methods=["GET"])
@jwt_required()
def get_sales_history_route():
    limit = request.args.get("limit")
    try:
        limit = as_int(limit, "limit", minimum=1) if limit else None
    except ValidationError as e:
        return error(e)
    return get_sales_history(user_id=_user_id(), limit=limit)


@sales_bp.route("/<int:p_id>", methods=["GET"])
@jwt_required()
def get_product_sales_route(p_id):
    return get_product_sales(user_id=_user_id(), product_id=p_id)


@sales_bp.route("/<int:p_id>", methods=["POST"])
@jwt_required()
def create_sales_route(p_id):
    try:
        data = json_body()
    except ValidationError as e:
        return error(e)
    return create_product_sales(user_id=_user_id(), product_id=p_id, data=data)


@sales_bp.route("/record/<int:sale_id>", methods=["DELETE"])
@jwt_required()
def delete_sale_route(sale_id):
    return delete_sale(user_id=_user_id(), sale_id=sale_id)
