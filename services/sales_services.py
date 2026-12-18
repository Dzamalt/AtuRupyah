from datetime import date

from flask import jsonify

from extensions import db
from models import Product, Sale
from services.inventory_services import StockError, grab_inventory, remove_stock
from validation import ValidationError, as_date, as_int, error


def _sale_dict(sale: Sale, product_name: str | None = None) -> dict:
    return {
        "id": sale.id,
        "product_id": sale.product_id,
        "product_name": product_name or (sale.product.name if sale.product else None),
        "quantity_sold": sale.quantity_sold,
        "sale_date": sale.sale_date.isoformat(),
        "price_at_sale": str(sale.price_at_sale),
        "total": str(sale.price_at_sale * sale.quantity_sold),
    }


def get_sales_history(user_id: int, limit: int | None = None):
    query = (
        db.select(Sale, Product.name)
        .join(Product, Sale.product_id == Product.id)
        .where(Product.user_id == user_id)
        .order_by(Sale.sale_date.desc(), Sale.id.desc())
    )
    if limit:
        query = query.limit(limit)
    rows = db.session.execute(query).all()
    return jsonify([_sale_dict(sale, name) for sale, name in rows]), 200


def get_product_sales(user_id: int, product_id: int):
    product = Product.query.filter(Product.user_id == user_id, Product.id == product_id).first()
    if not product:
        return jsonify({"message": "Product not found"}), 404
    sales = (
        Sale.query.filter(Sale.product_id == product_id)
        .order_by(Sale.sale_date.desc(), Sale.id.desc())
        .all()
    )
    return jsonify([_sale_dict(s, product.name) for s in sales]), 200


def create_product_sales(user_id: int, product_id: int, data: dict):
    try:
        if data.get("quantity_sold") in (None, ""):
            raise ValidationError("Missing fields: quantity_sold")
        quantity = as_int(data["quantity_sold"], "quantity_sold", minimum=1)
        sale_date = as_date(data["sale_date"]) if data.get("sale_date") else date.today()
    except ValidationError as e:
        return error(e)

    product = Product.query.filter(Product.user_id == user_id, Product.id == product_id).first()
    if not product:
        return jsonify({"message": "Product not found"}), 404
    inventory = grab_inventory(user_id, product_id, lock=True)
    if inventory is None:
        return jsonify({"message": "This product has no inventory yet"}), 400

    try:
        remove_stock(inventory, quantity)
    except StockError as e:
        db.session.rollback()
        return error(e)

    sale = Sale(
        product_id=product_id,
        quantity_sold=quantity,
        sale_date=sale_date,
        price_at_sale=product.price,
    )
    db.session.add(sale)
    db.session.commit()  # stock change and sale are saved together
    return jsonify(_sale_dict(sale, product.name)), 201


def delete_sale(user_id: int, sale_id: int):
    """Undo a sale recorded by mistake and put the units back in stock."""
    sale = (
        Sale.query.join(Product, Sale.product_id == Product.id)
        .filter(Product.user_id == user_id, Sale.id == sale_id)
        .first()
    )
    if not sale:
        return jsonify({"message": "Sale not found"}), 404
    inventory = grab_inventory(user_id, sale.product_id, lock=True)
    if inventory is not None:
        inventory.quantity += sale.quantity_sold
    db.session.delete(sale)
    db.session.commit()
    return "", 204
