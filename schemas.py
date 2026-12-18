from flask_marshmallow import Marshmallow
from models import Product, Inventory, Sale, Forecast

ma = Marshmallow()


class ProductSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Product
        load_instance = True
        exclude = ("user",)


class InventorySchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Inventory
        load_instance = True
        include_fk = True


class SaleSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Sale
        load_instance = True
        include_fk = True


class ForecastSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Forecast
        load_instance = True
        include_fk = True


product_schema = ProductSchema()
products_schema = ProductSchema(many=True)

inventory_schema = InventorySchema()
inventories_schema = InventorySchema(many=True)

sale_schema = SaleSchema()
sales_schema = SaleSchema(many=True)

forecast_schema = ForecastSchema()
forecasts_schema = ForecastSchema(many=True)


def product_with_stock(product: Product) -> dict:
    """Product fields plus its current stock, so clients don't need a second request."""
    data = product_schema.dump(product)
    inv = product.inventory
    data["inventory"] = (
        {"quantity": inv.quantity, "reorder_level": inv.reorder_level} if inv else None
    )
    return data
