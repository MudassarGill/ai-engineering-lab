"""Report binary inactivity results for probability and margin-based estimators."""

from time import perf_counter

import numpy as np
from sklearn.metrics import (
    accuracy_score, average_precision_score, balanced_accuracy_score, confusion_matrix,
    f1_score, log_loss, precision_score, recall_score, roc_auc_score,
)


def classifier_scores(model, inputs):
    """Return positive-class scores and whether they represent probabilities."""
    if hasattr(model, "predict_proba"):
        return model.predict_proba(inputs)[:, 1], True
    return model.decision_function(inputs), False


def score_metrics(target, scores, *, probabilities, threshold=None):
    """Measure discrimination and threshold behavior with the positive class set to 1."""
    if threshold is None:
        threshold = 0.5 if probabilities else 0.0
    prediction = np.asarray(scores) >= threshold
    tn, fp, fn, tp = confusion_matrix(target, prediction, labels=[0, 1]).ravel()
    return {
        "accuracy": accuracy_score(target, prediction),
        "precision": precision_score(target, prediction, zero_division=0),
        "recall": recall_score(target, prediction, zero_division=0),
        "f1": f1_score(target, prediction, zero_division=0),
        "specificity": float(tn / (tn + fp)) if tn + fp else None,
        "balanced_accuracy": balanced_accuracy_score(target, prediction),
        "roc_auc": roc_auc_score(target, scores),
        "average_precision": average_precision_score(target, scores),
        "log_loss": log_loss(target, scores, labels=[0, 1]) if probabilities else None,
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }


def evaluate_classifier(model, inputs, target, *, threshold=None):
    start = perf_counter()
    scores, probabilities = classifier_scores(model, inputs)
    seconds = perf_counter() - start
    metrics = score_metrics(target, scores, probabilities=probabilities, threshold=threshold)
    return metrics | {"predict_seconds": seconds}, scores, probabilities
