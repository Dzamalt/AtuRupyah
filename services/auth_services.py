import re

from flask import jsonify
from flask_jwt_extended import create_access_token

from extensions import db
from models import User
from validation import ValidationError, as_text, error, require

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def register_user(data: dict):
    try:
        require(data, "username", "email", "password")
        username = as_text(data["username"], "username", 80)
        email = as_text(data["email"], "email", 120).lower()
        password = str(data["password"])
        if not EMAIL_RE.match(email):
            raise ValidationError("email is not a valid email address")
        if len(password) < 6:
            raise ValidationError("password must be at least 6 characters")
    except ValidationError as e:
        return error(e)

    if User.query.filter_by(username=username).first():
        return jsonify({"message": "Username already exists"}), 409
    if User.query.filter(db.func.lower(User.email) == email).first():
        return jsonify({"message": "Email already exists"}), 409

    user = User(username=username, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "User created successfully"}), 201


def login_user(data: dict):
    try:
        require(data, "email", "password")
    except ValidationError as e:
        return error(e)
    email = str(data["email"]).strip().lower()
    user = User.query.filter(db.func.lower(User.email) == email).first()
    if not user or not user.check_password(str(data["password"])):
        return jsonify({"message": "Invalid email or password"}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({
        "access_token": token,
        "token_type": "access",
        "user": {"id": user.id, "username": user.username, "email": user.email},
    }), 200
