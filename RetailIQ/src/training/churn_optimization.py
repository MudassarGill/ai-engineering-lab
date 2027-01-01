"""Reusable point-in-time features and local artifacts for the churn notebook."""

from pathlib import Path
from tempfile import NamedTemporaryFile

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.utils.validation import check_is_fitted

from src.features.feature_engineering import customer_order_starts, purchase_lines, related_reversals


LOOKBACKS = (7, 14, 30, 60, 90)


def historical_features(transactions, cohorts):
    """Add 90-day behavior features as of each existing customer/cutoff key."""
    keys = cohorts.set_index(["customer_id", "cutoff"], verify_integrity=True).reset_index()
    prefix = transactions.loc[transactions["invoice_date"].lt(keys["cutoff"].max())]
    orders = customer_order_starts(prefix)
    snapshots = []
    for cutoff, group in keys.groupby("cutoff", sort=True):
        customers = group.set_index("customer_id").index
        start = cutoff - pd.Timedelta(days=90)
        history = prefix.loc[prefix["invoice_date"].ge(start) & prefix["invoice_date"].lt(cutoff)
                             & prefix["customer_id"].isin(customers)]
        starts = orders.loc[orders["order_started_at"].ge(start) & orders["order_started_at"].lt(cutoff)
                            & orders["customer_id"].isin(customers)]
        starts = starts.sort_values(["customer_id", "order_started_at", "invoice_no"])
        purchases = history.loc[purchase_lines(history)].copy()
        purchases["purchase_value"] = purchases["quantity"] * purchases["unit_price"]
        features = pd.DataFrame(index=customers)
        for days in LOOKBACKS:
            recent = starts["order_started_at"].ge(cutoff - pd.Timedelta(days=days))
            features[f"orders_{days}d"] = starts.loc[recent].groupby("customer_id").size().reindex(customers, fill_value=0)
        frequency = group.set_index("customer_id")["frequency_orders"].reindex(customers)
        if not np.array_equal(features.pop("orders_90d"), frequency):
            raise ValueError("Historical order counts disagree with the audited 90-day feature.")
        recent_purchase = purchases["invoice_date"].ge(cutoff - pd.Timedelta(days=30))
        total_spend = purchases.groupby("customer_id")["purchase_value"].sum().reindex(customers, fill_value=0).astype(float)
        audited_spend = group.set_index("customer_id")["monetary_gross"].reindex(customers).to_numpy(dtype=float)
        np.testing.assert_allclose(total_spend, audited_spend, rtol=1e-10, atol=1e-9)
        spend_30 = purchases.loc[recent_purchase].groupby("customer_id")["purchase_value"].sum().reindex(customers, fill_value=0).astype(float)
        features["spend_30d"] = spend_30
        features["recent_spend_share"] = spend_30 / total_spend.where(total_spend.gt(0))
        features["spend_rate_change"] = spend_30 / 30 - (total_spend - spend_30) / 60
        features["order_rate_change"] = features["orders_30d"] / 30 - (frequency - features["orders_30d"]) / 60
        features["recent_order_share"] = features["orders_30d"] / frequency

        intervals = starts.groupby("customer_id")["order_started_at"].diff().dt.total_seconds() / 86_400
        features["purchase_interval_std_days"] = intervals.groupby(starts["customer_id"]).std().reindex(customers)
        features["active_purchase_days"] = starts["order_started_at"].dt.normalize().groupby(starts["customer_id"]).nunique().reindex(customers, fill_value=0)
        features["products_30d"] = purchases.loc[recent_purchase].groupby("customer_id")["stock_code"].nunique().reindex(customers, fill_value=0)
        recent_events = history.loc[history["invoice_date"].ge(cutoff - pd.Timedelta(days=30))]
        features["reversal_lines_30d"] = related_reversals(recent_events).groupby(recent_events["customer_id"]).sum().reindex(customers, fill_value=0)
        features["cancellation_lines_30d"] = recent_events["transaction_type"].eq("cancellation").groupby(recent_events["customer_id"]).sum().reindex(customers, fill_value=0)
        recency = group.set_index("customer_id")["recency_days"].reindex(customers)
        features["frequency_recency_interaction"] = frequency / (1 + recency)
        snapshots.append(features.assign(cutoff=cutoff).reset_index())
    added = pd.concat(snapshots, ignore_index=True).set_index(["customer_id", "cutoff"])
    aligned = added.reindex(cohorts.set_index(["customer_id", "cutoff"]).index).set_axis(cohorts.index)
    if np.isinf(aligned.to_numpy(dtype=float)).any():
        raise ValueError("Engineered features unexpectedly contain an infinite value.")
    return aligned.astype(float)


def signed_log(values):
    """Compress heavy tails without discarding zeros or the sign of growth measures."""
    return np.sign(values) * np.log1p(np.abs(values))


class CorrelationPruner(TransformerMixin, BaseEstimator):
    """Keep the first feature in a highly correlated pair within each fitting fold."""

    def __init__(self, *, threshold=0.95):
        self.threshold = threshold

    def fit(self, frame, y=None):
        self.feature_names_in_ = np.asarray(frame.columns, dtype=object)
        self.n_features_in_ = frame.shape[1]
        correlations = frame.corr(method="spearman").abs()
        keep = []
        for column in frame.columns:
            if not correlations.loc[column, keep].ge(self.threshold).any():
                keep.append(column)
        self.support_ = frame.columns.isin(keep)
        return self

    def transform(self, frame):
        check_is_fitted(self)
        return frame.loc[:, self.get_feature_names_out()]

    def get_feature_names_out(self, input_features=None):
        check_is_fitted(self)
        return self.feature_names_in_[self.support_]


class FittedEnsemble:
    """Combine fitted members with explicit input schemas and optional chronological blender."""

    def __init__(self, members, *, mode="soft", weights=None, blender=None):
        self.members = members
        self.mode = mode
        self.weights = weights
        self.blender = blender

    def member_probabilities(self, frame):
        return pd.DataFrame({name: estimator.predict_proba(frame.loc[:, columns])[:, 1]
                             for name, estimator, columns in self.members}, index=frame.index)

    def scores(self, frame):
        probabilities = self.member_probabilities(frame)
        if self.blender is not None:
            return self.blender.predict_proba(probabilities)[:, 1], True
        if self.mode == "hard":
            return np.average(probabilities.ge(0.5), axis=1, weights=self.weights), False
        return np.average(probabilities, axis=1, weights=self.weights), True


def positive_scores(estimator, frame):
    """Return probability or hard-vote share with a flag for probability metrics."""
    if isinstance(estimator, FittedEnsemble):
        return estimator.scores(frame)
    return estimator.predict_proba(frame)[:, 1], True


def predict_artifact(artifact, frame):
    """Use the saved feature ordering and cutoff without fitting any transformer."""
    columns = artifact["feature_names"]
    if not frame.columns.is_unique or set(columns).difference(frame.columns):
        raise ValueError("Inference input is missing saved feature columns or has duplicate names.")
    ordered = frame.loc[:, columns].astype(float)
    if np.isinf(ordered.to_numpy()).any():
        raise ValueError("Inference input contains infinity.")
    scores, _ = positive_scores(artifact["estimator"], ordered)
    return pd.DataFrame({"score": scores, "prediction": (scores >= artifact["threshold"]).astype(int)}, index=frame.index)


def save_artifact(artifact, path):
    """Atomically save a local trusted joblib artifact after a complete write."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        joblib.dump(artifact, temporary_path, compress=3)
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return path
