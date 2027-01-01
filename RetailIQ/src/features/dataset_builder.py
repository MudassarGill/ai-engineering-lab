"""Build, check, and export the five RetailIQ Phase 8 datasets."""

import argparse
from pathlib import Path

import pandas as pd

from src.preprocessing.data_cleaning import load_cleaned_transactions, save_cleaned_transactions

from .feature_engineering import (
    customer_features,
    customer_order_starts,
    daily_purchase_history,
    recommendation_interactions,
    transaction_features,
)
from .target_engineering import build_churn_targets, build_forecast_targets, complete_day_coverage


FILENAMES = {
    "churn": "customer_churn_features.csv",
    "segmentation": "customer_segmentation_features.csv",
    "anomaly": "transaction_anomaly_features.csv",
    "forecasting": "sales_demand_forecasting_features.csv",
    "recommendation": "recommendation_interactions.csv",
}
KEYS = {
    "churn": ["customer_id", "cutoff"],
    "segmentation": ["customer_id"],
    "anomaly": ["transaction_id"],
    "forecasting": ["cutoff"],
    "recommendation": ["customer_id", "stock_code", "invoice_no", "invoice_date"],
}
MODEL_EXCLUSIONS = {
    "churn": ["customer_id", "observation_start", "cutoff", "prediction_end",
              "latest_feature_timestamp", "target_churn"],
    "segmentation": ["customer_id", "observation_start", "cutoff", "latest_feature_timestamp"],
    "anomaly": ["transaction_id", "invoice_no", "stock_code", "customer_id", "invoice_date",
                "transaction_type", "is_cancelled_invoice"],
    "forecasting": ["cutoff", "prediction_end", "target_gross_sales", "target_units"],
    "recommendation": ["customer_id", "stock_code", "invoice_no", "invoice_date", "event_day",
                       "implicit_purchase", "interaction_units"],
}


def build_datasets(transactions):
    """Build all tasks using the same validated snapshot and dataset definitions."""
    start, end = complete_day_coverage(transactions)
    orders = customer_order_starts(transactions)
    daily = daily_purchase_history(transactions, start, end)
    datasets = {
        "churn": build_churn_targets(transactions, orders, start, end),
        "segmentation": customer_features(transactions, orders, end),
        "anomaly": transaction_features(transactions),
        "forecasting": build_forecast_targets(daily),
        "recommendation": recommendation_interactions(transactions, start, end),
    }
    validate_datasets(datasets, transactions, start, end)
    return datasets


def validate_datasets(datasets, transactions, coverage_start, coverage_end):
    """Check keys, finite values, event coverage, and target/feature boundaries."""
    for name, keys in KEYS.items():
        frame = datasets[name]
        if frame.empty or frame[keys].isna().any().any() or frame.duplicated(keys).any():
            raise ValueError(f"{name} has no data or invalid observation keys.")
        if not set(MODEL_EXCLUSIONS[name]).issubset(frame.columns) or not frame.columns.is_unique:
            raise ValueError(f"{name} has an unexpected feature schema.")
        if frame.select_dtypes("number").isin([float("inf"), float("-inf")]).any().any():
            raise ValueError(f"{name} contains infinite values.")

    for name in ("churn", "segmentation"):
        frame = datasets[name]
        correct_history = (
            frame["observation_start"].ge(coverage_start)
            & frame["latest_feature_timestamp"].ge(frame["observation_start"])
            & frame["latest_feature_timestamp"].lt(frame["cutoff"])
            & frame["cutoff"].le(coverage_end)
        )
        required = frame.columns.drop("mean_purchase_interval_days")
        if frame[required].isna().any().any() or not correct_history.all():
            raise ValueError(f"Invalid data or history boundaries in {name}.")
        if not frame["mean_purchase_interval_days"].isna().equals(frame["frequency_orders"].eq(1)):
            raise ValueError(f"{name} has purchase intervals inconsistent with order frequency.")

    churn = datasets["churn"]
    if not (churn["target_churn"].isin([0, 1]).all()
            and churn["prediction_end"].gt(churn["cutoff"]).all()
            and churn["prediction_end"].le(coverage_end).all()):
        raise ValueError("Churn targets are invalid or right-censored.")

    anomaly = datasets["anomaly"]
    if not anomaly["transaction_id"].equals(transactions["transaction_id"]):
        raise ValueError("The anomaly dataset must preserve every source transaction.")

    forecast = datasets["forecasting"]
    forecast_columns = ["target_gross_sales", "target_units"]
    if not (forecast["cutoff"].ge(coverage_start + pd.Timedelta(days=28)).all()
            and forecast["prediction_end"].eq(forecast["cutoff"] + pd.Timedelta(days=1)).all()
            and forecast["prediction_end"].le(coverage_end).all()
            and forecast[forecast_columns].ge(0).all().all()
            and not forecast.isna().any().any()):
        raise ValueError("Invalid forecast targets, dates, or trailing history.")
    expected_forecast = build_forecast_targets(
        daily_purchase_history(transactions, coverage_start, coverage_end)
    )
    if not forecast.equals(expected_forecast):
        raise ValueError("Forecast dates, targets, or historical features disagree with the daily source.")

    recommendation = datasets["recommendation"]
    if not (recommendation["invoice_date"].ge(coverage_start).all()
            and recommendation["invoice_date"].lt(coverage_end).all()
            and recommendation["event_day"].eq(recommendation["invoice_date"].dt.normalize()).all()
            and recommendation["interaction_units"].gt(0).all()
            and recommendation["product_units_before_day"].ge(0).all()
            and recommendation["implicit_purchase"].all()):
        raise ValueError("Invalid recommendation event or history values.")


def dataset_summary(datasets):
    """Summarize rows, columns, unique keys, and missing cells for the saved datasets."""
    return pd.DataFrame.from_dict({
        name: {"Rows": len(frame), "Columns": frame.shape[1],
               "Duplicate keys": int(frame.duplicated(KEYS[name]).sum()),
               "Missing cells": int(frame.isna().sum().sum())}
        for name, frame in datasets.items()
    }, orient="index")


def save_datasets(datasets, directory):
    """Write each validated frame to its Phase 8 CSV and return the paths."""
    directory = Path(directory)
    paths = {name: directory / filename for name, filename in FILENAMES.items()}
    for name, path in paths.items():
        save_cleaned_transactions(datasets[name], path)
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    directory = Path(__file__).resolve().parents[2] / "data" / "processed"
    parser.add_argument("--source", type=Path, default=directory / "cleaned_transactions.csv")
    parser.add_argument("--output-dir", type=Path, default=directory)
    args = parser.parse_args()
    datasets = build_datasets(load_cleaned_transactions(args.source))
    save_datasets(datasets, args.output_dir)
    print(dataset_summary(datasets).to_string())


if __name__ == "__main__":
    main()
