"""Define fully observed churn and forecasting targets."""

import pandas as pd

from .feature_engineering import customer_features, daily_lag_features


def complete_day_coverage(transactions):
    """Use days strictly between the first and last observed calendar days."""
    dates = transactions["invoice_date"].dropna()
    if dates.empty:
        raise ValueError("Historical features require valid invoice dates.")
    start = dates.min().normalize() + pd.Timedelta(days=1)
    end = dates.max().normalize()
    if start >= end:
        raise ValueError("The export has no interior calendar days.")
    return start, end


def build_churn_targets(transactions, orders, coverage_start, coverage_end, *,
                        observation_days=90, prediction_days=60):
    """Label active customers with no new qualifying order in the next 60 days.

    Observation and prediction are adjacent and half-open. Cutoffs are a full
    prediction period apart, so adjacent target windows do not overlap.
    """
    if min(observation_days, prediction_days) < 1:
        raise ValueError("Observation and prediction windows must be positive.")
    observation = pd.Timedelta(days=observation_days)
    prediction = pd.Timedelta(days=prediction_days)
    cutoffs = pd.date_range(coverage_start + observation, coverage_end - prediction, freq=prediction)
    if cutoffs.empty:
        raise ValueError("Insufficient coverage for a complete churn observation and prediction window.")

    snapshots = []
    for cutoff in cutoffs:
        features = customer_features(transactions, orders, cutoff, observation_days=observation_days)
        prediction_end = cutoff + prediction
        future_orders = orders.loc[
            orders["order_started_at"].ge(cutoff) & orders["order_started_at"].lt(prediction_end)
        ]
        snapshots.append(features.assign(
            prediction_end=prediction_end,
            target_churn=(~features["customer_id"].isin(future_orders["customer_id"])).astype("Int8"),
        ))
    return pd.concat(snapshots, ignore_index=True)


def build_forecast_targets(daily):
    """Pair history known at midnight with gross sales and demand for that day."""
    features = daily_lag_features(daily)
    # Drop the 28-day warm-up explicitly, not rows with weak or zero outcomes.
    targets = daily.rename(columns={"gross_sales": "target_gross_sales", "purchased_units": "target_units"})
    return features.join(targets).iloc[28:].assign(
        prediction_end=lambda frame: frame.index + pd.Timedelta(days=1)
    ).reset_index()
