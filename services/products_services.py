from flask import jsonify

from extensions import db
from models import Inventory, Product
from schemas import product_with_stock
from validation import ValidationError, as_int, as_price, as_text, error, require


def get_products(user_id: int):
    return (
        Product.query.filter(Product.user_id == user_id)
        .order_by(Product.id.desc())
        .all()
    )


def find_product(user_id: int, product_id: int) -> Product | None:
    return Product.query.filter(
        Product.user_id == user_id, Product.id == product_id
    ).first()


def get_product_by_id(user_id: int, product_id: int):
    product = find_product(user_id, product_id)
    if product is None:
        return jsonify({"message": "Product not found"}), 404
    return jsonify(product_with_stock(product)), 200


def create_new_product(user_id: int, data: dict):
    try:
        require(data, "name", "category", "price")
        name = as_text(data["name"], "name")
        category = as_text(data["category"], "category")
        price = as_price(data["price"])
        quantity = as_int(data.get("quantity", 0) or 0, "quantity", minimum=0)
        reorder_level = as_int(data.get("reorder_level", 0) or 0, "reorder_level", minimum=0)
    except ValidationError as e:
        return error(e)

    product = Product(user_id=user_id, name=name, category=category, price=price)
    product.inventory = Inventory(quantity=quantity, reorder_level=reorder_level)
    db.session.add(product)
    db.session.commit()
    return jsonify(product_with_stock(product)), 201


def update_product(user_id: int, product_id: int, data: dict):
    product = find_product(user_id, product_id)
    if not product:
        return jsonify({"message": "Product not found"}), 404
    try:
        if "name" in data:
            product.name = as_text(data["name"], "name")
        if "category" in data:
            product.category = as_text(data["category"], "category")
        if "price" in data:
            product.price = as_price(data["price"])
    except ValidationError as e:
        db.session.rollback()
        return error(e)

    db.session.commit()
    return jsonify(product_with_stock(product)), 200


def delete_product(user_id: int, product_id: int):
    product = find_product(user_id, product_id)
    if not product:
        return jsonify({"message": "Product not found"}), 404
    db.session.delete(product)
    db.session.commit()
    return "", 204
