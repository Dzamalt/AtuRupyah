from datetime import date

from flask import jsonify

from analytics import (
    daily_revenue, daily_sales, load_sales_df, period_summary, top_products,
    total_revenue, total_units_sold,
)
from extensions import db
from forecasting import MIN_HISTORY_DAYS, daily_series, forecast, restock_advice
from models import Forecast, Product

STATUS_ORDER = {"out_of_stock": 0, "reorder_now": 1, "reorder_soon": 2, "ok": 3}


def _product_forecast(df, product: Product, horizon: int, lead_time: int):
    product_sales = df[df["product_id"] == product.id] if not df.empty else df
    series = daily_series(product_sales)
    result = forecast(series, horizon)
    inv = product.inventory
    advice = restock_advice(
        result,
        stock=inv.quantity if inv else 0,
        reorder_level=inv.reorder_level if inv else 0,
        lead_time_days=lead_time,
    )
    return series, result, advice


def _save_forecast(product_id: int, result):
    """Keep the latest forecast in the database (replaces the previous one)."""
    Forecast.query.filter(Forecast.product_id == product_id).delete()
    for d, qty in zip(result.dates, result.predicted):
        db.session.add(Forecast(product_id=product_id, date=d, predicted_quantity=qty))


def get_forecast(user_id: int, product_id: int, horizon: int = 14, lead_time: int = 7):
    product = Product.query.filter(Product.user_id == user_id, Product.id == product_id).first()
    if not product:
        return jsonify({"message": "Product not found"}), 404

    df = load_sales_df(user_id)
    series, result, advice = _product_forecast(df, product, horizon, lead_time)
    history = (
        [{"date": d.date().isoformat(), "quantity": int(q)} for d, q in series.tail(30).items()]
        if series is not None else []
    )
    body = {
        "product_id": product.id,
        "product_name": product.name,
        "history": history,
        "restock": advice,
    }
    if result is None:
        days = len(series) if series is not None else 0
        body.update(
            message=(
                f"Not enough sales history yet: {days} of {MIN_HISTORY_DAYS} days. "
                "Forecasts start once a product has sales spanning at least "
                f"{MIN_HISTORY_DAYS} days."
            ),
            min_history_days=MIN_HISTORY_DAYS,
            history_days=days,
            forecasts=[],
        )
        return jsonify(body), 200

    _save_forecast(product.id, result)
    db.session.commit()
    body.update(
        method=result.method,
        history_days=result.history_days,
        backtest_mae=result.backtest_mae,
        forecasts=[
            {
                "product_id": product.id,
                "date": d.isoformat(),
                "predicted_quantity": p,
                "lower": lo,
                "upper": hi,
            }
            for d, p, lo, hi in zip(result.dates, result.predicted, result.lower, result.upper)
        ],
    )
    return jsonify(body), 200


def restock_overview(user_id: int, df=None, lead_time: int = 7) -> list[dict]:
    df = load_sales_df(user_id) if df is None else df
    products = Product.query.filter(Product.user_id == user_id).all()
    rows = []
    for product in products:
        _, result, advice = _product_forecast(df, product, 14, lead_time)
        rows.append({
            "product_id": product.id,
            "name": product.name,
            "category": product.category,
            "method": result.method if result else None,
            **advice,
        })
    rows.sort(key=lambda r: (STATUS_ORDER[r["status"]], r["days_of_stock_left"] or 1e9))
    return rows


def get_basic_dashboard(user_id: int, lead_time: int = 7):
    df = load_sales_df(user_id)
    restock = restock_overview(user_id, df, lead_time)
    needs_action = [r for r in restock if r["status"] != "ok"]
    return jsonify({
        # Original fields (unchanged shape)
        "danger_product": [r["name"] for r in needs_action if r["status"] != "reorder_soon"],
        "total_item_sold": total_units_sold(df),
        "total_revenue": total_revenue(df),
        "best_product": top_products(df),
        "sale_daily": daily_sales(df),
        # New fields
        "revenue_daily": daily_revenue(df),
        "last_30_days": period_summary(df, 30, date.today()),
        "product_count": len(restock),
        "restock": needs_action,
    })
