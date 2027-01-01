"""Validation-only comparison, threshold scanning, and churn plots."""

import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve

from src.preprocessing.data_preprocessing import save_figure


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


def training_figures(results, directory):
    """Create actual validation and final test figures after model selection."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    directory.mkdir(parents=True, exist_ok=True)
    paths = []

    def save(figure, suffix):
        paths.append(save_figure(figure, directory, f"09_churn_{suffix}.png"))
        plt.close(figure)

    validation = results["validation"]
    training = results["training"]
    group = pd.concat([training, validation, results["test"]])
    counts = pd.crosstab(group["cutoff"].dt.date, group["target_churn"]).rename(columns={0: "Active", 1: "Inactive"})
    figure, axis = plt.subplots(figsize=(8, 4), layout="constrained")
    counts.plot.bar(ax=axis, rot=20)
    axis.set(title="Observed 60-day inactivity classes by cutoff", xlabel="Cutoff", ylabel="Customer snapshots")
    axis.legend(title="Observed outcome")
    save(figure, "target_distribution")

    from src.training.churn_training import model_inputs
    inputs, target = model_inputs(training)
    figure, axes = plt.subplots(2, 2, figsize=(9, 6), layout="constrained")
    for axis, column in zip(axes.flat, ["recency_days", "frequency_orders", "monetary_gross", "mean_purchase_interval_days"]):
        axis.hist(np.log1p(inputs[column].dropna()), bins=35)
        axis.set(title=column.replace("_", " ").capitalize(), xlabel=f"log1p({column})", ylabel="Training snapshots")
    save(figure, "feature_distributions")

    features = inputs.corr(method="spearman")
    figure, axis = plt.subplots(figsize=(8, 6), layout="constrained")
    image = axis.imshow(features, cmap="coolwarm", vmin=-1, vmax=1)
    axis.set(title="Training feature associations", xlabel="Feature", ylabel="Feature",
             xticks=range(len(features)), yticks=range(len(features)))
    axis.set_xticklabels(features.columns, rotation=45, ha="right")
    axis.set_yticklabels(features.columns)
    figure.colorbar(image, ax=axis, label="Spearman correlation")
    save(figure, "feature_correlation")

    valid_results = [item for item in results["models"] if item["status"] == "PASS" and not item.get("sensitivity_only")]
    figure, axes = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    for item in valid_results:
        fpr, tpr, _ = roc_curve(validation["target_churn"], item["scores"])
        precision, recall, _ = precision_recall_curve(validation["target_churn"], item["scores"])
        axes[0].plot(fpr, tpr, label=item["model"])
        axes[1].plot(recall, precision, label=item["model"])
    axes[0].plot([0, 1], [0, 1], "--", color="grey", label="Chance")
    axes[1].axhline(validation["target_churn"].mean(), linestyle="--", color="grey", label="Prevalence")
    axes[0].set(title="Validation ROC curves", xlabel="False positive rate", ylabel="True positive rate")
    axes[1].set(title="Validation precision–recall curves", xlabel="Recall", ylabel="Precision")
    axes[1].legend(fontsize=7, loc="lower left")
    save(figure, "validation_curves_roc_pr")

    compare = pd.DataFrame({item["model"]: {"Training AP": item["train"]["average_precision"],
                           "Validation AP": item["validation"]["average_precision"]} for item in valid_results}).T
    figure, axis = plt.subplots(figsize=(9, 5), layout="constrained")
    compare.sort_values("Validation AP").plot.barh(ax=axis)
    axis.set(title="Churn model comparison by average precision", xlabel="Average precision", ylabel="Classifier")
    save(figure, "model_comparison")

    figure, axes = plt.subplots(1, 2, figsize=(9, 4), layout="constrained")
    for axis, title, metrics in zip(axes, ["Validation", "Final test"],
                                    [results["adjusted_validation"], results["test_metrics"]]):
        matrix = [[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]]
        axis.imshow(matrix, cmap="Blues")
        axis.set(title=f"{title} confusion matrix", xlabel="Predicted outcome", ylabel="Observed outcome", xticks=[0, 1], yticks=[0, 1])
        axis.set_xticklabels(["Active", "Inactive"])
        axis.set_yticklabels(["Active", "Inactive"])
        for i in range(2):
            for j in range(2):
                axis.text(j, i, f"{matrix[i][j]:,}", ha="center", va="center",
                          color="white" if matrix[i][j] > max(map(max, matrix)) * .55 else "black")
    save(figure, "confusion_matrices")

    figure, axis = plt.subplots(figsize=(8, 4), layout="constrained")
    results["threshold_table"].set_index("threshold").plot(ax=axis)
    axis.axvline(results["threshold"], linestyle="--", color="grey", label="Selected threshold")
    axis.set(title="Validation decision threshold trade-offs", xlabel="Classifier score threshold", ylabel="Metric")
    axis.legend()
    save(figure, "threshold_tradeoffs")

    figure, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    results["learning"].set_index("rows").plot(ax=axes[0], marker="o")
    grid = results["grid"].cv_results_
    axes[1].plot([p["model__C"] for p in grid["params"]], grid["mean_test_score"], marker="o")
    axes[0].set(title="Learning curve on expanding cohorts", xlabel="Training snapshots", ylabel="Average precision")
    axes[1].set(title="Logistic C on the inner temporal fold", xlabel="C (log scale)", ylabel="Fold validation AP", xscale="log")
    save(figure, "learning_and_validation_curves")

    figure, axis = plt.subplots(figsize=(9, 5), layout="constrained")
    results["permutation"].sort_values().plot.barh(ax=axis)
    axis.set(title="Selected model permutation importance on validation", xlabel="Mean AP decrease after permutation", ylabel="Input feature")
    save(figure, "permutation_importance")

    logistic = next((item for item in valid_results if item["model"] == "Logistic regression"), None)
    if logistic:
        estimator = logistic["pipeline"]
        names = estimator[:-1].get_feature_names_out()
        coefficients = pd.Series(estimator.named_steps["model"].coef_[0], index=names).sort_values()
        figure, axis = plt.subplots(figsize=(9, 5), layout="constrained")
        coefficients.plot.barh(ax=axis)
        axis.set(title="Standardized logistic regression coefficients", xlabel="Change in fitted log odds per scaled unit", ylabel="Input feature")
        save(figure, "logistic_coefficients")
    forest = next((item for item in valid_results if item["model"] == "Random forest"), None)
    if forest:
        estimator = forest["pipeline"]
        names = estimator[:-1].get_feature_names_out()
        importances = pd.Series(estimator.named_steps["model"].feature_importances_, index=names).sort_values()
        figure, axis = plt.subplots(figsize=(9, 5), layout="constrained")
        importances.plot.barh(ax=axis)
        axis.set(title="Random forest training impurity importances", xlabel="Fraction of impurity reduction", ylabel="Input feature")
        save(figure, "tree_importance")
    return paths


def write_training_outputs(frame, results, audit_path, report_path):
    """Write self-contained results before attempting figure generation."""
    from src.training.churn_training import model_inputs

    winner = results["winner"]
    inputs, _ = model_inputs(results["training"])
    lines = ["RetailIQ | Phase 9 verification and training report", "Report date: 2027-01-01 (Asia/Karachi)",
             "Status: PASS for supervised churn training and single chronological holdout evaluation.",
             "", audit_path.read_text(encoding="utf-8"), "", "D. Churn modeling protocol and results",
             "Input columns: " + ", ".join(inputs.columns),
             "Excluded identifiers, cutoff/window stamps, observed outcome, and two deterministic frequency aliases "
             "(purchase_orders_per_30_days and has_repeat_purchase). All modeled columns are numeric.",
             f"Full audited churn frame: {frame.shape}. Missing cells: {frame.isna().sum().loc[lambda s: s.gt(0)].to_dict()}.",
             "Review the prior-phase section above for the exact cohort dates and target maturity. Final refit used matured train and validation labels."]
    for name in ("training", "validation", "test"):
        data = results[name]
        lines.append(f"{name}: cutoff(s) {', '.join(str(d.date()) for d in sorted(data['cutoff'].unique()))}; "
                     f"n={len(data):,}, inactive={data['target_churn'].sum():,}, active={data['target_churn'].eq(0).sum():,}, "
                     f"last label maturity {data['prediction_end'].max().date()}.")
    lines += ["", "Model attempts. AP is average precision, distinct from trapezoidal PR-AUC. "
              "Log loss is available only for model probabilities. Precision/recall/F1 use each model's default threshold here."]

    def metrics_text(metrics):
        return ", ".join(f"{name}={value:.5f}" if isinstance(value, float) else f"{name}={value}"
                         for name, value in metrics.items())

    for row in results["models"]:
        lines.append(f"{row['status']} {row['model']}" + (" (sensitivity only)" if row.get("sensitivity_only") else ""))
        if row["status"] != "PASS":
            lines.append("  " + row["message"])
            continue
        lines.extend([f"  Pipeline and parameters: {row['pipeline']!r}", f"  Fit seconds: {row['fit_seconds']:.5f}",
                      "  Train: " + metrics_text(row["train"]), "  Validation: " + metrics_text(row["validation"]),
                      "  Warnings: " + (" | ".join(row["warnings"]) or "none")])
    lines += ["", "E. Optimization and selection",
              f"Inner maturity-safe temporal folds: {len(results['folds'])}; selection objective: average precision.",
              "Logistic grid: " + str(results["grid"].param_grid) + f". Winner {results['grid'].best_params_}; fold AP {results['grid'].best_score_:.5f}.",
              "Forest randomized search (4 seeded trials): " + str(results["random_search"].param_distributions) +
              f". Winner {results['random_search'].best_params_}; fold AP {results['random_search'].best_score_:.5f}.",
              "Selection used June validation AP, then balanced accuracy and fit time. Threshold was picked on June F1 "
              "with a recall tie-break; the choice gives precision and recall equal weight before business costs are known.",
              "SMOTE: NOT EXECUTED in the main comparison. Use the supplemental run for a matched comparison. "
              "Weighting, random resampling, scaling, and log1p were sensitivity checks on fitting rows only.",
              results["table"][["model", "average_precision", "roc_auc", "balanced_accuracy", "f1", "fit_seconds"]].to_string(index=False),
              "", "F. Final results",
              f"Selected {winner['model']} by validation AP {winner['validation']['average_precision']:.5f}. "
              f"Validation default F1 {winner['validation']['f1']:.5f}; adjusted threshold {results['threshold']:.7f}.",
              "Adjusted validation: " + metrics_text(results["adjusted_validation"]),
              "Untouched August test: " + metrics_text(results["test_metrics"]),
              f"Final refit seconds: {results['refit_seconds']:.5f}.",
              "Validation-only permutation importance (AP decrease): " + results["permutation"].round(6).to_string(),
              "True positive: correctly flags 60-day inactivity. False positive: flags a customer who purchases. "
              "False negative: misses an inactive customer. True negative: correctly leaves an active customer unflagged.",
              "The next deployment decision requires outreach costs, calibration on more periods, and an agreed treatment threshold. "
              "A refit can shift the score distribution, so the transferred June threshold may need fresh validation. "
              "Repeated customers make this a warm-start evaluation. One later cohort does not establish stability or causal effects.",
              "", "G. Project status",
              "PASS Phase 9 training and chronological test evaluation. Phase 10 and later were not executed. "
              "No production model was saved and no PostgreSQL data was written.",
              "Created notebooks/07_supervised_learning_churn.ipynb, src/training/churn_training.py, "
              "src/training/classification_models.py, src/evaluation/classification_metrics.py, "
              "src/evaluation/model_comparison.py, and this report. Audit corrections are described in section A."]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        paths = training_figures(results, report_path.parent / "figures")
    except Exception as error:
        with report_path.open("a", encoding="utf-8") as report:
            report.write(f"WARNING: Plot rendering failed: {type(error).__name__}: {error}\n")
        raise
    with report_path.open("a", encoding="utf-8") as report:
        report.write("Generated figures:\n" + "\n".join(f"- figures/{path.name}" for path in paths) + "\n")
        learning = results["learning"]
        validation = results["adjusted_validation"]
        test = results["test_metrics"]
        associations = inputs.corr(method="spearman")
        feature_name = results["permutation"].idxmax()
        report.write(
            "\nFigure interpretation\n"
            f"- Target distribution: training inactivity is {results['training']['target_churn'].mean():.1%}, "
            f"compared with {results['test']['target_churn'].mean():.1%} in the test cohort.\n"
            f"- Feature distributions and correlation: recency median {inputs['recency_days'].median():.2f} days, "
            f"and frequency/gross spend Spearman association {associations.loc['frequency_orders', 'monetary_gross']:.3f}.\n"
            f"- Model comparison and ROC/PR curves: the winner had validation AP {validation['average_precision']:.3f} "
            f"versus the prevalence reference {results['validation']['target_churn'].mean():.3f}.\n"
            f"- Threshold and confusion matrices: at {results['threshold']:.3f}, June recall was {validation['recall']:.1%}. "
            f"August recall was {test['recall']:.1%}, with {test['fp']:,} false positives.\n"
            f"- Learning and validation curves: validation AP went from {learning.iloc[0]['validation AP']:.3f} "
            f"to {learning.iloc[-1]['validation AP']:.3f} as a second eligible cohort was added; "
            f"the best logistic C on the sole inner fold was {results['grid'].best_params_['model__C']}.\n"
            f"- Permutation importance: {feature_name} had the largest mean validation AP decrease "
            f"({results['permutation'].max():.3f}). Coefficient and impurity plots reflect different fitted models.\n"
        )
