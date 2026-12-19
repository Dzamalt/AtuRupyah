from flask import Blueprint

from services.auth_services import login_user, register_user
from validation import ValidationError, error, json_body

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["POST"])
def register():
    try:
        data = json_body()
    except ValidationError as e:
        return error(e)
    return register_user(data)


@auth_bp.route("/login", methods=["POST"])
def login():
    try:
        data = json_body()
    except ValidationError as e:
        return error(e)
    return login_user(data)
