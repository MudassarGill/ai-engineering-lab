"""Train and evaluate RetailIQ's 60-day inactivity classifiers chronologically."""

import argparse
from hashlib import file_digest
from pathlib import Path
from time import perf_counter
import warnings

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV
from sklearn.preprocessing import FunctionTransformer, MinMaxScaler, RobustScaler

from src.evaluation.classification_metrics import evaluate_classifier
from src.evaluation.model_comparison import choose_threshold, comparison_table, threshold_table
from src.features.dataset_builder import MODEL_EXCLUSIONS
from .classification_models import classification_models, smote_models


AUDIT = "model_readiness_audit.txt"
REPORT = "phase_09_verification_and_training_report.txt"
SUPPLEMENTAL_REPORT = "phase_09_optional_models_report.txt"
TIME_COLUMNS = ["observation_start", "cutoff", "latest_feature_timestamp", "prediction_end"]
FIXED_EXCLUSIONS = ["purchase_orders_per_30_days", "has_repeat_purchase"]


def load_churn(path, audit_path):
    """Verify that the export matches a passing audit before reading training data."""
    audit_text = Path(audit_path).read_text(encoding="utf-8")
    with Path(path).open("rb") as source:
        checksum = file_digest(source, "sha256").hexdigest()
    if "Audit status: PASS" not in audit_text or f"Churn SHA-256: {checksum}" not in audit_text:
        raise ValueError("A passing audit for this exact churn CSV is required before training.")

    frame = pd.read_csv(path, dtype={"customer_id": "string", "target_churn": "Int8"},
                        parse_dates=TIME_COLUMNS, keep_default_na=False, na_values=[""])
    if (frame[["customer_id", "target_churn", *TIME_COLUMNS]].isna().any().any()
            or frame.duplicated(["customer_id", "cutoff"]).any()
            or not frame["target_churn"].isin([0, 1]).all()
            or not frame["latest_feature_timestamp"].lt(frame["cutoff"]).all()
            or not frame["observation_start"].eq(frame["cutoff"] - pd.Timedelta(days=90)).all()
            or not frame["prediction_end"].eq(frame["cutoff"] + pd.Timedelta(days=60)).all()):
        raise ValueError("Churn keys, targets, or cutoff boundaries failed verification.")
    return frame


def chronological_split(frame):
    """Use full cutoff groups and purge fitting rows whose labels have not matured."""
    cutoffs = sorted(frame["cutoff"].unique())
    if len(cutoffs) < 4:
        raise ValueError("At least four cutoffs are required for train, validation, test, and an inner fold.")
    validation_start, test_start = cutoffs[-2:]
    train = frame.loc[frame["cutoff"].lt(validation_start) & frame["prediction_end"].le(validation_start)]
    validation = frame.loc[frame["cutoff"].eq(validation_start) & frame["prediction_end"].le(test_start)]
    test = frame.loc[frame["cutoff"].eq(test_start)]
    if any(part["target_churn"].nunique() != 2 for part in (train, validation, test)):
        raise ValueError("Each chronological partition must contain both target classes.")
    return tuple(part.reset_index(drop=True) for part in (train, validation, test))


def temporal_folds(training):
    """Yield expanding folds with label maturity enforced inside training."""
    folds = []
    for cutoff in sorted(training["cutoff"].unique())[1:]:
        fit = training["cutoff"].lt(cutoff) & training["prediction_end"].le(cutoff)
        valid = training["cutoff"].eq(cutoff)
        if training.loc[fit, "target_churn"].nunique() == training.loc[valid, "target_churn"].nunique() == 2:
            folds.append((np.flatnonzero(fit), np.flatnonzero(valid)))
    if not folds:
        raise ValueError("There is no maturity-safe cross-validation fold in training.")
    return folds


def model_inputs(frame):
    """Exclude split metadata, identifiers, target, and two deterministic frequency aliases."""
    features = frame.drop(columns=[*MODEL_EXCLUSIONS["churn"], *FIXED_EXCLUSIONS]).astype(float)
    if np.isinf(features.to_numpy()).any():
        raise ValueError("Churn inputs contain an infinite value.")
    return features, frame["target_churn"].astype(int)


def fit_candidate(name, model, training, validation):
    """Fit and capture actual train and validation metrics, elapsed time, and warnings."""
    x_train, y_train = model_inputs(training)
    x_val, y_val = model_inputs(validation)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        start = perf_counter()
        model.fit(x_train, y_train)
        elapsed = perf_counter() - start
        train_metrics, _, _ = evaluate_classifier(model, x_train, y_train)
        val_metrics, scores, probabilities = evaluate_classifier(model, x_val, y_val)
    result = {"model": name, "status": "PASS", "fit_seconds": elapsed,
              "train": train_metrics, "validation": val_metrics, "scores": scores,
              "probabilities": probabilities, "pipeline": model,
              "warnings": sorted({str(item.message) for item in caught})}
    return result


def resample_training(training, *, oversample, seed=42):
    """Balance the fitting frame only, preserving the original validation cohort."""
    groups = list(training.groupby("target_churn"))
    sizes = [len(group) for _, group in groups]
    size = max(sizes) if oversample else min(sizes)
    return pd.concat([group.sample(n=size, replace=len(group) < size, random_state=seed)
                      for _, group in groups]).reset_index(drop=True)


def train_and_evaluate(frame):
    training, validation, test = chronological_split(frame)
    x_train, y_train = model_inputs(training)
    x_val, y_val = model_inputs(validation)
    models, unavailable = classification_models()
    results = [{"model": name, "status": "SKIPPED", "message": error} for name, error in unavailable.items()]
    for name, model in models.items():
        print(f"Training {name}...", flush=True)
        try:
            results.append(fit_candidate(name, model, training, validation))
        except (ValueError, RuntimeError, ArithmeticError) as error:
            results.append({"model": name, "status": "FAIL", "message": f"{type(error).__name__}: {error}"})

    folds = temporal_folds(training)
    logistic = models["Logistic regression"]
    grid = GridSearchCV(clone(logistic), {"model__C": [0.03, 0.2, 1, 5]},
                        scoring="average_precision", cv=folds, n_jobs=1, error_score="raise")
    grid.fit(x_train, y_train)
    forest_space = {"model__max_depth": [4, 7, None], "model__min_samples_leaf": [8, 16, 30]}
    random_search = RandomizedSearchCV(clone(models["Random forest"]), forest_space, n_iter=4,
                                        scoring="average_precision", cv=folds, n_jobs=1,
                                        random_state=42, error_score="raise")
    random_search.fit(x_train, y_train)
    for name, search in (("Logistic regression tuned", grid), ("Random forest tuned", random_search)):
        results.append(fit_candidate(name, clone(search.best_estimator_), training, validation))

    for name, estimator, sample in (
        ("Balanced weights", clone(logistic).set_params(model__class_weight="balanced"), training),
        ("Random oversampling", clone(logistic), resample_training(training, oversample=True)),
        ("Random undersampling", clone(logistic), resample_training(training, oversample=False)),
        ("Min-max scaling", clone(logistic).set_params(scale=MinMaxScaler()), training),
        ("Robust scaling", clone(logistic).set_params(scale=RobustScaler()), training),
        ("Log1p inputs", clone(logistic), training),
    ):
        # The selected inputs are nonnegative. The fixed transform leaves zero
        # unchanged and the later imputer still supplies the interval indicator.
        if name == "Log1p inputs":
            estimator.steps.insert(0, ("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")))
        fit = fit_candidate(name, estimator, sample, validation)
        fit["sensitivity_only"] = True
        results.append(fit)

    table = comparison_table([result for result in results if not result.get("sensitivity_only")])
    winner = next(item for item in results if item["model"] == table.iloc[0]["model"])
    scan = threshold_table(y_val, winner["scores"])
    threshold = float(choose_threshold(scan)["threshold"])
    adjusted_validation, _, _ = evaluate_classifier(winner["pipeline"], x_val, y_val, threshold=threshold)
    permutation = permutation_importance(winner["pipeline"], x_val, y_val, scoring="average_precision",
                                         n_repeats=5, random_state=42, n_jobs=1)
    permutation_scores = pd.Series(permutation.importances_mean, index=x_val.columns).sort_values(ascending=False)

    # Study learning against a single later validation cohort using complete
    # fitting cohorts. These two points are descriptive rather than a CV estimate.
    learning = []
    for cutoff in sorted(training["cutoff"].unique()):
        history = training.loc[training["cutoff"].le(cutoff)]
        result = fit_candidate("learning", clone(winner["pipeline"]), history, validation)
        learning.append({"rows": len(history), "train AP": result["train"]["average_precision"],
                         "validation AP": result["validation"]["average_precision"]})

    refit_source = pd.concat([training, validation], ignore_index=True)
    if not refit_source["prediction_end"].le(test["cutoff"].min()).all():
        raise ValueError("Refit labels were not known at the test cutoff.")
    final_model = clone(winner["pipeline"])
    x_refit, y_refit = model_inputs(refit_source)
    start = perf_counter()
    final_model.fit(x_refit, y_refit)
    refit_seconds = perf_counter() - start
    x_test, y_test = model_inputs(test)
    test_metrics, _, _ = evaluate_classifier(final_model, x_test, y_test, threshold=threshold)
    return {"training": training, "validation": validation, "test": test, "models": results, "table": table,
            "winner": winner, "threshold": threshold, "threshold_table": scan, "permutation": permutation_scores,
            "adjusted_validation": adjusted_validation, "test_metrics": test_metrics, "refit_seconds": refit_seconds,
            "grid": grid, "random_search": random_search, "learning": pd.DataFrame(learning), "folds": folds}


def train_supplemental(frame, report):
    """Fit optional candidates on existing chronological splits without scoring the test set."""
    training, validation, _ = chronological_split(frame)
    models, skipped = classification_models()
    smote, smote_skipped = smote_models()
    candidates = {name: models[name] for name in ("XGBoost", "CatBoost") if name in models}
    candidates.update(smote)
    skipped.update(smote_skipped)

    lines = [
        "RetailIQ | Supplemental Phase 9 churn comparison",
        "PASS: Audited input checksum and chronological split checks.",
        f"Training: {len(training):,} rows. Validation: {len(validation):,} rows.",
        "NOT EXECUTED: Final test scoring. Prior Phase 9 results remain separate.",
        "XGBoost and CatBoost use fixed candidates. SMOTE is a sensitivity experiment",
        "with a matched logistic control and sampling confined to model.fit().",
    ]
    lines.extend(f"SKIPPED {name}: {reason}" for name, reason in skipped.items())
    for name, candidate in candidates.items():
        try:
            result = fit_candidate(name, candidate, training, validation)
        except (ValueError, RuntimeError, TypeError, ArithmeticError) as error:
            lines.append(f"FAIL {name}: {type(error).__name__}: {error}")
            continue

        lines.extend([f"PASS {name}", f"  Pipeline: {candidate!r}",
                      f"  Fit seconds: {result['fit_seconds']:.5f}"])
        for partition in ("train", "validation"):
            metrics = ", ".join(f"{key}={value:.5f}" if isinstance(value, float) else f"{key}={value}"
                                for key, value in result[partition].items())
            lines.append(f"  {partition.capitalize()}: {metrics}")
        lines.append("  Warnings: " + (" | ".join(result["warnings"]) or "none"))
    if not candidates:
        lines.append("NOT EXECUTED: No optional candidates could be loaded.")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    project = Path(__file__).resolve().parents[2]
    parser.add_argument("--source", type=Path, default=project / "data/processed/customer_churn_features.csv")
    parser.add_argument("--reports", type=Path, default=project / "reports")
    parser.add_argument("--supplemental", action="store_true",
                        help="Run only XGBoost, CatBoost, and the SMOTE comparison on train and validation.")
    args = parser.parse_args()
    from src.evaluation.model_comparison import write_training_outputs

    audit_path = args.reports / AUDIT
    report = args.reports / (SUPPLEMENTAL_REPORT if args.supplemental else REPORT)
    try:
        frame = load_churn(args.source, audit_path)
        if args.supplemental:
            train_supplemental(frame, report)
            return
        results = train_and_evaluate(frame)
    except (OSError, ValueError, RuntimeError, ArithmeticError) as error:
        audit = audit_path.read_text(encoding="utf-8") if audit_path.is_file() else "Audit report missing."
        report.write_text(
            f"FAIL: Phase 9 could not complete.\n{type(error).__name__}: {error}\n\n"
            f"NOT EXECUTED: final results were not collected.\n\n{audit}", encoding="utf-8"
        )
        raise
    write_training_outputs(frame, results, audit_path, report)
    print(results["table"].to_string(index=False))
    print(f"Selected {results['winner']['model']}; test AP {results['test_metrics']['average_precision']:.4f}")


if __name__ == "__main__":
    main()
