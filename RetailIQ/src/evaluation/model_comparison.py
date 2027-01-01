"""Validation-only comparison, threshold scanning, and churn plots."""

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve


def comparison_table(results):
    """Rank by validation average precision, followed by balanced accuracy and fit time."""
    records = [{"model": result["model"], "fit_seconds": result["fit_seconds"],
                **result["validation"]} for result in results if result["status"] == "PASS"]
    return pd.DataFrame(records).sort_values(
        ["average_precision", "balanced_accuracy", "fit_seconds", "model"],
        ascending=[False, False, True, True],
    ).reset_index(drop=True)


def threshold_table(target, scores):
    """Compute validation precision, recall, and F1 at observed score thresholds."""
    precision, recall, thresholds = precision_recall_curve(target, scores)
    precision, recall = precision[:-1], recall[:-1]
    denominator = precision + recall
    f1 = np.divide(2 * precision * recall, denominator, out=np.zeros_like(denominator), where=denominator != 0)
    return pd.DataFrame({"threshold": thresholds, "precision": precision, "recall": recall, "f1": f1})


def choose_threshold(table):
    """Maximize validation F1, using higher recall then precision to break ties."""
    return table.sort_values(["f1", "recall", "precision", "threshold"], ascending=False).iloc[0]
