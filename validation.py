"""Small helpers that turn request input into clean values or a clear 400 error."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import request


class ValidationError(ValueError):
    """Raised when client input is invalid. The message is safe to show to users."""


def json_body() -> dict:
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object")
    return data


def require(data: dict, *fields: str):
    missing = [f for f in fields if data.get(f) in (None, "")]
    if missing:
        raise ValidationError("Missing fields: " + ", ".join(missing))


def as_int(value, field: str, minimum: int | None = None) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"{field} must be a whole number")
    try:
        if isinstance(value, float) and not value.is_integer():
            raise ValueError
        number = int(str(value).strip()) if not isinstance(value, (int, float)) else int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a whole number")
    if minimum is not None and number < minimum:
        raise ValidationError(f"{field} must be at least {minimum}")
    return number


def as_price(value, field: str = "price") -> Decimal:
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, TypeError):
        raise ValidationError(f"{field} must be a number")
    if not amount.is_finite() or amount < 0:
        raise ValidationError(f"{field} must be zero or more")
    if amount >= Decimal("100000000"):
        raise ValidationError(f"{field} is too large")
    return amount.quantize(Decimal("0.01"))


def as_text(value, field: str, max_len: int = 80) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        raise ValidationError(f"{field} cannot be empty")
    if len(text) > max_len:
        raise ValidationError(f"{field} must be at most {max_len} characters")
    return text


def as_date(value, field: str = "sale_date") -> date:
    if isinstance(value, date):
        return value
    try:
        parsed = datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"{field} must be a date like 2026-01-31")
    if parsed > date.today():
        raise ValidationError(f"{field} cannot be in the future")
    return parsed


def error(err: Exception, status: int = 400):
    from flask import jsonify
    return jsonify({"message": str(err)}), status
