"""Validation-only metrics, threshold curves, and paired comparison for churn."""

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from src.evaluation.classification_metrics import score_metrics


def error_cases(cohort, scores, threshold):
    """Keep validation keys and classify each decision without exposing model inputs."""
    result = cohort[["customer_id", "cutoff", "target_churn", "recency_days", "frequency_orders",
                     "monetary_gross"]].copy()
    result["score"] = np.asarray(scores)
    actual = result["target_churn"].eq(1).to_numpy(dtype=bool)
    positive = result["score"].ge(threshold).to_numpy()
    result["outcome"] = np.select([actual & positive, actual & ~positive, ~actual & positive],
                                  ["True positive", "False negative", "False positive"], default="True negative")
    result["frequency_group"] = np.where(result["frequency_orders"].eq(1), "One order", "Repeat orders")
    return result


def threshold_profile(target, scores, *, probabilities):
    """Evaluate all distinct scores and the all-negative endpoint on one validation cohort."""
    scores = np.asarray(scores, dtype=float)
    thresholds, inverse = np.unique(scores, return_inverse=True)
    labels = np.asarray(target, dtype=int)
    positive_counts = np.bincount(inverse, weights=labels)
    total_counts = np.bincount(inverse)
    tp = np.r_[positive_counts[::-1].cumsum()[::-1], 0]
    fp = np.r_[(total_counts - positive_counts)[::-1].cumsum()[::-1], 0]
    positives, negatives = labels.sum(), len(labels) - labels.sum()
    if not positives or not negatives:
        raise ValueError("Threshold profiling requires both outcome classes.")
    precision = np.divide(tp, tp + fp, out=np.zeros_like(tp), where=tp + fp > 0)
    recall, specificity = tp / positives, (negatives - fp) / negatives
    f1 = np.divide(2 * precision * recall, precision + recall, out=np.zeros_like(tp), where=precision + recall > 0)
    ranking = score_metrics(labels, scores, probabilities=probabilities, threshold=0.5)
    return pd.DataFrame({
        "threshold": np.r_[thresholds, np.nextafter(thresholds[-1], np.inf)],
        "accuracy": (tp + negatives - fp) / len(labels), "precision": precision,
        "recall": recall, "f1": f1, "specificity": specificity,
        "balanced_accuracy": (recall + specificity) / 2,
        "average_precision": ranking["average_precision"], "roc_auc": ranking["roc_auc"],
    })


def select_operating_point(profile, *, minimum_recall=0.60, minimum_specificity=0.60):
    """Maximize accuracy subject to detecting both active and inactive customers."""
    eligible = profile.loc[profile["recall"].ge(minimum_recall) & profile["specificity"].ge(minimum_specificity)]
    ranking = ["accuracy", "balanced_accuracy", "f1"]
    if eligible.empty:
        eligible = profile.assign(worst_class=profile[["recall", "specificity"]].min(axis=1))
        ranking = ["worst_class", "balanced_accuracy", "f1"]
    return eligible.sort_values(ranking, ascending=False).iloc[0]


def paired_ap_interval(target, challenger, benchmark, *, resamples=500, seed=42):
    """Bootstrap within one validation snapshot; this does not measure time drift."""
    target, challenger, benchmark = map(np.asarray, (target, challenger, benchmark))
    rng = np.random.default_rng(seed)
    differences = []
    for _ in range(resamples):
        rows = rng.integers(len(target), size=len(target))
        if np.unique(target[rows]).size == 2:
            differences.append(average_precision_score(target[rows], challenger[rows])
                               - average_precision_score(target[rows], benchmark[rows]))
    low, high = np.quantile(differences, [0.025, 0.975])
    return float(low), float(high)


def prediction_importance(score_function, inputs, target, *, repeats=3, seed=42):
    """Score column permutations for an already fitted pipeline or voting blend."""
    rng = np.random.default_rng(seed)
    reference = average_precision_score(target, score_function(inputs))
    working = inputs.copy()
    ranking = {}
    for name in inputs:
        original = inputs[name].to_numpy(copy=True)
        reductions = []
        for _ in range(repeats):
            working[name] = rng.permutation(original)
            reductions.append(reference - average_precision_score(target, score_function(working)))
        ranking[name] = float(np.mean(reductions))
        working[name] = original
    return pd.Series(ranking, name="Mean AP reduction")
