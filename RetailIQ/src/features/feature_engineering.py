"""Point-in-time retail features built from validated Phase 6 transactions."""

import pandas as pd


def present_identifier(values):
    """Recognize available keys without changing their original values."""
    return values.astype("string").str.strip().ne("").fillna(False)


def calendar_features(dates):
    """Extract calendar measurements without filling missing dates."""
    return pd.DataFrame({
        "year": dates.dt.year,
        "month": dates.dt.month,
        "day": dates.dt.day,
        "weekday": dates.dt.dayofweek,
        "hour": dates.dt.hour,
        "is_weekend": dates.dt.dayofweek.ge(5).where(dates.notna()),
    }, index=dates.index).astype({"year": "Int16", "month": "Int8", "day": "Int8",
                                  "weekday": "Int8", "hour": "Int8", "is_weekend": "boolean"})


def purchase_lines(transactions):
    """Identify qualifying purchases using the Phase 6 event definition."""
    return transactions["transaction_type"].eq("purchase")


def related_reversals(transactions):
    """Identify priced negative units in cancellations or potential returns."""
    return (
        transactions["transaction_type"].isin(["cancellation", "potential_return"])
        & transactions["quantity"].lt(0).fillna(False)
        & transactions["unit_price"].gt(0).fillna(False)
    )


def customer_order_starts(transactions):
    """Timestamp each identified purchase invoice at its first qualifying line."""
    eligible = (
        purchase_lines(transactions) & present_identifier(transactions["customer_id"])
        & present_identifier(transactions["invoice_no"]) & transactions["invoice_date"].notna()
    )
    return (
        transactions.loc[eligible]
        .groupby(["customer_id", "invoice_no"], as_index=False)["invoice_date"].min()
        .rename(columns={"invoice_date": "order_started_at"})
    )


def customer_features(transactions, orders, cutoff, *, observation_days=90):
    """Summarize customers with a new purchase in the half-open lookback window."""
    cutoff = pd.Timestamp(cutoff)
    if observation_days < 1:
        raise ValueError("observation_days must be positive.")
    start = cutoff - pd.Timedelta(days=observation_days)
    order_history = orders.loc[orders["order_started_at"].lt(cutoff)]
    active_orders = order_history.loc[order_history["order_started_at"].ge(start)].sort_values(
        ["customer_id", "order_started_at", "invoice_no"]
    )
    active_orders = active_orders.assign(
        interval_days=active_orders.groupby("customer_id")["order_started_at"].diff().dt.total_seconds() / 86_400
    )
    features = active_orders.groupby("customer_id").agg(
        frequency_orders=("invoice_no", "size"),
        latest_order_start=("order_started_at", "max"),
        mean_purchase_interval_days=("interval_days", "mean"),
    )
    features["recency_days"] = (cutoff - features.pop("latest_order_start")).dt.total_seconds() / 86_400
    first_order = order_history.groupby("customer_id")["order_started_at"].min().reindex(features.index)
    features["observed_lifetime_days"] = (cutoff - first_order).dt.total_seconds() / 86_400

    current = transactions.loc[
        transactions["customer_id"].isin(features.index)
        & transactions["invoice_date"].ge(start) & transactions["invoice_date"].lt(cutoff)
    ]
    purchases = current.loc[purchase_lines(current)]
    purchase_values = purchases["quantity"] * purchases["unit_price"]
    purchase_stats = purchases.assign(purchase_value=purchase_values).groupby("customer_id").agg(
        monetary_gross=("purchase_value", "sum"),
        product_diversity=("stock_code", "nunique"),
    )
    order_values = purchases.assign(purchase_value=purchase_values).merge(
        active_orders[["customer_id", "invoice_no"]], on=["customer_id", "invoice_no"], how="inner"
    ).groupby("customer_id")["purchase_value"].sum()

    event_stats = current.assign(
        reversal=related_reversals(current), cancelled=current["transaction_type"].eq("cancellation")
    ).groupby("customer_id").agg(
        latest_feature_timestamp=("invoice_date", "max"),
        observed_lines=("transaction_id", "size"),
        reversal_lines=("reversal", "sum"),
        cancelled_lines=("cancelled", "sum"),
    )
    features = features.join(purchase_stats).join(event_stats)
    features["average_order_value"] = order_values / features["frequency_orders"]
    features["reversal_line_rate"] = features.pop("reversal_lines") / features["observed_lines"]
    features["cancellation_line_rate"] = features.pop("cancelled_lines") / features["observed_lines"]
    features["purchase_orders_per_30_days"] = features["frequency_orders"] * 30 / observation_days
    features["has_repeat_purchase"] = features["frequency_orders"].ge(2)
    return features.assign(observation_start=start, cutoff=cutoff).reset_index()


def transaction_features(transactions):
    """Keep anonymous lines and build contemporaneous anomaly inputs without labels."""
    columns = ["transaction_id", "invoice_no", "stock_code", "customer_id", "invoice_date",
               "country", "quantity", "unit_price", "transaction_type"]
    features = transactions[columns].copy()
    features["line_value"] = features["quantity"] * features["unit_price"]
    features["quantity_magnitude"] = features["quantity"].abs()
    features["is_anonymous"] = ~present_identifier(features["customer_id"])
    features["is_cancelled_invoice"] = features["transaction_type"].eq("cancellation")
    return features.join(calendar_features(features["invoice_date"]))


def recommendation_interactions(transactions, coverage_start, coverage_end):
    """Build observed implicit events with product history through the preceding day."""
    dated = transactions["invoice_date"].ge(coverage_start) & transactions["invoice_date"].lt(coverage_end)
    eligible = purchase_lines(transactions) & dated & present_identifier(transactions["stock_code"])
    product_lines = transactions.loc[eligible].copy()
    product_lines["event_day"] = product_lines["invoice_date"].dt.normalize()
    # Aggregate the full product stream, including anonymous purchases. Subtract
    # each day's own units so ties and later events that day never enter features.
    product_days = product_lines.groupby(["stock_code", "event_day"], as_index=False)["quantity"].sum()
    product_days = product_days.sort_values(["stock_code", "event_day"])
    product_days["product_units_before_day"] = (
        product_days.groupby("stock_code")["quantity"].cumsum() - product_days["quantity"]
    )
    keys = ["customer_id", "stock_code", "invoice_no", "invoice_date", "event_day"]
    identified = present_identifier(product_lines["customer_id"]) & present_identifier(product_lines["invoice_no"])
    interactions = (
        product_lines.loc[identified].groupby(keys, as_index=False)["quantity"].sum()
        .rename(columns={"quantity": "interaction_units"})
    )
    interactions["implicit_purchase"] = True
    return interactions.merge(
        product_days[["stock_code", "event_day", "product_units_before_day"]],
        on=["stock_code", "event_day"], validate="many_to_one"
    ).sort_values(["invoice_date", "invoice_no", "customer_id", "stock_code"], ignore_index=True)


def daily_purchase_history(transactions, coverage_start, coverage_end):
    """Calendar-day purchase totals, including anonymous purchases and observed zero days."""
    eligible = (
        purchase_lines(transactions) & transactions["invoice_date"].ge(coverage_start)
        & transactions["invoice_date"].lt(coverage_end)
    )
    lines = transactions.loc[eligible, ["invoice_date", "quantity", "unit_price"]]
    day = lines["invoice_date"].dt.normalize().rename("cutoff")
    totals = lines.assign(gross_sales=lines["quantity"] * lines["unit_price"]).groupby(day).agg(
        gross_sales=("gross_sales", "sum"), purchased_units=("quantity", "sum")
    )
    calendar = pd.date_range(coverage_start, coverage_end - pd.Timedelta(days=1), name="cutoff")
    return totals.reindex(calendar, fill_value=0)


def daily_lag_features(daily):
    """Feature row at midnight uses values only from earlier complete days."""
    dates = daily.index
    if not isinstance(dates, pd.DatetimeIndex) or dates.empty or dates.hasnans:
        raise ValueError("Forecast history requires a nonempty datetime index.")
    expected_dates = pd.date_range(dates[0].normalize(), periods=len(dates), freq="D")
    if not dates.equals(expected_dates):
        raise ValueError("Forecast history must contain one row per consecutive day, ordered at midnight.")
    features = calendar_features(dates.to_series()).drop(columns=["hour"])
    for column in daily:
        previous = daily[column].shift(1)
        for lag in (1, 7, 14, 28):
            features[f"{column}_lag_{lag}"] = daily[column].shift(lag)
        features[f"{column}_mean_7"] = previous.rolling(7).mean()
        features[f"{column}_std_7"] = previous.rolling(7).std()
        features[f"{column}_mean_28"] = previous.rolling(28).mean()
    return features
