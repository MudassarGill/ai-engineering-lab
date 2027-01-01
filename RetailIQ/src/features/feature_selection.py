"""Training-only feature diagnostics and educational selector comparisons."""

import pandas as pd
from sklearn.feature_selection import (
    RFE,
    SequentialFeatureSelector,
    VarianceThreshold,
    chi2,
    f_classif,
    mutual_info_classif,
)


def correlation_candidates(training_features, *, threshold=0.9, method="spearman"):
    """Report highly correlated training feature pairs without dropping any columns."""
    if not 0 < threshold <= 1:
        raise ValueError("threshold must be greater than zero and at most one.")
    correlations = training_features.corr(method=method, numeric_only=True)
    return pd.DataFrame([
        (left, right, correlations.loc[left, right])
        for index, left in enumerate(correlations.columns)
        for right in correlations.columns[index + 1:]
        if abs(correlations.loc[left, right]) >= threshold
    ], columns=["Feature A", "Feature B", "Correlation"])


def variance_scores(training_features):
    """Return population variances, including zero for constant inputs."""
    return training_features.var(ddof=0).rename("Variance")


def variance_selection(training_features, *, threshold=0.0):
    """Fit variance filtering on training inputs and return the retained names."""
    selector = VarianceThreshold(threshold=threshold).fit(training_features)
    return training_features.columns[selector.get_support()].tolist()


def chi_square_scores(training_counts, training_target):
    """Score nonnegative count or indicator inputs against categorical classes."""
    if training_counts.lt(0).any().any():
        raise ValueError("Chi-square requires nonnegative inputs.")
    scores, p_values = chi2(training_counts, training_target)
    return pd.DataFrame({"Chi-square": scores, "p-value": p_values}, index=training_counts.columns)


def anova_scores(training_features, training_target):
    """Score between-class variation relative to within-class variation."""
    scores, p_values = f_classif(training_features, training_target)
    return pd.DataFrame({"F-score": scores, "p-value": p_values}, index=training_features.columns)


def mutual_information_scores(training_features, training_target, *, discrete_features=False):
    """Estimate feature/target dependence with an explicit discrete mask if needed."""
    scores = mutual_info_classif(
        training_features, training_target, discrete_features=discrete_features, random_state=42
    )
    return pd.Series(scores, index=training_features.columns, name="Mutual information")


def sequential_selection(estimator, training_features, training_target, *, n_features,
                         direction, cv, scoring):
    """Run forward or backward wrapper selection inside the caller's training split."""
    selector = SequentialFeatureSelector(
        estimator, n_features_to_select=n_features, direction=direction, cv=cv, scoring=scoring
    ).fit(training_features, training_target)
    return training_features.columns[selector.get_support()].tolist()


def recursive_selection(estimator, training_features, training_target, *, n_features,
                        importance_getter="auto"):
    """Fit RFE using an estimator with coefficients or feature importances."""
    selector = RFE(
        estimator, n_features_to_select=n_features, importance_getter=importance_getter
    ).fit(training_features, training_target)
    return pd.Series(selector.ranking_, index=training_features.columns, name="RFE rank")
