"""Reusable diagnostics for cleaning and preprocessing demonstrations."""

import pandas as pd


def missing_value_summary(frame):
    """Report missing counts and percentages using all rows as the denominator."""
    counts = frame.isna().sum()
    return pd.DataFrame({"Missing": counts, "Missing (%)": counts / (len(frame) or float("nan")) * 100})


def z_scores(values):
    """Return population Z-scores, with missing scores when the spread is zero."""
    spread = values.std(ddof=0)
    if pd.isna(spread) or spread == 0:
        return pd.Series(pd.NA, index=values.index, dtype="Float64", name=values.name)
    return (values - values.mean()) / spread


def iqr_bounds(values, *, multiplier=1.5):
    """Return the quartiles, IQR, and Tukey-style lower and upper bounds."""
    if multiplier < 0:
        raise ValueError("The IQR multiplier must be non-negative.")
    q1 = values.quantile(0.25)
    q3 = values.quantile(0.75)
    spread = q3 - q1
    return pd.Series({
        "Q1": q1,
        "Q3": q3,
        "IQR": spread,
        "Lower": q1 - multiplier * spread,
        "Upper": q3 + multiplier * spread,
    })
