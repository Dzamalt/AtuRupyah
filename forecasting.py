"""Demand forecasting and restock recommendations.

How it works
------------
1. Sales are turned into a daily series that runs up to yesterday (today is
   still in progress), with zero for days without sales (so a product that stopped selling is forecast low).
2. Two models are tried:
   - ``moving_average``: the average of the last 7 days (the original method).
   - ``seasonal_smoothing``: exponential smoothing of the level, multiplied by a
     day-of-week factor, so weekend peaks and quiet days are captured.
3. When there is enough history (21+ days) both are back-tested on the most
   recent 7 days and the one with the lower error is used. Otherwise the
   moving average is used.
4. An 80% range (``lower``/``upper``) comes from the spread of past errors.
5. Restock advice uses the classic reorder-point formula:
       reorder_point = demand during lead time + safety stock
       safety stock  = 1.65 * daily std-dev * sqrt(lead time)   (~95% service)
   and suggests ordering enough to cover the lead time plus a review period.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
import pandas as pd

MIN_HISTORY_DAYS = 5
BACKTEST_DAYS = 7
MIN_DAYS_FOR_SEASONAL = 21
Z_INTERVAL_80 = 1.2816
Z_SERVICE_95 = 1.6449


@dataclass
class ForecastResult:
    method: str
    dates: list[date]
    predicted: list[float]
    lower: list[float]
    upper: list[float]
    history_days: int
    avg_daily_demand: float
    daily_std: float
    backtest_mae: dict[str, float] = field(default_factory=dict)


def daily_series(sales: pd.DataFrame, today: date | None = None) -> pd.Series | None:
    """Daily units sold from the first sale until yesterday, zero-filled.

    ``sales`` needs ``date`` and ``quantity`` columns.
    """
    if sales is None or sales.empty:
        return None
    df = sales[["date", "quantity"]].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.normalize()
    df = df.dropna(subset=["date"])
    if df.empty:
        return None
    grouped = df.groupby("date")["quantity"].sum().astype(float)
    # Today is still in progress, so the series stops at yesterday and the
    # forecast starts with today.
    end = pd.Timestamp(today or date.today()) - pd.Timedelta(days=1)
    grouped = grouped[grouped.index <= end]
    if grouped.empty:
        return None
    full = pd.date_range(grouped.index.min(), end, freq="D")
    return grouped.reindex(full, fill_value=0.0)


def _moving_average_fit(history: pd.Series, horizon: int, window: int = 7) -> np.ndarray:
    level = float(history.tail(window).mean())
    return np.full(horizon, level)


def _weekday_factors(history: pd.Series) -> np.ndarray:
    """Average sales per weekday relative to the overall average (last 8 weeks)."""
    recent = history.tail(56)
    overall = recent.mean()
    if overall <= 0:
        return np.ones(7)
    by_dow = recent.groupby(recent.index.dayofweek).mean()
    factors = np.array([by_dow.get(d, overall) / overall for d in range(7)])
    # Shrink towards 1 when we only have a few weeks, to avoid over-reacting.
    weeks = len(recent) / 7
    weight = min(1.0, weeks / 6)
    factors = 1 + (factors - 1) * weight
    return factors / factors.mean()


def _seasonal_fit(history: pd.Series, horizon: int, alpha: float = 0.3) -> np.ndarray:
    factors = _weekday_factors(history)
    dows = history.index.dayofweek.to_numpy()
    deseasonalised = history.to_numpy() / np.where(factors[dows] > 0, factors[dows], 1)
    level = deseasonalised[0]
    for value in deseasonalised[1:]:
        level = alpha * value + (1 - alpha) * level
    start = history.index[-1] + pd.Timedelta(days=1)
    future_dows = pd.date_range(start, periods=horizon, freq="D").dayofweek.to_numpy()
    return np.maximum(level * factors[future_dows], 0)


MODELS = {
    "moving_average": _moving_average_fit,
    "seasonal_smoothing": _seasonal_fit,
}


def _backtest(series: pd.Series, model) -> tuple[float, np.ndarray]:
    train, test = series.iloc[:-BACKTEST_DAYS], series.iloc[-BACKTEST_DAYS:]
    pred = model(train, BACKTEST_DAYS)
    errors = test.to_numpy() - pred
    return float(np.mean(np.abs(errors))), errors


def forecast(series: pd.Series | None, horizon: int = 14) -> ForecastResult | None:
    if series is None or len(series) < MIN_HISTORY_DAYS:
        return None

    candidates = ["moving_average"]
    if len(series) >= MIN_DAYS_FOR_SEASONAL:
        candidates.append("seasonal_smoothing")

    scores: dict[str, float] = {}
    errors_by_model: dict[str, np.ndarray] = {}
    if len(series) >= BACKTEST_DAYS + MIN_HISTORY_DAYS:
        for name in candidates:
            scores[name], errors_by_model[name] = _backtest(series, MODELS[name])
        method = min(scores, key=scores.get)
        # Prefer the simple model unless the other is clearly better (>5%).
        if method != "moving_average" and scores[method] > scores["moving_average"] * 0.95:
            method = "moving_average"
    else:
        method = "moving_average"

    predicted = MODELS[method](series, horizon)

    recent = series.tail(28)
    daily_std = float(recent.std(ddof=1)) if len(recent) > 1 else 0.0
    if method in errors_by_model and len(errors_by_model[method]) > 1:
        spread = float(np.std(errors_by_model[method], ddof=1))
        spread = max(spread, daily_std * 0.5)
    else:
        spread = daily_std
    margin = Z_INTERVAL_80 * spread

    start = series.index[-1] + pd.Timedelta(days=1)
    dates = [d.date() for d in pd.date_range(start, periods=horizon, freq="D")]
    rounded = [round(float(v), 2) for v in predicted]
    return ForecastResult(
        method=method,
        dates=dates,
        predicted=rounded,
        lower=[round(max(0.0, v - margin), 2) for v in predicted],
        upper=[round(float(v) + margin, 2) for v in predicted],
        history_days=len(series),
        avg_daily_demand=round(float(np.mean(predicted)), 2),
        daily_std=round(daily_std, 2),
        backtest_mae={k: round(v, 2) for k, v in scores.items()},
    )


def restock_advice(
    result: ForecastResult | None,
    stock: int,
    reorder_level: int,
    lead_time_days: int = 7,
    review_days: int = 7,
) -> dict:
    """How long stock lasts and how much to order. Works without a forecast too."""
    advice = {
        "current_stock": stock,
        "reorder_level": reorder_level,
        "lead_time_days": lead_time_days,
        "avg_daily_demand": None,
        "days_of_stock_left": None,
        "stockout_date": None,
        "reorder_point": reorder_level,
        "suggested_order_quantity": 0,
        "status": "ok",
    }
    if result is None:
        if stock <= reorder_level:
            advice["status"] = "out_of_stock" if stock == 0 else "reorder_now"
        return advice

    demand = result.avg_daily_demand
    safety = Z_SERVICE_95 * result.daily_std * math.sqrt(lead_time_days)
    reorder_point = max(reorder_level, math.ceil(demand * lead_time_days + safety))
    target = demand * (lead_time_days + review_days) + safety

    if demand > 0:
        days_left = stock / demand
        advice["days_of_stock_left"] = round(days_left, 1)
        advice["stockout_date"] = (result.dates[0] + timedelta(days=int(days_left))).isoformat() \
            if days_left < 365 else None

    if stock == 0:
        status = "out_of_stock"
    elif stock <= reorder_point:
        status = "reorder_now"
    elif demand > 0 and stock <= demand * (lead_time_days + review_days) + safety:
        status = "reorder_soon"
    else:
        status = "ok"

    order_qty = max(0, math.ceil(target - stock)) if status != "ok" else 0

    advice.update(
        avg_daily_demand=demand,
        reorder_point=reorder_point,
        suggested_order_quantity=order_qty,
        status=status,
    )
    return advice
