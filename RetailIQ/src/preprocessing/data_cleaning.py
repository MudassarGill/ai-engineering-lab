"""Clean RetailIQ transaction data in memory and validate it before export."""

from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd


INVOICE_DATE_FORMAT = "%m/%d/%Y %H:%M"
IDENTIFIER_COLUMNS = ("customer_id", "invoice_no", "stock_code")
EVENT_TYPES = ("purchase", "cancellation", "potential_return", "ambiguous")


def convert_transaction_types(raw):
    """Return converted data and every non-null source value that failed conversion."""
    converted = raw.copy()
    issues = []
    converted["invoice_date"] = pd.to_datetime(
        raw["invoice_date"], format=INVOICE_DATE_FORMAT, errors="coerce"
    )
    prices = pd.to_numeric(raw["unit_price"], errors="coerce").astype("Float64")
    converted["unit_price"] = prices.mask(prices.isin([float("inf"), float("-inf")]))

    for column in ("invoice_date", "unit_price"):
        failed = raw[column].notna() & converted[column].isna()
        values = raw.loc[failed, ["transaction_id", column]].rename(columns={column: "source_value"})
        values.insert(1, "column", column)
        issues.append(values)

    for column in IDENTIFIER_COLUMNS:
        converted[column] = raw[column].astype("string")

    return converted, pd.concat(issues, ignore_index=True)


def exact_duplicate_mask(raw):
    """Flag repeated raw rows after the first occurrence, excluding the database key."""
    return raw.duplicated(subset=raw.columns.drop("transaction_id"))


def canonical_text(values):
    """Trim surrounding whitespace and represent blank text as missing."""
    trimmed = values.astype("string").str.strip()
    return trimmed.mask(trimmed.eq(""), pd.NA)


def reliable_description_lookup(transactions):
    """Map stock codes with one nonblank description observed on at least two invoices."""
    descriptions = canonical_text(transactions["description"])
    known = transactions[["stock_code", "invoice_no"]].assign(description=descriptions)
    known = known.loc[known["stock_code"].notna() & known["stock_code"].str.strip().ne("")]
    known = known.loc[known["description"].notna()]
    known["invoice_no"] = canonical_text(known["invoice_no"])
    by_product = known.groupby("stock_code").agg(
        description_count=("description", "nunique"),
        invoice_count=("invoice_no", "nunique"),
        description=("description", "first"),
    )
    reliable = by_product["description_count"].eq(1) & by_product["invoice_count"].ge(2)
    return by_product.loc[reliable, "description"]


def classify_transactions(transactions):
    """Classify lines conservatively using the source invoice prefix, quantity, and price."""
    invoice = canonical_text(transactions["invoice_no"])
    cancelled = invoice.str.upper().str.startswith("C", na=False)
    positive_price = transactions["unit_price"].gt(0).fillna(False)
    quantity = transactions["quantity"]
    eligible = invoice.notna() & ~cancelled & positive_price

    events = pd.Series("ambiguous", index=transactions.index, dtype="string")
    events.loc[eligible & quantity.gt(0).fillna(False)] = "purchase"
    events.loc[eligible & quantity.lt(0).fillna(False)] = "potential_return"
    events.loc[cancelled] = "cancellation"
    return events


def _confirmed_duplicate_mask(raw, confirmed_duplicate_ids):
    # Require caller-supplied source evidence. Each removed row must have an exact
    # counterpart among the retained rows, ignoring only the generated key.
    remove = raw["transaction_id"].isin(confirmed_duplicate_ids)
    if remove.sum() != len(set(confirmed_duplicate_ids)):
        raise ValueError("Every confirmed duplicate ID must exist in the raw data.")
    if remove.any():
        columns = raw.columns.drop("transaction_id")
        retained_then_removed = pd.concat([raw.loc[~remove, columns], raw.loc[remove, columns]])
        if not retained_then_removed.duplicated().iloc[-int(remove.sum()):].all():
            raise ValueError("Each removed ID must have an exact counterpart that is retained.")
    return remove


def clean_transactions(raw, *, confirmed_duplicate_ids=()):
    """Return cleaned rows, an audit of changes, and conversion issues.

    Keep all rows by default. Pass IDs only when source evidence confirms that
    those exact copies were recorded in error.
    """
    if raw["transaction_id"].isna().any() or not raw["transaction_id"].is_unique:
        raise ValueError("Raw transaction IDs must be present and unique.")

    remove = _confirmed_duplicate_mask(raw, tuple(confirmed_duplicate_ids))
    retained = raw.loc[~remove]
    cleaned, conversion_issues = convert_transaction_types(retained)
    counts = {
        "Exact duplicate candidates in raw data": int(exact_duplicate_mask(raw).sum()),
        "Source-confirmed duplicate rows removed": int(remove.sum()),
        "Invoice dates converted successfully": int(cleaned["invoice_date"].notna().sum()),
        "Unit prices converted successfully": int(cleaned["unit_price"].notna().sum()),
    }
    for column in ("invoice_date", "unit_price"):
        counts[f"{column} conversion failures retained as missing"] = int(
            conversion_issues["column"].eq(column).sum()
        )
    for column in IDENTIFIER_COLUMNS:
        dtype_changed = retained[column].dtype != cleaned[column].dtype
        counts[f"{column} values represented as string dtype"] = (
            int(retained[column].notna().sum()) if dtype_changed else 0
        )

    for column in ("description", "country"):
        original = cleaned[column].astype("string")
        cleaned[column] = canonical_text(original)
        counts[f"{column} nonblank values trimmed"] = int(original.ne(cleaned[column]).sum())
        counts[f"{column} blank values marked missing"] = int(
            (original.notna() & cleaned[column].isna()).sum()
        )

    lookup = reliable_description_lookup(cleaned)
    mapped_descriptions = cleaned["stock_code"].map(lookup).astype("string")
    filled = cleaned["description"].isna() & mapped_descriptions.notna()
    cleaned.loc[filled, "description"] = mapped_descriptions[filled]
    cleaned["description_filled"] = filled
    cleaned["transaction_type"] = classify_transactions(cleaned)
    counts["Descriptions filled from reliable stock codes"] = int(filled.sum())
    counts["Rows assigned a transaction type"] = len(cleaned)

    validate_cleaned_transactions(raw, cleaned, confirmed_duplicate_ids=raw.loc[remove, "transaction_id"])
    return cleaned, pd.Series(counts, name="Records"), conversion_issues


def validate_cleaned_transactions(raw, cleaned, *, confirmed_duplicate_ids=()):
    """Check retained rows, identifiers, core fields, converted dtypes, and event labels."""
    remove = _confirmed_duplicate_mask(raw, tuple(confirmed_duplicate_ids))
    retained = raw.loc[~remove]
    unchanged = ["transaction_id", *IDENTIFIER_COLUMNS, "quantity"]
    expected = retained[unchanged].astype({column: "string" for column in IDENTIFIER_COLUMNS})
    if not expected.equals(cleaned[unchanged]):
        raise ValueError("Cleaning changed the retained row order, identifiers, or quantity values.")

    if not pd.api.types.is_datetime64_any_dtype(cleaned["invoice_date"]):
        raise ValueError("The cleaned invoice date must have a datetime dtype.")
    if cleaned["unit_price"].dtype != pd.Float64Dtype():
        raise ValueError("The cleaned unit price must have a nullable numeric dtype.")
    if not cleaned["transaction_type"].equals(classify_transactions(cleaned)):
        raise ValueError("Cleaned transaction types do not match the classification rules.")
    if (retained["unit_price"].isna() & cleaned["unit_price"].notna()).any():
        raise ValueError("Cleaning assigned a price where the source price was missing.")


def save_cleaned_transactions(cleaned, path):
    """Write the validated data to CSV, replacing the destination after a complete write."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, suffix=".tmp", delete=False
        ) as output:
            temporary_path = Path(output.name)
            cleaned.to_csv(output, index=False)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def load_cleaned_transactions(path):
    """Read a Phase 6 export without losing identifier text, and check its integrity."""
    dtypes = {
        "transaction_id": "Int64",
        "quantity": "Int64",
        "unit_price": "Float64",
        "description_filled": "boolean",
        **dict.fromkeys((*IDENTIFIER_COLUMNS, "country", "description", "transaction_type"), "string"),
    }
    cleaned = pd.read_csv(path, dtype=dtypes, keep_default_na=False, na_values=[""])
    expected = {*dtypes, "invoice_date"}
    if set(cleaned.columns) != expected:
        raise ValueError("Unexpected columns in the Phase 6 export. Regenerate it from Phase 6.")

    cleaned["invoice_date"] = pd.to_datetime(cleaned["invoice_date"], format="ISO8601", errors="raise")
    transaction_ids = cleaned["transaction_id"]
    if transaction_ids.isna().any() or not transaction_ids.is_unique:
        raise ValueError("Cleaned transaction IDs must be present and unique.")
    if cleaned["unit_price"].isin([float("inf"), float("-inf")]).any():
        raise ValueError("The cleaned export contains a non-finite unit price.")
    if not cleaned["transaction_type"].equals(classify_transactions(cleaned)):
        raise ValueError("The cleaned transaction labels are inconsistent with the Phase 6 rules.")
    if cleaned["description_filled"].isna().any() or (
        cleaned["description_filled"] & cleaned["description"].isna()
    ).any():
        raise ValueError("The cleaned export has inconsistent description fill markers.")
    return cleaned
