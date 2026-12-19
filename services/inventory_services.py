from flask import jsonify

from extensions import db
from models import Inventory, Product
from schemas import inventory_schema
from validation import ValidationError, as_int, error


class StockError(ValueError):
    pass


def grab_inventory(user_id: int, product_id: int, lock: bool = False) -> Inventory | None:
    query = (
        db.select(Inventory)
        .join(Product, Inventory.product_id == Product.id)
        .where(Product.user_id == user_id, Inventory.product_id == product_id)
    )
    if lock:
        query = query.with_for_update()
    return db.session.execute(query).scalar_one_or_none()


def _get_or_create(user_id: int, product_id: int) -> Inventory | None:
    inventory = grab_inventory(user_id, product_id)
    if inventory:
        return inventory
    product = Product.query.filter(Product.user_id == user_id, Product.id == product_id).first()
    if not product:
        return None
    inventory = Inventory(product_id=product.id, quantity=0, reorder_level=0)
    db.session.add(inventory)
    return inventory


def add_stock(inventory: Inventory, amount: int):
    if amount <= 0:
        raise StockError("Amount must be at least 1")
    inventory.quantity += amount


def remove_stock(inventory: Inventory, amount: int):
    if amount <= 0:
        raise StockError("Amount must be at least 1")
    if inventory.quantity < amount:
        raise StockError(f"Not enough stock: only {inventory.quantity} left")
    inventory.quantity -= amount


def get_inventory(user_id: int, product_id: int):
    inventory = grab_inventory(user_id=user_id, product_id=product_id)
    if not inventory:
        return jsonify({"message": "Inventory not found"}), 404
    return jsonify(inventory_schema.dump(inventory)), 200


def update_inventory(user_id: int, product_id: int, data: dict):
    """Set stock and/or reorder level to exact values (0 is allowed)."""
    inventory = _get_or_create(user_id, product_id)
    if inventory is None:
        return jsonify({"message": "Product not found"}), 404
    try:
        if data.get("quantity") is not None:
            inventory.quantity = as_int(data["quantity"], "quantity", minimum=0)
        if data.get("reorder_level") is not None:
            inventory.reorder_level = as_int(data["reorder_level"], "reorder_level", minimum=0)
    except ValidationError as e:
        db.session.rollback()
        return error(e)
    db.session.commit()
    return jsonify(inventory_schema.dump(inventory)), 200


def restock_inventory(user_id: int, product_id: int, data: dict):
    """Add units to the current stock."""
    inventory = grab_inventory(user_id=user_id, product_id=product_id, lock=True)
    if not inventory:
        return jsonify({"message": "Inventory not found"}), 404
    try:
        add_stock(inventory, as_int(data.get("quantity"), "quantity", minimum=1))
    except (ValidationError, StockError) as e:
        db.session.rollback()
        return error(e)
    db.session.commit()
    return jsonify(inventory_schema.dump(inventory)), 200
