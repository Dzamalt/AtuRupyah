from datetime import date, timedelta

import numpy as np
import pandas as pd

from forecasting import daily_series, forecast, restock_advice

TODAY = date(2026, 12, 18)


YESTERDAY = TODAY - timedelta(days=1)


def frame(values, end=YESTERDAY):
    start = end - timedelta(days=len(values) - 1)
    return pd.DataFrame({"date": [start + timedelta(days=i) for i in range(len(values))], "quantity": values})


def test_series_runs_until_today_with_zero_days():
    s = daily_series(frame([5, 5, 5], end=TODAY - timedelta(days=4)), today=TODAY)
    assert len(s) == 6 and s.iloc[-1] == 0
    assert s.index[-1].date() == YESTERDAY  # today is still in progress


def test_todays_partial_sales_are_ignored():
    df = pd.concat([frame([10] * 10), pd.DataFrame({"date": [TODAY], "quantity": [1]})])
    result = forecast(daily_series(df, today=TODAY))
    assert result.dates[0] == TODAY and result.predicted[0] == 10


def test_stopped_selling_lowers_forecast():
    s = daily_series(frame([10] * 20, end=TODAY - timedelta(days=10)), today=TODAY)
    assert forecast(s).predicted[0] < 3


def test_weekly_pattern_is_detected():
    rng = np.random.default_rng(1)
    values = []
    start = YESTERDAY - timedelta(days=83)
    for i in range(84):
        d = start + timedelta(days=i)
        values.append(int(rng.poisson(20 if d.weekday() >= 5 else 8)))
    result = forecast(daily_series(frame(values), today=TODAY))
    assert result.method == "seasonal_smoothing"
    by_day = {d.weekday(): p for d, p in zip(result.dates, result.predicted)}
    assert by_day[5] > by_day[2] * 1.6
    assert all(lo <= p <= hi for p, lo, hi in zip(result.predicted, result.lower, result.upper))


def test_too_little_history():
    assert forecast(daily_series(frame([1, 2, 3]), today=TODAY)) is None
    assert forecast(None) is None


def test_restock_advice():
    result = forecast(daily_series(frame([10] * 30), today=TODAY))
    low = restock_advice(result, stock=30, reorder_level=5, lead_time_days=7)
    assert low["status"] == "reorder_now" and low["suggested_order_quantity"] >= 110
    assert low["days_of_stock_left"] == 3.0
    plenty = restock_advice(result, stock=1000, reorder_level=5)
    assert plenty["status"] == "ok" and plenty["suggested_order_quantity"] == 0
    assert restock_advice(None, stock=0, reorder_level=0)["status"] == "out_of_stock"
