"""Sales analytics used by the dashboard."""
from datetime import date, timedelta

import pandas as pd

from extensions import db
from models import Product, Sale

SALES_COLUMNS = ["id", "date", "product_id", "quantity", "price", "product_name"]


def load_sales_df(user_id: int) -> pd.DataFrame:
    rows = db.session.execute(
        db.select(
            Sale.id,
            Sale.sale_date,
            Sale.product_id,
            Sale.quantity_sold,
            Sale.price_at_sale,
            Product.name,
        )
        .join(Product, Sale.product_id == Product.id)
        .where(Product.user_id == user_id)
    ).all()
    df = pd.DataFrame(rows, columns=SALES_COLUMNS)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df["quantity"] = df["quantity"].astype(int)
        df["price"] = df["price"].astype(float)
    return df


def total_units_sold(df: pd.DataFrame) -> int:
    return int(df["quantity"].sum()) if not df.empty else 0


def total_revenue(df: pd.DataFrame) -> float:
    return round(float((df["quantity"] * df["price"]).sum()), 2) if not df.empty else 0.0


def top_products(df: pd.DataFrame, limit: int = 5) -> dict:
    if df.empty:
        return {}
    series = df.groupby("product_name")["quantity"].sum().sort_values(ascending=False).head(limit)
    return {name: int(qty) for name, qty in series.items()}


def daily_sales(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    grouped = df.groupby(df["date"].dt.date)["quantity"].sum().sort_index()
    return {str(d): int(q) for d, q in grouped.items()}


def daily_revenue(df: pd.DataFrame) -> dict:
    if df.empty:
        return {}
    revenue = (df["quantity"] * df["price"]).groupby(df["date"].dt.date).sum().sort_index()
    return {str(d): round(float(v), 2) for d, v in revenue.items()}


def period_summary(df: pd.DataFrame, days: int = 30, today: date | None = None) -> dict:
    """Units and revenue in the last ``days`` days compared with the period before."""
    today = today or date.today()
    start = pd.Timestamp(today - timedelta(days=days - 1))
    prev_start = start - pd.Timedelta(days=days)

    def totals(frame):
        return int(frame["quantity"].sum()), round(float((frame["quantity"] * frame["price"]).sum()), 2)

    if df.empty:
        units = revenue = prev_units = prev_revenue = 0
    else:
        current = df[df["date"] >= start]
        previous = df[(df["date"] >= prev_start) & (df["date"] < start)]
        units, revenue = totals(current)
        prev_units, prev_revenue = totals(previous)

    def change(now, before):
        return None if not before else round((now - before) / before * 100, 1)

    return {
        "days": days,
        "units": units,
        "revenue": revenue,
        "units_change_pct": change(units, prev_units),
        "revenue_change_pct": change(revenue, prev_revenue),
    }
